"""
Movie service for managing the public domain movie catalog.
"""
import os
import subprocess
import json
from typing import List, Dict, Optional, Tuple
from sqlalchemy.orm import Session
from datetime import datetime
import hashlib

from src.core.database import Movie, SessionLocal
from src.core.config import settings


class MovieService:
    """Service for managing movie catalog operations."""
    
    def __init__(self, db: Optional[Session] = None):
        self.db = db or SessionLocal()
    
    def add_movie(self, file_path: str, title: Optional[str] = None, 
                  category: Optional[str] = None, **metadata) -> Movie:
        """
        Add a new movie to the catalog with metadata extraction.
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Movie file not found: {file_path}")
        
        # Extract video metadata
        video_metadata = self.extract_video_metadata(file_path)
        
        # Generate title if not provided
        if not title:
            title = os.path.splitext(os.path.basename(file_path))[0]
        
        # Look for subtitle files
        subtitle_path = self.find_subtitle_file(file_path)
        
        # Create movie record
        movie = Movie(
            title=title,
            file_path=file_path,
            subtitle_path=subtitle_path,
            duration=video_metadata.get("duration"),
            resolution=video_metadata.get("resolution"),
            file_size=os.path.getsize(file_path),
            category=category,
            **metadata
        )
        
        self.db.add(movie)
        self.db.commit()
        self.db.refresh(movie)
        
        return movie
    
    def extract_video_metadata(self, file_path: str) -> Dict:
        """
        Extract metadata from video file using FFmpeg.
        """
        metadata = {}
        
        try:
            # Use ffprobe to get video information
            cmd = [
                'ffprobe',
                '-v', 'quiet',
                '-print_format', 'json',
                '-show_format',
                '-show_streams',
                file_path
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            
            if result.returncode == 0:
                data = json.loads(result.stdout)
                
                # Extract format information
                format_info = data.get('format', {})
                metadata['duration'] = float(format_info.get('duration', 0))
                metadata['file_size'] = int(format_info.get('size', 0))
                metadata['bitrate'] = int(format_info.get('bit_rate', 0))
                
                # Extract video stream information
                video_streams = [s for s in data.get('streams', []) if s.get('codec_type') == 'video']
                if video_streams:
                    video_stream = video_streams[0]
                    width = video_stream.get('width', 0)
                    height = video_stream.get('height', 0)
                    metadata['resolution'] = f"{width}x{height}"
                    metadata['fps'] = eval(video_stream.get('r_frame_rate', '0/1'))
                    metadata['codec'] = video_stream.get('codec_name')
                
                # Extract audio stream information
                audio_streams = [s for s in data.get('streams', []) if s.get('codec_type') == 'audio']
                if audio_streams:
                    audio_stream = audio_streams[0]
                    metadata['audio_codec'] = audio_stream.get('codec_name')
                    metadata['sample_rate'] = int(audio_stream.get('sample_rate', 0))
                
        except Exception as e:
            print(f"Error extracting metadata from {file_path}: {e}")
        
        return metadata
    
    def find_subtitle_file(self, video_path: str) -> Optional[str]:
        """
        Find associated subtitle file for a video.
        """
        base_path = os.path.splitext(video_path)[0]
        subtitle_extensions = ['.srt', '.vtt', '.ass', '.ssa', '.sub']
        
        for ext in subtitle_extensions:
            subtitle_path = base_path + ext
            if os.path.exists(subtitle_path):
                return subtitle_path
        
        # Also check in the same directory with the same filename
        video_dir = os.path.dirname(video_path)
        video_name = os.path.splitext(os.path.basename(video_path))[0]
        
        for ext in subtitle_extensions:
            subtitle_path = os.path.join(video_dir, video_name + ext)
            if os.path.exists(subtitle_path):
                return subtitle_path
        
        return None
    
    def scan_directory(self, directory_path: str, recursive: bool = True) -> List[Movie]:
        """
        Scan a directory for video files and add them to the catalog.
        """
        if not os.path.exists(directory_path):
            raise FileNotFoundError(f"Directory not found: {directory_path}")
        
        video_extensions = ['.mp4', '.avi', '.mkv', '.mov', '.wmv', '.flv', '.webm', '.m4v']
        added_movies = []
        
        if recursive:
            for root, dirs, files in os.walk(directory_path):
                for file in files:
                    if any(file.lower().endswith(ext) for ext in video_extensions):
                        file_path = os.path.join(root, file)
                        
                        # Check if already in catalog
                        existing = self.db.query(Movie).filter(Movie.file_path == file_path).first()
                        if not existing:
                            try:
                                # Determine category from directory structure
                                category = self.guess_category_from_path(file_path, directory_path)
                                movie = self.add_movie(file_path, category=category)
                                added_movies.append(movie)
                            except Exception as e:
                                print(f"Error adding movie {file_path}: {e}")
        else:
            for file in os.listdir(directory_path):
                if any(file.lower().endswith(ext) for ext in video_extensions):
                    file_path = os.path.join(directory_path, file)
                    
                    # Check if already in catalog
                    existing = self.db.query(Movie).filter(Movie.file_path == file_path).first()
                    if not existing:
                        try:
                            category = self.guess_category_from_path(file_path, directory_path)
                            movie = self.add_movie(file_path, category=category)
                            added_movies.append(movie)
                        except Exception as e:
                            print(f"Error adding movie {file_path}: {e}")
        
        return added_movies
    
    def guess_category_from_path(self, file_path: str, base_path: str) -> Optional[str]:
        """
        Guess content category from file path and name.
        """
        relative_path = os.path.relpath(file_path, base_path).lower()
        filename = os.path.basename(file_path).lower()
        
        # Category keywords
        category_keywords = {
            'children': ['kids', 'children', 'family', 'cartoon', 'animated', 'disney'],
            'action': ['action', 'adventure', 'thriller', 'war', 'fight', 'chase'],
            'romance': ['romance', 'love', 'romantic', 'wedding', 'couple'],
            'motivation': ['motivation', 'inspiration', 'success', 'triumph', 'victory'],
            'men': ['sports', 'boxing', 'football', 'basketball', 'racing', 'car', 'motor']
        }
        
        # Check path and filename for category indicators
        text_to_check = relative_path + " " + filename
        
        for category, keywords in category_keywords.items():
            if any(keyword in text_to_check for keyword in keywords):
                return category
        
        return None
    
    def get_movie_statistics(self) -> Dict:
        """
        Get statistics about the movie catalog.
        """
        total_movies = self.db.query(Movie).filter(Movie.is_active == True).count()
        
        # Count by category
        category_counts = {}
        for category in settings.SUPPORTED_CATEGORIES:
            count = self.db.query(Movie).filter(
                Movie.is_active == True,
                Movie.category == category
            ).count()
            category_counts[category] = count
        
        # Calculate total duration and size
        movies = self.db.query(Movie).filter(Movie.is_active == True).all()
        total_duration = sum(movie.duration or 0 for movie in movies)
        total_size = sum(movie.file_size or 0 for movie in movies)
        
        return {
            'total_movies': total_movies,
            'category_counts': category_counts,
            'total_duration_hours': total_duration / 3600,
            'total_size_gb': total_size / (1024**3),
            'average_duration_minutes': (total_duration / total_movies / 60) if total_movies > 0 else 0
        }
    
    def find_movies_by_criteria(self, 
                              category: Optional[str] = None,
                              min_duration: Optional[float] = None,
                              max_duration: Optional[float] = None,
                              has_subtitles: Optional[bool] = None) -> List[Movie]:
        """
        Find movies based on various criteria.
        """
        query = self.db.query(Movie).filter(Movie.is_active == True)
        
        if category:
            query = query.filter(Movie.category == category)
        
        if min_duration is not None:
            query = query.filter(Movie.duration >= min_duration)
        
        if max_duration is not None:
            query = query.filter(Movie.duration <= max_duration)
        
        if has_subtitles is not None:
            if has_subtitles:
                query = query.filter(Movie.subtitle_path.isnot(None))
            else:
                query = query.filter(Movie.subtitle_path.is_(None))
        
        return query.all()
    
    def verify_movie_files(self) -> Dict[str, List[str]]:
        """
        Verify that all movie files in the catalog still exist.
        """
        movies = self.db.query(Movie).filter(Movie.is_active == True).all()
        
        missing_files = []
        missing_subtitles = []
        verified_count = 0
        
        for movie in movies:
            # Check movie file
            if not os.path.exists(movie.file_path):
                missing_files.append(movie.file_path)
                # Mark as inactive
                movie.is_active = False
            else:
                verified_count += 1
            
            # Check subtitle file
            if movie.subtitle_path and not os.path.exists(movie.subtitle_path):
                missing_subtitles.append(movie.subtitle_path)
                movie.subtitle_path = None
        
        self.db.commit()
        
        return {
            'verified_movies': verified_count,
            'missing_files': missing_files,
            'missing_subtitles': missing_subtitles
        }
    
    def update_movie_category(self, movie_id: int, category: str) -> Movie:
        """
        Update the category of a movie.
        """
        if category not in settings.SUPPORTED_CATEGORIES:
            raise ValueError(f"Invalid category: {category}")
        
        movie = self.db.query(Movie).filter(Movie.id == movie_id).first()
        if not movie:
            raise ValueError(f"Movie {movie_id} not found")
        
        movie.category = category
        movie.updated_at = datetime.utcnow()
        self.db.commit()
        
        return movie
    
    def delete_movie(self, movie_id: int, delete_file: bool = False) -> bool:
        """
        Delete a movie from the catalog.
        """
        movie = self.db.query(Movie).filter(Movie.id == movie_id).first()
        if not movie:
            return False
        
        if delete_file:
            try:
                if os.path.exists(movie.file_path):
                    os.remove(movie.file_path)
                if movie.subtitle_path and os.path.exists(movie.subtitle_path):
                    os.remove(movie.subtitle_path)
            except Exception as e:
                print(f"Error deleting files for movie {movie_id}: {e}")
        
        # Soft delete by marking as inactive
        movie.is_active = False
        self.db.commit()
        
        return True
    
    def close(self):
        """Close the database session."""
        if self.db:
            self.db.close()
