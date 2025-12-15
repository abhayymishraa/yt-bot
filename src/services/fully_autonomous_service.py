"""
Fully Autonomous YouTube Shorts Service
Combines auto-download with auto-processing for complete hands-off operation.
"""
import asyncio
import logging
from typing import Dict, Any

from src.services.autonomous_service import autonomous_service
from src.services.auto_download_service import auto_download_service

logger = logging.getLogger(__name__)


class FullyAutonomousService:
    """
    Master service that coordinates both auto-downloading and auto-processing.
    This is the ultimate hands-off YouTube Shorts creation system.
    """
    
    def __init__(self):
        self.is_running = False
        self.download_service = auto_download_service
        self.processing_service = autonomous_service
        
    async def start(self):
        """Start the fully autonomous service with both download and processing."""
        logger.info("🚀 Starting FULLY AUTONOMOUS YouTube Shorts Service")
        logger.info("=" * 60)
        logger.info("🎬 Auto-downloading movies from legitimate sources")
        logger.info("🤖 Auto-processing scenes with AI analysis")
        logger.info("📤 Auto-uploading clips to YouTube")
        logger.info("🔄 Running 24/7 with ZERO manual intervention")
        logger.info("=" * 60)
        
        self.is_running = True
        
        try:
            # Start both services concurrently
            await asyncio.gather(
                self._run_download_service(),
                self._run_processing_service(),
                return_exceptions=True
            )
        except KeyboardInterrupt:
            logger.info("🛑 Fully autonomous service stopped by user")
        except Exception as e:
            logger.error(f"💥 Fully autonomous service error: {e}")
            raise
        finally:
            self.is_running = False
            
    async def _run_download_service(self):
        """Run the auto-download service."""
        logger.info("📡 Starting auto-download service...")
        
        try:
            await self.download_service.start_auto_download()
        except Exception as e:
            logger.error(f"💥 Auto-download service error: {e}")
            
    async def _run_processing_service(self):
        """Run the autonomous processing service."""
        logger.info("⚙️ Starting autonomous processing service...")
        
        # Small delay to let download service start first
        await asyncio.sleep(10)
        
        try:
            await self.processing_service.start()
        except Exception as e:
            logger.error(f"💥 Autonomous processing service error: {e}")
            
    async def stop(self):
        """Stop the fully autonomous service."""
        logger.info("🛑 Stopping fully autonomous service...")
        self.is_running = False
        
        # Stop both services
        await self.processing_service.stop()
        # Download service will stop on its own when the main loop breaks
        
    async def get_full_status(self) -> Dict[str, Any]:
        """Get comprehensive status of the fully autonomous system."""
        try:
            # Get download stats
            download_stats = await self.download_service.get_download_stats()
            
            # Get processing stats (would need to implement in autonomous_service)
            processing_stats = {
                "is_running": self.processing_service.is_running,
                "processed_movies": len(self.processing_service.processed_movies),
            }
            
            return {
                "system_status": "running" if self.is_running else "stopped",
                "download_service": download_stats,
                "processing_service": processing_stats,
                "total_automation": True,
                "manual_intervention_required": False
            }
            
        except Exception as e:
            logger.error(f"Failed to get status: {e}")
            return {"error": str(e)}


# Global fully autonomous service instance
fully_autonomous_service = FullyAutonomousService()


async def run_fully_autonomous_service():
    """
    Main entry point for the fully autonomous service.
    This is the ULTIMATE hands-off YouTube Shorts creation system.
    """
    logger.info("🌟 FULLY AUTONOMOUS YOUTUBE SHORTS BOT")
    logger.info("🎯 Zero manual work required - everything automated!")
    
    try:
        await fully_autonomous_service.start()
    except KeyboardInterrupt:
        logger.info("🛑 Service stopped by user")
    except Exception as e:
        logger.error(f"💥 Service crashed: {e}")
        raise
    finally:
        await fully_autonomous_service.stop()


if __name__ == "__main__":
    asyncio.run(run_fully_autonomous_service())