"""
Optimization service for resource usage and performance tuning.
"""
import os
import psutil
import time
import json
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import func

from src.core.database import SessionLocal, Job, Clip, Upload
from src.core.config import settings
from src.services.job_service import JobService


class OptimizationService:
    """Service for monitoring and optimizing system performance."""
    
    def __init__(self, db: Optional[Session] = None):
        self.db = db or SessionLocal()
        self.job_service = JobService(self.db)
        self.target_daily_videos = 30  # Middle of 10-50 range
    
    def get_system_resources(self) -> Dict:
        """Get current system resource usage."""
        try:
            # CPU usage
            cpu_percent = psutil.cpu_percent(interval=1)
            cpu_count = psutil.cpu_count()
            
            # Memory usage
            memory = psutil.virtual_memory()
            memory_percent = memory.percent
            memory_available_gb = memory.available / (1024**3)
            
            # Disk usage
            disk_usage = psutil.disk_usage('/')
            disk_percent = (disk_usage.used / disk_usage.total) * 100
            disk_free_gb = disk_usage.free / (1024**3)
            
            # Storage usage for our directories
            storage_info = self._get_storage_usage()
            
            return {
                'cpu': {
                    'percent': cpu_percent,
                    'count': cpu_count,
                    'status': self._get_resource_status(cpu_percent, 'cpu')
                },
                'memory': {
                    'percent': memory_percent,
                    'available_gb': round(memory_available_gb, 2),
                    'total_gb': round(memory.total / (1024**3), 2),
                    'status': self._get_resource_status(memory_percent, 'memory')
                },
                'disk': {
                    'percent': disk_percent,
                    'free_gb': round(disk_free_gb, 2),
                    'total_gb': round(disk_usage.total / (1024**3), 2),
                    'status': self._get_resource_status(disk_percent, 'disk')
                },
                'storage': storage_info,
                'timestamp': datetime.utcnow()
            }
            
        except Exception as e:
            return {'error': str(e), 'timestamp': datetime.utcnow()}
    
    def _get_storage_usage(self) -> Dict:
        """Get storage usage for application directories."""
        storage_info = {}
        
        directories = {
            'movies': settings.MOVIES_DIR,
            'clips': settings.CLIPS_DIR,
            'temp': settings.TEMP_DIR,
            'uploads': settings.UPLOADS_DIR
        }
        
        for name, path in directories.items():
            if os.path.exists(path):
                total_size = self._get_directory_size(path)
                file_count = self._count_files(path)
                
                storage_info[name] = {
                    'size_gb': round(total_size / (1024**3), 2),
                    'file_count': file_count,
                    'path': path
                }
            else:
                storage_info[name] = {
                    'size_gb': 0,
                    'file_count': 0,
                    'path': path,
                    'exists': False
                }
        
        return storage_info
    
    def _get_directory_size(self, directory: str) -> int:
        """Get total size of directory in bytes."""
        total_size = 0
        try:
            for dirpath, dirnames, filenames in os.walk(directory):
                for filename in filenames:
                    filepath = os.path.join(dirpath, filename)
                    if os.path.exists(filepath):
                        total_size += os.path.getsize(filepath)
        except Exception as e:
            print(f"Error calculating directory size for {directory}: {e}")
        
        return total_size
    
    def _count_files(self, directory: str) -> int:
        """Count files in directory."""
        try:
            count = 0
            for _, _, filenames in os.walk(directory):
                count += len(filenames)
            return count
        except Exception as e:
            print(f"Error counting files in {directory}: {e}")
            return 0
    
    def _get_resource_status(self, usage_percent: float, resource_type: str) -> str:
        """Get status based on resource usage percentage."""
        thresholds = {
            'cpu': {'warning': 70, 'critical': 90},
            'memory': {'warning': 75, 'critical': 90},
            'disk': {'warning': 80, 'critical': 95}
        }
        
        threshold = thresholds.get(resource_type, {'warning': 75, 'critical': 90})
        
        if usage_percent >= threshold['critical']:
            return 'critical'
        elif usage_percent >= threshold['warning']:
            return 'warning'
        else:
            return 'good'
    
    def get_performance_metrics(self, days: int = 7) -> Dict:
        """Get performance metrics for the specified period."""
        start_date = datetime.utcnow() - timedelta(days=days)
        
        # Job performance metrics
        jobs = self.db.query(Job).filter(Job.created_at >= start_date).all()
        
        # Calculate processing rates
        daily_stats = self._calculate_daily_processing_rates(jobs, days)
        
        # Resource efficiency metrics
        efficiency_metrics = self._calculate_efficiency_metrics(jobs)
        
        # Current system load
        current_load = self._assess_current_load()
        
        # Optimization recommendations
        recommendations = self._generate_optimization_recommendations(
            daily_stats, efficiency_metrics, current_load
        )
        
        return {
            'daily_processing_rates': daily_stats,
            'efficiency_metrics': efficiency_metrics,
            'current_load': current_load,
            'recommendations': recommendations,
            'target_daily_videos': self.target_daily_videos,
            'analysis_period_days': days
        }
    
    def _calculate_daily_processing_rates(self, jobs: List[Job], days: int) -> Dict:
        """Calculate daily processing rates."""
        daily_stats = {}
        
        for i in range(days):
            date = datetime.utcnow().date() - timedelta(days=i)
            day_jobs = [j for j in jobs if j.created_at.date() == date]
            
            discovery_jobs = [j for j in day_jobs if j.job_type == 'discovery']
            processing_jobs = [j for j in day_jobs if j.job_type == 'processing']
            upload_jobs = [j for j in day_jobs if j.job_type == 'upload']
            
            # Calculate completion rates
            discovery_completed = len([j for j in discovery_jobs if j.status == 'completed'])
            processing_completed = len([j for j in processing_jobs if j.status == 'completed'])
            upload_completed = len([j for j in upload_jobs if j.status == 'completed'])
            
            daily_stats[str(date)] = {
                'discovery': {
                    'total': len(discovery_jobs),
                    'completed': discovery_completed,
                    'rate': (discovery_completed / len(discovery_jobs) * 100) if discovery_jobs else 0
                },
                'processing': {
                    'total': len(processing_jobs),
                    'completed': processing_completed,
                    'rate': (processing_completed / len(processing_jobs) * 100) if processing_jobs else 0
                },
                'upload': {
                    'total': len(upload_jobs),
                    'completed': upload_completed,
                    'rate': (upload_completed / len(upload_jobs) * 100) if upload_jobs else 0
                },
                'videos_completed': upload_completed
            }
        
        return daily_stats
    
    def _calculate_efficiency_metrics(self, jobs: List[Job]) -> Dict:
        """Calculate system efficiency metrics."""
        completed_jobs = [j for j in jobs if j.status == 'completed' and j.started_at and j.completed_at]
        
        if not completed_jobs:
            return {
                'average_processing_time': 0,
                'job_type_efficiency': {},
                'throughput_per_hour': 0,
                'resource_utilization': 'unknown'
            }
        
        # Calculate average processing times by job type
        job_type_times = {}
        for job_type in ['discovery', 'processing', 'upload']:
            type_jobs = [j for j in completed_jobs if j.job_type == job_type]
            
            if type_jobs:
                times = [(j.completed_at - j.started_at).total_seconds() for j in type_jobs]
                job_type_times[job_type] = {
                    'average_seconds': sum(times) / len(times),
                    'median_seconds': sorted(times)[len(times) // 2],
                    'job_count': len(type_jobs)
                }
        
        # Calculate overall throughput
        total_processing_time = sum(
            (j.completed_at - j.started_at).total_seconds() for j in completed_jobs
        )
        average_processing_time = total_processing_time / len(completed_jobs)
        throughput_per_hour = 3600 / average_processing_time if average_processing_time > 0 else 0
        
        return {
            'average_processing_time': average_processing_time,
            'job_type_efficiency': job_type_times,
            'throughput_per_hour': throughput_per_hour,
            'total_completed_jobs': len(completed_jobs)
        }
    
    def _assess_current_load(self) -> Dict:
        """Assess current system load."""
        queue_status = self.job_service.get_job_queue_status()
        
        # Calculate load factors
        pending_jobs = queue_status['pending_jobs']
        running_jobs = queue_status['running_jobs']
        max_concurrent = settings.MAX_CONCURRENT_JOBS
        
        load_factor = running_jobs / max_concurrent if max_concurrent > 0 else 0
        queue_pressure = pending_jobs / 10  # Normalize queue size
        
        return {
            'load_factor': load_factor,
            'queue_pressure': min(1.0, queue_pressure),
            'pending_jobs': pending_jobs,
            'running_jobs': running_jobs,
            'max_concurrent_jobs': max_concurrent,
            'system_status': self._determine_system_status(load_factor, queue_pressure)
        }
    
    def _determine_system_status(self, load_factor: float, queue_pressure: float) -> str:
        """Determine overall system status."""
        if load_factor >= 0.9 or queue_pressure >= 0.8:
            return 'overloaded'
        elif load_factor >= 0.7 or queue_pressure >= 0.5:
            return 'busy'
        elif load_factor >= 0.3 or queue_pressure >= 0.2:
            return 'normal'
        else:
            return 'idle'
    
    def _generate_optimization_recommendations(self, daily_stats: Dict, 
                                             efficiency_metrics: Dict,
                                             current_load: Dict) -> List[Dict]:
        """Generate optimization recommendations."""
        recommendations = []
        
        # Check if we're meeting daily video targets
        recent_daily_videos = []
        for date_stats in list(daily_stats.values())[:3]:  # Last 3 days
            recent_daily_videos.append(date_stats['videos_completed'])
        
        if recent_daily_videos:
            avg_daily_videos = sum(recent_daily_videos) / len(recent_daily_videos)
            
            if avg_daily_videos < self.target_daily_videos * 0.7:  # Below 70% of target
                recommendations.append({
                    'type': 'throughput',
                    'priority': 'high',
                    'title': 'Increase Video Production',
                    'description': f'Currently producing {avg_daily_videos:.1f} videos/day, target is {self.target_daily_videos}',
                    'actions': [
                        'Increase concurrent job limit',
                        'Optimize processing parameters',
                        'Add more source movies',
                        'Reduce processing quality if acceptable'
                    ]
                })
        
        # Resource optimization recommendations
        if current_load['system_status'] == 'overloaded':
            recommendations.append({
                'type': 'resource',
                'priority': 'high',
                'title': 'Reduce System Load',
                'description': 'System is overloaded, performance may be degraded',
                'actions': [
                    'Reduce concurrent jobs',
                    'Increase processing intervals',
                    'Clean up temporary files',
                    'Consider upgrading hardware'
                ]
            })
        elif current_load['system_status'] == 'idle':
            recommendations.append({
                'type': 'resource',
                'priority': 'medium',
                'title': 'Increase Utilization',
                'description': 'System is underutilized, can handle more load',
                'actions': [
                    'Increase concurrent jobs',
                    'Reduce processing intervals',
                    'Process more clips per batch',
                    'Add more content categories'
                ]
            })
        
        # Processing efficiency recommendations
        if efficiency_metrics.get('throughput_per_hour', 0) < 5:  # Less than 5 jobs per hour
            recommendations.append({
                'type': 'efficiency',
                'priority': 'medium',
                'title': 'Improve Processing Efficiency',
                'description': 'Job processing is slower than expected',
                'actions': [
                    'Optimize FFmpeg parameters',
                    'Use lower quality settings',
                    'Enable hardware acceleration if available',
                    'Reduce clip duration limits'
                ]
            })
        
        # Storage recommendations
        storage_info = self.get_system_resources().get('storage', {})
        total_storage_gb = sum(info.get('size_gb', 0) for info in storage_info.values())
        
        if total_storage_gb > 100:  # More than 100GB used
            recommendations.append({
                'type': 'storage',
                'priority': 'medium',
                'title': 'Manage Storage Usage',
                'description': f'Using {total_storage_gb:.1f}GB of storage',
                'actions': [
                    'Clean up old processed videos',
                    'Compress existing videos',
                    'Implement automatic cleanup policies',
                    'Archive old content'
                ]
            })
        
        return recommendations
    
    def optimize_concurrent_jobs(self) -> Dict:
        """Automatically optimize concurrent job settings."""
        resources = self.get_system_resources()
        current_load = self._assess_current_load()
        
        current_max = settings.MAX_CONCURRENT_JOBS
        recommended_max = current_max
        
        # Base recommendation on system resources
        cpu_status = resources.get('cpu', {}).get('status', 'good')
        memory_status = resources.get('memory', {}).get('status', 'good')
        
        if cpu_status == 'critical' or memory_status == 'critical':
            recommended_max = max(1, current_max - 1)
        elif cpu_status == 'warning' or memory_status == 'warning':
            recommended_max = current_max  # Keep current
        elif cpu_status == 'good' and memory_status == 'good':
            if current_load['system_status'] == 'idle':
                recommended_max = min(current_max + 1, 8)  # Max 8 concurrent jobs
        
        # Consider daily target achievement
        performance = self.get_performance_metrics(days=3)
        daily_rates = performance.get('daily_processing_rates', {})
        
        if daily_rates:
            recent_videos = [
                stats['videos_completed'] 
                for stats in daily_rates.values()
            ]
            avg_daily = sum(recent_videos) / len(recent_videos) if recent_videos else 0
            
            if avg_daily < self.target_daily_videos * 0.5:  # Very low production
                recommended_max = min(recommended_max + 1, 6)
        
        return {
            'current_max_concurrent_jobs': current_max,
            'recommended_max_concurrent_jobs': recommended_max,
            'change_reason': self._explain_concurrency_change(current_max, recommended_max, resources, current_load),
            'system_resources': resources,
            'current_load': current_load
        }
    
    def _explain_concurrency_change(self, current: int, recommended: int, 
                                   resources: Dict, load: Dict) -> str:
        """Explain why concurrency change is recommended."""
        if recommended == current:
            return "No change needed - system is well balanced"
        elif recommended > current:
            return f"Increase recommended - system can handle more load (status: {load['system_status']})"
        else:
            return f"Decrease recommended - system is under pressure (CPU: {resources.get('cpu', {}).get('status')}, Memory: {resources.get('memory', {}).get('status')})"
    
    def clean_up_resources(self) -> Dict:
        """Clean up system resources to free space and improve performance."""
        cleanup_results = {
            'temp_files': 0,
            'old_clips': 0,
            'old_jobs': 0,
            'freed_space_gb': 0,
            'actions': []
        }
        
        try:
            # Clean up temp files
            temp_files_removed = self._cleanup_temp_files()
            cleanup_results['temp_files'] = temp_files_removed
            cleanup_results['actions'].append(f"Removed {temp_files_removed} temporary files")
            
            # Clean up old jobs
            old_jobs_removed = self.job_service.cleanup_old_jobs(days_to_keep=14)
            cleanup_results['old_jobs'] = old_jobs_removed
            cleanup_results['actions'].append(f"Removed {old_jobs_removed} old job records")
            
            # Clean up old processed clips if storage is high
            storage_info = self.get_system_resources().get('storage', {})
            clips_storage = storage_info.get('clips', {}).get('size_gb', 0)
            
            if clips_storage > 50:  # More than 50GB in clips
                old_clips_removed = self._cleanup_old_clips(max_clips=500)
                cleanup_results['old_clips'] = old_clips_removed
                cleanup_results['actions'].append(f"Removed {old_clips_removed} old processed clips")
            
            # Calculate freed space (approximate)
            new_storage = self.get_system_resources().get('storage', {})
            old_clips_storage = storage_info.get('clips', {}).get('size_gb', 0)
            new_clips_storage = new_storage.get('clips', {}).get('size_gb', 0)
            freed_space = max(0, old_clips_storage - new_clips_storage)
            
            cleanup_results['freed_space_gb'] = round(freed_space, 2)
            
        except Exception as e:
            cleanup_results['error'] = str(e)
        
        return cleanup_results
    
    def _cleanup_temp_files(self) -> int:
        """Clean up temporary files."""
        from src.utils.video_processor import VideoProcessor
        
        processor = VideoProcessor()
        
        # Count files before cleanup
        files_before = self._count_files(settings.TEMP_DIR)
        
        # Clean up files older than 1 hour
        processor.cleanup_temp_files(max_age_hours=1)
        
        # Count files after cleanup
        files_after = self._count_files(settings.TEMP_DIR)
        
        return files_before - files_after
    
    def _cleanup_old_clips(self, max_clips: int = 500) -> int:
        """Clean up old processed clips."""
        # Get old clips (keep only the most recent max_clips)
        clips = (
            self.db.query(Clip)
            .filter(Clip.is_processed == True)
            .order_by(Clip.created_at.desc())
            .offset(max_clips)
            .all()
        )
        
        removed_count = 0
        for clip in clips:
            try:
                # Remove files
                if clip.processed_file_path and os.path.exists(clip.processed_file_path):
                    os.remove(clip.processed_file_path)
                
                if clip.thumbnail_path and os.path.exists(clip.thumbnail_path):
                    os.remove(clip.thumbnail_path)
                
                # Reset processed status (keep clip record but mark as unprocessed)
                clip.is_processed = False
                clip.processed_file_path = None
                clip.thumbnail_path = None
                
                removed_count += 1
                
            except Exception as e:
                print(f"Error cleaning up clip {clip.id}: {e}")
        
        self.db.commit()
        return removed_count
    
    def get_optimization_summary(self) -> Dict:
        """Get a comprehensive optimization summary."""
        resources = self.get_system_resources()
        performance = self.get_performance_metrics(days=7)
        concurrency = self.optimize_concurrent_jobs()
        
        # Overall system health score
        health_score = self._calculate_health_score(resources, performance)
        
        return {
            'health_score': health_score,
            'system_status': self._determine_overall_status(health_score),
            'resources': resources,
            'performance': performance,
            'concurrency_optimization': concurrency,
            'daily_target': self.target_daily_videos,
            'optimization_priority': self._get_optimization_priority(performance, resources)
        }
    
    def _calculate_health_score(self, resources: Dict, performance: Dict) -> int:
        """Calculate overall system health score (0-100)."""
        score = 100
        
        # Deduct for resource issues
        cpu_status = resources.get('cpu', {}).get('status', 'good')
        memory_status = resources.get('memory', {}).get('status', 'good')
        
        if cpu_status == 'critical':
            score -= 30
        elif cpu_status == 'warning':
            score -= 15
        
        if memory_status == 'critical':
            score -= 30
        elif memory_status == 'warning':
            score -= 15
        
        # Deduct for low performance
        efficiency = performance.get('efficiency_metrics', {})
        throughput = efficiency.get('throughput_per_hour', 0)
        
        if throughput < 2:
            score -= 25
        elif throughput < 5:
            score -= 10
        
        # Deduct for not meeting daily targets
        daily_rates = performance.get('daily_processing_rates', {})
        if daily_rates:
            recent_videos = [
                stats['videos_completed'] 
                for stats in list(daily_rates.values())[:3]
            ]
            if recent_videos:
                avg_daily = sum(recent_videos) / len(recent_videos)
                target_ratio = avg_daily / self.target_daily_videos
                
                if target_ratio < 0.5:
                    score -= 20
                elif target_ratio < 0.7:
                    score -= 10
        
        return max(0, min(100, score))
    
    def _determine_overall_status(self, health_score: int) -> str:
        """Determine overall system status based on health score."""
        if health_score >= 85:
            return 'excellent'
        elif health_score >= 70:
            return 'good'
        elif health_score >= 50:
            return 'fair'
        else:
            return 'poor'
    
    def _get_optimization_priority(self, performance: Dict, resources: Dict) -> List[str]:
        """Get prioritized list of optimization areas."""
        priorities = []
        
        # Check daily targets
        daily_rates = performance.get('daily_processing_rates', {})
        if daily_rates:
            recent_videos = [
                stats['videos_completed'] 
                for stats in list(daily_rates.values())[:3]
            ]
            if recent_videos:
                avg_daily = sum(recent_videos) / len(recent_videos)
                if avg_daily < self.target_daily_videos * 0.7:
                    priorities.append('increase_throughput')
        
        # Check resource issues
        cpu_status = resources.get('cpu', {}).get('status', 'good')
        memory_status = resources.get('memory', {}).get('status', 'good')
        
        if cpu_status in ['critical', 'warning'] or memory_status in ['critical', 'warning']:
            priorities.append('reduce_resource_usage')
        
        # Check efficiency
        efficiency = performance.get('efficiency_metrics', {})
        throughput = efficiency.get('throughput_per_hour', 0)
        
        if throughput < 5:
            priorities.append('improve_processing_efficiency')
        
        # Check storage
        storage_info = resources.get('storage', {})
        total_storage = sum(info.get('size_gb', 0) for info in storage_info.values())
        
        if total_storage > 100:
            priorities.append('manage_storage')
        
        return priorities if priorities else ['maintain_current_performance']
    
    def close(self):
        """Close the database session."""
        if self.db:
            self.db.close()


def auto_optimize_system():
    """Automatically optimize system settings based on current performance."""
    optimizer = OptimizationService()
    
    try:
        # Get optimization recommendations
        summary = optimizer.get_optimization_summary()
        
        print(f"System Health Score: {summary['health_score']}/100 ({summary['system_status']})")
        
        # Apply automatic optimizations if safe
        if summary['health_score'] < 70:
            print("Applying automatic optimizations...")
            
            # Clean up resources
            cleanup_results = optimizer.clean_up_resources()
            print(f"Cleanup: {cleanup_results['actions']}")
            
            # Optimize concurrency if needed
            concurrency = summary['concurrency_optimization']
            if concurrency['current_max_concurrent_jobs'] != concurrency['recommended_max_concurrent_jobs']:
                print(f"Concurrency: {concurrency['change_reason']}")
        
        return summary
        
    finally:
        optimizer.close()


if __name__ == "__main__":
    # Run optimization analysis
    result = auto_optimize_system()
    print(json.dumps(result, default=str, indent=2))
