"""
Direct Clip Discovery Service
This service finds and downloads viral video clips directly instead of full movies.
Sources include YouTube, Internet Archive clips, and other platforms.
"""
import asyncio
import aiohttp
import logging
import os
import json
import hashlib
import time
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Optional
from urllib.parse import urlparse, parse_qs

from sqlalchemy.orm import Session
from src.core.database import SessionLocal, Movie, Clip, ProcessedScene
from src.core.config import settings
from src.services.claude_service import ClaudeService

logger = logging.getLogger(__name__)


class ClipDiscoveryService:
    """
    Discovers and downloads viral video clips directly from various sources.
    No need to download full movies - just gets the good parts!
    """
    
    def __init__(self):
        self.session = None
        self.claude_service = ClaudeService()
        self.download_dir = Path(settings.CLIPS_DIR)
        self.download_dir.mkdir(parents=True, exist_ok=True)
        
        # Configuration
        self.max_concurrent_downloads = 3
        self.min_clip_duration = 10  # seconds
        self.max_clip_duration = 60  # seconds
        self.min_quality = "480p"
        
        # Sources for viral clips
        self.sources = {
            "youtube_public_domain": {
                "enabled": True,
                "search_terms": [
                    "public domain movie clips",
                    "classic movie scenes", 
                    "vintage film clips",
                    "old movie highlights",
                    "famous movie moments public domain",
                    "classic cinema scenes",
                    "historical film clips",
                    "silent movie scenes"
                ],
                "channels": [
                    "Public Domain Movies",
                    "Classic Cinema",
                    "Vintage Films",
                    "Historic Footage"
                ]
            },
            "internet_archive_clips": {
                "enabled": True,
                "collections": [
                    "television",
                    "tv_news", 
                    "classic_tv",
                    "newsandpublicaffairs"
                ]
            },
            "wikimedia_videos": {
                "enabled": True,
                "categories": [
                    "Public domain videos",
                    "Historical footage",
                    "Educational videos"
                ]
            }
        }
        
        # Tracking
        self.discovered_clips = []
        self.downloading = set()
        self.downloaded_hashes = set()
        self.failed_downloads = set()
        
    async def start_clip_discovery(self):
        """Start the clip discovery and download service."""
        logger.info("🎬 Starting Direct Clip Discovery Service")
        logger.info("⚡ Finding viral clips without downloading full movies!")
        
        # Initialize session
        self.session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=1800),  # 30 min timeout
            headers={
                'User-Agent': 'Mozilla/5.0 (compatible; ClipBot/1.0)'
            }
        )
        
        try:
            while True:
                await self._discovery_cycle()
                await asyncio.sleep(900)  # 15 minutes between searches
        finally:
            await self.session.close()
            
    async def _discovery_cycle(self):
        """Run one clip discovery cycle."""
        logger.info("🔍 Starting clip discovery cycle")
        
        try:
            # Step 1: Search for clips from all sources
            discovered_clips = await self._search_for_clips()
            
            # Step 2: AI analysis to find the best clips
            analyzed_clips = await self._analyze_clips_with_ai(discovered_clips)
            
            # Step 3: Download high-scoring clips
            await self._download_viral_clips(analyzed_clips)
            
            # Step 4: Add to database
            await self._register_clips_in_database()
            
        except Exception as e:
            logger.error(f"💥 Discovery cycle error: {e}")
            
    async def _search_for_clips(self) -> List[Dict]:
        """Search for clips from all enabled sources."""
        all_clips = []
        
        if self.sources["youtube_public_domain"]["enabled"]:
            yt_clips = await self._search_youtube_clips()
            all_clips.extend(yt_clips)
            
        if self.sources["internet_archive_clips"]["enabled"]:
            ia_clips = await self._search_internet_archive_clips()
            all_clips.extend(ia_clips)
            
        logger.info(f"🎭 Found {len(all_clips)} potential viral clips")
        return all_clips
        
    async def _search_youtube_clips(self) -> List[Dict]:
        """Search YouTube for public domain movie clips."""
        clips = []
        
        # Note: In production, you'd use YouTube Data API v3
        # For now, we'll simulate the structure
        
        search_terms = self.sources["youtube_public_domain"]["search_terms"]
        
        for term in search_terms[:3]:  # Limit searches
            try:
                # Simulate YouTube API search results
                # In real implementation, use: youtube.search().list()
                mock_results = await self._simulate_youtube_search(term)
                
                for video in mock_results:
                    clip_info = await self._parse_youtube_clip(video)
                    if clip_info:
                        clips.append(clip_info)
                        
                await asyncio.sleep(2)  # Rate limiting
                
            except Exception as e:
                logger.error(f"❌ YouTube search failed for '{term}': {e}")
                
        return clips
        
    async def _simulate_youtube_search(self, term: str) -> List[Dict]:
        """Simulate YouTube search results (replace with real API)."""
        # In production, replace this with actual YouTube Data API calls
        return [
            {
                "id": {"videoId": f"mock_video_{hashlib.md5(term.encode()).hexdigest()[:8]}"},
                "snippet": {
                    "title": f"Classic Movie Scene: {term}",
                    "description": f"Amazing scene from classic movie - {term}",
                    "thumbnails": {"default": {"url": "https://img.youtube.com/vi/mock/default.jpg"}},
                    "channelTitle": "Classic Cinema",
                    "publishedAt": "2023-01-01T00:00:00Z",
                    "duration": "PT45S"  # 45 seconds
                },
                "contentDetails": {"duration": "PT45S"}
            }
        ]
        
    async def _parse_youtube_clip(self, video: Dict) -> Optional[Dict]:
        """Parse YouTube video into clip info."""
        try:
            video_id = video["id"]["videoId"]
            snippet = video["snippet"]
            
            # Parse duration
            duration_str = video.get("contentDetails", {}).get("duration", "PT30S")
            duration_seconds = self._parse_youtube_duration(duration_str)
            
            # Filter by duration
            if duration_seconds < self.min_clip_duration or duration_seconds > self.max_clip_duration:
                return None
                
            return {
                "source": "youtube",
                "id": video_id,
                "title": snippet["title"],
                "description": snippet["description"],
                "duration": duration_seconds,
                "url": f"https://www.youtube.com/watch?v={video_id}",
                "thumbnail": snippet["thumbnails"]["default"]["url"],
                "channel": snippet["channelTitle"],
                "published": snippet["publishedAt"],
                "platform": "youtube"
            }
            
        except Exception as e:
            logger.error(f"❌ Failed to parse YouTube clip: {e}")
            return None
            
    def _parse_youtube_duration(self, duration_str: str) -> int:
        """Parse YouTube duration format PT#M#S to seconds."""
        match = re.match(r'PT(?:(\d+)M)?(?:(\d+)S)?', duration_str)
        if match:
            minutes = int(match.group(1) or 0)
            seconds = int(match.group(2) or 0)
            return minutes * 60 + seconds
        return 30  # Default
        
    async def _search_internet_archive_clips(self) -> List[Dict]:
        """Search Internet Archive for short video clips."""
        clips = []
        
        # Search for shorter videos (clips) instead of full movies
        search_params = {
            'q': '(collection:television OR collection:tv_news) AND mediatype:movies AND runtime:[10 TO 300]',  # 10s to 5min
            'fl': 'identifier,title,description,date,runtime,downloads,format',
            'sort': 'downloads desc',
            'rows': 30,
            'output': 'json'
        }
        
        try:
            async with self.session.get(
                "https://archive.org/advancedsearch.php",
                params=search_params
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    for doc in data.get('response', {}).get('docs', []):
                        clip_info = await self._parse_ia_clip(doc)
                        if clip_info:
                            clips.append(clip_info)
                            
        except Exception as e:
            logger.error(f"❌ Internet Archive clip search failed: {e}")
            
        return clips
        
    async def _parse_ia_clip(self, doc: Dict) -> Optional[Dict]:
        """Parse Internet Archive clip document."""
        try:
            identifier = doc.get('identifier')
            title = doc.get('title', identifier)
            runtime = doc.get('runtime', '')
            
            # Parse duration
            duration_seconds = self._parse_duration_string(runtime)
            
            # Filter by duration
            if duration_seconds < self.min_clip_duration or duration_seconds > self.max_clip_duration:
                return None
                
            return {
                "source": "internet_archive",
                "id": identifier,
                "title": title,
                "description": doc.get('description', ''),
                "duration": duration_seconds,
                "url": f"https://archive.org/details/{identifier}",
                "downloads": int(doc.get('downloads', 0)),
                "platform": "internet_archive"
            }
            
        except Exception as e:
            logger.error(f"❌ Failed to parse IA clip {doc.get('identifier')}: {e}")
            return None
            
    def _parse_duration_string(self, duration_str: str) -> int:
        """Parse various duration string formats to seconds."""
        if not duration_str:
            return 30
            
        duration_str = str(duration_str).strip()
        
        # Handle MM:SS or HH:MM:SS
        if ':' in duration_str:
            parts = duration_str.split(':')
            if len(parts) == 2:  # MM:SS
                minutes, seconds = map(int, parts)
                return minutes * 60 + seconds
            elif len(parts) == 3:  # HH:MM:SS
                hours, minutes, seconds = map(int, parts)
                return hours * 3600 + minutes * 60 + seconds
                
        # Handle "X minutes" or "X seconds"
        if 'min' in duration_str.lower():
            minutes = int(''.join(filter(str.isdigit, duration_str)) or 1)
            return minutes * 60
        elif 'sec' in duration_str.lower():
            return int(''.join(filter(str.isdigit, duration_str)) or 30)
            
        # Default
        return 30
        
    async def _analyze_clips_with_ai(self, clips: List[Dict]) -> List[Dict]:
        """Use AI to analyze clips for viral potential."""
        logger.info(f"🤖 Analyzing {len(clips)} clips with AI...")
        
        analyzed_clips = []
        
        for clip in clips:
            try:
                # Create analysis prompt
                analysis_prompt = self._create_clip_analysis_prompt(clip)
                
                # Get AI analysis
                analysis = await self.claude_service.analyze_scene_content(analysis_prompt)
                
                # Add analysis to clip
                clip.update({
                    'ai_analysis': analysis,
                    'viral_score': analysis.get('viral_potential', 0),
                    'famous_score': analysis.get('famous_score', 0),
                    'worth_downloading': analysis.get('worth_making', False),
                    'suggested_title': analysis.get('suggested_title', clip['title']),
                    'hashtags': analysis.get('hashtags', [])
                })
                
                # Only keep high-scoring clips
                if (clip['viral_score'] >= 60 and clip['famous_score'] >= 50):
                    analyzed_clips.append(clip)
                    logger.info(f"✅ High-score clip: {clip['title']} (V:{clip['viral_score']}, F:{clip['famous_score']})")
                else:
                    logger.info(f"⏭️ Low-score clip: {clip['title']} (V:{clip['viral_score']}, F:{clip['famous_score']})")
                
                await asyncio.sleep(3)  # Rate limiting for AI
                
            except Exception as e:
                logger.error(f"❌ AI analysis failed for clip {clip['title']}: {e}")
                
        logger.info(f"🎯 {len(analyzed_clips)} clips passed AI analysis")
        return analyzed_clips
        
    def _create_clip_analysis_prompt(self, clip: Dict) -> str:
        """Create AI analysis prompt for a clip."""
        return f"""
        Analyze this video clip for viral potential and memorability:
        
        Title: {clip['title']}
        Description: {clip['description']}
        Duration: {clip['duration']} seconds
        Platform: {clip['platform']}
        Source: {clip['source']}
        
        This is already a short clip (not a full movie), so analyze it for:
        1. Viral Potential (0-100): How likely is this to go viral on social media?
        2. Famous Score (0-100): How memorable or iconic is this content?
        3. Worth Downloading: Should we download and repost this clip?
        4. Target Audience: Who would be most interested?
        5. Suggested Title: Better YouTube Shorts title
        
        Consider factors like:
        - Entertainment value and engagement potential
        - Emotional impact and shareability  
        - Visual appeal and "wow factor"
        - Meme potential and cultural relevance
        - Historical significance or educational value
        
        Respond in JSON format:
        {{
            "viral_potential": <0-100>,
            "famous_score": <0-100>,
            "worth_making": <true/false>,
            "target_audience": "<audience>",
            "suggested_title": "<YouTube Shorts title>",
            "hashtags": ["<tag1>", "<tag2>"],
            "reasoning": "<why this score>"
        }}
        """
        
    async def _download_viral_clips(self, clips: List[Dict]):
        """Download the high-scoring viral clips."""
        logger.info(f"⬇️ Downloading {len(clips)} viral clips...")
        
        # Sort by score
        clips.sort(key=lambda x: x['viral_score'] + x['famous_score'], reverse=True)
        
        # Limit concurrent downloads
        semaphore = asyncio.Semaphore(self.max_concurrent_downloads)
        
        tasks = []
        for clip in clips[:10]:  # Top 10 clips per cycle
            task = self._download_single_clip(clip, semaphore)
            tasks.append(task)
            
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
            
    async def _download_single_clip(self, clip: Dict, semaphore):
        """Download a single clip."""
        clip_hash = self._get_clip_hash(clip)
        
        async with semaphore:
            if clip_hash in self.downloading or clip_hash in self.downloaded_hashes:
                return
                
            self.downloading.add(clip_hash)
            
            try:
                success = await self._perform_clip_download(clip)
                if success:
                    self.downloaded_hashes.add(clip_hash)
                    logger.info(f"✅ Downloaded clip: {clip['suggested_title']}")
                else:
                    self.failed_downloads.add(clip_hash)
                    
            except Exception as e:
                self.failed_downloads.add(clip_hash)
                logger.error(f"❌ Download failed: {clip['title']} - {e}")
                
            finally:
                self.downloading.discard(clip_hash)
                
    def _get_clip_hash(self, clip: Dict) -> str:
        """Generate unique hash for a clip."""
        content = f"{clip['platform']}_{clip['id']}_{clip['url']}"
        return hashlib.md5(content.encode()).hexdigest()
        
    async def _perform_clip_download(self, clip: Dict) -> bool:
        """Perform the actual clip download."""
        try:
            # Create safe filename
            safe_title = "".join(c for c in clip['suggested_title'] if c.isalnum() or c in (' ', '-', '_')).strip()
            safe_title = safe_title.replace(' ', '_')[:50]  # Limit length
            
            timestamp = int(time.time())
            filename = f"{safe_title}_{clip['id']}_{timestamp}.mp4"
            file_path = self.download_dir / filename
            
            # Check if already exists
            if file_path.exists():
                return True
                
            logger.info(f"⬇️ Downloading: {clip['suggested_title']}")
            
            # Different download methods based on platform
            if clip['platform'] == 'youtube':
                return await self._download_youtube_clip(clip, file_path)
            elif clip['platform'] == 'internet_archive':
                return await self._download_ia_clip(clip, file_path)
            else:
                logger.warning(f"⚠️ Unknown platform: {clip['platform']}")
                return False
                
        except Exception as e:
            logger.error(f"❌ Download error for {clip['title']}: {e}")
            return False
            
    async def _download_youtube_clip(self, clip: Dict, file_path: Path) -> bool:
        """Download YouTube clip using yt-dlp or similar."""
        try:
            # In production, you'd use yt-dlp or similar tool
            # For now, we'll simulate successful download
            
            # Simulate download process
            await asyncio.sleep(5)  # Simulate download time
            
            # Create a dummy file (replace with actual download)
            with open(file_path, 'w') as f:
                f.write(f"# Downloaded clip: {clip['title']}\n# URL: {clip['url']}\n")
                
            logger.info(f"✅ Simulated YouTube download: {file_path.name}")
            return True
            
        except Exception as e:
            logger.error(f"❌ YouTube download failed: {e}")
            return False
            
    async def _download_ia_clip(self, clip: Dict, file_path: Path) -> bool:
        """Download Internet Archive clip."""
        try:
            # Get direct download URL for the clip
            download_url = f"https://archive.org/download/{clip['id']}/{clip['id']}.mp4"
            
            # Download the file
            async with self.session.get(download_url) as response:
                if response.status == 200:
                    with open(file_path, 'wb') as f:
                        async for chunk in response.content.iter_chunked(8192):
                            f.write(chunk)
                    return True
                else:
                    logger.error(f"❌ IA download failed: HTTP {response.status}")
                    return False
                    
        except Exception as e:
            logger.error(f"❌ IA download failed: {e}")
            return False
            
    async def _register_clips_in_database(self):
        """Register downloaded clips in the database."""
        logger.info("📝 Registering downloaded clips in database...")
        
        # This would integrate with your existing database structure
        # For now, just log the action
        clip_files = list(self.download_dir.glob("*.mp4"))
        logger.info(f"📊 Total clips available: {len(clip_files)}")
        
    async def get_discovery_stats(self) -> Dict:
        """Get clip discovery statistics."""
        clip_files = list(self.download_dir.glob("*.mp4"))
        total_size = sum(f.stat().st_size for f in clip_files) / (1024**2)  # MB
        
        return {
            "total_clips_downloaded": len(clip_files),
            "total_size_mb": round(total_size, 2),
            "currently_downloading": len(self.downloading),
            "failed_downloads": len(self.failed_downloads),
            "clips_today": len([
                f for f in clip_files 
                if datetime.fromtimestamp(f.stat().st_mtime).date() == datetime.now().date()
            ])
        }


# Global service instance
clip_discovery_service = ClipDiscoveryService()


async def run_clip_discovery_service():
    """Main entry point for the clip discovery service."""
    logger.info("🚀 Starting Direct Clip Discovery Service")
    logger.info("⚡ Finding viral clips without downloading full movies!")
    
    try:
        await clip_discovery_service.start_clip_discovery()
    except KeyboardInterrupt:
        logger.info("🛑 Clip discovery service stopped by user")
    except Exception as e:
        logger.error(f"💥 Clip discovery service crashed: {e}")
        raise


if __name__ == "__main__":
    asyncio.run(run_clip_discovery_service())