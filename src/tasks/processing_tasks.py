"""
Celery tasks for video processing operations.
"""
from celery import current_task
import json
import os
from datetime import datetime
from typing import Dict, Optional

from src.core.celery_app import celery_app
from src.core.database import SessionLocal, Clip, Job
from src.core.config import settings
from src.utils.video_processor import VideoProcessor


@celery_app.task(bind=True)
def process_video_clip(self, job_id: int):
    """
    Process a video clip through the complete pipeline.
    
    Args:
        job_id: ID of the processing job
        
    Returns:
        Dictionary with processing results
    """
    db = SessionLocal()
    try:
        # Get job details
        job = db.query(Job).filter(Job.id == job_id).first()
        if not job:
            raise ValueError(f"Job {job_id} not found")
        
        # Get clip details
        clip = db.query(Clip).filter(Clip.id == job.clip_id).first()
        if not clip:
            raise ValueError(f"Clip {job.clip_id} not found")
        
        # Update job status
        job.status = "in_progress"
        job.started_at = datetime.utcnow()
        db.commit()
        
        # Parse processing parameters
        parameters = json.loads(job.parameters) if job.parameters else {}
        category = parameters.get("category", clip.category)
        quality = parameters.get("quality", "medium")
        add_music = parameters.get("add_music", True)
        add_captions = parameters.get("add_captions", True)
        
        # Initialize video processor
        processor = VideoProcessor()
        
        # Generate output paths
        clip_filename = f"clip_{clip.id}_{int(clip.start_time)}_{int(clip.duration)}.mp4"
        temp_paths = []
        
        try:
            # Step 1: Extract clip from original movie
            current_task.update_state(
                state='PROGRESS',
                meta={'step': 'extracting', 'progress': 0.2}
            )
            
            extracted_path = processor.extract_clip(
                input_path=clip.movie.file_path,
                start_time=clip.start_time,
                duration=clip.duration
            )
            temp_paths.append(extracted_path)
            
            # Step 2: Convert to vertical format
            current_task.update_state(
                state='PROGRESS',
                meta={'step': 'converting', 'progress': 0.4}
            )
            
            vertical_path = processor.convert_to_vertical(
                input_path=extracted_path,
                target_width=settings.TARGET_WIDTH,
                target_height=settings.TARGET_HEIGHT
            )
            temp_paths.append(vertical_path)
            current_path = vertical_path
            
            # Step 3: Add background music if requested
            if add_music:
                current_task.update_state(
                    state='PROGRESS',
                    meta={'step': 'adding_music', 'progress': 0.6}
                )
                
                music_path = get_background_music(category)
                if music_path and os.path.exists(music_path):
                    music_video_path = processor.add_background_audio(
                        video_path=current_path,
                        audio_path=music_path,
                        video_volume=0.7,
                        audio_volume=0.3
                    )
                    temp_paths.append(music_video_path)
                    current_path = music_video_path
            
            # Step 4: Add subtitles if available and requested
            if add_captions and clip.movie.subtitle_path:
                current_task.update_state(
                    state='PROGRESS',
                    meta={'step': 'adding_captions', 'progress': 0.8}
                )
                
                # Create subtitle file for this clip duration
                clip_subtitle_path = create_clip_subtitle_file(
                    original_subtitle_path=clip.movie.subtitle_path,
                    start_time=clip.start_time,
                    duration=clip.duration
                )
                
                if clip_subtitle_path:
                    temp_paths.append(clip_subtitle_path)
                    
                    captioned_path = processor.add_subtitles(
                        video_path=current_path,
                        subtitle_path=clip_subtitle_path,
                        font_size=get_font_size_for_category(category),
                        position='bottom'
                    )
                    temp_paths.append(captioned_path)
                    current_path = captioned_path
            
            # Step 5: Final compression and optimization
            current_task.update_state(
                state='PROGRESS',
                meta={'step': 'compressing', 'progress': 0.9}
            )
            
            final_output_path = os.path.join(settings.CLIPS_DIR, clip_filename)
            compressed_path = processor.compress_video(
                input_path=current_path,
                output_path=final_output_path,
                quality=quality
            )
            
            # Step 6: Create thumbnail
            thumbnail_filename = f"clip_{clip.id}_thumb.jpg"
            thumbnail_path = os.path.join(settings.CLIPS_DIR, "thumbnails", thumbnail_filename)
            os.makedirs(os.path.dirname(thumbnail_path), exist_ok=True)
            
            thumbnail_result = processor.create_thumbnail(
                video_path=compressed_path,
                timestamp=clip.duration / 2,  # Middle of clip
                output_path=thumbnail_path
            )
            
            # Update clip record
            clip.is_processed = True
            clip.processed_file_path = compressed_path
            clip.thumbnail_path = thumbnail_result
            
            # Get final file info
            video_info = processor.get_video_info(compressed_path)
            file_size = os.path.getsize(compressed_path)
            
            # Update job completion
            job.status = "completed"
            job.completed_at = datetime.utcnow()
            job.result = json.dumps({
                "output_path": compressed_path,
                "thumbnail_path": thumbnail_result,
                "file_size": file_size,
                "video_info": video_info,
                "processing_steps": {
                    "extracted": True,
                    "converted": True,
                    "music_added": add_music,
                    "captions_added": add_captions and clip.movie.subtitle_path is not None,
                    "compressed": True
                }
            })
            
            db.commit()
            
            # Clean up temporary files
            for temp_path in temp_paths:
                try:
                    if os.path.exists(temp_path):
                        os.remove(temp_path)
                except Exception as e:
                    print(f"Error cleaning up temp file {temp_path}: {e}")
            
            return {
                "clip_id": clip.id,
                "output_path": compressed_path,
                "thumbnail_path": thumbnail_result,
                "file_size": file_size
            }
            
        except Exception as e:
            # Clean up on error
            for temp_path in temp_paths:
                try:
                    if os.path.exists(temp_path):
                        os.remove(temp_path)
                except:
                    pass
            raise e
            
    except Exception as e:
        # Handle job failure
        job.status = "failed"
        job.error_message = str(e)
        job.completed_at = datetime.utcnow()
        db.commit()
        raise
    
    finally:
        db.close()


