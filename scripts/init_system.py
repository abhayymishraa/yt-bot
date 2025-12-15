#!/usr/bin/env python3
"""
System initialization script for YouTube Shorts automation platform.
"""
import os
import sys
import json
from pathlib import Path

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.core.config import settings
from src.core.database import create_tables, SessionLocal
from src.services.movie_service import MovieService
from src.utils.public_domain import create_sample_movie_catalog
from src.utils.video_processor import test_video_processor


def main():
    """Initialize the YouTube Shorts automation system."""
    print("YouTube Shorts Automation Platform - System Initialization")
    print("=" * 60)
    
    # Step 1: Create directories
    print("\n📁 Creating directories...")
    directories = [
        settings.MOVIES_DIR,
        settings.CLIPS_DIR,
        settings.TEMP_DIR,
        settings.UPLOADS_DIR,
        os.path.join(settings.CLIPS_DIR, "thumbnails"),
        "logs",
        "config",
        "data/music"
    ]
    
    for directory in directories:
        os.makedirs(directory, exist_ok=True)
        print(f"   ✓ Created: {directory}")
    
    # Step 2: Initialize database
    print("\n🗄️ Initializing database...")
    try:
        create_tables()
        print("   ✓ Database tables created successfully")
    except Exception as e:
        print(f"   FAIL Database initialization failed: {e}")
        return False
    
    # Step 3: Test database connection
    print("\n🔗 Testing database connection...")
    try:
        db = SessionLocal()
        db.execute("SELECT 1")
        db.close()
        print("   ✓ Database connection successful")
    except Exception as e:
        print(f"   FAIL Database connection failed: {e}")
        return False
    
    # Step 4: Test video processor
    print("\n🎥 Testing video processor...")
    try:
        if test_video_processor():
            print("   ✓ Video processor initialized successfully")
        else:
            print("   FAIL Video processor test failed")
            return False
    except Exception as e:
        print(f"   FAIL Video processor error: {e}")
        return False
    
    # Step 5: Create sample movie catalog
    print("\n📚 Creating sample movie catalog...")
    try:
        catalog_file = create_sample_movie_catalog()
        print(f"   ✓ Sample catalog created: {catalog_file}")
    except Exception as e:
        print(f"   FAIL Catalog creation failed: {e}")
        return False
    
    # Step 6: Create configuration files
    print("\n⚙️ Creating configuration files...")
    create_config_files()
    
    # Step 7: Display system status
    print("\nSystem Status:")
    display_system_status()
    
    # Step 8: Display next steps
    print("\nNext Steps:")
    print_next_steps()
    
    print("\nSystem initialization completed successfully!")
    return True


def create_config_files():
    """Create sample configuration files."""
    
    # Create .env file if it doesn't exist
    env_file = ".env"
    if not os.path.exists(env_file):
        with open("config.env.example", "r") as f:
            env_content = f.read()
        
        with open(env_file, "w") as f:
            f.write(env_content)
        print(f"   ✓ Created .env file from template")
    else:
        print(f"   WARN .env file already exists")
    
    # Create YouTube credentials template
    youtube_creds_file = "config/youtube_credentials.json"
    if not os.path.exists(youtube_creds_file):
        youtube_template = {
            "installed": {
                "client_id": "YOUR_CLIENT_ID.apps.googleusercontent.com",
                "project_id": "your-project-id",
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
                "client_secret": "YOUR_CLIENT_SECRET",
                "redirect_uris": ["urn:ietf:wg:oauth:2.0:oob", "http://localhost"]
            }
        }
        
        with open(youtube_creds_file, "w") as f:
            json.dump(youtube_template, f, indent=2)
        print(f"   ✓ Created YouTube credentials template: {youtube_creds_file}")
    else:
        print(f"   WARN YouTube credentials file already exists")
    
    # Create sample music directory structure
    music_dirs = [
        "data/music/children",
        "data/music/action", 
        "data/music/romance",
        "data/music/motivation",
        "data/music/men"
    ]
    
    for music_dir in music_dirs:
        os.makedirs(music_dir, exist_ok=True)
    
    # Create README for music
    music_readme = "data/music/README.md"
    if not os.path.exists(music_readme):
        with open(music_readme, "w") as f:
            f.write("""# Background Music

Add royalty-free music files to these directories:

- `children/`: Upbeat, playful music for kids content
- `action/`: Energetic, dramatic music for action scenes  
- `romance/`: Soft, romantic music for love scenes
- `motivation/`: Inspiring, uplifting music for motivational content
- `men/`: Strong, masculine music for male-oriented content

Supported formats: MP3, WAV, M4A, AAC

## Free Music Sources:
- YouTube Audio Library
- Freesound.org
- Pixabay Music
- Zapsplat (free tier)
""")
        print(f"   ✓ Created music directory README")


def display_system_status():
    """Display current system status."""
    
    # Check directories
    print("   📁 Directories:")
    for directory in [settings.MOVIES_DIR, settings.CLIPS_DIR, settings.TEMP_DIR]:
        status = "OK" if os.path.exists(directory) else "FAIL"
        print(f"      {status} {directory}")
    
    # Check database
    print("   🗄️ Database:")
    try:
        db = SessionLocal()
        movie_count = db.execute("SELECT COUNT(*) FROM movies").scalar()
        clip_count = db.execute("SELECT COUNT(*) FROM clips").scalar()
        job_count = db.execute("SELECT COUNT(*) FROM jobs").scalar()
        db.close()
        
        print(f"      ✓ Movies: {movie_count}")
        print(f"      ✓ Clips: {clip_count}")
        print(f"      ✓ Jobs: {job_count}")
    except Exception as e:
        print(f"      FAIL Database error: {e}")
    
    # Check configuration
    print("   ⚙️ Configuration:")
    env_exists = os.path.exists(".env")
    youtube_creds_exists = os.path.exists("config/youtube_credentials.json")
    
    print(f"      {'OK' if env_exists else 'FAIL'} .env file")
    print(f"      {'OK' if youtube_creds_exists else 'FAIL'} YouTube credentials")


def print_next_steps():
    """Print next steps for user."""
    steps = [
        "1. Add public domain movies to the data/movies/ directory",
        "2. Add royalty-free background music to data/music/ subdirectories", 
        "3. Set up YouTube API credentials in config/youtube_credentials.json",
        "4. Run: docker-compose up -d to start the services",
        "5. Visit http://localhost:8000 to access the web interface",
        "6. Use the API to scan for movies: POST /api/v1/discover-clips",
        "7. Monitor job progress: GET /api/v1/jobs",
        "8. Process clips: POST /api/v1/process-clips",
        "9. Upload to YouTube: Check upload queue in the web interface"
    ]
    
    for step in steps:
        print(f"   {step}")
    
    print("\n📖 Documentation:")
    print("   - API docs: http://localhost:8000/docs")
    print("   - System health: http://localhost:8000/health")
    print("   - Job monitoring: http://localhost:8000/api/v1/stats")


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
