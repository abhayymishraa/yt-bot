"""
Automatic Movie Download Service
This service automatically downloads public domain movies from legitimate sources
"""
import asyncio
import aiohttp
import logging
import os
import json
import hashlib
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Optional
from urllib.parse import urlparse, urljoin

from sqlalchemy.orm import Session
from src.core.database import SessionLocal, Movie, Configuration
from src.core.config import settings

logger = logging.getLogger(__name__)


class AutoDownloadService:
    """
    Automatically downloads public domain movies from legitimate sources.
    Sources include Internet Archive, Wikimedia Commons, and other legal repositories.
    """
    
    def __init__(self):
        self.session = None
        self.download_dir = Path(settings.MOVIES_DIR)
        self.download_dir.mkdir(parents=True, exist_ok=True)
        
        # Download configuration
        self.max_concurrent_downloads = 2
        self.max_file_size_gb = 5  # Maximum file size to download
        self.min_duration_minutes = 30  # Minimum movie duration
        self.max_duration_minutes = 180  # Maximum movie duration
        
        # Sources configuration
        self.sources = {
            "internet_archive": {
                "enabled": True,
                "api_url": "https://archive.org/advancedsearch.php",
                "download_url": "https://archive.org/download/",
                "collections": [
                    "feature_films",
                    "movies", 
                    "television",
                    "classic_tv",
                    "tv_news"
                ]
            },
            "wikimedia": {
                "enabled": True,
                "api_url": "https://commons.wikimedia.org/w/api.php",
                "categories": [
                    "Public domain films",
                    "Films in the public domain",
                    "Classic films"
                ]
            }
        }
        
        # Download queue and tracking
        self.download_queue = []
        self.downloading = set()
        self.downloaded_hashes = set()
        self.failed_downloads = set()
        
    async def start_auto_download(self):
        """Start the automatic download service."""
        logger.info("🔄 Starting Auto Movie Download Service")
        
        # Initialize session
        self.session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=3600),  # 1 hour timeout
            headers={
                'User-Agent': 'Mozilla/5.0 (compatible; YouTubeBotDownloader/1.0)'
            }
        )
        
        try:
            while True:
                await self._download_cycle()
                await asyncio.sleep(1800)  # 30 minutes between searches
        finally:
            await self.session.close()
            
    async def _download_cycle(self):
        """Run one download cycle."""
        logger.info("🎬 Starting movie discovery and download cycle")
        
        try:
            # Step 1: Search for new movies
            new_movies = await self._search_for_movies()
            
            # Step 2: Filter and prioritize
            filtered_movies = await self._filter_movies(new_movies)
            
            # Step 3: Download movies
            await self._download_movies(filtered_movies)
            
            # Step 4: Update database
            await self._update_movie_database()
            
        except Exception as e:
            logger.error(f"💥 Download cycle error: {e}")
            
    async def _search_for_movies(self) -> List[Dict]:
        """Search for movies from all configured sources."""
        all_movies = []
        
        if self.sources["internet_archive"]["enabled"]:
            ia_movies = await self._search_internet_archive()
            all_movies.extend(ia_movies)
            
        # Add more sources here as needed
        
        logger.info(f"📡 Found {len(all_movies)} potential movies")
        return all_movies
        
    async def _search_internet_archive(self) -> List[Dict]:
        """Search Internet Archive for public domain movies."""
        movies = []
        
        # Search parameters for public domain movies
        search_params = {
            'q': '(collection:feature_films OR collection:movies) AND mediatype:movies AND subject:"public domain"',
            'fl': 'identifier,title,description,date,runtime,downloads,format,size',
            'sort': 'downloads desc',
            'rows': 50,
            'output': 'json'
        }
        
        try:
            async with self.session.get(
                self.sources["internet_archive"]["api_url"],
                params=search_params
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    for doc in data.get('response', {}).get('docs', []):
                        movie_info = await self._parse_ia_movie(doc)
                        if movie_info:
                            movies.append(movie_info)
                            
        except Exception as e:
            logger.error(f"❌ Internet Archive search failed: {e}")
            
        return movies
        
    async def _parse_ia_movie(self, doc: Dict) -> Optional[Dict]:
        """Parse Internet Archive movie document."""
        try:
            identifier = doc.get('identifier')
            title = doc.get('title')
            runtime = doc.get('runtime', '')
            
            # Parse runtime
            duration_minutes = self._parse_duration(runtime)
            
            # Check duration filter
            if (duration_minutes < self.min_duration_minutes or 
                duration_minutes > self.max_duration_minutes):
                return None
                
            # Get movie files info
            files_info = await self._get_ia_files(identifier)
            if not files_info:
                return None
                
            return {
                'source': 'internet_archive',
                'identifier': identifier,
                'title': title or identifier,
                'description': doc.get('description', ''),
                'duration_minutes': duration_minutes,
                'download_url': files_info['download_url'],
                'file_size_mb': files_info['file_size_mb'],
                'format': files_info['format'],
                'quality_score': self._calculate_quality_score(doc, files_info)
            }
            
        except Exception as e:
            logger.error(f"❌ Failed to parse movie {doc.get('identifier')}: {e}")
            return None
            
    async def _get_ia_files(self, identifier: str) -> Optional[Dict]:
        """Get downloadable files for an Internet Archive item."""
        try:
            files_url = f"https://archive.org/metadata/{identifier}"
            
            async with self.session.get(files_url) as response:
                if response.status != 200:
                    return None
                    
                data = await response.json()
                files = data.get('files', [])
                
                # Find best video file
                video_files = [
                    f for f in files 
                    if f.get('format', '').lower() in ['mp4', 'mpeg4', 'h.264']
                    and 'original' not in f.get('name', '').lower()
                ]
                
                if not video_files:
                    return None
                    
                # Sort by file size (prefer reasonable sizes)
                video_files.sort(key=lambda x: abs(
                    int(x.get('size', 0)) - 1000000000  # Prefer ~1GB files
                ))
                
                best_file = video_files[0]
                file_size_mb = int(best_file.get('size', 0)) / (1024 * 1024)
                
                # Check size limits
                if file_size_mb > self.max_file_size_gb * 1024:
                    return None
                    
                return {
                    'download_url': f"https://archive.org/download/{identifier}/{best_file['name']}",
                    'file_size_mb': file_size_mb,
                    'format': best_file.get('format', 'mp4'),
                    'filename': best_file['name']
                }
                
        except Exception as e:
            logger.error(f"❌ Failed to get files for {identifier}: {e}")
            return None
            
    def _parse_duration(self, runtime_str: str) -> int:
        """Parse duration string to minutes."""
        try:
            if not runtime_str:
                return 90  # Default 1.5 hours
                
            # Handle different formats: "1:30:00", "90:00", "90 min", etc.
            runtime_str = str(runtime_str).strip()
            
            if ':' in runtime_str:
                parts = runtime_str.split(':')
                if len(parts) == 3:  # HH:MM:SS
                    hours, minutes, _ = map(int, parts)
                    return hours * 60 + minutes
                elif len(parts) == 2:  # MM:SS
                    minutes, _ = map(int, parts)
                    return minutes
                    
            elif 'min' in runtime_str.lower():
                return int(''.join(filter(str.isdigit, runtime_str)) or 90)
                
            else:
                # Assume it's just a number (minutes)
                return int(''.join(filter(str.isdigit, runtime_str)) or 90)
                
        except:
            return 90  # Default fallback
            
    def _calculate_quality_score(self, doc: Dict, files_info: Dict) -> int:
        """Calculate quality score for movie (0-100)."""
        score = 50  # Base score
        
        # Popularity boost
        downloads = int(doc.get('downloads', 0))
        if downloads > 10000:
            score += 20
        elif downloads > 1000:
            score += 10
            
        # File size bonus (reasonable sizes are better)
        file_size_mb = files_info['file_size_mb']
        if 500 <= file_size_mb <= 2000:  # Sweet spot
            score += 15
        elif 200 <= file_size_mb <= 500:
            score += 10
            
        # Format bonus
        if files_info['format'].lower() == 'mp4':
            score += 10
            
        # Title quality (avoid weird/incomplete titles)
        title = doc.get('title', '')
        if len(title) > 10 and not any(char in title for char in ['_', '.avi', '.mp4']):
            score += 5
            
        return min(100, max(0, score))
        
    async def _filter_movies(self, movies: List[Dict]) -> List[Dict]:
        """Filter and prioritize movies for download."""
        # Remove already downloaded or failed
        filtered = []
        
        for movie in movies:
            movie_hash = self._get_movie_hash(movie)
            
            if (movie_hash not in self.downloaded_hashes and 
                movie_hash not in self.failed_downloads):
                
                # Check if already exists in database
                if not await self._movie_exists_in_db(movie):
                    filtered.append(movie)
                    
        # Sort by quality score
        filtered.sort(key=lambda x: x['quality_score'], reverse=True)
        
        # Limit to max concurrent downloads
        return filtered[:self.max_concurrent_downloads * 2]
        
    def _get_movie_hash(self, movie: Dict) -> str:
        """Generate unique hash for a movie."""
        content = f"{movie['source']}_{movie['identifier']}_{movie['download_url']}"
        return hashlib.md5(content.encode()).hexdigest()
        
    async def _movie_exists_in_db(self, movie: Dict) -> bool:
        """Check if movie already exists in database."""
        with SessionLocal() as db:
            existing = db.query(Movie).filter(
                Movie.title == movie['title']
            ).first()
            return existing is not None
            
    async def _download_movies(self, movies: List[Dict]):
        """Download filtered movies."""
        semaphore = asyncio.Semaphore(self.max_concurrent_downloads)
        
        tasks = []
        for movie in movies:
            if len(self.downloading) < self.max_concurrent_downloads:
                task = self._download_single_movie(movie, semaphore)
                tasks.append(task)
                
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
            
    async def _download_single_movie(self, movie: Dict, semaphore):
        """Download a single movie."""
        movie_hash = self._get_movie_hash(movie)
        
        async with semaphore:
            if movie_hash in self.downloading:
                return
                
            self.downloading.add(movie_hash)
            
            try:
                await self._perform_download(movie)
                self.downloaded_hashes.add(movie_hash)
                logger.info(f"✅ Downloaded: {movie['title']}")
                
            except Exception as e:
                self.failed_downloads.add(movie_hash)
                logger.error(f"❌ Download failed: {movie['title']} - {e}")
                
            finally:
                self.downloading.discard(movie_hash)
                
    async def _perform_download(self, movie: Dict):
        """Perform the actual download."""
        # Create safe filename
        safe_title = "".join(c for c in movie['title'] if c.isalnum() or c in (' ', '-', '_')).strip()
        safe_title = safe_title.replace(' ', '_')
        
        # Determine file extension
        url_path = urlparse(movie['download_url']).path
        ext = Path(url_path).suffix or '.mp4'
        
        filename = f"{safe_title}_{movie['identifier']}{ext}"
        file_path = self.download_dir / filename
        
        # Check if file already exists
        if file_path.exists():
            logger.info(f"⏭️ Skipping existing file: {filename}")
            return
            
        logger.info(f"⬇️ Downloading: {movie['title']} ({movie['file_size_mb']:.0f}MB)")
        
        # Download with progress
        async with self.session.get(movie['download_url']) as response:
            if response.status != 200:
                raise Exception(f"HTTP {response.status}")
                
            file_size = int(response.headers.get('content-length', 0))
            downloaded = 0
            
            with open(file_path, 'wb') as f:
                async for chunk in response.content.iter_chunked(8192):
                    f.write(chunk)
                    downloaded += len(chunk)
                    
                    # Log progress every 50MB
                    if downloaded % (50 * 1024 * 1024) == 0:
                        progress = (downloaded / file_size * 100) if file_size > 0 else 0
                        logger.info(f"📊 {movie['title']}: {progress:.1f}% complete")
                        
        logger.info(f"✅ Download complete: {filename}")
        
    async def _update_movie_database(self):
        """Update database with newly downloaded movies."""
        # This will be picked up by the autonomous service's movie discovery
        logger.info("🔄 Database will be updated by autonomous service")
        
    async def get_download_stats(self) -> Dict:
        """Get download statistics."""
        movie_files = list(self.download_dir.glob("*.mp4")) + list(self.download_dir.glob("*.avi"))
        
        total_size = sum(f.stat().st_size for f in movie_files) / (1024**3)  # GB
        
        return {
            "total_movies": len(movie_files),
            "total_size_gb": round(total_size, 2),
            "currently_downloading": len(self.downloading),
            "download_queue_size": len(self.download_queue),
            "failed_downloads": len(self.failed_downloads),
            "downloaded_today": len([
                f for f in movie_files 
                if datetime.fromtimestamp(f.stat().st_mtime).date() == datetime.now().date()
            ])
        }


# Global service instance
auto_download_service = AutoDownloadService()


async def run_auto_download_service():
    """Main entry point for the auto download service."""
    logger.info("🚀 Starting Auto Movie Download Service")
    
    try:
        await auto_download_service.start_auto_download()
    except KeyboardInterrupt:
        logger.info("🛑 Auto download service stopped by user")
    except Exception as e:
        logger.error(f"💥 Auto download service crashed: {e}")
        raise


if __name__ == "__main__":
    asyncio.run(run_auto_download_service())