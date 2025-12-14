"""
Celery tasks for uploading videos to platforms with AI-enhanced metadata.
"""
from celery import current_task
import json
import os
import asyncio
from datetime import datetime
from typing import Dict, Optional

from src.core.celery_app import celery_app
from src.core.database import SessionLocal, Clip, Job, Upload
from src.core.config import settings
from src.services.claude_service import ClaudeService


@celery_app.task(bind=True)
def upload_to_platform(self, job_id: int):
    """
    Upload a processed video clip to a platform.
    
    Args:
        job_id: ID of the upload job
        
    Returns:
        Dictionary with upload results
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
        
        # Parse upload parameters
        parameters = json.loads(job.parameters) if job.parameters else {}
        platform = parameters.get("platform", "youtube")
        title = parameters.get("title")
        description = parameters.get("description")
        tags = parameters.get("tags", [])
        privacy_status = parameters.get("privacy_status", "public")
        
        # Check if clip is processed
        if not clip.is_processed or not clip.processed_file_path:
            raise ValueError(f"Clip {clip.id} is not processed")
        
        if not os.path.exists(clip.processed_file_path):
            raise ValueError(f"Processed video file not found: {clip.processed_file_path}")
        
        # Generate AI-enhanced metadata if not provided
        if not title or not description or not tags:
            ai_metadata = generate_ai_enhanced_metadata(clip, platform)
            
            if not title:
                title = ai_metadata.get('title') or generate_video_title(clip)
            
            if not description:
                description = ai_metadata.get('description') or generate_video_description(clip)
            
            if not tags:
                tags = ai_metadata.get('tags') or generate_video_tags(clip)
        
        # Update task progress
        current_task.update_state(
            state='PROGRESS',
            meta={'step': 'uploading', 'platform': platform, 'progress': 0.1}
        )
        
        # Upload based on platform
        upload_result = None
        if platform.lower() == 'youtube':
            upload_result = upload_to_youtube(
                video_path=clip.processed_file_path,
                title=title,
                description=description,
                tags=tags,
                privacy_status=privacy_status,
                thumbnail_path=clip.thumbnail_path
            )
        else:
            raise ValueError(f"Unsupported platform: {platform}")
        
        # Create upload record
        upload = Upload(
            clip_id=clip.id,
            platform=platform.lower(),
            platform_video_id=upload_result.get('video_id'),
            video_url=upload_result.get('video_url'),
            title=title,
            description=description,
            tags=json.dumps(tags),
            upload_status="completed",
            uploaded_at=datetime.utcnow()
        )
        
        db.add(upload)
        
        # Update job completion
        job.status = "completed"
        job.completed_at = datetime.utcnow()
        job.result = json.dumps({
            "platform": platform,
            "video_id": upload_result.get('video_id'),
            "video_url": upload_result.get('video_url'),
            "title": title,
            "upload_id": upload.id
        })
        
        db.commit()
        
        return {
            "clip_id": clip.id,
            "platform": platform,
            "video_id": upload_result.get('video_id'),
            "video_url": upload_result.get('video_url'),
            "upload_id": upload.id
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


@celery_app.task
def process_upload_queue():
    """
    Process pending uploads in batch.
    """
    db = SessionLocal()
    try:
        # Find clips that are processed but not uploaded
        clips_to_upload = (
            db.query(Clip)
            .filter(Clip.is_processed == True)
            .filter(~Clip.id.in_(
                db.query(Upload.clip_id).filter(Upload.upload_status == "completed")
            ))
            .limit(10)  # Process up to 10 uploads at once
            .all()
        )
        
        upload_count = 0
        job_ids = []
        
        for clip in clips_to_upload:
            try:
                # Create upload job
                job_data = {
                    "job_type": "upload",
                    "clip_id": clip.id,
                    "parameters": json.dumps({
                        "platform": "youtube",
                        "privacy_status": "public"
                    })
                }
                
                job = Job(**job_data)
                db.add(job)
                db.commit()
                db.refresh(job)
                
                # Submit upload task
                upload_to_platform.delay(job.id)
                job_ids.append(job.id)
                upload_count += 1
                
            except Exception as e:
                print(f"Error creating upload job for clip {clip.id}: {e}")
        
        return {
            "uploads_queued": upload_count,
            "job_ids": job_ids
        }
        
    finally:
        db.close()


def upload_to_youtube(video_path: str,
                     title: str,
                     description: str,
                     tags: list,
                     privacy_status: str = "public",
                     thumbnail_path: Optional[str] = None) -> Dict:
    """
    Upload video to YouTube using the YouTube Data API.
    
    Args:
        video_path: Path to video file
        title: Video title
        description: Video description
        tags: List of tags
        privacy_status: Privacy status (public, private, unlisted)
        thumbnail_path: Optional path to thumbnail image
        
    Returns:
        Dictionary with upload results
    """
    try:
        from googleapiclient.discovery import build
        from googleapiclient.errors import HttpError
        from googleapiclient.http import MediaFileUpload
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        
        # YouTube API scope
        SCOPES = ['https://www.googleapis.com/auth/youtube.upload']
        
        # Load credentials
        creds = None
        token_path = os.path.join("config", "youtube_token.json")
        credentials_path = os.path.join("config", "youtube_credentials.json")
        
        # Load existing token
        if os.path.exists(token_path):
            creds = Credentials.from_authorized_user_file(token_path, SCOPES)
        
        # Refresh or get new credentials
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                if not os.path.exists(credentials_path):
                    raise FileNotFoundError(
                        "YouTube credentials not found. Please add youtube_credentials.json to config directory."
                    )
                
                flow = InstalledAppFlow.from_client_secrets_file(credentials_path, SCOPES)
                creds = flow.run_local_server(port=0)
            
            # Save credentials for next run
            os.makedirs(os.path.dirname(token_path), exist_ok=True)
            with open(token_path, 'w') as token:
                token.write(creds.to_json())
        
        # Build YouTube service
        youtube = build('youtube', 'v3', credentials=creds)
        
        # Prepare video metadata
        body = {
            'snippet': {
                'title': title,
                'description': description,
                'tags': tags,
                'categoryId': '22'  # People & Blogs category
            },
            'status': {
                'privacyStatus': privacy_status
            }
        }
        
        # Upload video
        media = MediaFileUpload(
            video_path, 
            chunksize=-1, 
            resumable=True,
            mimetype='video/*'
        )
        
        insert_request = youtube.videos().insert(
            part=','.join(body.keys()),
            body=body,
            media_body=media
        )
        
        # Execute upload with progress tracking
        response = None
        error = None
        retry = 0
        
        while response is None:
            try:
                print(f"Uploading video: {title}")
                status, response = insert_request.next_chunk()
                
                if status:
                    progress = int(status.progress() * 100)
                    print(f"Upload progress: {progress}%")
                    
                    # Update Celery task progress
                    current_task.update_state(
                        state='PROGRESS',
                        meta={'step': 'uploading', 'progress': status.progress()}
                    )
                    
            except HttpError as e:
                if e.resp.status in [500, 502, 503, 504]:
                    # Retryable error
                    error = f"Retryable error: {e}"
                    retry += 1
                    if retry > 5:
                        raise Exception("Too many retries")
                else:
                    raise e
        
        if response is not None:
            video_id = response['id']
            video_url = f"https://www.youtube.com/watch?v={video_id}"
            
            print(f"Video uploaded successfully: {video_url}")
            
            # Upload thumbnail if provided
            if thumbnail_path and os.path.exists(thumbnail_path):
                try:
                    youtube.thumbnails().set(
                        videoId=video_id,
                        media_body=MediaFileUpload(thumbnail_path)
                    ).execute()
                    print("Thumbnail uploaded successfully")
                except Exception as e:
                    print(f"Warning: Failed to upload thumbnail: {e}")
            
            return {
                'success': True,
                'video_id': video_id,
                'video_url': video_url,
                'platform': 'youtube'
            }
        else:
            raise Exception("Upload failed - no response received")
    
    except ImportError:
        raise Exception(
            "YouTube upload requires google-auth and google-api-python-client. "
            "Install with: pip install google-auth google-auth-oauthlib google-auth-httplib2 google-api-python-client"
        )
    
    except Exception as e:
        print(f"Error uploading to YouTube: {e}")
        raise


def generate_video_title(clip: Clip) -> str:
    """
    Generate an engaging title for a video clip (fallback when AI is not available).
    
    Args:
        clip: Clip object
        
    Returns:
        Generated title string
    """
    # Check if we have AI-enhanced data
    emotional_tone = getattr(clip, "emotional_tone", None)
    hook_potential = getattr(clip, "hook_potential", 5)
    
    # Enhanced title templates by category with emotional context
    title_templates = {
        'children': {
            'high_engagement': [
                "🎬 Amazing Kids Movie Moment from {movie_title}!",
                "✨ Magical Scene | {movie_title}",
                "🌟 Best Kids Movie Clip Ever!"
            ],
            'default': [
                "Fun Adventure from {movie_title}",
                "Amazing Kids Movie Moment | {movie_title}",
                "Classic Children's Film Clip"
            ]
        },
        'action': {
            'high_engagement': [
                "🔥 EPIC Action Scene from {movie_title}",
                "💥 Mind-Blowing Movie Moment!",
                "⚡ Classic Action That Still HITS!"
            ],
            'default': [
                "Epic Action Scene from {movie_title}",
                "Thrilling Movie Moment",
                "Classic Action Sequence | {movie_title}"
            ]
        },
        'romance': {
            'high_engagement': [
                "💕 Beautiful Love Scene from {movie_title}",
                "💖 This Movie Moment Will Melt Your Heart",
                "🌹 Classic Romance That Never Gets Old"
            ],
            'default': [
                "Beautiful Love Scene from {movie_title}",
                "Romantic Movie Moment",
                "Classic Romance | {movie_title}"
            ]
        },
        'motivation': {
            'high_engagement': [
                "🚀 Life-Changing Quote from {movie_title}",
                "💪 This Scene Will Inspire You!",
                "✨ Motivational Moment That Hits Different"
            ],
            'default': [
                "Inspiring Moment from {movie_title}",
                "Motivational Movie Scene",
                "Life Lessons from Classic Films"
            ]
        },
        'men': {
            'high_engagement': [
                "🔥 Legendary Scene from {movie_title}",
                "💯 Classic Movie Moment Every Man Should See",
                "⚡ This Scene Goes HARD!"
            ],
            'default': [
                "Powerful Scene from {movie_title}",
                "Classic Movie Moment",
                "Legendary Film Scene | {movie_title}"
            ]
        }
    }
    
    category = clip.category or 'action'
    category_templates = title_templates.get(category, title_templates['action'])
    
    # Choose template set based on engagement potential
    if hook_potential >= 7 or emotional_tone in ['excited', 'dramatic', 'inspiring']:
        templates = category_templates.get('high_engagement', category_templates['default'])
    else:
        templates = category_templates['default']
    
    # Choose template (cycle through based on clip ID)
    template = templates[clip.id % len(templates)]
    
    # Format title
    title = template.format(
        movie_title=clip.movie.title,
        clip_id=clip.id
    )
    
    # Add emotional context if available
    if emotional_tone == 'dramatic':
        title = title.replace('Scene', 'Dramatic Scene').replace('Moment', 'Powerful Moment')
    elif emotional_tone == 'inspiring':
        title = title.replace('Scene', 'Inspiring Scene').replace('Moment', 'Uplifting Moment')
    
    # Ensure title is within YouTube limits (100 characters)
    if len(title) > 100:
        title = title[:97] + "..."
    
    return title


def generate_video_description(clip: Clip) -> str:
    """
    Generate an enhanced description for a video clip (fallback when AI is not available).
    
    Args:
        clip: Clip object
        
    Returns:
        Generated description string
    """
    description_parts = []
    
    # Get AI-enhanced data if available
    emotional_tone = getattr(clip, "emotional_tone", "neutral")
    themes = getattr(clip, "themes", [])
    target_audience = getattr(clip, "target_audience", "general")
    engagement_potential = getattr(clip, "engagement_potential", 5)
    
    # Enhanced main description with emotional context
    main_description = clip.scene_description or f"Amazing scene from the classic film '{clip.movie.title}'"
    
    # Add emotional context
    if emotional_tone == "dramatic":
        description_parts.append(f"🎭 Dramatic moment: {main_description}")
    elif emotional_tone == "inspiring":
        description_parts.append(f"✨ Inspiring scene: {main_description}")
    elif emotional_tone == "exciting":
        description_parts.append(f"🔥 Thrilling moment: {main_description}")
    elif emotional_tone == "romantic":
        description_parts.append(f"💕 Beautiful scene: {main_description}")
    else:
        description_parts.append(f"🎬 {main_description}")
    
    # Add themes if available
    if themes:
        theme_text = ", ".join(themes[:3])  # Limit to 3 themes
        description_parts.append(f"🎯 Themes: {theme_text}")
    
    # Movie information
    description_parts.append(f"\n🎭 From: {clip.movie.title}")
    
    if clip.movie.year:
        description_parts.append(f"📅 Year: {clip.movie.year}")
    
    # Enhanced category-specific content with audience targeting
    category_descriptions = {
        'children': {
            'general': "Perfect for family viewing! Classic children's cinema at its best.",
            'educational': "Great educational content for kids! Learn while being entertained.",
            'fun': "Pure fun and adventure for the whole family!"
        },
        'action': {
            'general': "Heart-pumping action from classic cinema!",
            'intense': "Edge-of-your-seat action that never gets old!",
            'heroic': "Classic heroic moments that define great cinema!"
        },
        'romance': {
            'general': "Beautiful romantic moments from timeless films.",
            'emotional': "Heart-touching romance that transcends time.",
            'classic': "Timeless love stories that still resonate today."
        },
        'motivation': {
            'general': "Inspiring scenes that motivate and uplift.",
            'success': "Powerful lessons about achieving your dreams!",
            'perseverance': "Stories of determination that inspire greatness."
        },
        'men': {
            'general': "Powerful moments from legendary films.",
            'strength': "Classic displays of character and strength.",
            'wisdom': "Timeless wisdom from cinema's greatest characters."
        }
    }
    
    category = clip.category or 'general'
    if category in category_descriptions:
        category_variants = category_descriptions[category]
        
        # Choose variant based on themes or emotional tone
        if 'education' in themes:
            variant_key = 'educational'
        elif emotional_tone in ['inspiring', 'uplifting']:
            variant_key = 'success' if category == 'motivation' else 'heroic'
        elif emotional_tone in ['intense', 'dramatic']:
            variant_key = 'intense'
        else:
            variant_key = 'general'
        
        description = category_variants.get(variant_key, category_variants['general'])
        description_parts.append(f"\n✨ {description}")
    
    # Enhanced call to action based on engagement potential
    if engagement_potential >= 7:
        description_parts.extend([
            "\n\n🔥 This clip is AMAZING! Hit that like button if you agree!",
            "🚀 Subscribe for more incredible movie moments!",
            "💬 What's your favorite part? Let us know in the comments!"
        ])
    else:
        description_parts.extend([
            "\n\n👍 Like if you enjoyed this classic movie moment!",
            "🔔 Subscribe for more amazing film clips!",
            "💬 Share your thoughts in the comments below!"
        ])
    
    # Smart hashtags based on content
    hashtags = generate_enhanced_hashtags(clip)
    description_parts.append(f"\n\n{' '.join(hashtags)}")
    
    # Disclaimer
    description_parts.append(
        "\n\n📝 This content is from public domain films and is shared for educational and entertainment purposes."
    )
    
    return '\n'.join(description_parts)


def generate_enhanced_hashtags(clip: Clip) -> list:
    """
    Generate enhanced hashtags based on AI analysis and content data.
    
    Args:
        clip: Clip object
        
    Returns:
        List of hashtags
    """
    hashtags = ["#ClassicMovies", "#PublicDomain", "#MovieClips"]
    
    # Add category-specific hashtags
    if clip.category:
        category_hashtags = {
            'children': ["#KidsMovies", "#FamilyFun", "#ChildrensFilms"],
            'action': ["#ActionMovies", "#ClassicAction", "#ActionScenes"],
            'romance': ["#Romance", "#LoveStories", "#RomanticMovies"],
            'motivation': ["#Motivation", "#Inspiration", "#LifeLessons"],
            'men': ["#ClassicCinema", "#FilmHistory", "#LegendaryMovies"]
        }
        
        if clip.category in category_hashtags:
            hashtags.extend(category_hashtags[clip.category])
    
    # Add AI-enhanced hashtags
    emotional_tone = getattr(clip, "emotional_tone", None)
    themes = getattr(clip, "themes", [])
    
    if emotional_tone:
        emotion_hashtags = {
            'dramatic': ["#Drama", "#Powerful"],
            'inspiring': ["#Inspiring", "#Uplifting"],
            'exciting': ["#Thrilling", "#Exciting"],
            'romantic': ["#Romantic", "#Love"],
            'funny': ["#Funny", "#Comedy"]
        }
        
        if emotional_tone in emotion_hashtags:
            hashtags.extend(emotion_hashtags[emotional_tone])
    
    # Add theme-based hashtags
    for theme in themes[:2]:  # Limit to 2 themes
        clean_theme = theme.replace(' ', '').title()
        if len(clean_theme) <= 15:  # Keep hashtags reasonable
            hashtags.append(f"#{clean_theme}")
    
    # Add year-based hashtag
    if clip.movie.year and clip.movie.year >= 1920:
        decade = (clip.movie.year // 10) * 10
        hashtags.append(f"#{decade}s")
    
    return hashtags[:12]  # Limit to 12 hashtags


def generate_video_tags(clip: Clip) -> list:
    """
    Generate tags for a video clip.
    
    Args:
        clip: Clip object
        
    Returns:
        List of tags
    """
    tags = []
    
    # Basic tags
    tags.extend([
        "classic movies",
        "public domain",
        "vintage films",
        "movie clips",
        "classic cinema"
    ])
    
    # Movie-specific tags
    if clip.movie.title:
        # Add movie title as tag (clean it first)
        clean_title = ''.join(c for c in clip.movie.title if c.isalnum() or c.isspace()).strip()
        if clean_title:
            tags.append(clean_title.lower())
    
    # Year-based tags
    if clip.movie.year:
        decade = (clip.movie.year // 10) * 10
        tags.extend([
            str(clip.movie.year),
            f"{decade}s movies",
            f"{decade}s films"
        ])
    
    # Category-specific tags
    category_tags = {
        'children': [
            "kids movies", "family films", "children entertainment",
            "animated movies", "family friendly"
        ],
        'action': [
            "action movies", "adventure films", "thriller clips",
            "action sequences", "movie action"
        ],
        'romance': [
            "romantic movies", "love scenes", "romantic films",
            "love stories", "romantic drama"
        ],
        'motivation': [
            "motivational movies", "inspiring films", "life lessons",
            "motivation", "inspirational clips"
        ],
        'men': [
            "classic films", "legendary movies", "powerful scenes",
            "dramatic moments", "film history"
        ]
    }
    
    if clip.category in category_tags:
        tags.extend(category_tags[clip.category])
    
    # Remove duplicates and limit to 30 tags (YouTube limit)
    unique_tags = list(dict.fromkeys(tags))[:30]
    
    return unique_tags


def generate_hashtags(clip: Clip) -> list:
    """
    Generate hashtags for video description.
    
    Args:
        clip: Clip object
        
    Returns:
        List of hashtags
    """
    hashtags = ["#ClassicMovies", "#PublicDomain", "#MovieClips"]
    
    if clip.category:
        category_hashtags = {
            'children': ["#KidsMovies", "#FamilyFun"],
            'action': ["#ActionMovies", "#ClassicAction"],
            'romance': ["#Romance", "#LoveStories"],
            'motivation': ["#Motivation", "#Inspiration"],
            'men': ["#ClassicCinema", "#FilmHistory"]
        }
        
        if clip.category in category_hashtags:
            hashtags.extend(category_hashtags[clip.category])
    
    if clip.movie.year and clip.movie.year >= 1920:
        decade = (clip.movie.year // 10) * 10
        hashtags.append(f"#{decade}s")
    
    return hashtags[:10]  # Limit hashtags


@celery_app.task
def schedule_uploads(category: Optional[str] = None, max_uploads: int = 5):
    """
    Schedule uploads for processed clips.
    
    Args:
        category: Optional category filter
        max_uploads: Maximum number of uploads to schedule
        
    Returns:
        Scheduling results
    """
    db = SessionLocal()
    try:
        # Find processed clips without uploads
        query = (
            db.query(Clip)
            .filter(Clip.is_processed == True)
            .filter(~Clip.id.in_(
                db.query(Upload.clip_id).filter(Upload.upload_status.in_(["completed", "pending"]))
            ))
        )
        
        if category:
            query = query.filter(Clip.category == category)
        
        # Order by quality score (best clips first)
        clips = query.order_by(Clip.quality_score.desc()).limit(max_uploads).all()
        
        scheduled_count = 0
        job_ids = []
        
        for clip in clips:
            # Create upload job
            job_data = {
                "job_type": "upload",
                "clip_id": clip.id,
                "parameters": json.dumps({
                    "platform": "youtube",
                    "privacy_status": "public"
                })
            }
            
            job = Job(**job_data)
            db.add(job)
            db.commit()
            db.refresh(job)
            
            # Schedule for later execution (stagger uploads)
            upload_to_platform.apply_async(
                args=[job.id],
                countdown=scheduled_count * 300  # 5 minutes between uploads
            )
            
            job_ids.append(job.id)
            scheduled_count += 1
        
        return {
            "scheduled_uploads": scheduled_count,
            "job_ids": job_ids
        }
        
    finally:
        db.close()


def generate_ai_enhanced_metadata(clip: Clip, platform: str = "youtube") -> Dict:
    """
    Generate AI-enhanced metadata using Claude for better engagement.
    
    Args:
        clip: Clip object with content data
        platform: Target platform
        
    Returns:
        Dictionary with AI-generated metadata
    """
    claude_service = ClaudeService()
    
    if not claude_service.is_enabled():
        return {}
    
    try:
        # Prepare content analysis data
        content_data = {
            "emotional_tone": getattr(clip, "emotional_tone", "neutral"),
            "themes": getattr(clip, "themes", []),
            "engagement_potential": getattr(clip, "engagement_potential", 5),
            "target_audience": getattr(clip, "target_audience", "general"),
            "content_type": getattr(clip, "content_type", "dialogue"),
            "hook_potential": getattr(clip, "hook_potential", 5),
            "scene_description": clip.scene_description or "",
            "duration": clip.duration,
            "movie_title": clip.movie.title,
            "movie_year": clip.movie.year,
            "category": clip.category or "general"
        }
        
        # If no AI data available, create basic content analysis
        if not hasattr(clip, "emotional_tone"):
            # Get subtitle text for analysis
            subtitle_text = None
            if clip.movie.subtitle_path and os.path.exists(clip.movie.subtitle_path):
                subtitle_text = extract_clip_subtitle_text_for_metadata(
                    clip.movie.subtitle_path,
                    clip.start_time,
                    clip.duration
                )
            
            # Run basic content analysis
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            try:
                content_analysis = loop.run_until_complete(
                    claude_service.analyze_video_content(
                        subtitle_text=subtitle_text,
                        scene_description=clip.scene_description,
                        duration=clip.duration,
                        movie_title=clip.movie.title,
                        movie_year=clip.movie.year
                    )
                )
                content_data.update(content_analysis)
            finally:
                loop.close()
        
        # Generate metadata using Claude
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            ai_metadata = loop.run_until_complete(
                claude_service.generate_video_metadata(
                    content_analysis=content_data,
                    target_category=clip.category or "general",
                    platform=platform
                )
            )
            
            return ai_metadata
        finally:
            loop.close()
            
    except Exception as e:
        print(f"Error generating AI metadata for clip {clip.id}: {e}")
        return {}


def extract_clip_subtitle_text_for_metadata(subtitle_path: str, start_time: float, duration: float) -> Optional[str]:
    """Extract subtitle text for metadata generation."""
    try:
        import pysubs2
        
        subs = pysubs2.load(subtitle_path)
        start_ms = int(start_time * 1000)
        end_ms = int((start_time + duration) * 1000)
        
        clip_text = []
        for line in subs:
            if line.start < end_ms and line.end > start_ms:
                clean_text = line.text.replace('\\N', ' ').strip()
                if clean_text:
                    clip_text.append(clean_text)
        
        return ' '.join(clip_text) if clip_text else None
        
    except Exception:
        return None


@celery_app.task(bind=True)
async def generate_ai_metadata_batch(self, clip_ids: List[int], platform: str = "youtube"):
    """
    Generate AI-enhanced metadata for multiple clips in batch.
    
    Args:
        clip_ids: List of clip IDs to process
        platform: Target platform
        
    Returns:
        Batch processing results
    """
    db = SessionLocal()
    claude_service = ClaudeService()
    
    try:
        if not claude_service.is_enabled():
            return {"error": "Claude AI service not enabled"}
        
        results = []
        
        for clip_id in clip_ids:
            clip = db.query(Clip).filter(Clip.id == clip_id).first()
            if not clip:
                results.append({"clip_id": clip_id, "error": "Clip not found"})
                continue
            
            try:
                # Generate AI metadata
                ai_metadata = generate_ai_enhanced_metadata(clip, platform)
                
                if ai_metadata:
                    results.append({
                        "clip_id": clip_id,
                        "metadata": ai_metadata,
                        "success": True
                    })
                else:
                    results.append({
                        "clip_id": clip_id,
                        "error": "Failed to generate AI metadata",
                        "success": False
                    })
                    
            except Exception as e:
                results.append({
                    "clip_id": clip_id,
                    "error": str(e),
                    "success": False
                })
        
        return {
            "processed_clips": len(clip_ids),
            "successful": len([r for r in results if r.get("success")]),
            "results": results
        }
        
    finally:
        db.close()
