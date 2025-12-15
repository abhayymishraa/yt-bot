#!/usr/bin/env python3
"""
Validation script to ensure YouTube Shorts automation platform is correctly installed.
"""
import os
import sys
import json
import subprocess
import time
from datetime import datetime

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))


def main():
    """Validate the installation."""
    print("🔍 YouTube Shorts Automation - Installation Validation")
    print("=" * 60)
    
    validation_results = {
        'passed': [],
        'failed': [],
        'warnings': [],
        'overall_status': 'unknown'
    }
    
    # Test 1: Check project structure
    print("\n1. Checking project structure...")
    structure_result = validate_project_structure()
    if structure_result['success']:
        validation_results['passed'].append("Project structure")
        print("   Project structure is correct")
    else:
        validation_results['failed'].append("Project structure")
        print("   Project structure issues found")
        for issue in structure_result['issues']:
            print(f"      - {issue}")
    
    # Test 2: Check dependencies
    print("\n2. Checking Python dependencies...")
    deps_result = validate_dependencies()
    if deps_result['success']:
        validation_results['passed'].append("Python dependencies")
        print("   PASS All required dependencies are installed")
    else:
        validation_results['failed'].append("Python dependencies")
        print("   FAIL Missing dependencies found")
        for dep in deps_result['missing']:
            print(f"      - {dep}")
    
    # Test 3: Check system dependencies
    print("\n3. Checking system dependencies...")
    sys_deps_result = validate_system_dependencies()
    if sys_deps_result['success']:
        validation_results['passed'].append("System dependencies")
        print("   PASS System dependencies are available")
    else:
        validation_results['failed'].append("System dependencies")
        print("   FAIL Missing system dependencies")
        for dep in sys_deps_result['missing']:
            print(f"      - {dep}")
    
    # Test 4: Check configuration
    print("\n4. Checking configuration...")
    config_result = validate_configuration()
    if config_result['success']:
        validation_results['passed'].append("Configuration")
        print("   PASS Configuration is valid")
    else:
        validation_results['warnings'].append("Configuration")
        print("   WARN Configuration warnings")
        for warning in config_result['warnings']:
            print(f"      - {warning}")
    
    # Test 5: Test database
    print("\n5. Testing database...")
    db_result = test_database()
    if db_result['success']:
        validation_results['passed'].append("Database")
        print("   PASS Database is working correctly")
    else:
        validation_results['failed'].append("Database")
        print("   FAIL Database issues found")
        print(f"      - {db_result['error']}")
    
    # Test 6: Test video processor
    print("\n6. Testing video processor...")
    video_result = test_video_processor()
    if video_result['success']:
        validation_results['passed'].append("Video processor")
        print("   PASS Video processor is working")
    else:
        validation_results['failed'].append("Video processor")
        print("   FAIL Video processor issues")
        print(f"      - {video_result['error']}")
    
    # Test 7: Test services
    print("\n7. Testing core services...")
    services_result = test_services()
    if services_result['success']:
        validation_results['passed'].append("Core services")
        print("   PASS Core services are working")
    else:
        validation_results['failed'].append("Core services")
        print("   FAIL Service issues found")
        for error in services_result['errors']:
            print(f"      - {error}")
    
    # Test 8: Check Docker setup
    print("\n8. Checking Docker setup...")
    docker_result = validate_docker_setup()
    if docker_result['success']:
        validation_results['passed'].append("Docker setup")
        print("   PASS Docker configuration is correct")
    else:
        validation_results['warnings'].append("Docker setup")
        print("   WARN Docker warnings")
        for warning in docker_result['warnings']:
            print(f"      - {warning}")
    
    # Final assessment
    print("\n" + "="*60)
    print("📊 VALIDATION SUMMARY")
    print("="*60)
    
    total_tests = len(validation_results['passed']) + len(validation_results['failed']) + len(validation_results['warnings'])
    passed_tests = len(validation_results['passed'])
    failed_tests = len(validation_results['failed'])
    warning_tests = len(validation_results['warnings'])
    
    print(f"Total Tests: {total_tests}")
    print(f"PASS Passed: {passed_tests}")
    print(f"WARN Warnings: {warning_tests}")
    print(f"FAIL Failed: {failed_tests}")
    
    # Determine overall status
    if failed_tests == 0:
        if warning_tests == 0:
            validation_results['overall_status'] = 'excellent'
            status_message = "🎉 EXCELLENT - System is ready for production!"
        else:
            validation_results['overall_status'] = 'good'
            status_message = "GOOD - System is ready, minor configuration needed"
    elif failed_tests <= 2:
        validation_results['overall_status'] = 'needs_attention'
        status_message = "WARN NEEDS ATTENTION - Some critical issues need to be resolved"
    else:
        validation_results['overall_status'] = 'not_ready'
        status_message = "FAIL NOT READY - Multiple critical issues need resolution"
    
    print(f"\nOverall Status: {status_message}")
    
    # Next steps
    print("\nNEXT STEPS:")
    if validation_results['overall_status'] in ['excellent', 'good']:
        print("1. Run: docker-compose up -d")
        print("2. Visit: http://localhost:8000")
        print("3. Add movies to data/movies/ directory")
        print("4. Configure YouTube credentials")
        print("5. Start processing!")
    else:
        print("1. Review failed tests above")
        print("2. Install missing dependencies")
        print("3. Fix configuration issues")
        print("4. Re-run this validation script")
    
    # Save validation report
    save_validation_report(validation_results)
    
    return validation_results['overall_status'] in ['excellent', 'good']