@celery_app.task
def process_clips_batch(category: Optional[str] = None, limit: int = 5):
    """
    Process multiple clips in batch.
    
    Args:
        category: Optional category filter
        limit: Maximum number of clips to process
        
    Returns:
        Dictionary with batch processing results
    """
    db = SessionLocal()
    try:
        # Find unprocessed clips
        query = db.query(Clip).filter(Clip.is_processed == False)
        
        if category:
            query = query.filter(Clip.category == category)
        
        # Order by quality score (highest first)
        clips = query.order_by(Clip.quality_score.desc()).limit(limit).all()
        
        processed_count = 0
        failed_count = 0
        job_ids = []
        
        for clip in clips:
            try:
                # Create processing job
                job_data = {
                    "job_type": "processing",
                    "clip_id": clip.id,
                    "parameters": json.dumps({
                        "category": category or clip.category,
                        "quality": "medium",
                        "add_music": True,
                        "add_captions": True
                    })
                }
                
                job = Job(**job_data)
                db.add(job)
                db.commit()
                db.refresh(job)
                
                # Submit processing task
                process_video_clip.delay(job.id)
                job_ids.append(job.id)
                processed_count += 1
                
            except Exception as e:
                print(f"Error creating job for clip {clip.id}: {e}")
                failed_count += 1
        
        return {
            "processed_count": processed_count,
            "failed_count": failed_count,
            "job_ids": job_ids
        }
        
    finally:
        db.close()


@celery_app.task
def cleanup_temp_files():
    """
    Clean up temporary files and old processed clips.
    """
    processor = VideoProcessor()
    
    # Clean up temp files older than 24 hours
    processor.cleanup_temp_files(max_age_hours=24)
    
    # Clean up old clips if storage is getting full
    cleanup_old_clips()
    
    return {"message": "Cleanup completed"}


def get_background_music(category: str) -> Optional[str]:
    """
    Get appropriate background music file for a category.
    
    Args:
        category: Content category
        
    Returns:
        Path to music file or None
    """
    music_dir = os.path.join("data", "music")
    
    # Category-specific music mapping
    music_mapping = {
        "children": "upbeat_kids.mp3",
        "action": "energetic_action.mp3",
        "romance": "soft_romantic.mp3",
        "motivation": "inspiring_motivational.mp3",
        "men": "strong_masculine.mp3"
    }
    
    music_filename = music_mapping.get(category, "generic_background.mp3")
    music_path = os.path.join(music_dir, music_filename)
    
    # Return path if file exists
    if os.path.exists(music_path):
        return music_path
    
    # Fallback: look for any music file in the music directory
    if os.path.exists(music_dir):
        for filename in os.listdir(music_dir):
            if filename.lower().endswith(('.mp3', '.wav', '.m4a', '.aac')):
                return os.path.join(music_dir, filename)
    
    return None


