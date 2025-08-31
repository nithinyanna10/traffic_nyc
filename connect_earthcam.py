#!/usr/bin/env python3
"""
NYC EarthCam Stream Connector
Connects to NYC EarthCam and converts to RTSP stream
"""

import subprocess
import time
import signal
import sys
from loguru import logger


class EarthCamConnector:
    """Connect to NYC EarthCam and stream via RTSP"""
    
    def __init__(self):
        self.ffmpeg_process = None
        self.rtsp_url = "rtsp://localhost:8554/nyc_cam"
        
        # NYC EarthCam URLs (public streams)
        self.earthcam_urls = [
            "https://www.earthcam.com/usa/newyork/timessquare/?cam=tsrobo1",
            "https://www.earthcam.com/usa/newyork/timessquare/?cam=tsrobo2", 
            "https://www.earthcam.com/usa/newyork/timessquare/?cam=tsrobo3",
            "https://www.earthcam.com/usa/newyork/timessquare/?cam=tsrobo4"
        ]
        
        # Current stream URL
        self.current_url = None
        
    def find_working_stream(self):
        """Find a working EarthCam stream"""
        logger.info("🔍 Searching for working NYC EarthCam streams...")
        
        for url in self.earthcam_urls:
            try:
                logger.info(f"📡 Testing: {url}")
                
                # Test with ffprobe
                result = subprocess.run([
                    'ffprobe', '-v', 'quiet', '-print_format', 'json', 
                    '-show_streams', url
                ], capture_output=True, timeout=10)
                
                if result.returncode == 0:
                    logger.info(f"✅ Working stream found: {url}")
                    self.current_url = url
                    return url
                    
            except subprocess.TimeoutExpired:
                logger.warning(f"⏰ Timeout testing: {url}")
            except Exception as e:
                logger.warning(f"❌ Error testing {url}: {e}")
        
        logger.error("❌ No working EarthCam streams found")
        return None
    
    def start_streaming(self, duration: int = None):
        """Start streaming EarthCam to RTSP"""
        if not self.current_url:
            if not self.find_working_stream():
                return False
        
        logger.info(f"🚀 Starting EarthCam stream to RTSP")
        logger.info(f"📹 Source: {self.current_url}")
        logger.info(f"📡 RTSP: {self.rtsp_url}")
        
        # FFmpeg command to convert HLS to RTSP
        ffmpeg_cmd = [
            'ffmpeg',
            '-i', self.current_url,
            '-c:v', 'libx264',           # H.264 video codec
            '-c:a', 'aac',               # AAC audio codec
            '-preset', 'ultrafast',       # Fast encoding
            '-tune', 'zerolatency',       # Low latency
            '-f', 'rtsp',                # RTSP output format
            '-rtsp_transport', 'tcp',     # TCP transport
            self.rtsp_url
        ]
        
        try:
            logger.info("🎬 Starting FFmpeg stream...")
            self.ffmpeg_process = subprocess.Popen(
                ffmpeg_cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )
            
            # Wait for stream to start
            time.sleep(5)
            
            if self.ffmpeg_process.poll() is None:
                logger.info("✅ EarthCam stream started successfully!")
                logger.info("🎥 You can now run: python3 live_video_pipeline.py")
                return True
            else:
                logger.error("❌ FFmpeg process failed to start")
                return False
                
        except Exception as e:
            logger.error(f"❌ Failed to start streaming: {e}")
            return False
    
    def stop_streaming(self):
        """Stop the streaming process"""
        if self.ffmpeg_process:
            logger.info("⏹️  Stopping EarthCam stream...")
            self.ffmpeg_process.terminate()
            
            try:
                self.ffmpeg_process.wait(timeout=10)
                logger.info("✅ Stream stopped")
            except subprocess.TimeoutExpired:
                logger.warning("⚠️  Force killing FFmpeg process...")
                self.ffmpeg_process.kill()
            
            self.ffmpeg_process = None
    
    def monitor_stream(self, duration: int = None):
        """Monitor the stream and keep it alive"""
        start_time = time.time()
        
        try:
            while True:
                # Check if process is still running
                if self.ffmpeg_process and self.ffmpeg_process.poll() is not None:
                    logger.error("❌ FFmpeg process died, restarting...")
                    if not self.start_streaming():
                        break
                
                # Check duration limit
                if duration and (time.time() - start_time) > duration:
                    logger.info(f"⏰ Duration limit reached ({duration}s)")
                    break
                
                time.sleep(5)  # Check every 5 seconds
                
        except KeyboardInterrupt:
            logger.info("⏹️  Stream stopped by user")
        finally:
            self.stop_streaming()
    
    def get_stream_status(self):
        """Get current stream status"""
        if self.ffmpeg_process and self.ffmpeg_process.poll() is None:
            return "running"
        elif self.ffmpeg_process:
            return "stopped"
        else:
            return "not_started"


def signal_handler(sig, frame):
    """Handle Ctrl+C gracefully"""
    logger.info("⏹️  Received interrupt signal, shutting down...")
    if connector:
        connector.stop_streaming()
    sys.exit(0)


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="NYC EarthCam Stream Connector")
    parser.add_argument('--duration', '-d', type=int, 
                       help='Stream duration in seconds (optional)')
    parser.add_argument('--url', '-u', type=str,
                       help='Custom EarthCam URL')
    parser.add_argument('--status', '-s', action='store_true',
                       help='Check stream status only')
    
    args = parser.parse_args()
    
    # Set up signal handler
    signal.signal(signal.SIGINT, signal_handler)
    
    # Initialize connector
    connector = EarthCamConnector()
    
    if args.url:
        connector.current_url = args.url
    
    if args.status:
        status = connector.get_stream_status()
        print(f"📡 Stream Status: {status}")
        sys.exit(0)
    
    # Start streaming
    if connector.start_streaming():
        connector.monitor_stream(duration=args.duration)
    else:
        logger.error("❌ Failed to start EarthCam stream")
        sys.exit(1)
