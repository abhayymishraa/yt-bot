"""
Main API routes for the YouTube Shorts automation platform.
"""
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from sqlalchemy.orm import Session
from typing import List, Optional
import json

from src.core.database import get_db, Movie, Clip, Job, Upload
from src.api.schemas import (
    MovieCreate, MovieResponse, ClipResponse, JobResponse, 
    JobCreate, UploadResponse, SystemStats, AIAnalysisRequest, AIAnalysisResponse,
    AIMetadataRequest, AIOptimizationRequest, AIStatusResponse
)
from src.core.celery_app import celery_app
from src.services.claude_service import ClaudeService

# Create main router
router = APIRouter()

# Health check endpoint
@router.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "youtube-shorts-automation"}

# System stats endpoint
@router.get("/stats", response_model=SystemStats)
async def get_system_stats(db: Session = Depends(get_db)):
    """Get system statistics."""
    # Count various entities
    total_movies = db.query(Movie).count()
    total_clips = db.query(Clip).count()
    pending_jobs = db.query(Job).filter(Job.status == "pending").count()
    completed_uploads = db.query(Upload).filter(Upload.upload_status == "completed").count()
    
    # Get Celery stats
    celery_inspect = celery_app.control.inspect()
    active_tasks = len(celery_inspect.active() or {})
    
    return SystemStats(
        total_movies=total_movies,
        total_clips=total_clips,
        pending_jobs=pending_jobs,
        completed_uploads=completed_uploads,
        active_tasks=active_tasks
    )

# Movie endpoints
@router.post("/movies", response_model=MovieResponse, status_code=status.HTTP_201_CREATED)
async def create_movie(movie: MovieCreate, db: Session = Depends(get_db)):
    """Create a new movie entry."""
    db_movie = Movie(**movie.dict())
    db.add(db_movie)
    db.commit()
    db.refresh(db_movie)
    return db_movie

