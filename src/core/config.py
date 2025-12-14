"""
Configuration settings for the YouTube Shorts automation platform.
"""
import os
from typing import Optional
from pydantic_settings import BaseSettings
from pydantic import validator


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Database Configuration
    DATABASE_URL: str = "sqlite:///data/youtube_bot.db"
    
    # Redis Configuration
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # YouTube API Configuration
    YOUTUBE_API_KEY: Optional[str] = None
    YOUTUBE_CLIENT_ID: Optional[str] = None
    YOUTUBE_CLIENT_SECRET: Optional[str] = None
    
    # Claude AI Configuration
    CLAUDE_API_KEY: Optional[str] = None
    CLAUDE_MODEL: str = "claude-3-haiku-20240307"  # Fast and cost-effective for video analysis
    CLAUDE_MAX_TOKENS: int = 1000
    ENABLE_AI_ANALYSIS: bool = True
    AI_ANALYSIS_TIMEOUT: int = 30
    
    # Application Settings
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"
    MAX_CONCURRENT_JOBS: int = 2
    MAX_CLIP_DURATION: int = 60
    MIN_CLIP_DURATION: int = 10
    
    # Storage Paths
    MOVIES_DIR: str = "data/movies"
    CLIPS_DIR: str = "data/clips"
    TEMP_DIR: str = "data/temp"
    UPLOADS_DIR: str = "data/uploads"
    
    # Processing Settings
    DEFAULT_VIDEO_QUALITY: str = "720p"
    DEFAULT_AUDIO_BITRATE: str = "128k"
    FFMPEG_THREADS: int = 2
    
    # Content Categories Configuration
    SUPPORTED_CATEGORIES: list = [
        "children", "men", "motivation", "action", "romance"
    ]
    
    # Video Processing Settings
    TARGET_ASPECT_RATIO: str = "9:16"
    TARGET_WIDTH: int = 1080
    TARGET_HEIGHT: int = 1920
    
    @validator('ENVIRONMENT')
    def validate_environment(cls, v):
        """Validate environment setting."""
        if v not in ['development', 'production', 'testing']:
            raise ValueError('Environment must be development, production, or testing')
        return v
    
    @validator('MAX_CONCURRENT_JOBS')
    def validate_max_concurrent_jobs(cls, v):
        """Validate maximum concurrent jobs."""
        if v < 1 or v > 10:
            raise ValueError('Max concurrent jobs must be between 1 and 10')
        return v
    
    @validator('MIN_CLIP_DURATION', 'MAX_CLIP_DURATION')
    def validate_clip_duration(cls, v):
        """Validate clip duration settings."""
        if v < 5 or v > 300:
            raise ValueError('Clip duration must be between 5 and 300 seconds')
        return v
    
    class Config:
        """Pydantic config class."""
        env_file = ".env"
        env_file_encoding = 'utf-8'


# Global settings instance
settings = Settings()

# Ensure required directories exist
os.makedirs(settings.MOVIES_DIR, exist_ok=True)
os.makedirs(settings.CLIPS_DIR, exist_ok=True)
os.makedirs(settings.TEMP_DIR, exist_ok=True)
os.makedirs(settings.UPLOADS_DIR, exist_ok=True)