def create_clip_subtitle_file(original_subtitle_path: str, 
                            start_time: float, 
                            duration: float) -> Optional[str]:
    """
    Create a subtitle file for a specific clip.
    
    Args:
        original_subtitle_path: Path to original subtitle file
        start_time: Clip start time in seconds
        duration: Clip duration in seconds
        
    Returns:
        Path to clip subtitle file or None
    """
    try:
        import pysubs2
        
        # Load original subtitles
        subs = pysubs2.load(original_subtitle_path)
        
        # Convert times to milliseconds
        start_ms = int(start_time * 1000)
        end_ms = int((start_time + duration) * 1000)
        
        # Filter subtitles for clip timerange
        clip_subs = pysubs2.SSAFile()
        
        for line in subs:
            # Check if subtitle line overlaps with clip
            if line.start < end_ms and line.end > start_ms:
                # Adjust timing relative to clip start
                new_line = line.copy()
                new_line.start = max(0, line.start - start_ms)
                new_line.end = min(end_ms - start_ms, line.end - start_ms)
                
                # Only add if there's meaningful duration
                if new_line.end > new_line.start and new_line.end > 100:  # At least 0.1 seconds
                    clip_subs.append(new_line)
        
        # Save clip subtitle file if we have content
        if len(clip_subs) > 0:
            clip_subtitle_path = os.path.join(
                settings.TEMP_DIR, 
                f"clip_subs_{int(start_time)}_{int(duration)}.srt"
            )
            clip_subs.save(clip_subtitle_path)
            return clip_subtitle_path
    
    except Exception as e:
        print(f"Error creating clip subtitle file: {e}")
    
    return None


def get_font_size_for_category(category: str) -> int:
    """
    Get appropriate font size for subtitle category.
    
    Args:
        category: Content category
        
    Returns:
        Font size in pixels
    """
    font_sizes = {
        "children": 28,  # Larger for kids content
        "action": 24,    # Standard for action
        "romance": 22,   # Slightly smaller for romance
        "motivation": 26, # Larger for impact
        "men": 24        # Standard
    }
    
    return font_sizes.get(category, 24)


def cleanup_old_clips(max_clips: int = 1000):
    """
    Clean up old processed clips if we have too many.
    
    Args:
        max_clips: Maximum number of clips to keep
    """
    db = SessionLocal()
    try:
        # Count processed clips
        total_clips = db.query(Clip).filter(Clip.is_processed == True).count()
        
        if total_clips > max_clips:
            # Get oldest clips to remove
            clips_to_remove = total_clips - max_clips
            old_clips = (
                db.query(Clip)
                .filter(Clip.is_processed == True)
                .order_by(Clip.created_at.asc())
                .limit(clips_to_remove)
                .all()
            )
            
            removed_count = 0
            for clip in old_clips:
                try:
                    # Remove files
                    if clip.processed_file_path and os.path.exists(clip.processed_file_path):
                        os.remove(clip.processed_file_path)
                    
                    if clip.thumbnail_path and os.path.exists(clip.thumbnail_path):
                        os.remove(clip.thumbnail_path)
                    
                    # Remove from database
                    db.delete(clip)
                    removed_count += 1
                    
                except Exception as e:
                    print(f"Error removing clip {clip.id}: {e}")
            
            db.commit()
            print(f"Cleaned up {removed_count} old clips")
    
    finally:
        db.close()


@celery_app.task
def optimize_clip_quality(clip_id: int, target_quality_score: float = 70.0):
    """
    Re-process a clip with optimized settings to improve quality.
    
    Args:
        clip_id: ID of clip to optimize
        target_quality_score: Target quality score
        
    Returns:
        Optimization results
    """
    db = SessionLocal()
    try:
        clip = db.query(Clip).filter(Clip.id == clip_id).first()
        if not clip:
            raise ValueError(f"Clip {clip_id} not found")
        
        # Create optimization job with high quality settings
        job_data = {
            "job_type": "processing",
            "clip_id": clip.id,
            "parameters": json.dumps({
                "category": clip.category,
                "quality": "high",
                "add_music": True,
                "add_captions": True
            })
        }
        
        job = Job(**job_data)
        db.add(job)
        db.commit()
        db.refresh(job)
        
        # Process with high quality settings
        result = process_video_clip(job.id)
        
        # Update quality score
        clip.quality_score = min(target_quality_score, clip.quality_score + 10)
        db.commit()
        
        return result
        
    finally:
        db.close()
