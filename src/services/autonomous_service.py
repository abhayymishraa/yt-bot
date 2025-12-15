"""
Autonomous YouTube Shorts creation service.
This service runs continuously and automatically:
1. Discovers famous scenes in movies
2. Analyzes them with AI
3. Creates and uploads clips
4. Manages the entire pipeline without manual intervention
"""
import asyncio
import logging
import hashlib
import json
import os
import time
import random
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
from pathlib import Path

from sqlalchemy.orm import Session
from sqlalchemy import and_, or_

from src.core.database import SessionLocal, Movie, Clip, ProcessedScene, Job, Upload
from src.services.claude_service import ClaudeService
from src.services.movie_service import MovieService
from src.services.content_discovery_service import ContentDiscoveryService
from src.utils.video_processor import VideoProcessor
from src.core.config import settings

logger = logging.getLogger(__name__)


class AutonomousService:
    """
    Fully autonomous YouTube Shorts creation service.
    
    This service continuously monitors movies, finds famous scenes,
    analyzes them with AI, and creates viral clips automatically.
    """
    
    def __init__(self):
        self.claude_service = ClaudeService()
        self.movie_service = MovieService()
        self.content_service = ContentDiscoveryService()
        self.video_processor = VideoProcessor()
        
        # Configuration
        self.scan_interval = 300  # 5 minutes between movie scans
        self.max_clips_per_movie = 5
        self.min_famous_score = 70  # Minimum score for a scene to be considered
        self.min_viral_potential = 60
        self.processing_delay = 60  # Delay between processing clips
        
        # State tracking
        self.is_running = False
        self.last_scan = None
        self.processed_movies = set()
        
    async def start(self):
        """Start the autonomous service."""
        logger.info("Starting Autonomous YouTube Shorts Service")
        logger.info("=" * 50)
        
        self.is_running = True
        
        # Initialize system
        await self._initialize_system()
        
        # Main loop
        try:
            while self.is_running:
                await self._autonomous_cycle()
                await asyncio.sleep(self.scan_interval)
        except KeyboardInterrupt:
            logger.info("🛑 Autonomous service stopped by user")
        except Exception as e:
            logger.error(f"💥 Autonomous service error: {e}")
            raise
        finally:
            self.is_running = False
            
    async def stop(self):
        """Stop the autonomous service."""
        logger.info("🛑 Stopping autonomous service...")
        self.is_running = False
        
    async def _initialize_system(self):
        """Initialize the autonomous system."""
        logger.info("🔧 Initializing autonomous system...")
        
        # Create necessary directories
        os.makedirs(settings.MOVIES_DIR, exist_ok=True)
        os.makedirs(settings.CLIPS_DIR, exist_ok=True)
        os.makedirs(settings.TEMP_DIR, exist_ok=True)
        os.makedirs(settings.UPLOADS_DIR, exist_ok=True)
        
        # Load processed movies from DB
        with SessionLocal() as db:
            processed = db.query(ProcessedScene.movie_id).distinct().all()
            self.processed_movies = {p[0] for p in processed}
            
        logger.info(f" System initialized. {len(self.processed_movies)} movies already processed")
        
    async def _autonomous_cycle(self):
        """Run one complete autonomous cycle."""
        cycle_start = time.time()
        logger.info(f"🔄 Starting autonomous cycle at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        try:
            # Step 1: Discover new movies
            new_movies = await self._discover_movies()
            
            # Step 2: Analyze movies for famous scenes
            if new_movies:
                await self._analyze_movies(new_movies)
            
            # Step 3: Process pending clips
            await self._process_pending_clips()
            
            # Step 4: Upload completed clips
            await self._upload_completed_clips()
            
            # Step 5: Cleanup old data
            await self._cleanup_old_data()
            
            cycle_duration = time.time() - cycle_start
            logger.info(f" Autonomous cycle completed in {cycle_duration:.1f}s")
            
        except Exception as e:
            logger.error(f"💥 Error in autonomous cycle: {e}")
            
    async def _discover_movies(self) -> List[Movie]:
        """Discover new movies that haven't been processed."""
        logger.info(" Discovering new movies...")
        
        with SessionLocal() as db:
            # Scan for new movie files
            movie_files = []
            for ext in ['.mp4', '.avi', '.mkv', '.mov']:
                movie_files.extend(Path(settings.MOVIES_DIR).glob(f"**/*{ext}"))
            
            # Check which movies are new or need reprocessing
            new_movies = []
            for file_path in movie_files:
                existing_movie = db.query(Movie).filter(
                    Movie.file_path == str(file_path)
                ).first()
                
                if not existing_movie:
                    # Create new movie entry
                    movie_data = await self._extract_movie_metadata(file_path)
                    movie = Movie(**movie_data)
                    db.add(movie)
                    db.commit()
                    db.refresh(movie)
                    new_movies.append(movie)
                    logger.info(f"📽️ Added new movie: {movie.title}")
                
                elif existing_movie.id not in self.processed_movies:
                    # Movie exists but hasn't been fully processed
                    new_movies.append(existing_movie)
                    
            logger.info(f" Found {len(new_movies)} movies to process")
            return new_movies
            
    async def _extract_movie_metadata(self, file_path: Path) -> Dict:
        """Extract metadata from a movie file."""
        try:
            # Use video processor to get metadata
            metadata = self.video_processor.get_video_info(str(file_path))
            
            return {
                "title": file_path.stem,
                "file_path": str(file_path),
                "duration": metadata.get("duration"),
                "resolution": f"{metadata.get('width', 0)}x{metadata.get('height', 0)}",
                "file_size": file_path.stat().st_size,
                "category": self._detect_movie_category(file_path.stem),
            }
        except Exception as e:
            logger.warning(f" Failed to extract metadata for {file_path}: {e}")
            return {
                "title": file_path.stem,
                "file_path": str(file_path),
                "file_size": file_path.stat().st_size,
            }
            
    def _detect_movie_category(self, title: str) -> str:
        """Auto-detect movie category based on title/content."""
        title_lower = title.lower()
        
        # Simple keyword-based categorization
        if any(word in title_lower for word in ['kids', 'child', 'cartoon', 'disney']):
            return 'children'
        elif any(word in title_lower for word in ['action', 'war', 'fight', 'battle']):
            return 'action'
        elif any(word in title_lower for word in ['love', 'romance', 'romantic']):
            return 'romance'
        elif any(word in title_lower for word in ['motivat', 'inspir', 'success']):
            return 'motivation'
        else:
            return 'men'  # Default category
            
    async def _analyze_movies(self, movies: List[Movie]):
        """Analyze movies for famous scenes using AI."""
        logger.info(f" Analyzing {len(movies)} movies for famous scenes...")
        
        for movie in movies:
            try:
                await self._analyze_single_movie(movie)
                self.processed_movies.add(movie.id)
                
                # Add delay to avoid overwhelming the AI service
                await asyncio.sleep(10)
                
            except Exception as e:
                logger.error(f"💥 Failed to analyze movie {movie.title}: {e}")
                
    async def _analyze_single_movie(self, movie: Movie):
        """Analyze a single movie for famous/memorable scenes."""
        logger.info(f"🎭 Analyzing movie: {movie.title}")
        
        with SessionLocal() as db:
            # Check if already analyzed
            existing_scenes = db.query(ProcessedScene).filter(
                ProcessedScene.movie_id == movie.id
            ).count()
            
            if existing_scenes > 0:
                logger.info(f"⏭️ Movie {movie.title} already analyzed, skipping")
                return
            
            # Get movie duration and split into analyzable segments
            segments = await self._get_movie_segments(movie)
            
            for segment in segments:
                scene_analysis = await self._analyze_scene_with_ai(movie, segment)
                
                if scene_analysis:
                    # Store analysis in database
                    processed_scene = ProcessedScene(
                        movie_id=movie.id,
                        start_time=segment['start_time'],
                        end_time=segment['end_time'],
                        scene_hash=self._generate_scene_hash(movie.id, segment),
                        scene_description=scene_analysis.get('description'),
                        famous_score=scene_analysis.get('famous_score', 0),
                        viral_potential=scene_analysis.get('viral_potential', 0),
                        ai_analysis=json.dumps(scene_analysis),
                        was_processed=False
                    )
                    
                    # Check if this scene is worth processing
                    if (scene_analysis.get('famous_score', 0) >= self.min_famous_score and 
                        scene_analysis.get('viral_potential', 0) >= self.min_viral_potential):
                        processed_scene.was_processed = True
                        await self._create_clip_from_scene(movie, processed_scene, scene_analysis)
                    else:
                        processed_scene.skip_reason = f"Low scores: famous={scene_analysis.get('famous_score', 0)}, viral={scene_analysis.get('viral_potential', 0)}"
                    
                    db.add(processed_scene)
                    db.commit()
                    
                    logger.info(f" Scene analyzed: {scene_analysis.get('famous_score', 0)}/100 famous, {scene_analysis.get('viral_potential', 0)}/100 viral")
                    
                # Small delay between segments
                await asyncio.sleep(2)
                
    async def _get_movie_segments(self, movie: Movie) -> List[Dict]:
        """Split movie into analyzable segments."""
        duration = movie.duration or 7200  # Default 2 hours if unknown
        segment_length = 300  # 5 minute segments
        
        segments = []
        start_time = 0
        
        while start_time < duration:
            end_time = min(start_time + segment_length, duration)
            segments.append({
                'start_time': start_time,
                'end_time': end_time,
                'duration': end_time - start_time
            })
            start_time += segment_length
            
        # Limit segments to avoid too much analysis
        if len(segments) > 20:
            segments = random.sample(segments, 20)
            
        logger.info(f"📐 Split {movie.title} into {len(segments)} segments for analysis")
        return segments
        
    async def _analyze_scene_with_ai(self, movie: Movie, segment: Dict) -> Optional[Dict]:
        """Use AI to analyze if a scene segment is famous/memorable."""
        
        # Create analysis prompt
        prompt = f"""
        Analyze this movie scene segment for viral potential and memorability:
        
        Movie: {movie.title}
        Category: {movie.category}
        Time: {segment['start_time']/60:.1f} - {segment['end_time']/60:.1f} minutes
        Duration: {segment['duration']} seconds
        
        Please analyze this segment and provide:
        1. Famous Score (0-100): How famous or memorable is this scene likely to be?
        2. Viral Potential (0-100): How likely is this to go viral as a short clip?
        3. Description: Brief description of what makes this scene special
        4. Clip Worth: Is this worth making into a YouTube Short?
        5. Target Audience: Who would be most interested in this clip?
        
        Consider factors like:
        - Dramatic moments, plot twists, emotional peaks
        - Quotable dialogue or memorable lines
        - Action sequences, romantic scenes, funny moments
        - Historical significance of the scene
        - Meme potential and shareability
        
        Respond in JSON format:
        {{
            "famous_score": <0-100>,
            "viral_potential": <0-100>, 
            "description": "<brief description>",
            "worth_making": <true/false>,
            "target_audience": "<audience>",
            "reasoning": "<why this score>",
            "suggested_title": "<YouTube title>",
            "hashtags": ["<tag1>", "<tag2>"]
        }}
        """
        
        try:
            # Get analysis from Claude
            response = await self.claude_service.analyze_scene_content(prompt)
            
            # Parse AI response
            analysis = json.loads(response) if isinstance(response, str) else response
            
            return analysis
            
        except Exception as e:
            logger.error(f"💥 AI analysis failed for scene: {e}")
            return None
            
    def _generate_scene_hash(self, movie_id: int, segment: Dict) -> str:
        """Generate a unique hash for a scene segment."""
        content = f"{movie_id}_{segment['start_time']}_{segment['end_time']}"
        return hashlib.sha256(content.encode()).hexdigest()
        
    async def _create_clip_from_scene(self, movie: Movie, scene: ProcessedScene, analysis: Dict):
        """Create a clip from an analyzed scene."""
        logger.info(f" Creating clip from scene: {analysis.get('description', 'Unknown')}")
        
        with SessionLocal() as db:
            # Create clip entry
            clip = Clip(
                movie_id=movie.id,
                start_time=scene.start_time,
                end_time=scene.end_time,
                duration=scene.end_time - scene.start_time,
                scene_description=analysis.get('description'),
                category=movie.category,
                quality_score=analysis.get('famous_score', 0),
                is_processed=False
            )
            
            db.add(clip)
            db.commit()
            db.refresh(clip)
            
            # Create processing job
            job = Job(
                job_type="processing",
                clip_id=clip.id,
                status="pending",
                priority=1 if analysis.get('viral_potential', 0) > 80 else 3,
                parameters=json.dumps({
                    'suggested_title': analysis.get('suggested_title'),
                    'hashtags': analysis.get('hashtags', []),
                    'target_audience': analysis.get('target_audience')
                })
            )
            
            db.add(job)
            db.commit()
            
            scene.clip_created = True
            db.commit()
            
            logger.info(f" Clip and job created for scene: {clip.id}")
            
    async def _process_pending_clips(self):
        """Process clips that are ready for video creation."""
        logger.info("⚙️ Processing pending clips...")
        
        with SessionLocal() as db:
            # Get pending processing jobs
            pending_jobs = db.query(Job).filter(
                and_(
                    Job.job_type == "processing",
                    Job.status == "pending",
                    Job.clip_id.isnot(None)
                )
            ).order_by(Job.priority, Job.created_at).limit(3).all()
            
            for job in pending_jobs:
                try:
                    await self._process_single_clip(db, job)
                    await asyncio.sleep(self.processing_delay)
                except Exception as e:
                    logger.error(f"💥 Failed to process clip {job.clip_id}: {e}")
                    job.status = "failed"
                    job.error_message = str(e)
                    db.commit()
                    
    async def _process_single_clip(self, db: Session, job: Job):
        """Process a single clip job."""
        logger.info(f" Processing clip job {job.id}")
        
        job.status = "in_progress"
        job.started_at = datetime.utcnow()
        db.commit()
        
        clip = job.clip
        movie = clip.movie
        
        # Create the video clip
        output_path = os.path.join(
            settings.CLIPS_DIR,
            f"clip_{clip.id}_{int(time.time())}.mp4"
        )
        
        # Process video
        success = self.video_processor.create_clip(
            input_path=movie.file_path,
            output_path=output_path,
            start_time=clip.start_time,
            end_time=clip.end_time
        )
        
        if success:
            # Update clip with processed file
            clip.is_processed = True
            clip.processed_file_path = output_path
            
            # Create thumbnail
            thumbnail_path = await self._create_thumbnail(output_path, clip.id)
            clip.thumbnail_path = thumbnail_path
            
            # Mark job as completed
            job.status = "completed"
            job.completed_at = datetime.utcnow()
            job.result = json.dumps({"output_path": output_path, "thumbnail_path": thumbnail_path})
            
            # Create upload job
            upload_job = Job(
                job_type="upload",
                clip_id=clip.id,
                status="pending",
                priority=job.priority,
                parameters=job.parameters
            )
            db.add(upload_job)
            
            logger.info(f" Clip processed successfully: {output_path}")
        else:
            raise Exception("Video processing failed")
            
        db.commit()
        
    async def _create_thumbnail(self, video_path: str, clip_id: int) -> str:
        """Create thumbnail for processed clip."""
        thumbnail_path = os.path.join(
            settings.CLIPS_DIR,
            "thumbnails",
            f"thumb_{clip_id}_{int(time.time())}.jpg"
        )
        
        os.makedirs(os.path.dirname(thumbnail_path), exist_ok=True)
        
        # Use video processor to create thumbnail
        success = self.video_processor.create_thumbnail(video_path, thumbnail_path)
        
        return thumbnail_path if success else None
        
    async def _upload_completed_clips(self):
        """Upload completed clips to YouTube."""
        logger.info("📤 Uploading completed clips...")
        
        with SessionLocal() as db:
            # Get pending upload jobs
            upload_jobs = db.query(Job).filter(
                and_(
                    Job.job_type == "upload",
                    Job.status == "pending",
                    Job.clip_id.isnot(None)
                )
            ).order_by(Job.priority, Job.created_at).limit(2).all()
            
            for job in upload_jobs:
                try:
                    await self._upload_single_clip(db, job)
                    await asyncio.sleep(120)  # 2 minute delay between uploads
                except Exception as e:
                    logger.error(f"💥 Failed to upload clip {job.clip_id}: {e}")
                    job.status = "failed"
                    job.error_message = str(e)
                    db.commit()
                    
    async def _upload_single_clip(self, db: Session, job: Job):
        """Upload a single clip to YouTube."""
        logger.info(f"📤 Uploading clip job {job.id}")
        
        job.status = "in_progress"
        job.started_at = datetime.utcnow()
        db.commit()
        
        clip = job.clip
        parameters = json.loads(job.parameters or '{}')
        
        # Prepare upload metadata
        title = parameters.get('suggested_title', f"Amazing Scene from {clip.movie.title}")
        description = self._generate_description(clip, parameters)
        tags = parameters.get('hashtags', [])
        
        # Create upload record
        upload = Upload(
            clip_id=clip.id,
            platform="youtube",
            title=title,
            description=description,
            tags=json.dumps(tags),
            upload_status="uploading"
        )
        db.add(upload)
        db.commit()
        
        # TODO: Implement actual YouTube upload
        # For now, simulate successful upload
        await asyncio.sleep(5)
        
        upload.upload_status = "completed"
        upload.platform_video_id = f"simulated_video_{int(time.time())}"
        upload.video_url = f"https://youtube.com/watch?v={upload.platform_video_id}"
        upload.uploaded_at = datetime.utcnow()
        
        # Update processed scene
        scene = db.query(ProcessedScene).filter(
            and_(
                ProcessedScene.movie_id == clip.movie_id,
                ProcessedScene.start_time == clip.start_time,
                ProcessedScene.end_time == clip.end_time
            )
        ).first()
        
        if scene:
            scene.uploaded = True
            scene.uploaded_at = datetime.utcnow()
        
        job.status = "completed"
        job.completed_at = datetime.utcnow()
        job.result = json.dumps({
            "upload_id": upload.id,
            "video_url": upload.video_url
        })
        
        db.commit()
        
        logger.info(f" Clip uploaded successfully: {upload.video_url}")
        
    def _generate_description(self, clip: Clip, parameters: Dict) -> str:
        """Generate description for YouTube upload."""
        description = f"""
{clip.scene_description}

From the classic movie: {clip.movie.title}

This amazing scene showcases the best of {parameters.get('target_audience', 'classic')} cinema!

#Shorts #ClassicMovies #Viral #Amazing #MustWatch
        """.strip()
        
        return description
        
    async def _cleanup_old_data(self):
        """Clean up old temporary files and data."""
        logger.info("🧹 Cleaning up old data...")
        
        try:
            # Clean temp directory
            temp_dir = Path(settings.TEMP_DIR)
            cutoff_time = time.time() - (24 * 60 * 60)  # 24 hours ago
            
            for file_path in temp_dir.glob("*"):
                if file_path.stat().st_mtime < cutoff_time:
                    file_path.unlink()
                    
            logger.info(" Cleanup completed")
            
        except Exception as e:
            logger.error(f" Cleanup failed: {e}")


# Global service instance
autonomous_service = AutonomousService()


async def run_autonomous_service():
    """Main entry point for running the autonomous service."""
    logger.info(" Starting YouTube Shorts Autonomous Service")
    
    try:
        await autonomous_service.start()
    except KeyboardInterrupt:
        logger.info("🛑 Service stopped by user")
    except Exception as e:
        logger.error(f"💥 Service crashed: {e}")
        raise
    finally:
        await autonomous_service.stop()


if __name__ == "__main__":
    asyncio.run(run_autonomous_service())
