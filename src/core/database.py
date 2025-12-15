"""
Database configuration and models for the YouTube Shorts automation platform.
"""
from sqlalchemy import create_engine, Column, Integer, String, DateTime, Boolean, Float, Text, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime
import enum

from src.core.config import settings

# Create database engine
engine = create_engine(
    settings.DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in settings.DATABASE_URL else {}
)

# Create session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base class for all models
Base = declarative_base()


class JobStatus(enum.Enum):
    """Job status enumeration."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ContentCategory(enum.Enum):
    """Content category enumeration."""
    CHILDREN = "children"
    MEN = "men"
    MOTIVATION = "motivation"
    ACTION = "action"
    ROMANCE = "romance"


class Movie(Base):
    """Movie model for storing public domain movie metadata."""
    
    __tablename__ = "movies"
    
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False, index=True)
    file_path = Column(String(500), nullable=False)
    subtitle_path = Column(String(500), nullable=True)
    duration = Column(Float, nullable=True)  # Duration in seconds
    resolution = Column(String(50), nullable=True)  # e.g., "1920x1080"
    file_size = Column(Integer, nullable=True)  # Size in bytes
    category = Column(String(50), nullable=True)
    year = Column(Integer, nullable=True)
    description = Column(Text, nullable=True)
    
    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_active = Column(Boolean, default=True)
    
    # Relationships
    clips = relationship("Clip", back_populates="movie")


class Clip(Base):
    """Clip model for storing discovered video clips."""
    
    __tablename__ = "clips"
    
    id = Column(Integer, primary_key=True, index=True)
    movie_id = Column(Integer, ForeignKey("movies.id"), nullable=False)
    
    # Clip details
    start_time = Column(Float, nullable=False)  # Start time in seconds
    end_time = Column(Float, nullable=False)    # End time in seconds
    duration = Column(Float, nullable=False)    # Duration in seconds
    
    # Content analysis
    dialogue_density = Column(Float, nullable=True)  # Words per minute
    scene_description = Column(Text, nullable=True)
    category = Column(String(50), nullable=True)
    quality_score = Column(Float, nullable=True)  # 0-100 quality rating
    
    # Processing status
    is_processed = Column(Boolean, default=False)
    processed_file_path = Column(String(500), nullable=True)
    thumbnail_path = Column(String(500), nullable=True)
    
    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    movie = relationship("Movie", back_populates="clips")
    jobs = relationship("Job", back_populates="clip")


class Job(Base):
    """Job model for tracking processing and upload tasks."""
    
    __tablename__ = "jobs"
    
    id = Column(Integer, primary_key=True, index=True)
    job_type = Column(String(50), nullable=False)  # discovery, processing, upload
    clip_id = Column(Integer, ForeignKey("clips.id"), nullable=True)
    
    # Job details
    status = Column(String(20), default=JobStatus.PENDING.value)
    priority = Column(Integer, default=5)  # 1-10, lower is higher priority
    
    # Parameters and results
    parameters = Column(Text, nullable=True)  # JSON string of job parameters
    result = Column(Text, nullable=True)      # JSON string of job result
    error_message = Column(Text, nullable=True)
    
    # Timing
    created_at = Column(DateTime, default=datetime.utcnow)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    
    # Retry handling
    retry_count = Column(Integer, default=0)
    max_retries = Column(Integer, default=3)
    
    # Relationships
    clip = relationship("Clip", back_populates="jobs")


class Upload(Base):
    """Upload model for tracking video uploads to platforms."""
    
    __tablename__ = "uploads"
    
    id = Column(Integer, primary_key=True, index=True)
    clip_id = Column(Integer, ForeignKey("clips.id"), nullable=False)
    
    # Platform details
    platform = Column(String(50), nullable=False)  # youtube, instagram, tiktok
    platform_video_id = Column(String(100), nullable=True)
    video_url = Column(String(500), nullable=True)
    
    # Upload metadata
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    tags = Column(Text, nullable=True)  # JSON array of tags
    
    # Status tracking
    upload_status = Column(String(20), default="pending")
    uploaded_at = Column(DateTime, nullable=True)
    
    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ProcessedScene(Base):
    """Track processed scenes to prevent duplicate processing."""
    
    __tablename__ = "processed_scenes"
    
    id = Column(Integer, primary_key=True, index=True)
    movie_id = Column(Integer, ForeignKey("movies.id"), nullable=False)
    
    # Scene identification
    start_time = Column(Float, nullable=False)  # Start time in seconds
    end_time = Column(Float, nullable=False)    # End time in seconds
    scene_hash = Column(String(64), nullable=False, index=True)  # Hash of scene content
    
    # AI Analysis results
    scene_description = Column(Text, nullable=True)
    famous_score = Column(Float, nullable=True)  # 0-100 how famous/memorable this scene is
    viral_potential = Column(Float, nullable=True)  # 0-100 viral potential score
    ai_analysis = Column(Text, nullable=True)  # JSON of full AI analysis
    
    # Processing status
    was_processed = Column(Boolean, default=False)
    clip_created = Column(Boolean, default=False)
    uploaded = Column(Boolean, default=False)
    skip_reason = Column(String(255), nullable=True)  # Why this scene was skipped
    
    # Timestamps
    analyzed_at = Column(DateTime, default=datetime.utcnow)
    processed_at = Column(DateTime, nullable=True)
    uploaded_at = Column(DateTime, nullable=True)
    
    # Relationships
    movie = relationship("Movie")


class Configuration(Base):
    """Configuration model for storing application settings."""
    
    __tablename__ = "configurations"
    
    id = Column(Integer, primary_key=True, index=True)
    key = Column(String(100), nullable=False, unique=True, index=True)
    value = Column(Text, nullable=False)
    description = Column(Text, nullable=True)
    category = Column(String(50), nullable=True)  # processing, upload, discovery
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


def create_tables():
    """Create all database tables."""
    Base.metadata.create_all(bind=engine)


def get_db():
    """Dependency to get database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
