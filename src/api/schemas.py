"""
Pydantic schemas for API request and response models.
"""
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime


# Movie schemas
class MovieBase(BaseModel):
    """Base movie schema."""
    title: str = Field(..., description="Movie title")
    file_path: str = Field(..., description="Path to movie file")
    subtitle_path: Optional[str] = Field(None, description="Path to subtitle file")
    duration: Optional[float] = Field(None, description="Duration in seconds")
    resolution: Optional[str] = Field(None, description="Video resolution")
    file_size: Optional[int] = Field(None, description="File size in bytes")
    category: Optional[str] = Field(None, description="Movie category")
    year: Optional[int] = Field(None, description="Release year")
    description: Optional[str] = Field(None, description="Movie description")


class MovieCreate(MovieBase):
    """Schema for creating a new movie."""
    pass


class MovieResponse(MovieBase):
    """Schema for movie response."""
    id: int
    created_at: datetime
    updated_at: datetime
    is_active: bool
    
    class Config:
        from_attributes = True


# Clip schemas
class ClipBase(BaseModel):
    """Base clip schema."""
    start_time: float = Field(..., description="Start time in seconds")
    end_time: float = Field(..., description="End time in seconds")
    duration: float = Field(..., description="Duration in seconds")
    dialogue_density: Optional[float] = Field(None, description="Words per minute")
    scene_description: Optional[str] = Field(None, description="Scene description")
    category: Optional[str] = Field(None, description="Content category")
    quality_score: Optional[float] = Field(None, description="Quality score 0-100")


class ClipCreate(ClipBase):
    """Schema for creating a new clip."""
    movie_id: int = Field(..., description="Associated movie ID")


class ClipResponse(ClipBase):
    """Schema for clip response."""
    id: int
    movie_id: int
    is_processed: bool
    processed_file_path: Optional[str]
    thumbnail_path: Optional[str]
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


# Job schemas
class JobBase(BaseModel):
    """Base job schema."""
    job_type: str = Field(..., description="Type of job: discovery, processing, upload")
    priority: int = Field(5, description="Job priority 1-10")
    parameters: Optional[str] = Field(None, description="JSON parameters")
    max_retries: int = Field(3, description="Maximum retry attempts")


class JobCreate(JobBase):
    """Schema for creating a new job."""
    clip_id: Optional[int] = Field(None, description="Associated clip ID")


class JobResponse(JobBase):
    """Schema for job response."""
    id: int
    clip_id: Optional[int]
    status: str
    result: Optional[str]
    error_message: Optional[str]
    created_at: datetime
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    retry_count: int
    
    class Config:
        from_attributes = True


# Upload schemas
class UploadBase(BaseModel):
    """Base upload schema."""
    platform: str = Field(..., description="Platform: youtube, instagram, tiktok")
    title: str = Field(..., description="Video title")
    description: Optional[str] = Field(None, description="Video description")
    tags: Optional[str] = Field(None, description="JSON array of tags")


class UploadCreate(UploadBase):
    """Schema for creating a new upload."""
    clip_id: int = Field(..., description="Associated clip ID")


class UploadResponse(UploadBase):
    """Schema for upload response."""
    id: int
    clip_id: int
    platform_video_id: Optional[str]
    video_url: Optional[str]
    upload_status: str
    uploaded_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


# System schemas
class SystemStats(BaseModel):
    """Schema for system statistics."""
    total_movies: int = Field(..., description="Total number of movies")
    total_clips: int = Field(..., description="Total number of clips")
    pending_jobs: int = Field(..., description="Number of pending jobs")
    completed_uploads: int = Field(..., description="Number of completed uploads")
    active_tasks: int = Field(..., description="Number of active Celery tasks")


# Configuration schemas
class ConfigurationBase(BaseModel):
    """Base configuration schema."""
    key: str = Field(..., description="Configuration key")
    value: str = Field(..., description="Configuration value")
    description: Optional[str] = Field(None, description="Configuration description")
    category: Optional[str] = Field(None, description="Configuration category")


class ConfigurationCreate(ConfigurationBase):
    """Schema for creating a new configuration."""
    pass


class ConfigurationResponse(ConfigurationBase):
    """Schema for configuration response."""
    id: int
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


# Processing request schemas
class ClipDiscoveryRequest(BaseModel):
    """Schema for clip discovery request."""
    movie_id: Optional[int] = Field(None, description="Specific movie to process")
    category: Optional[str] = Field(None, description="Target category")
    min_duration: int = Field(10, description="Minimum clip duration in seconds")
    max_duration: int = Field(60, description="Maximum clip duration in seconds")


class ClipProcessingRequest(BaseModel):
    """Schema for clip processing request."""
    clip_ids: List[int] = Field(..., description="List of clip IDs to process")
    category: Optional[str] = Field(None, description="Processing category")
    quality: str = Field("720p", description="Output quality")
    add_music: bool = Field(True, description="Add background music")
    add_captions: bool = Field(True, description="Add captions")


class UploadRequest(BaseModel):
    """Schema for upload request."""
    clip_id: int = Field(..., description="Clip ID to upload")
    platform: str = Field(..., description="Upload platform")
    title: Optional[str] = Field(None, description="Custom title")
    description: Optional[str] = Field(None, description="Custom description")
    tags: Optional[List[str]] = Field(None, description="Custom tags")
    schedule_time: Optional[datetime] = Field(None, description="Scheduled upload time")


# AI Analysis schemas
class AIAnalysisRequest(BaseModel):
    """Schema for AI analysis request."""
    clip_id: Optional[int] = Field(None, description="Clip ID to analyze")
    subtitle_text: Optional[str] = Field(None, description="Subtitle text for analysis")
    scene_description: Optional[str] = Field(None, description="Scene description")
    movie_title: Optional[str] = Field(None, description="Movie title")
    movie_year: Optional[int] = Field(None, description="Movie year")
    duration: Optional[float] = Field(None, description="Duration in seconds")
    analysis_type: str = Field("full", description="Type of analysis (full, category, quality, metadata)")


class AIAnalysisResponse(BaseModel):
    """Schema for AI analysis response."""
    success: bool = Field(..., description="Whether analysis was successful")
    analysis_type: str = Field(..., description="Type of analysis performed")
    results: Dict[str, Any] = Field(..., description="Analysis results")
    processing_time: Optional[float] = Field(None, description="Processing time in seconds")
    ai_enabled: bool = Field(..., description="Whether AI is enabled")
    error_message: Optional[str] = Field(None, description="Error message if failed")


class AIMetadataRequest(BaseModel):
    """Schema for AI metadata generation request."""
    clip_id: int = Field(..., description="Clip ID for metadata generation")
    platform: str = Field("youtube", description="Target platform")
    target_category: Optional[str] = Field(None, description="Target category")


class AIOptimizationRequest(BaseModel):
    """Schema for AI optimization request."""
    category: Optional[str] = Field(None, description="Category to optimize")
    days: int = Field(7, description="Days of performance data to analyze")
    target_metrics: Dict[str, float] = Field(default_factory=dict, description="Target performance metrics")


class AIStatusResponse(BaseModel):
    """Schema for AI service status."""
    enabled: bool = Field(..., description="Whether AI is enabled")
    api_key_configured: bool = Field(..., description="Whether API key is configured")
    model: Optional[str] = Field(None, description="AI model being used")
    max_tokens: Optional[int] = Field(None, description="Maximum tokens per request")
    timeout: Optional[int] = Field(None, description="Request timeout in seconds")
    last_analysis: Optional[datetime] = Field(None, description="Last successful analysis time")
