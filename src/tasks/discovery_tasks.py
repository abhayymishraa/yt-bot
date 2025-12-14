"""
Celery tasks for clip discovery and analysis with AI integration.
"""
from celery import current_task
import json
import os
import subprocess
import asyncio
from typing import List, Dict, Optional
from datetime import datetime

from src.core.celery_app import celery_app
from src.core.database import SessionLocal, Movie, Clip, Job
from src.core.config import settings
from src.services.claude_service import ClaudeService
from src.services.content_discovery_service import ContentDiscoveryService


@celery_app.task(bind=True)
def discover_clips_batch(self, job_id: int):
    """
    Discover clips from movies in batch.
    """
    db = SessionLocal()
    try:
        # Get job details
        job = db.query(Job).filter(Job.id == job_id).first()
        if not job:
            raise ValueError(f"Job {job_id} not found")
        
        # Update job status
        job.status = "in_progress"
        job.started_at = datetime.utcnow()
        db.commit()
        
        # Parse parameters
        parameters = json.loads(job.parameters) if job.parameters else {}
        movie_id = parameters.get("movie_id")
        category = parameters.get("category")
        
        # Get movies to process
        query = db.query(Movie).filter(Movie.is_active == True)
        if movie_id:
            query = query.filter(Movie.id == movie_id)
        if category:
            query = query.filter(Movie.category == category)
        
        movies = query.all()
        
        total_clips = 0
        processed_movies = 0
        
        for movie in movies:
            try:
                # Discover clips for this movie
                clips = discover_movie_clips(movie)
                
                # Save clips to database
                for clip_data in clips:
                    clip = Clip(
                        movie_id=movie.id,
                        start_time=clip_data["start_time"],
                        end_time=clip_data["end_time"],
                        duration=clip_data["duration"],
                        dialogue_density=clip_data.get("dialogue_density"),
                        scene_description=clip_data.get("scene_description"),
                        category=clip_data.get("category", movie.category),
                        quality_score=clip_data.get("quality_score", 50.0)
                    )
                    db.add(clip)
                
                db.commit()
                total_clips += len(clips)
                processed_movies += 1
                
                # Update task progress
                current_task.update_state(
                    state='PROGRESS',
                    meta={
                        'processed_movies': processed_movies,
                        'total_movies': len(movies),
                        'total_clips': total_clips
                    }
                )
                
            except Exception as e:
                print(f"Error processing movie {movie.id}: {e}")
                continue
        
        # Update job completion
        job.status = "completed"
        job.completed_at = datetime.utcnow()
        job.result = json.dumps({
            "processed_movies": processed_movies,
            "total_clips": total_clips
        })
        db.commit()
        
        return {
            "processed_movies": processed_movies,
            "total_clips": total_clips
        }
        
    except Exception as e:
        # Handle job failure
        job.status = "failed"
        job.error_message = str(e)
        job.completed_at = datetime.utcnow()
        db.commit()
        raise
    
    finally:
        db.close()


def discover_movie_clips(movie: Movie) -> List[Dict]:
    """
    Discover clips from a single movie using rule-based analysis enhanced with AI.
    """
    clips = []
    
    # Check if movie file exists
    if not os.path.exists(movie.file_path):
        print(f"Movie file not found: {movie.file_path}")
        return clips
    
    # Analyze subtitles if available
    if movie.subtitle_path and os.path.exists(movie.subtitle_path):
        clips.extend(analyze_subtitle_clips(movie))
    
    # Analyze video structure
    clips.extend(analyze_video_structure(movie))
    
    # Filter and deduplicate clips
    clips = filter_and_merge_clips(clips, movie)
    
    # Enhance clips with AI analysis
    clips = enhance_clips_with_ai(clips, movie)
    
    return clips


