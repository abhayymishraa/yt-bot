"""
Celery configuration for asynchronous job processing.
"""
from celery import Celery
from kombu import Queue
import os

from src.core.config import settings

# Create Celery app
celery_app = Celery(
    "youtube_shorts_automation",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=[
        'src.tasks.discovery_tasks',
        'src.tasks.processing_tasks',
        'src.tasks.upload_tasks'
    ]
)

# Configure Celery
celery_app.conf.update(
    # Task routing
    task_routes={
        'src.tasks.discovery_tasks.*': {'queue': 'discovery'},
        'src.tasks.processing_tasks.*': {'queue': 'processing'},
        'src.tasks.upload_tasks.*': {'queue': 'upload'},
    },
    
    # Define queues with priorities
    task_queues=(
        Queue('discovery', routing_key='discovery', priority=3),
        Queue('processing', routing_key='processing', priority=2),
        Queue('upload', routing_key='upload', priority=1),
    ),
    
    # Task execution settings
    task_default_queue='processing',
    task_default_exchange='default',
    task_default_routing_key='default',
    
    # Worker settings
    worker_concurrency=settings.MAX_CONCURRENT_JOBS,
    worker_prefetch_multiplier=1,
    task_acks_late=True,
    worker_max_tasks_per_child=50,
    
    # Task result settings
    result_expires=3600,  # 1 hour
    task_ignore_result=False,
    
    # Retry settings
    task_default_retry_delay=60,  # 1 minute
    task_max_retries=3,
    
    # Serialization
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    
    # Timezone
    timezone='UTC',
    enable_utc=True,
    
    # Beat schedule for periodic tasks
    beat_schedule={
        'discover-clips-every-hour': {
            'task': 'src.tasks.discovery_tasks.discover_clips_batch',
            'schedule': 3600.0,  # Every hour
        },
        'cleanup-temp-files': {
            'task': 'src.tasks.processing_tasks.cleanup_temp_files',
            'schedule': 1800.0,  # Every 30 minutes
        },
        'process-upload-queue': {
            'task': 'src.tasks.upload_tasks.process_upload_queue',
            'schedule': 600.0,  # Every 10 minutes
        },
    },
    
    # Monitoring
    worker_send_task_events=True,
    task_send_sent_event=True,
)

# Task base class with custom retry logic
class BaseTask(celery_app.Task):
    """Base task class with custom error handling."""
    
    def on_failure(self, exc, task_id, args, kwargs, einfo):
        """Handle task failure."""
        print(f"Task {task_id} failed: {exc}")
        
    def on_retry(self, exc, task_id, args, kwargs, einfo):
        """Handle task retry."""
        print(f"Task {task_id} retrying: {exc}")
        
    def on_success(self, retval, task_id, args, kwargs):
        """Handle task success."""
        print(f"Task {task_id} succeeded: {retval}")

# Set custom base task
celery_app.Task = BaseTask
