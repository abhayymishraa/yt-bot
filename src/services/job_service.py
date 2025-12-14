"""
Job service for managing asynchronous processing jobs.
"""
from typing import List, Dict, Optional, Any
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
import json
import uuid

from src.core.database import SessionLocal, Job, JobStatus
from src.core.celery_app import celery_app
from src.core.config import settings


class JobService:
    """Service for managing job operations and monitoring."""
    
    def __init__(self, db: Optional[Session] = None):
        self.db = db or SessionLocal()
    
    def create_job(self, 
                   job_type: str,
                   clip_id: Optional[int] = None,
                   parameters: Optional[Dict] = None,
                   priority: int = 5,
                   max_retries: int = 3) -> Job:
        """
        Create a new job and submit it to the appropriate queue.
        
        Args:
            job_type: Type of job (discovery, processing, upload)
            clip_id: Optional clip ID for processing/upload jobs
            parameters: Job parameters dictionary
            priority: Job priority (1-10, lower is higher priority)
            max_retries: Maximum retry attempts
            
        Returns:
            Created job instance
        """
        # Validate job type
        valid_job_types = ['discovery', 'processing', 'upload']
        if job_type not in valid_job_types:
            raise ValueError(f"Invalid job type: {job_type}")
        
        # Create job record
        job = Job(
            job_type=job_type,
            clip_id=clip_id,
            status=JobStatus.PENDING.value,
            priority=priority,
            parameters=json.dumps(parameters) if parameters else None,
            max_retries=max_retries
        )
        
        self.db.add(job)
        self.db.commit()
        self.db.refresh(job)
        
        # Submit to appropriate Celery queue
        self._submit_job_to_celery(job)
        
        return job
    
    def _submit_job_to_celery(self, job: Job):
        """Submit job to appropriate Celery queue."""
        task_mapping = {
            'discovery': 'src.tasks.discovery_tasks.discover_clips_batch',
            'processing': 'src.tasks.processing_tasks.process_video_clip',
            'upload': 'src.tasks.upload_tasks.upload_to_platform'
        }
        
        task_name = task_mapping.get(job.job_type)
        if not task_name:
            raise ValueError(f"No task mapping for job type: {job.job_type}")
        
        # Submit task with job ID
        celery_app.send_task(
            task_name,
            args=[job.id],
            queue=job.job_type,
            priority=job.priority
        )
    
    def get_job_status(self, job_id: int) -> Optional[Dict]:
        """
        Get detailed job status including Celery task info.
        
        Args:
            job_id: Job ID
            
        Returns:
            Job status dictionary or None if not found
        """
        job = self.db.query(Job).filter(Job.id == job_id).first()
        if not job:
            return None
        
        status_info = {
            'id': job.id,
            'job_type': job.job_type,
            'status': job.status,
            'clip_id': job.clip_id,
            'priority': job.priority,
            'created_at': job.created_at,
            'started_at': job.started_at,
            'completed_at': job.completed_at,
            'retry_count': job.retry_count,
            'max_retries': job.max_retries,
            'error_message': job.error_message
        }
        
        # Parse parameters and results
        if job.parameters:
            try:
                status_info['parameters'] = json.loads(job.parameters)
            except json.JSONDecodeError:
                status_info['parameters'] = job.parameters
        
        if job.result:
            try:
                status_info['result'] = json.loads(job.result)
            except json.JSONDecodeError:
                status_info['result'] = job.result
        
        # Add progress information if available
        if job.status == JobStatus.IN_PROGRESS.value:
            # Try to get Celery task state
            celery_inspect = celery_app.control.inspect()
            active_tasks = celery_inspect.active()
            
            if active_tasks:
                for worker, tasks in active_tasks.items():
                    for task in tasks:
                        if str(job_id) in task.get('args', []):
                            status_info['worker'] = worker
                            status_info['celery_task_id'] = task.get('id')
                            break
        
        return status_info
    
    def cancel_job(self, job_id: int) -> bool:
        """
        Cancel a pending or running job.
        
        Args:
            job_id: Job ID to cancel
            
        Returns:
            True if cancelled successfully, False otherwise
        """
        job = self.db.query(Job).filter(Job.id == job_id).first()
        if not job:
            return False
        
        # Can only cancel pending or in-progress jobs
        if job.status in [JobStatus.COMPLETED.value, JobStatus.FAILED.value, JobStatus.CANCELLED.value]:
            return False
        
        # Update job status
        job.status = JobStatus.CANCELLED.value
        job.completed_at = datetime.utcnow()
        self.db.commit()
        
        # Try to revoke Celery task
        try:
            # Get active tasks to find the Celery task ID
            celery_inspect = celery_app.control.inspect()
            active_tasks = celery_inspect.active()
            
            if active_tasks:
                for worker, tasks in active_tasks.items():
                    for task in tasks:
                        if str(job_id) in task.get('args', []):
                            celery_app.control.revoke(task['id'], terminate=True)
                            break
        except Exception as e:
            print(f"Warning: Could not revoke Celery task for job {job_id}: {e}")
        
        return True
    
    def retry_job(self, job_id: int) -> bool:
        """
        Retry a failed job if it hasn't exceeded max retries.
        
        Args:
            job_id: Job ID to retry
            
        Returns:
            True if retry was scheduled, False otherwise
        """
        job = self.db.query(Job).filter(Job.id == job_id).first()
        if not job:
            return False
        
        # Can only retry failed jobs
        if job.status != JobStatus.FAILED.value:
            return False
        
        # Check retry limit
        if job.retry_count >= job.max_retries:
            return False
        
        # Update job for retry
        job.status = JobStatus.PENDING.value
        job.retry_count += 1
        job.error_message = None
        job.started_at = None
        job.completed_at = None
        self.db.commit()
        
        # Resubmit to Celery
        self._submit_job_to_celery(job)
        
        return True
    
    def get_job_queue_status(self) -> Dict:
        """
        Get overall job queue status and statistics.
        
        Returns:
            Dictionary with queue statistics
        """
        # Database job statistics
        total_jobs = self.db.query(Job).count()
        pending_jobs = self.db.query(Job).filter(Job.status == JobStatus.PENDING.value).count()
        running_jobs = self.db.query(Job).filter(Job.status == JobStatus.IN_PROGRESS.value).count()
        completed_jobs = self.db.query(Job).filter(Job.status == JobStatus.COMPLETED.value).count()
        failed_jobs = self.db.query(Job).filter(Job.status == JobStatus.FAILED.value).count()
        
        # Job type breakdown
        job_types = {}
        for job_type in ['discovery', 'processing', 'upload']:
            job_types[job_type] = {
                'pending': self.db.query(Job).filter(
                    Job.job_type == job_type,
                    Job.status == JobStatus.PENDING.value
                ).count(),
                'running': self.db.query(Job).filter(
                    Job.job_type == job_type,
                    Job.status == JobStatus.IN_PROGRESS.value
                ).count(),
                'completed': self.db.query(Job).filter(
                    Job.job_type == job_type,
                    Job.status == JobStatus.COMPLETED.value
                ).count()
            }
        
        # Celery queue statistics
        celery_stats = {}
        try:
            celery_inspect = celery_app.control.inspect()
            
            # Active tasks
            active_tasks = celery_inspect.active()
            active_count = sum(len(tasks) for tasks in active_tasks.values()) if active_tasks else 0
            
            # Reserved tasks (queued)
            reserved_tasks = celery_inspect.reserved()
            reserved_count = sum(len(tasks) for tasks in reserved_tasks.values()) if reserved_tasks else 0
            
            # Scheduled tasks
            scheduled_tasks = celery_inspect.scheduled()
            scheduled_count = sum(len(tasks) for tasks in scheduled_tasks.values()) if scheduled_tasks else 0
            
            celery_stats = {
                'active_tasks': active_count,
                'reserved_tasks': reserved_count,
                'scheduled_tasks': scheduled_count,
                'workers_online': len(active_tasks) if active_tasks else 0
            }
            
        except Exception as e:
            print(f"Could not get Celery statistics: {e}")
            celery_stats = {'error': str(e)}
        
        return {
            'total_jobs': total_jobs,
            'pending_jobs': pending_jobs,
            'running_jobs': running_jobs,
            'completed_jobs': completed_jobs,
            'failed_jobs': failed_jobs,
            'job_types': job_types,
            'celery_stats': celery_stats,
            'max_concurrent_jobs': settings.MAX_CONCURRENT_JOBS
        }
    
    def get_recent_jobs(self, limit: int = 50, job_type: Optional[str] = None) -> List[Dict]:
        """
        Get recently created or updated jobs.
        
        Args:
            limit: Maximum number of jobs to return
            job_type: Optional job type filter
            
        Returns:
            List of job dictionaries
        """
        query = self.db.query(Job)
        
        if job_type:
            query = query.filter(Job.job_type == job_type)
        
        jobs = query.order_by(Job.created_at.desc()).limit(limit).all()
        
        result = []
        for job in jobs:
            job_dict = {
                'id': job.id,
                'job_type': job.job_type,
                'status': job.status,
                'clip_id': job.clip_id,
                'priority': job.priority,
                'created_at': job.created_at,
                'started_at': job.started_at,
                'completed_at': job.completed_at,
                'retry_count': job.retry_count,
                'error_message': job.error_message
            }
            
            # Calculate duration if completed
            if job.started_at and job.completed_at:
                duration = job.completed_at - job.started_at
                job_dict['duration_seconds'] = duration.total_seconds()
            
            result.append(job_dict)
        
        return result
    
    def cleanup_old_jobs(self, days_to_keep: int = 30) -> int:
        """
        Clean up old completed jobs from the database.
        
        Args:
            days_to_keep: Number of days to keep completed jobs
            
        Returns:
            Number of jobs deleted
        """
        cutoff_date = datetime.utcnow() - timedelta(days=days_to_keep)
        
        # Delete old completed and failed jobs
        old_jobs = self.db.query(Job).filter(
            Job.status.in_([JobStatus.COMPLETED.value, JobStatus.FAILED.value, JobStatus.CANCELLED.value]),
            Job.completed_at < cutoff_date
        ).all()
        
        deleted_count = len(old_jobs)
        
        for job in old_jobs:
            self.db.delete(job)
        
        self.db.commit()
        return deleted_count
    
    def get_job_performance_stats(self, days: int = 7) -> Dict:
        """
        Get job performance statistics for the past N days.
        
        Args:
            days: Number of days to analyze
            
        Returns:
            Performance statistics dictionary
        """
        start_date = datetime.utcnow() - timedelta(days=days)
        
        # Get jobs from the specified period
        jobs = self.db.query(Job).filter(
            Job.created_at >= start_date
        ).all()
        
        stats = {
            'total_jobs': len(jobs),
            'success_rate': 0,
            'average_duration': 0,
            'job_type_performance': {},
            'daily_stats': []
        }
        
        if not jobs:
            return stats
        
        # Calculate success rate
        completed_jobs = [j for j in jobs if j.status == JobStatus.COMPLETED.value]
        stats['success_rate'] = len(completed_jobs) / len(jobs) * 100
        
        # Calculate average duration
        completed_with_duration = [
            j for j in completed_jobs 
            if j.started_at and j.completed_at
        ]
        
        if completed_with_duration:
            total_duration = sum(
                (j.completed_at - j.started_at).total_seconds() 
                for j in completed_with_duration
            )
            stats['average_duration'] = total_duration / len(completed_with_duration)
        
        # Job type performance
        for job_type in ['discovery', 'processing', 'upload']:
            type_jobs = [j for j in jobs if j.job_type == job_type]
            type_completed = [j for j in type_jobs if j.status == JobStatus.COMPLETED.value]
            
            stats['job_type_performance'][job_type] = {
                'total': len(type_jobs),
                'completed': len(type_completed),
                'success_rate': (len(type_completed) / len(type_jobs) * 100) if type_jobs else 0
            }
        
        return stats
    
    def requeue_stuck_jobs(self, stuck_threshold_minutes: int = 60) -> int:
        """
        Requeue jobs that have been stuck in 'in_progress' state for too long.
        
        Args:
            stuck_threshold_minutes: Minutes after which a job is considered stuck
            
        Returns:
            Number of jobs requeued
        """
        cutoff_time = datetime.utcnow() - timedelta(minutes=stuck_threshold_minutes)
        
        stuck_jobs = self.db.query(Job).filter(
            Job.status == JobStatus.IN_PROGRESS.value,
            Job.started_at < cutoff_time
        ).all()
        
        requeued_count = 0
        
        for job in stuck_jobs:
            # Reset job status
            job.status = JobStatus.PENDING.value
            job.started_at = None
            job.error_message = "Job was stuck and requeued"
            
            # Increment retry count
            job.retry_count += 1
            
            # Only requeue if under retry limit
            if job.retry_count <= job.max_retries:
                self._submit_job_to_celery(job)
                requeued_count += 1
            else:
                # Mark as failed if exceeded retries
                job.status = JobStatus.FAILED.value
                job.completed_at = datetime.utcnow()
                job.error_message = "Exceeded maximum retries after being stuck"
        
        self.db.commit()
        return requeued_count
    
    def close(self):
        """Close the database session."""
        if self.db:
            self.db.close()