def analyze_subtitle_clips(movie: Movie) -> List[Dict]:
    """
    Analyze subtitles to find interesting dialogue segments.
    """
    clips = []
    
    try:
        import pysubs2
        
        # Load subtitles
        subs = pysubs2.load(movie.subtitle_path)
        
        # Group subtitles into potential clips
        current_segment = []
        segment_start = None
        word_count = 0
        
        for line in subs:
            # Convert milliseconds to seconds
            start_time = line.start / 1000.0
            end_time = line.end / 1000.0
            
            # Count words in the line
            words = len(line.text.split())
            
            # Start new segment if needed
            if not current_segment:
                segment_start = start_time
                current_segment = [line]
                word_count = words
                continue
            
            # Check if we should continue the segment
            time_gap = start_time - (current_segment[-1].end / 1000.0)
            segment_duration = end_time - segment_start
            
            # End segment if:
            # - Too long (> max duration)
            # - Large time gap (> 3 seconds)
            # - Minimum duration reached and natural break
            if (segment_duration > settings.MAX_CLIP_DURATION or
                time_gap > 3.0 or
                (segment_duration > settings.MIN_CLIP_DURATION and time_gap > 1.0)):
                
                # Create clip from current segment
                if segment_duration >= settings.MIN_CLIP_DURATION:
                    clips.append({
                        "start_time": segment_start,
                        "end_time": current_segment[-1].end / 1000.0,
                        "duration": segment_duration,
                        "dialogue_density": word_count / (segment_duration / 60.0) if segment_duration > 0 else 0,
                        "scene_description": " ".join([l.text for l in current_segment[:3]]),
                        "quality_score": calculate_dialogue_quality_score(current_segment, word_count, segment_duration)
                    })
                
                # Start new segment
                segment_start = start_time
                current_segment = [line]
                word_count = words
            else:
                # Continue current segment
                current_segment.append(line)
                word_count += words
        
        # Handle last segment
        if current_segment and segment_start is not None:
            segment_duration = (current_segment[-1].end / 1000.0) - segment_start
            if segment_duration >= settings.MIN_CLIP_DURATION:
                clips.append({
                    "start_time": segment_start,
                    "end_time": current_segment[-1].end / 1000.0,
                    "duration": segment_duration,
                    "dialogue_density": word_count / (segment_duration / 60.0) if segment_duration > 0 else 0,
                    "scene_description": " ".join([l.text for l in current_segment[:3]]),
                    "quality_score": calculate_dialogue_quality_score(current_segment, word_count, segment_duration)
                })
    
    except Exception as e:
        print(f"Error analyzing subtitles for {movie.file_path}: {e}")
    
    return clips


