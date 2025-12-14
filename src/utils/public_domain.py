"""
Utilities for working with public domain movie sources.
"""
import os
import json
import requests
from typing import List, Dict, Optional
from urllib.parse import urljoin, urlparse
import time

from src.core.config import settings


class PublicDomainSources:
    """Class for discovering and managing public domain movie sources."""
    
    # Known public domain movie collections
    SOURCES = {
        'internet_archive': {
            'name': 'Internet Archive',
            'base_url': 'https://archive.org',
            'search_url': 'https://archive.org/advancedsearch.php',
            'categories': ['feature_films', 'shorts', 'animation']
        },
        'wikimedia_commons': {
            'name': 'Wikimedia Commons',
            'base_url': 'https://commons.wikimedia.org',
            'api_url': 'https://commons.wikimedia.org/w/api.php'
        },
        'prelinger_archives': {
            'name': 'Prelinger Archives',
            'base_url': 'https://archive.org/details/prelinger',
            'description': 'Educational, industrial, and advertising films'
        }
    }
    
    # Curated list of known public domain movies with metadata
    CURATED_MOVIES = [
        {
            'title': 'Night of the Living Dead',
            'year': 1968,
            'category': 'action',
            'duration': 5760,  # 96 minutes
            'description': 'Classic zombie horror film',
            'archive_identifier': 'night_of_the_living_dead'
        },
        {
            'title': 'Plan 9 from Outer Space',
            'year': 1957,
            'category': 'action',
            'duration': 4740,  # 79 minutes
            'description': 'Sci-fi B-movie',
            'archive_identifier': 'Plan9FromOuterSpace'
        },
        {
            'title': 'Charade',
            'year': 1963,
            'category': 'romance',
            'duration': 6780,  # 113 minutes
            'description': 'Romantic thriller with Cary Grant',
            'archive_identifier': 'Charade'
        },
        {
            'title': 'His Girl Friday',
            'year': 1940,
            'category': 'romance',
            'duration': 5520,  # 92 minutes
            'description': 'Screwball comedy',
            'archive_identifier': 'His_Girl_Friday'
        },
        {
            'title': 'Little Prince',
            'year': 1974,
            'category': 'children',
            'duration': 5280,  # 88 minutes
            'description': 'Musical adaptation',
            'archive_identifier': 'TheLittlePrince1974'
        },
        {
            'title': 'Gulliver\'s Travels',
            'year': 1939,
            'category': 'children',
            'duration': 4560,  # 76 minutes
            'description': 'Animated adventure',
            'archive_identifier': 'gulliver_travels_1939'
        },
        {
            'title': 'Triumph of the Will',
            'year': 1935,
            'category': 'motivation',
            'duration': 6600,  # 110 minutes
            'description': 'Historical documentary (use with caution)',
            'archive_identifier': 'TriumphOfTheWill'
        }
    ]
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'YouTube-Shorts-Automation/1.0 (Educational Use)'
        })
    
    def get_curated_movies(self, category: Optional[str] = None) -> List[Dict]:
        """
        Get curated list of public domain movies.
        """
        movies = self.CURATED_MOVIES.copy()
        
        if category:
            movies = [m for m in movies if m.get('category') == category]
        
        return movies
    
    def search_internet_archive(self, 
                              query: str = '',
                              category: Optional[str] = None,
                              limit: int = 50) -> List[Dict]:
        """
        Search Internet Archive for public domain movies.
        """
        search_params = {
            'q': f'collection:opensource_movies OR collection:feature_films {query}',
            'fl': 'identifier,title,description,date,subject,creator,runtime',
            'sort': 'downloads desc',
            'rows': limit,
            'page': 1,
            'output': 'json'
        }
        
        # Add category-specific filters
        if category:
            category_filters = {
                'children': 'animation OR cartoon OR kids OR family',
                'action': 'action OR adventure OR thriller OR war',
                'romance': 'romance OR love OR romantic',
                'motivation': 'documentary OR biography OR success'
            }
            
            if category in category_filters:
                search_params['q'] += f' AND ({category_filters[category]})'
        
        try:
            response = self.session.get(
                self.SOURCES['internet_archive']['search_url'],
                params=search_params,
                timeout=30
            )
            response.raise_for_status()
            
            data = response.json()
            movies = []
            
            for doc in data.get('response', {}).get('docs', []):
                movie_info = {
                    'title': doc.get('title'),
                    'identifier': doc.get('identifier'),
                    'description': doc.get('description'),
                    'year': self._extract_year(doc.get('date')),
                    'runtime': doc.get('runtime'),
                    'subjects': doc.get('subject', []),
                    'creator': doc.get('creator'),
                    'archive_url': f"https://archive.org/details/{doc.get('identifier')}",
                    'category': self._guess_category(doc.get('subject', []), doc.get('title', ''))
                }
                movies.append(movie_info)
            
            return movies
            
        except Exception as e:
            print(f"Error searching Internet Archive: {e}")
            return []
    
    def get_movie_download_info(self, archive_identifier: str) -> Dict:
        """
        Get download information for a movie from Internet Archive.
        """
        metadata_url = f"https://archive.org/metadata/{archive_identifier}"
        
        try:
            response = self.session.get(metadata_url, timeout=30)
            response.raise_for_status()
            
            metadata = response.json()
            
            # Find video files
            video_files = []
            for file_info in metadata.get('files', []):
                if file_info.get('format') in ['MPEG4', 'h.264', 'Matroska', 'MPEG2']:
                    video_files.append({
                        'name': file_info.get('name'),
                        'format': file_info.get('format'),
                        'size': file_info.get('size'),
                        'download_url': f"https://archive.org/download/{archive_identifier}/{file_info.get('name')}"
                    })
            
            # Find subtitle files
            subtitle_files = []
            for file_info in metadata.get('files', []):
                if file_info.get('name', '').endswith(('.srt', '.vtt', '.sub')):
                    subtitle_files.append({
                        'name': file_info.get('name'),
                        'format': file_info.get('format'),
                        'download_url': f"https://archive.org/download/{archive_identifier}/{file_info.get('name')}"
                    })
            
            return {
                'identifier': archive_identifier,
                'title': metadata.get('metadata', {}).get('title'),
                'description': metadata.get('metadata', {}).get('description'),
                'video_files': video_files,
                'subtitle_files': subtitle_files,
                'metadata': metadata.get('metadata', {})
            }
            
        except Exception as e:
            print(f"Error getting download info for {archive_identifier}: {e}")
            return {}
    
    def download_movie(self, archive_identifier: str, 
                      download_dir: str,
                      quality_preference: List[str] = ['MPEG4', 'h.264']) -> Dict:
        """
        Download a movie from Internet Archive.
        """
        download_info = self.get_movie_download_info(archive_identifier)
        
        if not download_info:
            return {'success': False, 'error': 'Could not get download info'}
        
        video_files = download_info.get('video_files', [])
        if not video_files:
            return {'success': False, 'error': 'No video files found'}
        
        # Choose best quality file
        selected_file = None
        for preferred_format in quality_preference:
            for video_file in video_files:
                if video_file['format'] == preferred_format:
                    selected_file = video_file
                    break
            if selected_file:
                break
        
        if not selected_file:
            selected_file = video_files[0]  # Fallback to first file
        
        # Create download directory
        os.makedirs(download_dir, exist_ok=True)
        
        # Download video file
        video_filename = f"{archive_identifier}.{selected_file['name'].split('.')[-1]}"
        video_path = os.path.join(download_dir, video_filename)
        
        try:
            print(f"Downloading {selected_file['name']} to {video_path}")
            response = self.session.get(selected_file['download_url'], stream=True)
            response.raise_for_status()
            
            with open(video_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            # Download subtitles if available
            subtitle_path = None
            subtitle_files = download_info.get('subtitle_files', [])
            if subtitle_files:
                subtitle_file = subtitle_files[0]
                subtitle_filename = f"{archive_identifier}.{subtitle_file['name'].split('.')[-1]}"
                subtitle_path = os.path.join(download_dir, subtitle_filename)
                
                try:
                    print(f"Downloading subtitles to {subtitle_path}")
                    sub_response = self.session.get(subtitle_file['download_url'])
                    sub_response.raise_for_status()
                    
                    with open(subtitle_path, 'wb') as f:
                        f.write(sub_response.content)
                        
                except Exception as e:
                    print(f"Error downloading subtitles: {e}")
                    subtitle_path = None
            
            return {
                'success': True,
                'video_path': video_path,
                'subtitle_path': subtitle_path,
                'metadata': download_info.get('metadata', {})
            }
            
        except Exception as e:
            print(f"Error downloading {archive_identifier}: {e}")
            return {'success': False, 'error': str(e)}
    
    def _extract_year(self, date_str: str) -> Optional[int]:
        """Extract year from date string."""
        if not date_str:
            return None
        
        try:
            # Try to extract 4-digit year
            import re
            year_match = re.search(r'\b(19|20)\d{2}\b', str(date_str))
            if year_match:
                return int(year_match.group())
        except:
            pass
        
        return None
    
    def _guess_category(self, subjects: List[str], title: str) -> Optional[str]:
        """Guess category based on subjects and title."""
        text = ' '.join(subjects + [title]).lower()
        
        category_keywords = {
            'children': ['animation', 'cartoon', 'kids', 'family', 'children'],
            'action': ['action', 'adventure', 'thriller', 'war', 'crime'],
            'romance': ['romance', 'love', 'romantic', 'drama'],
            'motivation': ['documentary', 'biography', 'educational', 'training']
        }
        
        for category, keywords in category_keywords.items():
            if any(keyword in text for keyword in keywords):
                return category
        
        return None


def create_sample_movie_catalog():
    """
    Create a sample movie catalog with curated public domain movies.
    """
    from src.services.movie_service import MovieService
    
    movie_service = MovieService()
    sources = PublicDomainSources()
    
    # Get curated movies
    curated_movies = sources.get_curated_movies()
    
    catalog_file = os.path.join(settings.MOVIES_DIR, 'public_domain_catalog.json')
    
    # Save catalog to file
    with open(catalog_file, 'w') as f:
        json.dump({
            'created_at': str(time.time()),
            'movies': curated_movies,
            'sources': sources.SOURCES
        }, f, indent=2)
    
    print(f"Created movie catalog with {len(curated_movies)} entries")
    print(f"Catalog saved to: {catalog_file}")
    
    return catalog_file