def validate_project_structure():
    """Validate project file structure."""
    required_files = [
        'src/main.py',
        'src/core/config.py',
        'src/core/database.py',
        'src/core/celery_app.py',
        'src/api/routes.py',
        'src/services/movie_service.py',
        'src/services/job_service.py',
        'src/tasks/discovery_tasks.py',
        'src/tasks/processing_tasks.py',
        'src/tasks/upload_tasks.py',
        'src/utils/video_processor.py',
        'docker-compose.yml',
        'Dockerfile',
        'requirements.txt'
    ]
    
    required_directories = [
        'src',
        'src/core',
        'src/api',
        'src/services',
        'src/tasks',
        'src/utils',
        'data',
        'data/movies',
        'data/clips',
        'data/temp',
        'config',
        'scripts'
    ]
    
    issues = []
    
    # Check files
    for file_path in required_files:
        if not os.path.exists(file_path):
            issues.append(f"Missing file: {file_path}")
    
    # Check directories
    for dir_path in required_directories:
        if not os.path.exists(dir_path):
            issues.append(f"Missing directory: {dir_path}")
    
    return {'success': len(issues) == 0, 'issues': issues}


def validate_dependencies():
    """Check if required Python packages are installed."""
    required_packages = [
        'fastapi',
        'uvicorn',
        'sqlalchemy',
        'celery',
        'redis',
        'pydantic',
        'pysubs2',
        'psutil'
    ]
    
    missing_packages = []
    
    for package in required_packages:
        try:
            __import__(package)
        except ImportError:
            missing_packages.append(package)
    
    return {'success': len(missing_packages) == 0, 'missing': missing_packages}


def validate_system_dependencies():
    """Check system-level dependencies."""
    required_commands = ['ffmpeg', 'ffprobe']
    missing_commands = []
    
    for cmd in required_commands:
        try:
            subprocess.run([cmd, '-version'], capture_output=True, check=True)
        except (subprocess.CalledProcessError, FileNotFoundError):
            missing_commands.append(cmd)
    
    return {'success': len(missing_commands) == 0, 'missing': missing_commands}


def validate_configuration():
    """Check configuration files and settings."""
    warnings = []
    
    # Check .env file
    if not os.path.exists('.env'):
        warnings.append(".env file not found - using defaults")
    
    # Check YouTube credentials
    if not os.path.exists('config/youtube_credentials.json'):
        warnings.append("YouTube credentials not configured")
    
    # Check music directory
    music_dirs = ['data/music/children', 'data/music/action', 'data/music/romance']
    for music_dir in music_dirs:
        if not os.path.exists(music_dir) or not os.listdir(music_dir):
            warnings.append(f"No music files in {music_dir}")
    
    # Import and validate config
    try:
        from src.core.config import settings
        if not settings.DATABASE_URL:
            warnings.append("Database URL not configured")
        if not settings.REDIS_URL:
            warnings.append("Redis URL not configured")
    except Exception as e:
        warnings.append(f"Configuration error: {e}")
    
    return {'success': True, 'warnings': warnings}


def test_database():
    """Test database connectivity and setup."""
    try:
        from src.core.database import create_tables, SessionLocal, Movie
        
        # Create tables
        create_tables()
        
        # Test connection
        db = SessionLocal()
        result = db.execute("SELECT 1").scalar()
        
        # Test basic operations
        movie_count = db.query(Movie).count()
        
        db.close()
        
        return {'success': True, 'movie_count': movie_count}
        
    except Exception as e:
        return {'success': False, 'error': str(e)}


def test_video_processor():
    """Test video processor functionality."""
    try:
        from src.utils.video_processor import VideoProcessor, test_video_processor
        
        # Test initialization
        processor = VideoProcessor()
        
        # Test FFmpeg availability
        if not test_video_processor():
            return {'success': False, 'error': 'FFmpeg test failed'}
        
        return {'success': True}
        
    except Exception as e:
        return {'success': False, 'error': str(e)}


def test_services():
    """Test core services."""
    errors = []
    
    try:
        from src.services.movie_service import MovieService
        movie_service = MovieService()
        stats = movie_service.get_movie_statistics()
        movie_service.close()
    except Exception as e:
        errors.append(f"Movie service error: {e}")
    
    try:
        from src.services.job_service import JobService
        job_service = JobService()
        status = job_service.get_job_queue_status()
        job_service.close()
    except Exception as e:
        errors.append(f"Job service error: {e}")
    
    try:
        from src.services.category_service import CategoryService
        category_service = CategoryService()
        categories = category_service.get_all_categories()
        category_service.close()
    except Exception as e:
        errors.append(f"Category service error: {e}")
    
    return {'success': len(errors) == 0, 'errors': errors}


def validate_docker_setup():
    """Validate Docker configuration."""
    warnings = []
    
    # Check docker-compose.yml
    if not os.path.exists('docker-compose.yml'):
        warnings.append("docker-compose.yml not found")
    
    # Check Dockerfile
    if not os.path.exists('Dockerfile'):
        warnings.append("Dockerfile not found")
    
    # Check if Docker is running (optional)
    try:
        result = subprocess.run(['docker', '--version'], capture_output=True)
        if result.returncode != 0:
            warnings.append("Docker not found or not running")
    except FileNotFoundError:
        warnings.append("Docker command not available")
    
    return {'success': True, 'warnings': warnings}


def save_validation_report(results):
    """Save validation report to file."""
    report = {
        'timestamp': datetime.utcnow().isoformat(),
        'results': results,
        'system_info': {
            'python_version': sys.version,
            'platform': sys.platform,
            'cwd': os.getcwd()
        }
    }
    
    os.makedirs('logs', exist_ok=True)
    report_file = f"logs/validation_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    
    with open(report_file, 'w') as f:
        json.dump(report, f, indent=2, default=str)
    
    print(f"\n📄 Validation report saved to: {report_file}")


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