@router.get("/movies", response_model=List[MovieResponse])
async def list_movies(
    skip: int = 0, 
    limit: int = 100, 
    category: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """List movies with optional filtering."""
    query = db.query(Movie).filter(Movie.is_active == True)
    
    if category:
        query = query.filter(Movie.category == category)
    
    movies = query.offset(skip).limit(limit).all()
    return movies

@router.get("/movies/{movie_id}", response_model=MovieResponse)
async def get_movie(movie_id: int, db: Session = Depends(get_db)):
    """Get a specific movie by ID."""
    movie = db.query(Movie).filter(Movie.id == movie_id).first()
    if movie is None:
        raise HTTPException(status_code=404, detail="Movie not found")
    return movie

@router.delete("/movies/{movie_id}")
async def delete_movie(movie_id: int, db: Session = Depends(get_db)):
    """Delete a movie (soft delete)."""
    movie = db.query(Movie).filter(Movie.id == movie_id).first()
    if movie is None:
        raise HTTPException(status_code=404, detail="Movie not found")
    
    movie.is_active = False
    db.commit()
    return {"message": "Movie deleted successfully"}

# Clip endpoints
@router.get("/clips", response_model=List[ClipResponse])
async def list_clips(
    skip: int = 0, 
    limit: int = 100,
    movie_id: Optional[int] = None,
    category: Optional[str] = None,
    processed: Optional[bool] = None,
    db: Session = Depends(get_db)
):
    """List clips with optional filtering."""
    query = db.query(Clip)
    
    if movie_id:
        query = query.filter(Clip.movie_id == movie_id)
    if category:
        query = query.filter(Clip.category == category)
    if processed is not None:
        query = query.filter(Clip.is_processed == processed)
    
    clips = query.offset(skip).limit(limit).all()
    return clips

@router.get("/clips/{clip_id}", response_model=ClipResponse)
async def get_clip(clip_id: int, db: Session = Depends(get_db)):
    """Get a specific clip by ID."""
    clip = db.query(Clip).filter(Clip.id == clip_id).first()
    if clip is None:
        raise HTTPException(status_code=404, detail="Clip not found")
    return clip

# Job endpoints
@router.post("/jobs", response_model=JobResponse, status_code=status.HTTP_201_CREATED)
async def create_job(job: JobCreate, db: Session = Depends(get_db)):
    """Create a new job."""
    # Validate clip exists if clip_id is provided
    if job.clip_id:
        clip = db.query(Clip).filter(Clip.id == job.clip_id).first()
        if clip is None:
            raise HTTPException(status_code=404, detail="Clip not found")
    
    # Create job in database
    db_job = Job(**job.dict())
    db.add(db_job)
    db.commit()
    db.refresh(db_job)
    
    # Submit job to appropriate Celery queue
    task_name = f"src.tasks.{job.job_type}_tasks.process_{job.job_type}"
    celery_app.send_task(
        task_name,
        args=[db_job.id],
        queue=job.job_type
    )
    
    return db_job

@router.get("/jobs", response_model=List[JobResponse])
async def list_jobs(
    skip: int = 0,
    limit: int = 100,
    job_type: Optional[str] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """List jobs with optional filtering."""
    query = db.query(Job)
    
    if job_type:
        query = query.filter(Job.job_type == job_type)
    if status:
        query = query.filter(Job.status == status)
    
    jobs = query.order_by(Job.created_at.desc()).offset(skip).limit(limit).all()
    return jobs

@router.get("/jobs/{job_id}", response_model=JobResponse)
async def get_job(job_id: int, db: Session = Depends(get_db)):
    """Get a specific job by ID."""
    job = db.query(Job).filter(Job.id == job_id).first()
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return job

@router.delete("/jobs/{job_id}")
async def cancel_job(job_id: int, db: Session = Depends(get_db)):
    """Cancel a job."""
    job = db.query(Job).filter(Job.id == job_id).first()
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    
    if job.status in ["completed", "failed"]:
        raise HTTPException(status_code=400, detail="Cannot cancel completed or failed job")
    
    job.status = "cancelled"
    db.commit()
    
    # Try to revoke the Celery task
    try:
        celery_app.control.revoke(str(job_id), terminate=True)
    except Exception as e:
        print(f"Failed to revoke Celery task: {e}")
    
    return {"message": "Job cancelled successfully"}

# Upload endpoints
@router.get("/uploads", response_model=List[UploadResponse])
async def list_uploads(
    skip: int = 0,
    limit: int = 100,
    platform: Optional[str] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """List uploads with optional filtering."""
    query = db.query(Upload)
    
    if platform:
        query = query.filter(Upload.platform == platform)
    if status:
        query = query.filter(Upload.upload_status == status)
    
    uploads = query.order_by(Upload.created_at.desc()).offset(skip).limit(limit).all()
    return uploads

@router.get("/uploads/{upload_id}", response_model=UploadResponse)
async def get_upload(upload_id: int, db: Session = Depends(get_db)):
    """Get a specific upload by ID."""
    upload = db.query(Upload).filter(Upload.id == upload_id).first()
    if upload is None:
        raise HTTPException(status_code=404, detail="Upload not found")
    return upload

# Batch operations
@router.post("/discover-clips")
async def trigger_clip_discovery(
    movie_id: Optional[int] = None,
    category: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Trigger clip discovery for movies."""
    # Create discovery job
    job_data = {
        "job_type": "discovery",
        "parameters": json.dumps({
            "movie_id": movie_id,
            "category": category
        })
    }
    
    db_job = Job(**job_data)
    db.add(db_job)
    db.commit()
    db.refresh(db_job)
    
    # Submit to Celery
    celery_app.send_task(
        "src.tasks.discovery_tasks.discover_clips_batch",
        args=[db_job.id],
        queue="discovery"
    )
    
    return {"message": "Clip discovery triggered", "job_id": db_job.id}

@router.post("/process-clips")
async def trigger_clip_processing(
    category: Optional[str] = None,
    limit: int = 10,
    db: Session = Depends(get_db)
):
    """Trigger processing of unprocessed clips."""
    query = db.query(Clip).filter(Clip.is_processed == False)
    
    if category:
        query = query.filter(Clip.category == category)
    
    clips = query.limit(limit).all()
    
    job_ids = []
    for clip in clips:
        job_data = {
            "job_type": "processing",
            "clip_id": clip.id,
            "parameters": json.dumps({"category": category})
        }
        
        db_job = Job(**job_data)
        db.add(db_job)
        db.commit()
        db.refresh(db_job)
        
        # Submit to Celery
        celery_app.send_task(
            "src.tasks.processing_tasks.process_video_clip",
            args=[db_job.id],
            queue="processing"
        )
        
        job_ids.append(db_job.id)
    
    return {"message": f"Processing triggered for {len(clips)} clips", "job_ids": job_ids}


# AI Analysis endpoints
@router.get("/ai/status", response_model=AIStatusResponse)
async def get_ai_status():
    """Get AI service status."""
    claude_service = ClaudeService()
    status = claude_service.get_status()
    
    return AIStatusResponse(
        enabled=status['enabled'],
        api_key_configured=status['api_key_configured'],
        model=status.get('model'),
        max_tokens=status.get('max_tokens'),
        timeout=status.get('timeout')
    )


@router.post("/ai/analyze", response_model=AIAnalysisResponse)
async def analyze_content_with_ai(
    request: AIAnalysisRequest,
    db: Session = Depends(get_db)
):
    """Perform AI analysis on content."""
    import time
    start_time = time.time()
    
    claude_service = ClaudeService()
    
    if not claude_service.is_enabled():
        return AIAnalysisResponse(
            success=False,
            analysis_type=request.analysis_type,
            results={},
            ai_enabled=False,
            error_message="AI service not enabled or configured"
        )
    
    try:
        # Get clip data if clip_id provided
        clip_data = {}
        if request.clip_id:
            clip = db.query(Clip).filter(Clip.id == request.clip_id).first()
            if not clip:
                return AIAnalysisResponse(
                    success=False,
                    analysis_type=request.analysis_type,
                    results={},
                    ai_enabled=True,
                    error_message=f"Clip {request.clip_id} not found"
                )
            
            clip_data = {
                "subtitle_text": request.subtitle_text,
                "scene_description": request.scene_description or clip.scene_description,
                "duration": request.duration or clip.duration,
                "movie_title": request.movie_title or clip.movie.title,
                "movie_year": request.movie_year or clip.movie.year
            }
        else:
            clip_data = {
                "subtitle_text": request.subtitle_text,
                "scene_description": request.scene_description,
                "duration": request.duration or 30,
                "movie_title": request.movie_title or "Unknown",
                "movie_year": request.movie_year
            }
        
        results = {}
        
        if request.analysis_type in ["full", "content"]:
            content_analysis = await claude_service.analyze_video_content(**clip_data)
            results["content_analysis"] = content_analysis
        
        if request.analysis_type in ["full", "category"]:
            category_suggestion = await claude_service.suggest_category(**clip_data)
            results["category_suggestion"] = category_suggestion
        
        if request.analysis_type in ["full", "quality"]:
            content_analysis = results.get("content_analysis") or await claude_service.analyze_video_content(**clip_data)
            quality_assessment = await claude_service.assess_content_quality(
                content_analysis=content_analysis,
                target_category=clip_data.get("category", "general")
            )
            results["quality_assessment"] = quality_assessment
        
        if request.analysis_type in ["full", "appropriateness"]:
            appropriateness = await claude_service.check_content_appropriateness(
                subtitle_text=clip_data["subtitle_text"],
                scene_description=clip_data["scene_description"],
                target_category=clip_data.get("category", "general")
            )
            results["appropriateness"] = appropriateness
        
        processing_time = time.time() - start_time
        
        return AIAnalysisResponse(
            success=True,
            analysis_type=request.analysis_type,
            results=results,
            processing_time=processing_time,
            ai_enabled=True
        )
        
    except Exception as e:
        processing_time = time.time() - start_time
        return AIAnalysisResponse(
            success=False,
            analysis_type=request.analysis_type,
            results={},
            processing_time=processing_time,
            ai_enabled=True,
            error_message=str(e)
        )


@router.post("/ai/metadata")
async def generate_ai_metadata(
    request: AIMetadataRequest,
    db: Session = Depends(get_db)
):
    """Generate AI-enhanced metadata for a clip."""
    claude_service = ClaudeService()
    
    if not claude_service.is_enabled():
        raise HTTPException(status_code=503, detail="AI service not available")
    
    # Get clip
    clip = db.query(Clip).filter(Clip.id == request.clip_id).first()
    if not clip:
        raise HTTPException(status_code=404, detail="Clip not found")
    
    try:
        # Prepare content analysis data
        content_data = {
            "scene_description": clip.scene_description,
            "duration": clip.duration,
            "movie_title": clip.movie.title,
            "movie_year": clip.movie.year,
            "category": clip.category or "general"
        }
        
        # Generate metadata
        metadata = await claude_service.generate_video_metadata(
            content_analysis=content_data,
            target_category=request.target_category or clip.category or "general",
            platform=request.platform
        )
        
        return {
            "success": True,
            "clip_id": request.clip_id,
            "platform": request.platform,
            "metadata": metadata
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Metadata generation failed: {e}")


@router.post("/ai/optimize")
async def get_ai_optimization(
    request: AIOptimizationRequest,
    db: Session = Depends(get_db)
):
    """Get AI-powered optimization recommendations."""
    claude_service = ClaudeService()
    
    if not claude_service.is_enabled():
        raise HTTPException(status_code=503, detail="AI service not available")
    
    try:
        # Get performance data from uploads
        query = db.query(Upload).filter(Upload.upload_status == "completed")
        
        if request.category:
            # Filter by category through clips
            query = query.join(Clip).filter(Clip.category == request.category)
        
        # Get recent uploads
        from datetime import timedelta
        cutoff_date = datetime.utcnow() - timedelta(days=request.days)
        uploads = query.filter(Upload.uploaded_at >= cutoff_date).all()
        
        # Format performance data for AI analysis
        performance_data = []
        for upload in uploads[:20]:  # Limit to 20 most recent
            performance_data.append({
                "title": upload.title,
                "description": upload.description[:200],  # Truncate for token limits
                "platform": upload.platform,
                "uploaded_at": upload.uploaded_at.isoformat(),
                "category": upload.clip.category if upload.clip else "unknown",
                "duration": upload.clip.duration if upload.clip else 0
            })
        
        # Get optimization recommendations
        optimization = await claude_service.optimize_content_strategy(
            video_performance_data=performance_data,
            target_metrics=request.target_metrics
        )
        
        return {
            "success": True,
            "category": request.category,
            "analyzed_videos": len(performance_data),
            "recommendations": optimization
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Optimization analysis failed: {e}")


@router.post("/ai/analyze-clip/{clip_id}")
async def trigger_ai_clip_analysis(
    clip_id: int,
    db: Session = Depends(get_db)
):
    """Trigger comprehensive AI analysis for a specific clip."""
    clip = db.query(Clip).filter(Clip.id == clip_id).first()
    if not clip:
        raise HTTPException(status_code=404, detail="Clip not found")
    
    # Create AI analysis job
    job_data = {
        "job_type": "discovery",
        "clip_id": clip_id,
        "parameters": json.dumps({
            "ai_analysis_only": True,
            "comprehensive": True
        })
    }
    
    job = Job(**job_data)
    db.add(job)
    db.commit()
    db.refresh(job)
    
    # Submit AI analysis task
    from src.tasks.discovery_tasks import ai_analyze_clip
    ai_analyze_clip.delay(clip_id)
    
    return {"message": f"AI analysis triggered for clip {clip_id}", "job_id": job.id}


@router.get("/ai/insights")
async def get_ai_insights(
    category: Optional[str] = None,
    days: int = 7,
    db: Session = Depends(get_db)
):
    """Get AI-powered insights about content performance."""
    claude_service = ClaudeService()
    
    if not claude_service.is_enabled():
        return {"ai_enabled": False, "message": "AI service not available"}
    
    try:
        # Get clips with AI analysis data
        query = db.query(Clip).filter(Clip.quality_score.isnot(None))
        
        if category:
            query = query.filter(Clip.category == category)
        
        clips = query.limit(50).all()  # Limit for analysis
        
        # Analyze patterns in successful clips
        high_quality_clips = [c for c in clips if c.quality_score >= 70]
        
        insights = {
            "total_clips_analyzed": len(clips),
            "high_quality_clips": len(high_quality_clips),
            "average_quality_score": sum(c.quality_score for c in clips) / len(clips) if clips else 0,
            "category_distribution": {},
            "duration_analysis": {},
            "ai_enabled": True
        }
        
        # Category distribution
        for clip in clips:
            cat = clip.category or "unknown"
            insights["category_distribution"][cat] = insights["category_distribution"].get(cat, 0) + 1
        
        # Duration analysis
        if clips:
            durations = [c.duration for c in clips if c.duration]
            if durations:
                insights["duration_analysis"] = {
                    "average": sum(durations) / len(durations),
                    "min": min(durations),
                    "max": max(durations),
                    "optimal_range": [15, 45]  # Based on analysis
                }
        
        return insights
        
    except Exception as e:
        return {"ai_enabled": True, "error": str(e)}


# Enhanced Content Discovery Endpoints
@router.post("/discover/popular-safe")
async def trigger_popular_safe_discovery(
    movie_id: Optional[int] = None,
    category: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Trigger enhanced discovery focused on popular, famous, and safe content."""
    # Create enhanced discovery job
    job_data = {
        "job_type": "discovery",
        "parameters": json.dumps({
            "movie_id": movie_id,
            "category": category,
            "enhanced_discovery": True,
            "safety_filtering": True,
            "focus_on_famous": True
        })
    }
    
    job = Job(**job_data)
    db.add(job)
    db.commit()
    db.refresh(job)
    
    # Submit to enhanced discovery task
    from src.tasks.discovery_tasks import discover_popular_and_safe_clips
    discover_popular_and_safe_clips.delay(job.id)
    
    return {
        "message": "Enhanced discovery (popular + safe) triggered",
        "job_id": job.id,
        "features": [
            "18+ content filtering",
            "Famous scene detection", 
            "Viral potential analysis",
            "Safety compliance checking"
        ]
    }


@router.get("/recommendations/popular")
async def get_popular_recommendations(
    category: Optional[str] = None,
    limit: int = 10,
    db: Session = Depends(get_db)
):
    """Get recommendations for popular and famous clips to process."""
    from src.tasks.discovery_tasks import get_popular_clips_recommendations
    
    try:
        recommendations = get_popular_clips_recommendations(category, limit)
        
        # Add additional metadata
        enhanced_recommendations = []
        for rec in recommendations:
            clip = db.query(Clip).filter(Clip.id == rec['clip_id']).first()
            if clip:
                enhanced_rec = rec.copy()
                enhanced_rec.update({
                    'scene_description': clip.scene_description,
                    'category': clip.category,
                    'quality_score': clip.quality_score,
                    'is_processed': clip.is_processed
                })
                enhanced_recommendations.append(enhanced_rec)
        
        return {
            "recommendations": enhanced_recommendations,
            "total_found": len(enhanced_recommendations),
            "category_filter": category,
            "safety_filtered": True,
            "features_analyzed": [
                "Fame/iconic scene detection",
                "Viral potential scoring", 
                "Content safety verification",
                "Platform compliance checking",
                "18+ content filtering"
            ]
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error getting recommendations: {e}")


@router.post("/analyze/content-safety/{clip_id}")
async def analyze_clip_safety(
    clip_id: int,
    db: Session = Depends(get_db)
):
    """Perform comprehensive safety analysis on a specific clip."""
    clip = db.query(Clip).filter(Clip.id == clip_id).first()
    if not clip:
        raise HTTPException(status_code=404, detail="Clip not found")
    
    try:
        from src.services.content_discovery_service import ContentDiscoveryService
        
        content_discovery = ContentDiscoveryService(db)
        
        # Run comprehensive safety analysis
        analysis = await content_discovery.analyze_clip_popularity_and_safety(clip)
        
        # Return detailed safety report
        safety_report = {
            "clip_id": clip_id,
            "movie_title": clip.movie.title,
            "analysis_timestamp": datetime.utcnow().isoformat(),
            "safety_analysis": analysis.get('safety_analysis', {}),
            "fame_analysis": analysis.get('fame_analysis', {}),
            "popularity_analysis": analysis.get('popularity_analysis', {}),
            "recommendations": analysis.get('recommendations', {}),
            "overall_score": analysis.get('overall_score', 0),
            "approved_for_upload": analysis.get('approved_for_upload', False),
            "content_warnings": analysis.get('safety_analysis', {}).get('content_warnings', []),
            "age_rating": analysis.get('safety_analysis', {}).get('age_rating', 'Unknown'),
            "platform_compliance": analysis.get('safety_analysis', {}).get('platform_compliance', {})
        }
        
        content_discovery.close()
        return safety_report
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Safety analysis failed: {e}")


@router.get("/content/famous-scenes")
async def get_famous_scenes_info():
    """Get information about famous scenes database and detection capabilities."""
    from src.services.content_discovery_service import ContentDiscoveryService
    
    content_discovery = ContentDiscoveryService()
    famous_db = content_discovery.famous_scenes_db
    
    # Summarize famous scenes database
    summary = {
        "total_movies_in_database": len(famous_db),
        "detection_capabilities": [
            "Famous quote recognition",
            "Iconic scene timestamp matching",
            "Cultural significance scoring",
            "Historical importance assessment"
        ],
        "available_movies": []
    }
    
    for movie_key, movie_data in famous_db.items():
        summary["available_movies"].append({
            "title": movie_data["movie_title"],
            "year": movie_data["year"],
            "popularity_score": movie_data["popularity_score"],
            "cultural_impact": movie_data["cultural_impact"],
            "famous_quotes_count": len(movie_data.get("famous_quotes", [])),
            "iconic_scenes_count": len(movie_data.get("iconic_scenes", [])),
            "has_content_warnings": bool(movie_data.get("content_warnings"))
        })
    
    content_discovery.close()
    return summary


@router.get("/stats/content-safety")
async def get_content_safety_stats(
    days: int = 7,
    db: Session = Depends(get_db)
):
    """Get statistics about content safety analysis and filtering."""
    from datetime import timedelta
    
    cutoff_date = datetime.utcnow() - timedelta(days=days)
    
    # Get clips created in the specified period
    clips = db.query(Clip).filter(Clip.created_at >= cutoff_date).all()
    
    stats = {
        "analysis_period_days": days,
        "total_clips_analyzed": len(clips),
        "safety_breakdown": {
            "safe_content": 0,
            "adult_content_detected": 0,
            "famous_scenes": 0,
            "high_viral_potential": 0
        },
        "age_rating_distribution": {},
        "platform_compliance": {
            "youtube_compliant": 0,
            "instagram_compliant": 0,
            "tiktok_compliant": 0
        },
        "rejection_reasons": {}
    }
    
    for clip in clips:
        scene_desc = clip.scene_description or ""
        
        # Check for safety markers in scene description
        if "[18+]" in scene_desc:
            stats["safety_breakdown"]["adult_content_detected"] += 1
        elif "[FAMOUS]" in scene_desc:
            stats["safety_breakdown"]["famous_scenes"] += 1
        else:
            stats["safety_breakdown"]["safe_content"] += 1
        
        # High quality clips (likely high viral potential)
        if clip.quality_score > 80:
            stats["safety_breakdown"]["high_viral_potential"] += 1
    
    return stats