def analyze_video_structure(movie: Movie) -> List[Dict]:
    """
    Analyze video structure to find scene changes and interesting segments.
    """
    clips = []
    
    try:
        # Use FFmpeg to detect scene changes
        cmd = [
            'ffmpeg',
            '-i', movie.file_path,
            '-filter:v', 'select="gt(scene,0.3)",showinfo',
            '-f', 'null',
            '-',
            '2>&1'
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        
        # Parse scene change timestamps
        scene_times = []
        for line in result.stderr.split('\n'):
            if 'pts_time:' in line:
                try:
                    # Extract timestamp
                    timestamp_str = line.split('pts_time:')[1].split()[0]
                    timestamp = float(timestamp_str)
                    scene_times.append(timestamp)
                except:
                    continue
        
        # Create clips from scene boundaries
        if len(scene_times) > 1:
            for i in range(len(scene_times) - 1):
                start_time = scene_times[i]
                end_time = scene_times[i + 1]
                duration = end_time - start_time
                
                # Only include clips within duration limits
                if settings.MIN_CLIP_DURATION <= duration <= settings.MAX_CLIP_DURATION:
                    clips.append({
                        "start_time": start_time,
                        "end_time": end_time,
                        "duration": duration,
                        "scene_description": f"Scene change at {start_time:.1f}s",
                        "quality_score": 40.0  # Base score for scene-based clips
                    })
    
    except Exception as e:
        print(f"Error analyzing video structure for {movie.file_path}: {e}")
    
    return clips


def calculate_dialogue_quality_score(subtitle_lines: List, word_count: int, duration: float) -> float:
    """
    Calculate quality score for dialogue-based clips.
    """
    base_score = 50.0
    
    # Factor in dialogue density (words per minute)
    wpm = word_count / (duration / 60.0) if duration > 0 else 0
    if 80 <= wpm <= 160:  # Good speaking pace
        base_score += 20
    elif wpm > 160:  # Too fast
        base_score -= 10
    elif wpm < 50:  # Too slow
        base_score -= 15
    
    # Factor in text quality indicators
    text = " ".join([line.text for line in subtitle_lines])
    
    # Check for emotional indicators
    emotional_words = ['!', '?', 'amazing', 'incredible', 'wonderful', 'terrible', 'love', 'hate']
    if any(word.lower() in text.lower() for word in emotional_words):
        base_score += 10
    
    # Penalize very short text
    if len(text.split()) < 10:
        base_score -= 15
    
    # Reward medium-length clips
    if 15 <= duration <= 45:
        base_score += 10
    
    return max(0, min(100, base_score))


def filter_and_merge_clips(clips: List[Dict], movie: Movie) -> List[Dict]:
    """
    Filter overlapping clips and merge similar ones.
    """
    if not clips:
        return clips
    
    # Sort clips by start time
    clips.sort(key=lambda x: x["start_time"])
    
    # Merge overlapping or very close clips
    merged_clips = []
    current_clip = clips[0].copy()
    
    for next_clip in clips[1:]:
        # Check if clips overlap or are very close (< 2 seconds apart)
        time_gap = next_clip["start_time"] - current_clip["end_time"]
        
        if time_gap < 2.0 and (current_clip["end_time"] - current_clip["start_time"]) < settings.MAX_CLIP_DURATION:
            # Merge clips
            current_clip["end_time"] = next_clip["end_time"]
            current_clip["duration"] = current_clip["end_time"] - current_clip["start_time"]
            
            # Update quality score (take average)
            current_score = current_clip.get("quality_score", 50)
            next_score = next_clip.get("quality_score", 50)
            current_clip["quality_score"] = (current_score + next_score) / 2
            
            # Update scene description
            current_desc = current_clip.get("scene_description", "")
            next_desc = next_clip.get("scene_description", "")
            if current_desc and next_desc:
                current_clip["scene_description"] = f"{current_desc}; {next_desc}"
        else:
            # Add current clip and start new one
            if current_clip["duration"] >= settings.MIN_CLIP_DURATION:
                merged_clips.append(current_clip)
            current_clip = next_clip.copy()
    
    # Add the last clip
    if current_clip["duration"] >= settings.MIN_CLIP_DURATION:
        merged_clips.append(current_clip)
    
    # Filter by quality score
    quality_threshold = 30.0
    filtered_clips = [clip for clip in merged_clips if clip.get("quality_score", 0) >= quality_threshold]
    
    return filtered_clips


@celery_app.task
def analyze_single_movie(movie_id: int):
    """
    Analyze a single movie for clip discovery.
    """
    db = SessionLocal()
    try:
        movie = db.query(Movie).filter(Movie.id == movie_id).first()
        if not movie:
            raise ValueError(f"Movie {movie_id} not found")
        
        clips = discover_movie_clips(movie)
        
        # Save clips to database
        for clip_data in clips:
            clip = Clip(
                movie_id=movie.id,
                start_time=clip_data["start_time"],
                end_time=clip_data["end_time"],
                duration=clip_data["duration"],
                dialogue_density=clip_data.get("dialogue_density"),
                scene_description=clip_data.get("scene_description"),
                category=clip_data.get("category", movie.category),
                quality_score=clip_data.get("quality_score", 50.0)
            )
            db.add(clip)
        
        db.commit()
        return {"movie_id": movie_id, "clips_found": len(clips)}
        
    finally:
        db.close()


def enhance_clips_with_ai(clips: List[Dict], movie: Movie) -> List[Dict]:
    """
    Enhance clip data with AI-powered analysis using Claude.
    
    Args:
        clips: List of clip dictionaries from rule-based analysis
        movie: Movie object with metadata
        
    Returns:
        Enhanced clips with AI analysis
    """
    claude_service = ClaudeService()
    
    if not claude_service.is_enabled():
        print("Claude AI service not enabled, skipping AI enhancement")
        return clips
    
    enhanced_clips = []
    
    for clip in clips:
        try:
            # Get subtitle text for this specific clip if available
            clip_subtitle_text = None
            if movie.subtitle_path and os.path.exists(movie.subtitle_path):
                clip_subtitle_text = extract_clip_subtitle_text(
                    movie.subtitle_path, 
                    clip['start_time'], 
                    clip['duration']
                )
            
            # Run AI analysis
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            try:
                # Content analysis
                content_analysis = loop.run_until_complete(
                    claude_service.analyze_video_content(
                        subtitle_text=clip_subtitle_text,
                        scene_description=clip.get('scene_description', ''),
                        duration=clip['duration'],
                        movie_title=movie.title,
                        movie_year=movie.year
                    )
                )
                
                # Category suggestion
                category_suggestion = loop.run_until_complete(
                    claude_service.suggest_category(
                        subtitle_text=clip_subtitle_text,
                        scene_description=clip.get('scene_description', ''),
                        movie_title=movie.title,
                        movie_year=movie.year
                    )
                )
                
                # Quality assessment
                quality_assessment = loop.run_until_complete(
                    claude_service.assess_content_quality(
                        content_analysis=content_analysis,
                        target_category=category_suggestion.get('category', 'general')
                    )
                )
                
                # Appropriateness check
                appropriateness = loop.run_until_complete(
                    claude_service.check_content_appropriateness(
                        subtitle_text=clip_subtitle_text,
                        scene_description=clip.get('scene_description', ''),
                        target_category=category_suggestion.get('category', 'general')
                    )
                )
                
                # Enhance clip data with AI insights
                enhanced_clip = clip.copy()
                enhanced_clip.update({
                    # AI Analysis
                    'ai_analysis': content_analysis,
                    'ai_category_suggestion': category_suggestion,
                    'ai_quality_assessment': quality_assessment,
                    'ai_appropriateness': appropriateness,
                    
                    # Enhanced metadata
                    'emotional_tone': content_analysis.get('emotional_tone', 'neutral'),
                    'themes': content_analysis.get('themes', []),
                    'target_audience': content_analysis.get('target_audience', 'general'),
                    'engagement_potential': content_analysis.get('engagement_potential', 5),
                    'hook_potential': content_analysis.get('hook_potential', 5),
                    'content_type': content_analysis.get('content_type', 'dialogue'),
                    
                    # Enhanced categorization
                    'suggested_category': category_suggestion.get('category', 'general'),
                    'category_confidence': category_suggestion.get('confidence', 0.5),
                    'category_reasoning': category_suggestion.get('reasoning', ''),
                    
                    # Enhanced quality scoring
                    'ai_quality_score': quality_assessment.get('quality_score', 50),
                    'quality_strengths': quality_assessment.get('strengths', []),
                    'quality_weaknesses': quality_assessment.get('weaknesses', []),
                    'viral_potential': quality_assessment.get('viral_potential', 5),
                    
                    # Content safety
                    'content_appropriate': appropriateness.get('appropriate', True),
                    'appropriateness_confidence': appropriateness.get('confidence', 0.8),
                    'content_warnings': appropriateness.get('issues', []),
                    'risk_level': appropriateness.get('risk_level', 'low'),
                    
                    # AI enhancement flag
                    'ai_enhanced': True,
                    'ai_analysis_timestamp': datetime.utcnow().isoformat()
                })
                
                # Update quality score with AI assessment
                ai_quality = quality_assessment.get('quality_score', 50)
                rule_quality = clip.get('quality_score', 50)
                
                # Weighted combination: 60% AI, 40% rule-based
                enhanced_clip['quality_score'] = (ai_quality * 0.6) + (rule_quality * 0.4)
                
                # Use AI suggested category if confidence is high
                if category_suggestion.get('confidence', 0) > 0.7:
                    enhanced_clip['category'] = category_suggestion.get('category')
                
                # Update scene description with AI insights
                if content_analysis.get('key_moments'):
                    enhanced_clip['scene_description'] = '; '.join(content_analysis['key_moments'][:2])
                
                enhanced_clips.append(enhanced_clip)
                
            finally:
                loop.close()
            
        except Exception as e:
            print(f"Error in AI enhancement for clip at {clip['start_time']}: {e}")
            # Add clip without AI enhancement
            clip['ai_enhanced'] = False
            clip['ai_error'] = str(e)
            enhanced_clips.append(clip)
    
    return enhanced_clips


def extract_clip_subtitle_text(subtitle_path: str, start_time: float, duration: float) -> Optional[str]:
    """
    Extract subtitle text for a specific clip timeframe.
    
    Args:
        subtitle_path: Path to subtitle file
        start_time: Clip start time in seconds
        duration: Clip duration in seconds
        
    Returns:
        Subtitle text for the clip or None
    """
    try:
        import pysubs2
        
        subs = pysubs2.load(subtitle_path)
        
        # Convert to milliseconds
        start_ms = int(start_time * 1000)
        end_ms = int((start_time + duration) * 1000)
        
        clip_text = []
        for line in subs:
            # Check if subtitle overlaps with clip timeframe
            if line.start < end_ms and line.end > start_ms:
                # Clean the text
                clean_text = line.text.replace('\\N', ' ').strip()
                if clean_text:
                    clip_text.append(clean_text)
        
        return ' '.join(clip_text) if clip_text else None
        
    except Exception as e:
        print(f"Error extracting clip subtitle text: {e}")
        return None


@celery_app.task(bind=True)
async def ai_analyze_clip(self, clip_id: int):
    """
    Perform detailed AI analysis on a specific clip.
    
    Args:
        clip_id: ID of the clip to analyze
        
    Returns:
        AI analysis results
    """
    db = SessionLocal()
    claude_service = ClaudeService()
    
    try:
        clip = db.query(Clip).filter(Clip.id == clip_id).first()
        if not clip:
            raise ValueError(f"Clip {clip_id} not found")
        
        if not claude_service.is_enabled():
            return {"error": "Claude AI service not enabled"}
        
        # Get subtitle text for the clip
        subtitle_text = None
        if clip.movie.subtitle_path:
            subtitle_text = extract_clip_subtitle_text(
                clip.movie.subtitle_path,
                clip.start_time,
                clip.duration
            )
        
        # Perform comprehensive AI analysis
        content_analysis = await claude_service.analyze_video_content(
            subtitle_text=subtitle_text,
            scene_description=clip.scene_description,
            duration=clip.duration,
            movie_title=clip.movie.title,
            movie_year=clip.movie.year
        )
        
        category_suggestion = await claude_service.suggest_category(
            subtitle_text=subtitle_text,
            scene_description=clip.scene_description,
            movie_title=clip.movie.title,
            movie_year=clip.movie.year
        )
        
        quality_assessment = await claude_service.assess_content_quality(
            content_analysis=content_analysis,
            target_category=category_suggestion.get('category', 'general')
        )
        
        # Update clip with AI analysis results
        clip.quality_score = quality_assessment.get('quality_score', clip.quality_score)
        
        if category_suggestion.get('confidence', 0) > 0.7:
            clip.category = category_suggestion.get('category')
        
        if content_analysis.get('key_moments'):
            clip.scene_description = '; '.join(content_analysis['key_moments'][:2])
        
        # Store AI analysis in a JSON field (you might need to add this field to the model)
        ai_results = {
            'content_analysis': content_analysis,
            'category_suggestion': category_suggestion,
            'quality_assessment': quality_assessment,
            'analysis_timestamp': datetime.utcnow().isoformat()
        }
        
        db.commit()
        
        return ai_results
        
    except Exception as e:
        print(f"Error in AI clip analysis: {e}")
        raise
    
    finally:
        db.close()


@celery_app.task(bind=True)
def discover_popular_and_safe_clips(self, job_id: int):
    """
    Enhanced clip discovery focusing on popular, famous, and safe content.
    
    Args:
        job_id: ID of the discovery job
        
    Returns:
        Discovery results with safety and popularity analysis
    """
    db = SessionLocal()
    content_discovery = ContentDiscoveryService(db)
    
    try:
        # Get job details
        job = db.query(Job).filter(Job.id == job_id).first()
        if not job:
            raise ValueError(f"Job {job_id} not found")
        
        # Update job status
        job.status = "in_progress"
        job.started_at = datetime.utcnow()
        db.commit()
        
        # Parse parameters
        parameters = json.loads(job.parameters) if job.parameters else {}
        movie_id = parameters.get("movie_id")
        category = parameters.get("category")
        
        # Get movies to process
        query = db.query(Movie).filter(Movie.is_active == True)
        if movie_id:
            query = query.filter(Movie.id == movie_id)
        if category:
            query = query.filter(Movie.category == category)
        
        movies = query.all()
        
        approved_clips = 0
        rejected_clips = 0
        processed_movies = 0
        
        for movie in movies:
            try:
                print(f"Processing movie: {movie.title}")
                
                # First discover clips using existing method
                base_clips = discover_movie_clips(movie)
                
                # Enhanced analysis for each clip
                for clip_data in base_clips:
                    # Create temporary clip object for analysis
                    temp_clip = Clip(
                        movie_id=movie.id,
                        start_time=clip_data["start_time"],
                        end_time=clip_data["end_time"],
                        duration=clip_data["duration"],
                        scene_description=clip_data.get("scene_description"),
                        quality_score=clip_data.get("quality_score", 50)
                    )
                    temp_clip.movie = movie
                    
                    # Run comprehensive analysis
                    loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(loop)
                    
                    try:
                        analysis = loop.run_until_complete(
                            content_discovery.analyze_clip_popularity_and_safety(temp_clip)
                        )
                        
                        # Apply filtering - reject 18+ content
                        safety_analysis = analysis.get('safety_analysis', {})
                        is_adult_content = (
                            safety_analysis.get('adult_content_detected', False) or
                            safety_analysis.get('age_rating', 'G') in ['R', 'X'] or
                            not safety_analysis.get('is_safe', True)
                        )
                        
                        if is_adult_content:
                            rejected_clips += 1
                            print(f"Rejected 18+ content at {clip_data['start_time']}s: {safety_analysis.get('content_warnings', [])}")
                            continue
                        
                        # Only save safe, high-quality content
                        if analysis.get('approved_for_upload', False):
                            # Create enhanced clip
                            clip = Clip(
                                movie_id=movie.id,
                                start_time=clip_data["start_time"],
                                end_time=clip_data["end_time"],
                                duration=clip_data["duration"],
                                dialogue_density=clip_data.get("dialogue_density"),
                                scene_description=clip_data.get("scene_description"),
                                category=movie.category,
                                quality_score=analysis.get('overall_score', 0) * 100
                            )
                            
                            # Mark famous scenes
                            if analysis.get('fame_analysis', {}).get('is_famous_scene'):
                                clip.scene_description = f"[FAMOUS] {clip.scene_description or ''}"
                            
                            db.add(clip)
                            approved_clips += 1
                        else:
                            rejected_clips += 1
                    
                    finally:
                        loop.close()
                
                db.commit()
                processed_movies += 1
                
                # Update task progress
                current_task.update_state(
                    state='PROGRESS',
                    meta={
                        'processed_movies': processed_movies,
                        'total_movies': len(movies),
                        'approved_clips': approved_clips,
                        'rejected_clips': rejected_clips
                    }
                )
                
            except Exception as e:
                print(f"Error processing movie {movie.id}: {e}")
                continue
        
        # Update job completion
        job.status = "completed"
        job.completed_at = datetime.utcnow()
        job.result = json.dumps({
            "processed_movies": processed_movies,
            "approved_clips": approved_clips,
            "rejected_clips": rejected_clips,
            "approval_rate": (approved_clips / (approved_clips + rejected_clips) * 100) if (approved_clips + rejected_clips) > 0 else 0
        })
        db.commit()
        
        return {
            "processed_movies": processed_movies,
            "approved_clips": approved_clips,
            "rejected_clips": rejected_clips
        }
        
    except Exception as e:
        job.status = "failed"
        job.error_message = str(e)
        job.completed_at = datetime.utcnow()
        db.commit()
        raise
    
    finally:
        content_discovery.close()
        db.close()


@celery_app.task
def get_popular_clips_recommendations(category: Optional[str] = None, limit: int = 10):
    """
    Get recommendations for popular, famous, and safe clips to process.
    
    Args:
        category: Optional category filter
        limit: Maximum number of recommendations
        
    Returns:
        List of recommended clips with safety and popularity scores
    """
    db = SessionLocal()
    content_discovery = ContentDiscoveryService(db)
    
    try:
        recommendations = content_discovery.get_popular_clips_recommendations(limit)
        
        # Filter out any 18+ content that might have slipped through
        safe_recommendations = []
        for rec in recommendations:
            clip = db.query(Clip).filter(Clip.id == rec['clip_id']).first()
            if clip and not '[18+]' in (clip.scene_description or ''):
                safe_recommendations.append(rec)
        
        return safe_recommendations
        
    except Exception as e:
        print(f"Error getting recommendations: {e}")
        return []
    
    finally:
        content_discovery.close()
        db.close()
