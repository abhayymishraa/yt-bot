#!/usr/bin/env python3
"""
Quick start script for autonomous YouTube Shorts service.
This script prepares everything and starts the autonomous service.
"""
import os
import sys
import asyncio
from pathlib import Path

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.core.database import create_tables, SessionLocal
from src.services.autonomous_service import run_autonomous_service


def initialize_system():
    """Initialize the system for autonomous operation."""
    print("🔧 Initializing Autonomous YouTube Bot...")
    
    # Create data directories
    directories = [
        "data/movies",
        "data/clips", 
        "data/temp",
        "data/uploads",
        "data/clips/thumbnails",
        "logs"
    ]
    
    for directory in directories:
        os.makedirs(directory, exist_ok=True)
        
    # Initialize database
    try:
        create_tables()
        print(" Database initialized")
    except Exception as e:
        print(f"ERROR: Database initialization failed: {e}")
        return False
        
    # Test database connection
    try:
        db = SessionLocal()
        db.execute("SELECT 1")
        db.close()
        print(" Database connection tested")
    except Exception as e:
        print(f"ERROR: Database connection failed: {e}")
        return False
        
    return True


def show_instructions():
    """Show usage instructions."""
    print("\n" + "="*60)
    print(" AUTONOMOUS YOUTUBE SHORTS BOT")
    print("="*60)
    print()
    print("📋 QUICK START:")
    print("1. Add movie files (.mp4, .avi, .mkv) to data/movies/")
    print("2. Configure your .env file with API keys")
    print("3. Run: make autonomous-start")
    print()
    print("🎯 WHAT IT DOES:")
    print("• Automatically finds famous scenes in movies")
    print("• Uses AI to analyze viral potential")
    print("• Creates and uploads clips without manual work")
    print("• Tracks processed content to avoid duplicates")
    print()
    print(" MONITORING:")
    print("• make status          - System status")
    print("• make monitor-autonomous - Watch logs")
    print("• make view-scenes     - See analyzed scenes")
    print("• make view-jobs       - Check processing jobs")
    print()
    print("🛑 TO STOP:")
    print("• make autonomous-stop - Stop everything")
    print()
    
    # Check if movies directory has content
    movies_dir = Path("data/movies")
    if movies_dir.exists():
        movie_files = list(movies_dir.glob("*.mp4")) + list(movies_dir.glob("*.avi")) + list(movies_dir.glob("*.mkv"))
        if movie_files:
            print(f" Found {len(movie_files)} movie files ready for processing!")
            for movie in movie_files[:5]:  # Show first 5
                print(f"   • {movie.name}")
            if len(movie_files) > 5:
                print(f"   • ... and {len(movie_files) - 5} more")
        else:
            print("WARNING:  No movie files found in data/movies/")
            print("   Add .mp4, .avi, or .mkv files to get started!")
    
    print("\n" + "="*60)


async def main():
    """Main entry point."""
    print(" Autonomous YouTube Bot Startup")
    print("=" * 40)
    
    # Initialize system
    if not initialize_system():
        print("ERROR: System initialization failed")
        sys.exit(1)
        
    # Check command line arguments
    if len(sys.argv) > 1 and sys.argv[1] == "--start":
        print("\n Starting autonomous service...")
        await run_autonomous_service()
    else:
        show_instructions()
        
        response = input("\n Start autonomous service now? (y/N): ").lower().strip()
        if response in ['y', 'yes']:
            print("\n Starting autonomous service...")
            await run_autonomous_service()
        else:
            print("\n📝 To start later, run: make autonomous-start")


if __name__ == "__main__":
    asyncio.run(main())
