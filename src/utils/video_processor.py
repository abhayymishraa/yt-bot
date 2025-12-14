"""
FFmpeg wrapper for video processing operations.
"""
import os
import subprocess
import tempfile
from typing import Dict, Optional, Tuple, List
import json
import shutil
from pathlib import Path

from src.core.config import settings


class VideoProcessor:
    """FFmpeg-based video processing utility."""
    
    def __init__(self):
        self.temp_dir = settings.TEMP_DIR
        self.ffmpeg_threads = settings.FFMPEG_THREADS
        
        # Ensure temp directory exists
        os.makedirs(self.temp_dir, exist_ok=True)
        
        # Verify FFmpeg installation
        self._verify_ffmpeg()
    
    def _verify_ffmpeg(self):
        """Verify FFmpeg is installed and accessible."""
        try:
            subprocess.run(['ffmpeg', '-version'], capture_output=True, check=True)
            subprocess.run(['ffprobe', '-version'], capture_output=True, check=True)
        except (subprocess.CalledProcessError, FileNotFoundError):
            raise RuntimeError("FFmpeg not found. Please install FFmpeg.")
    
    def extract_clip(self, 
                    input_path: str, 
                    start_time: float, 
                    duration: float,
                    output_path: Optional[str] = None) -> str:
        """
        Extract a clip from a video file.
        
        Args:
            input_path: Path to input video file
            start_time: Start time in seconds
            duration: Duration in seconds
            output_path: Optional output path, if not provided will generate one
            
        Returns:
            Path to extracted clip
        """
        if not os.path.exists(input_path):
            raise FileNotFoundError(f"Input file not found: {input_path}")
        
        if output_path is None:
            output_path = os.path.join(
                self.temp_dir, 
                f"clip_{int(start_time)}_{int(duration)}_{os.path.basename(input_path)}"
            )
        
        # Ensure output directory exists
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        
        cmd = [
            'ffmpeg',
            '-y',  # Overwrite output file
            '-ss', str(start_time),  # Start time
            '-i', input_path,  # Input file
            '-t', str(duration),  # Duration
            '-c', 'copy',  # Copy streams without re-encoding (fast)
            '-avoid_negative_ts', 'make_zero',  # Handle timing issues
            output_path
        ]
        
        try:
            result = subprocess.run(
                cmd, 
                capture_output=True, 
                text=True, 
                timeout=duration * 2 + 30,  # Timeout based on clip length
                check=True
            )
            
            if not os.path.exists(output_path):
                raise RuntimeError("Output file was not created")
            
            return output_path
            
        except subprocess.TimeoutExpired:
            raise RuntimeError(f"FFmpeg timeout extracting clip from {input_path}")
        except subprocess.CalledProcessError as e:
            raise RuntimeError(f"FFmpeg error: {e.stderr}")
    
    def convert_to_vertical(self, 
                           input_path: str, 
                           output_path: Optional[str] = None,
                           target_width: int = 1080,
                           target_height: int = 1920) -> str:
        """
        Convert video to vertical format (9:16 aspect ratio).
        
        Args:
            input_path: Path to input video
            output_path: Optional output path
            target_width: Target width in pixels
            target_height: Target height in pixels
            
        Returns:
            Path to converted video
        """
        if not os.path.exists(input_path):
            raise FileNotFoundError(f"Input file not found: {input_path}")
        
        if output_path is None:
            name, ext = os.path.splitext(os.path.basename(input_path))
            output_path = os.path.join(self.temp_dir, f"{name}_vertical{ext}")
        
        # Get input video dimensions
        input_info = self.get_video_info(input_path)
        input_width = input_info.get('width', 1920)
        input_height = input_info.get('height', 1080)
        
        # Calculate scaling and cropping
        input_aspect = input_width / input_height
        target_aspect = target_width / target_height
        
        if input_aspect > target_aspect:
            # Input is wider, need to crop width
            scale_height = target_height
            scale_width = int(input_width * target_height / input_height)
            crop_x = (scale_width - target_width) // 2
            crop_y = 0
        else:
            # Input is taller, need to crop height
            scale_width = target_width
            scale_height = int(input_height * target_width / input_width)
            crop_x = 0
            crop_y = (scale_height - target_height) // 2
        
        # Build filter chain
        filter_chain = f"scale={scale_width}:{scale_height},crop={target_width}:{target_height}:{crop_x}:{crop_y}"
        
        cmd = [
            'ffmpeg',
            '-y',  # Overwrite output file
            '-i', input_path,
            '-vf', filter_chain,
            '-c:a', 'aac',  # Re-encode audio
            '-b:a', settings.DEFAULT_AUDIO_BITRATE,
            '-c:v', 'libx264',  # Re-encode video
            '-preset', 'medium',  # Encoding speed vs quality tradeoff
            '-crf', '23',  # Quality setting (lower is better quality)
            '-threads', str(self.ffmpeg_threads),
            output_path
        ]
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300,  # 5 minute timeout
                check=True
            )
            
            return output_path
            
        except subprocess.TimeoutExpired:
            raise RuntimeError(f"FFmpeg timeout converting {input_path}")
        except subprocess.CalledProcessError as e:
            raise RuntimeError(f"FFmpeg error: {e.stderr}")
    
    def add_background_audio(self, 
                            video_path: str, 
                            audio_path: str,
                            output_path: Optional[str] = None,
                            video_volume: float = 0.8,
                            audio_volume: float = 0.3) -> str:
        """
        Add background audio to a video.
        
        Args:
            video_path: Path to input video
            audio_path: Path to background audio
            output_path: Optional output path
            video_volume: Original video volume (0.0-1.0)
            audio_volume: Background audio volume (0.0-1.0)
            
        Returns:
            Path to output video with background audio
        """
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"Video file not found: {video_path}")
        if not os.path.exists(audio_path):
            raise FileNotFoundError(f"Audio file not found: {audio_path}")
        
        if output_path is None:
            name, ext = os.path.splitext(os.path.basename(video_path))
            output_path = os.path.join(self.temp_dir, f"{name}_with_audio{ext}")
        
        # Get video duration
        video_info = self.get_video_info(video_path)
        video_duration = video_info.get('duration', 0)
        
        cmd = [
            'ffmpeg',
            '-y',  # Overwrite output file
            '-i', video_path,  # Video input
            '-i', audio_path,   # Audio input
            '-filter_complex', 
            f'[0:a]volume={video_volume}[a0];'
            f'[1:a]volume={audio_volume},aloop=loop=-1:size=2e+09,atrim=duration={video_duration}[a1];'
            f'[a0][a1]amix=inputs=2[aout]',
            '-map', '0:v',  # Use video from first input
            '-map', '[aout]',  # Use mixed audio
            '-c:v', 'copy',  # Copy video stream
            '-c:a', 'aac',   # Encode audio
            '-shortest',  # Stop when shortest input ends
            output_path
        ]
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300,
                check=True
            )
            
            return output_path
            
        except subprocess.TimeoutExpired:
            raise RuntimeError(f"FFmpeg timeout adding audio to {video_path}")
        except subprocess.CalledProcessError as e:
            raise RuntimeError(f"FFmpeg error: {e.stderr}")
    
    def add_subtitles(self, 
                     video_path: str, 
                     subtitle_path: str,
                     output_path: Optional[str] = None,
                     font_size: int = 24,
                     font_color: str = 'white',
                     outline_color: str = 'black',
                     position: str = 'bottom') -> str:
        """
        Burn subtitles into video.
        
        Args:
            video_path: Path to input video
            subtitle_path: Path to subtitle file (.srt)
            output_path: Optional output path
            font_size: Subtitle font size
            font_color: Subtitle color
            outline_color: Subtitle outline color
            position: Subtitle position ('top', 'center', 'bottom')
            
        Returns:
            Path to video with burned subtitles
        """
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"Video file not found: {video_path}")
        if not os.path.exists(subtitle_path):
            raise FileNotFoundError(f"Subtitle file not found: {subtitle_path}")
        
        if output_path is None:
            name, ext = os.path.splitext(os.path.basename(video_path))
            output_path = os.path.join(self.temp_dir, f"{name}_subtitled{ext}")
        
        # Escape subtitle path for FFmpeg
        escaped_subtitle_path = subtitle_path.replace('\\', '\\\\').replace(':', '\\:')
        
        # Set subtitle position
        position_map = {
            'top': '(h-text_h)/8',
            'center': '(h-text_h)/2',
            'bottom': '(h-text_h)*7/8'
        }
        y_position = position_map.get(position, position_map['bottom'])
        
        # Build subtitle filter
        subtitle_filter = (
            f"subtitles='{escaped_subtitle_path}'"
            f":force_style='FontSize={font_size},"
            f"PrimaryColour=&H{self._color_to_hex(font_color)},"
            f"OutlineColour=&H{self._color_to_hex(outline_color)},"
            f"Outline=2,Alignment=2'"
        )
        
        cmd = [
            'ffmpeg',
            '-y',  # Overwrite output file
            '-i', video_path,
            '-vf', subtitle_filter,
            '-c:a', 'copy',  # Copy audio stream
            '-c:v', 'libx264',
            '-threads', str(self.ffmpeg_threads),
            output_path
        ]
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300,
                check=True
            )
            
            return output_path
            
        except subprocess.TimeoutExpired:
            raise RuntimeError(f"FFmpeg timeout adding subtitles to {video_path}")
        except subprocess.CalledProcessError as e:
            raise RuntimeError(f"FFmpeg error: {e.stderr}")
    
    def get_video_info(self, video_path: str) -> Dict:
        """
        Get video information using ffprobe.
        
        Args:
            video_path: Path to video file
            
        Returns:
            Dictionary with video information
        """
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"Video file not found: {video_path}")
        
        cmd = [
            'ffprobe',
            '-v', 'quiet',
            '-print_format', 'json',
            '-show_format',
            '-show_streams',
            video_path
        ]
        
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            data = json.loads(result.stdout)
            
            # Extract video stream info
            video_stream = None
            audio_stream = None
            
            for stream in data.get('streams', []):
                if stream.get('codec_type') == 'video' and not video_stream:
                    video_stream = stream
                elif stream.get('codec_type') == 'audio' and not audio_stream:
                    audio_stream = stream
            
            info = {
                'duration': float(data.get('format', {}).get('duration', 0)),
                'size': int(data.get('format', {}).get('size', 0)),
                'bitrate': int(data.get('format', {}).get('bit_rate', 0)),
            }
            
            if video_stream:
                info.update({
                    'width': int(video_stream.get('width', 0)),
                    'height': int(video_stream.get('height', 0)),
                    'fps': eval(video_stream.get('r_frame_rate', '0/1')) if '/' in str(video_stream.get('r_frame_rate', '')) else 0,
                    'video_codec': video_stream.get('codec_name'),
                    'pixel_format': video_stream.get('pix_fmt')
                })
            
            if audio_stream:
                info.update({
                    'audio_codec': audio_stream.get('codec_name'),
                    'sample_rate': int(audio_stream.get('sample_rate', 0)),
                    'channels': int(audio_stream.get('channels', 0))
                })
            
            return info
            
        except subprocess.CalledProcessError as e:
            raise RuntimeError(f"FFprobe error: {e.stderr}")
        except json.JSONDecodeError:
            raise RuntimeError("Failed to parse ffprobe output")
    
    def create_thumbnail(self, 
                        video_path: str, 
                        timestamp: float,
                        output_path: Optional[str] = None,
                        width: int = 720,
                        height: int = 1280) -> str:
        """
        Create a thumbnail from video at specified timestamp.
        
        Args:
            video_path: Path to video file
            timestamp: Time in seconds for thumbnail
            output_path: Optional output path for thumbnail
            width: Thumbnail width
            height: Thumbnail height
            
        Returns:
            Path to created thumbnail
        """
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"Video file not found: {video_path}")
        
        if output_path is None:
            name = os.path.splitext(os.path.basename(video_path))[0]
            output_path = os.path.join(self.temp_dir, f"{name}_thumb_{int(timestamp)}.jpg")
        
        cmd = [
            'ffmpeg',
            '-y',  # Overwrite output file
            '-ss', str(timestamp),
            '-i', video_path,
            '-vframes', '1',  # Extract one frame
            '-vf', f'scale={width}:{height}:force_original_aspect_ratio=decrease,'
                   f'pad={width}:{height}:(ow-iw)/2:(oh-ih)/2',
            '-q:v', '2',  # High quality
            output_path
        ]
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30,
                check=True
            )
            
            return output_path
            
        except subprocess.TimeoutExpired:
            raise RuntimeError(f"FFmpeg timeout creating thumbnail for {video_path}")
        except subprocess.CalledProcessError as e:
            raise RuntimeError(f"FFmpeg error: {e.stderr}")
    
    def compress_video(self, 
                      input_path: str, 
                      output_path: Optional[str] = None,
                      target_size_mb: Optional[float] = None,
                      quality: str = "medium") -> str:
        """
        Compress video for optimal upload size and quality.
        
        Args:
            input_path: Path to input video
            output_path: Optional output path
            target_size_mb: Target file size in MB
            quality: Compression quality ('low', 'medium', 'high')
            
        Returns:
            Path to compressed video
        """
        if not os.path.exists(input_path):
            raise FileNotFoundError(f"Input file not found: {input_path}")
        
        if output_path is None:
            name, ext = os.path.splitext(os.path.basename(input_path))
            output_path = os.path.join(self.temp_dir, f"{name}_compressed{ext}")
        
        # Quality settings
        quality_settings = {
            'low': {'crf': '28', 'preset': 'fast'},
            'medium': {'crf': '23', 'preset': 'medium'},
            'high': {'crf': '18', 'preset': 'slow'}
        }
        
        settings_dict = quality_settings.get(quality, quality_settings['medium'])
        
        cmd = [
            'ffmpeg',
            '-y',  # Overwrite output file
            '-i', input_path,
            '-c:v', 'libx264',
            '-crf', settings_dict['crf'],
            '-preset', settings_dict['preset'],
            '-c:a', 'aac',
            '-b:a', '128k',
            '-movflags', '+faststart',  # Optimize for streaming
            '-threads', str(self.ffmpeg_threads),
            output_path
        ]
        
        # If target size is specified, use two-pass encoding
        if target_size_mb:
            video_info = self.get_video_info(input_path)
            duration = video_info.get('duration', 0)
            if duration > 0:
                target_bitrate = int((target_size_mb * 8 * 1024) / duration)  # kbps
                cmd = [
                    'ffmpeg',
                    '-y',
                    '-i', input_path,
                    '-c:v', 'libx264',
                    '-b:v', f'{target_bitrate}k',
                    '-pass', '1',
                    '-c:a', 'aac',
                    '-b:a', '128k',
                    '-f', 'null',
                    '/dev/null',
                    '&&',
                    'ffmpeg',
                    '-y',
                    '-i', input_path,
                    '-c:v', 'libx264',
                    '-b:v', f'{target_bitrate}k',
                    '-pass', '2',
                    '-c:a', 'aac',
                    '-b:a', '128k',
                    '-movflags', '+faststart',
                    output_path
                ]
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=600,  # 10 minute timeout
                check=True
            )
            
            return output_path
            
        except subprocess.TimeoutExpired:
            raise RuntimeError(f"FFmpeg timeout compressing {input_path}")
        except subprocess.CalledProcessError as e:
            raise RuntimeError(f"FFmpeg error: {e.stderr}")
    
    def _color_to_hex(self, color: str) -> str:
        """Convert color name to hex for FFmpeg subtitle styling."""
        colors = {
            'white': 'FFFFFF',
            'black': '000000',
            'red': 'FF0000',
            'green': '00FF00',
            'blue': '0000FF',
            'yellow': 'FFFF00'
        }
        return colors.get(color.lower(), 'FFFFFF')
    
    def cleanup_temp_files(self, max_age_hours: int = 24):
        """
        Clean up temporary files older than specified age.
        
        Args:
            max_age_hours: Maximum age of files to keep in hours
        """
        import time
        
        current_time = time.time()
        max_age_seconds = max_age_hours * 3600
        
        for filename in os.listdir(self.temp_dir):
            file_path = os.path.join(self.temp_dir, filename)
            
            if os.path.isfile(file_path):
                file_age = current_time - os.path.getmtime(file_path)
                
                if file_age > max_age_seconds:
                    try:
                        os.remove(file_path)
                        print(f"Deleted old temp file: {filename}")
                    except Exception as e:
                        print(f"Error deleting {filename}: {e}")


# Convenience function for testing
def test_video_processor():
    """Test the video processor with a sample operation."""
    processor = VideoProcessor()
    
    print("Video processor initialized successfully!")
    print(f"Temp directory: {processor.temp_dir}")
    print(f"FFmpeg threads: {processor.ffmpeg_threads}")
    
    # Test FFmpeg availability
    try:
        result = subprocess.run(['ffmpeg', '-version'], capture_output=True, text=True)
        version_line = result.stdout.split('\n')[0]
        print(f"FFmpeg version: {version_line}")
        
        result = subprocess.run(['ffprobe', '-version'], capture_output=True, text=True)
        version_line = result.stdout.split('\n')[0]
        print(f"FFprobe version: {version_line}")
        
        return True
        
    except Exception as e:
        print(f"Error testing video processor: {e}")
        return False


if __name__ == "__main__":
    test_video_processor()
