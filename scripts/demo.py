#!/usr/bin/env python3
"""
Demo script showing YouTube Shorts automation platform capabilities.
"""
import os
import sys
import json
import time

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

def main():
    """Run the demo."""
    print("🎬 YouTube Shorts Automation Platform - Demo")
    print("=" * 50)
    
    try:
        # Initialize services
        from src.services.movie_service import MovieService
        from src.services.job_service import JobService
        from src.services.category_service import CategoryService
        from src.utils.public_domain import PublicDomainSources
        
        print("✅ All modules imported successfully!")
        
        # Demo 1: Movie catalog
        print("\n📚 Demo 1: Movie Catalog Management")
        print("-" * 40)
        
        movie_service = MovieService()
        stats = movie_service.get_movie_statistics()
        print(f"Current catalog: {stats['total_movies']} movies")
        print(f"Categories: {stats['category_counts']}")
        movie_service.close()
        
        # Demo 2: Public domain sources
        print("\n🌐 Demo 2: Public Domain Sources")
        print("-" * 40)
        
        sources = PublicDomainSources()
        curated_movies = sources.get_curated_movies()
        print(f"Available curated movies: {len(curated_movies)}")
        
        for movie in curated_movies[:3]:  # Show first 3
            print(f"  • {movie['title']} ({movie['year']}) - {movie['category']}")
        
        # Demo 3: Category system
        print("\n📂 Demo 3: Category System")
        print("-" * 40)
        
        category_service = CategoryService()
        categories = category_service.get_all_categories()
        print(f"Supported categories: {list(categories.keys())}")
        
        # Show category rules for 'action'
        action_config = category_service.get_category_config('action')
        if action_config:
            rules = action_config['clip_rules']
            print(f"Action category rules:")
            print(f"  • Duration: {rules['min_duration']}-{rules['max_duration']}s")
            print(f"  • Min quality score: {rules['min_quality_score']}")
        
        category_service.close()
        
        # Demo 4: Job system
        print("\n⚙️ Demo 4: Job Queue System")
        print("-" * 40)
        
        job_service = JobService()
        queue_status = job_service.get_job_queue_status()
        print(f"Job queue status:")
        print(f"  • Total jobs: {queue_status['total_jobs']}")
        print(f"  • Pending: {queue_status['pending_jobs']}")
        print(f"  • Running: {queue_status['running_jobs']}")
        print(f"  • Completed: {queue_status['completed_jobs']}")
        job_service.close()
        
        # Demo 5: Video processor
        print("\n🎥 Demo 5: Video Processor")
        print("-" * 40)
        
        from src.utils.video_processor import test_video_processor
        if test_video_processor():
            print("✅ Video processor (FFmpeg) is working correctly")
        else:
            print("❌ Video processor needs setup")
        
        # Demo 6: System capabilities
        print("\n🚀 Demo 6: System Capabilities Summary")
        print("-" * 40)
        
        capabilities = [
            "✅ Automated clip discovery from public domain movies",
            "✅ Rule-based scene analysis using subtitles",
            "✅ Video processing pipeline (extract, crop, compress)",
            "✅ Category-specific processing rules",
            "✅ Asynchronous job queue with Redis/Celery",
            "✅ YouTube API integration for automated uploads",
            "✅ Resource optimization for 10-50 videos/day",
            "✅ Local-first operation with Docker",
            "✅ SQLite database for metadata storage",
            "✅ RESTful API with FastAPI",
            "✅ Background music integration",
            "✅ Subtitle burning and caption generation",
            "✅ Configurable content categories",
            "✅ Performance monitoring and optimization"
        ]
        
        for capability in capabilities:
            print(f"  {capability}")
        
        print("\n🎯 Target Performance:")
        print("  • 10-50 videos per day")
        print("  • Low CPU and memory usage")
        print("  • Fully automated workflow")
        print("  • Public domain content only")
        
        print("\n📊 Next Steps:")
        print("1. Run: python scripts/init_system.py")
        print("2. Add movies to data/movies/")
        print("3. Configure YouTube API credentials")
        print("4. Start: docker-compose up -d")
        print("5. Access: http://localhost:8000")
        
        print("\n✨ Demo completed successfully!")
        return True
        
    except ImportError as e:
        print(f"❌ Import error: {e}")
        print("Please ensure all dependencies are installed.")
        return False
    except Exception as e:
        print(f"❌ Demo error: {e}")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
