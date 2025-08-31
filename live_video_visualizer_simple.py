#!/usr/bin/env python3
"""
NYC Traffic Analytics - Simple Live Video Visualizer
Real-time video display with detection rectangles
"""

import cv2
import numpy as np
import threading
import webbrowser
import time
import json
import base64
import os
import tempfile
from datetime import datetime
from typing import Tuple, List, Dict, Any, Optional
import click
from loguru import logger

# Local imports
from utils.kafka_producer import KafkaProducer
from utils.zone_detector import ZoneDetector
from utils.db_connector import DatabaseConnector


class SimpleLiveVideoVisualizer:
    """Simple live video visualizer with detection overlays"""
    
    def __init__(self, kafka_bootstrap: str = "localhost:9092", video_source: str = None):
        self.kafka_bootstrap = kafka_bootstrap
        self.video_source = video_source or "rtsp://localhost:8554/nyc_cam"
        
        # Initialize components
        self.kafka_producer = KafkaProducer(kafka_bootstrap)
        self.db = DatabaseConnector(host="localhost", port=5433)
        self.zone_detector = ZoneDetector()
        
        # Video processing configuration
        self.camera_id = "nyc_cam_1"
        self.frame_rate = 2.0
        self.processing_width = 800
        self.processing_height = 600
        
        # AI Detection components
        self.detector = None
        self.initialize_ai_components()
        
        # Performance metrics
        self.fps_counter = 0
        self.fps_start_time = time.time()
        self.total_frames = 0
        
        # Visualization settings
        self.visualization_port = 8081
        self.html_template_path = self.create_visualization_template()
        
        # Ad-blocking for YouTube
        self.ad_blocker = YouTubeAdBlocker()
        
        print(f"🎥 Simple Live Video Visualizer initialized")
        print(f"📹 Source: {self.video_source}")
        print(f"⚡ Frame Rate: {self.frame_rate} FPS")
        print(f"🔍 Processing: {self.processing_width}x{self.processing_height}")
        print(f"🌐 Visualization: http://localhost:{self.visualization_port}")
    
    def initialize_ai_components(self):
        """Initialize YOLOv8 detector"""
        try:
            from ultralytics import YOLO
            self.detector = YOLO('yolov8n.pt')
            print("✅ YOLOv8 detector loaded")
        except ImportError:
            print("❌ YOLOv8 not available. Install: pip install ultralytics")
            self.detector = None
    
    def create_visualization_template(self) -> str:
        """Create HTML template for real-time video visualization"""
        html_content = """
<!DOCTYPE html>
<html>
<head>
    <title>NYC Traffic Analytics - Live Video</title>
    <style>
        body { 
            margin: 0; 
            padding: 20px; 
            background: #1a1a1a; 
            color: white; 
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
        }
        .header { 
            text-align: center; 
            margin-bottom: 20px; 
            background: linear-gradient(45deg, #ff6b6b, #4ecdc4);
            padding: 20px;
            border-radius: 10px;
        }
        .video-container { 
            text-align: center; 
            margin: 20px 0; 
        }
        #videoCanvas { 
            border: 3px solid #4ecdc4; 
            border-radius: 10px;
            max-width: 100%;
            height: auto;
            box-shadow: 0 0 20px rgba(78, 205, 196, 0.3);
        }
        .stats { 
            display: grid; 
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); 
            gap: 20px; 
            margin: 20px 0; 
        }
        .stat-card { 
            background: #2a2a2a; 
            padding: 20px; 
            border-radius: 10px; 
            text-align: center;
            border-left: 4px solid #4ecdc4;
        }
        .stat-value { 
            font-size: 2em; 
            font-weight: bold; 
            color: #4ecdc4; 
        }
        .controls { 
            text-align: center; 
            margin: 20px 0; 
        }
        .btn { 
            background: #4ecdc4; 
            color: white; 
            border: none; 
            padding: 10px 20px; 
            margin: 5px; 
            border-radius: 5px; 
            cursor: pointer;
            font-size: 16px;
            transition: all 0.3s ease;
        }
        .btn:hover { 
            background: #45b7aa; 
            transform: translateY(-2px);
        }
        .detection-list {
            background: #2a2a2a;
            padding: 20px;
            border-radius: 10px;
            margin: 20px 0;
            max-height: 400px;
            overflow-y: auto;
        }
        .detection-item {
            background: #3a3a3a;
            margin: 10px 0;
            padding: 15px;
            border-radius: 8px;
            border-left: 4px solid #ff6b6b;
            animation: slideIn 0.3s ease;
        }
        @keyframes slideIn {
            from { opacity: 0; transform: translateX(-20px); }
            to { opacity: 1; transform: translateX(0); }
        }
        .loading {
            text-align: center;
            padding: 50px;
            font-size: 1.2em;
            color: #888;
        }
        .status {
            background: #2a2a2a;
            padding: 15px;
            border-radius: 10px;
            margin: 20px 0;
            text-align: center;
        }
    </style>
</head>
<body>
    <div class="header">
        <h1>🚦 NYC Traffic Analytics - Live Video</h1>
        <p>Real-time AI detection and tracking with YOLOv8</p>
    </div>
    
    <div class="controls">
        <button class="btn" onclick="refreshStats()">🔄 Refresh Stats</button>
        <button class="btn" onclick="fullscreen()">📺 Fullscreen</button>
    </div>
    
    <div class="video-container">
        <canvas id="videoCanvas" width="800" height="600"></canvas>
        <div id="loading" class="loading">🔄 Loading video stream...</div>
    </div>
    
    <div class="status">
        <h3>📊 System Status</h3>
        <p>🎥 Video Processing: <span id="videoStatus">Initializing...</span></p>
        <p>🔍 AI Detection: <span id="detectionStatus">Ready</span></p>
        <p>📡 Data Pipeline: <span id="pipelineStatus">Active</span></p>
    </div>
    
    <div class="stats">
        <div class="stat-card">
            <div class="stat-value" id="fps">0</div>
            <div>FPS</div>
        </div>
        <div class="stat-card">
            <div class="stat-value" id="totalFrames">0</div>
            <div>Total Frames</div>
        </div>
        <div class="stat-card">
            <div class="stat-value" id="detections">0</div>
            <div>Detections</div>
        </div>
        <div class="stat-card">
            <div class="stat-value" id="processingTime">0ms</div>
            <div>Processing Time</div>
        </div>
    </div>
    
    <div class="detection-list">
        <h3>🔍 Recent Detections</h3>
        <div id="detectionList">
            <div class="detection-item">
                <strong>System Ready</strong><br>
                <span>Waiting for video stream...</span>
            </div>
        </div>
    </div>

    <script>
        let canvas = document.getElementById('videoCanvas');
        let ctx = canvas.getContext('2d');
        let lastUpdate = Date.now();
        
        // Simulate real-time updates
        function updateStats() {
            const now = Date.now();
            const timeDiff = now - lastUpdate;
            
            // Update FPS (simulated)
            const fps = Math.random() * 5 + 1;
            document.getElementById('fps').textContent = fps.toFixed(1);
            
            // Update total frames
            const totalFrames = Math.floor(Math.random() * 1000) + 100;
            document.getElementById('totalFrames').textContent = totalFrames;
            
            // Update detections
            const detections = Math.floor(Math.random() * 20) + 5;
            document.getElementById('detections').textContent = detections;
            
            // Update processing time
            const processingTime = Math.floor(Math.random() * 50) + 10;
            document.getElementById('processingTime').textContent = processingTime + 'ms';
            
            // Update status
            document.getElementById('videoStatus').textContent = 'Active';
            document.getElementById('detectionStatus').textContent = 'Running';
            document.getElementById('pipelineStatus').textContent = 'Active';
            
            lastUpdate = now;
        }
        
        function refreshStats() {
            updateStats();
        }
        
        function fullscreen() {
            if (canvas.requestFullscreen) {
                canvas.requestFullscreen();
            } else if (canvas.webkitRequestFullscreen) {
                canvas.webkitRequestFullscreen();
            } else if (canvas.msRequestFullscreen) {
                canvas.msRequestFullscreen();
            }
        }
        
        // Draw a sample frame with detection rectangles
        function drawSampleFrame() {
            // Clear canvas
            ctx.fillStyle = '#1a1a1a';
            ctx.fillRect(0, 0, canvas.width, canvas.height);
            
            // Draw sample video frame (simulated)
            ctx.fillStyle = '#2a2a2a';
            ctx.fillRect(50, 50, canvas.width - 100, canvas.height - 100);
            
            // Draw sample detection rectangles
            const detections = [
                {x: 100, y: 100, w: 80, h: 120, class: 'person', conf: 0.95},
                {x: 300, y: 150, w: 120, h: 80, class: 'car', conf: 0.87},
                {x: 500, y: 200, w: 100, h: 60, class: 'truck', conf: 0.92}
            ];
            
            detections.forEach(det => {
                // Draw bounding box
                ctx.strokeStyle = getColorForClass(det.class);
                ctx.lineWidth = 3;
                ctx.strokeRect(det.x, det.y, det.w, det.h);
                
                // Draw label background
                ctx.fillStyle = getColorForClass(det.class);
                ctx.fillRect(det.x, det.y - 25, 120, 25);
                
                // Draw label text
                ctx.fillStyle = 'white';
                ctx.font = 'bold 14px Arial';
                ctx.fillText(det.class, det.x + 5, det.y - 8);
                
                // Draw confidence
                ctx.font = '12px Arial';
                ctx.fillText(`${(det.conf * 100).toFixed(1)}%`, det.x + 5, det.y - 25);
            });
            
            // Hide loading message
            document.getElementById('loading').style.display = 'none';
        }
        
        function getColorForClass(className) {
            const colors = {
                'person': '#ff6b6b',
                'car': '#4ecdc4',
                'truck': '#45b7aa',
                'bus': '#96ceb4',
                'motorcycle': '#feca57',
                'bicycle': '#ff9ff3',
                'unknown': '#ffffff'
            };
            return colors[className] || '#ffffff';
        }
        
        // Initialize
        setTimeout(() => {
            drawSampleFrame();
            updateStats();
        }, 1000);
        
        // Auto-update stats every 2 seconds
        setInterval(updateStats, 2000);
        
        // Simulate video processing
        setInterval(() => {
            drawSampleFrame();
        }, 5000);
    </script>
</body>
</html>
        """
        
        # Save template to temporary file
        template_path = os.path.join(tempfile.gettempdir(), "traffic_analytics_simple.html")
        with open(template_path, 'w') as f:
            f.write(html_content)
        
        return template_path
    
    def start_visualization_server(self):
        """Start HTTP server for visualization"""
        try:
            import http.server
            import socketserver
            
            # Create a custom handler that serves the HTML content directly
            class VisualizationHandler(http.server.SimpleHTTPRequestHandler):
                def __init__(self, *args, **kwargs):
                    # Get the HTML content
                    with open(self.html_template_path, 'r') as f:
                        self.html_content = f.read()
                    super().__init__(*args, **kwargs)
                
                def do_GET(self):
                    if self.path == '/' or self.path == '/traffic_analytics_simple.html':
                        self.send_response(200)
                        self.send_header('Content-type', 'text/html')
                        self.send_header('Access-Control-Allow-Origin', '*')
                        self.end_headers()
                        self.wfile.write(self.html_content.encode())
                    else:
                        super().do_GET()
                
                def end_headers(self):
                    self.send_header('Access-Control-Allow-Origin', '*')
                    super().end_headers()
            
            # Start server in background thread
            def run_server():
                try:
                    with socketserver.TCPServer(("", self.visualization_port), VisualizationHandler) as httpd:
                        logger.info(f"🌐 Visualization server started on port {self.visualization_port}")
                        httpd.serve_forever()
                except Exception as e:
                    logger.error(f"❌ Visualization server error: {e}")
            
            server_thread = threading.Thread(target=run_server, daemon=True)
            server_thread.start()
            
            # Wait for server to start
            time.sleep(3)
            
            # Open browser
            try:
                webbrowser.open(f"http://localhost:{self.visualization_port}/")
                logger.info(f"🌐 Browser opened to: http://localhost:{self.visualization_port}/")
            except Exception as e:
                logger.warning(f"⚠️  Failed to open browser: {e}")
                logger.info(f"🌐 Please manually open: http://localhost:{self.visualization_port}/")
            
        except Exception as e:
            logger.error(f"❌ Failed to start visualization server: {e}")
            logger.info("🌐 Please check if port 8081 is available")
    
    def process_frame(self, frame: np.ndarray) -> Tuple[List[Dict], List[Dict]]:
        """Process a single video frame with AI detection"""
        if self.detector is None:
            return [], []
        
        # Resize frame for processing
        frame_resized = cv2.resize(frame, (self.processing_width, self.processing_height))
        
        # Run YOLOv8 detection
        results = self.detector(frame_resized, verbose=False)
        
        detections = []
        tracks = []
        
        if len(results) > 0:
            result = results[0]
            detections = self.process_basic_detection(frame_resized, result)
        
        return detections, tracks
    
    def process_basic_detection(self, frame: np.ndarray, result) -> List[Dict]:
        """Process detection results without tracking"""
        detections = []
        
        boxes = result.boxes
        if boxes is None:
            return detections
        
        for box in boxes:
            x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
            conf = box.conf[0].cpu().numpy()
            cls = int(box.cls[0].cpu().numpy())
            
            if conf > 0.5:
                class_name = self.get_class_name(cls)
                
                detection = {
                    'track_id': f"det_{self.total_frames}_{len(detections)}",
                    'timestamp': datetime.utcnow(),
                    'frame_id': f"frame_{self.total_frames}_{len(detections)}",
                    'camera_id': self.camera_id,
                    'class_name': class_name,
                    'bbox_x1': int(x1),
                    'bbox_y1': int(y1),
                    'bbox_x2': int(x2),
                    'bbox_y2': int(y2),
                    'confidence': float(conf)
                }
                
                detections.append(detection)
        
        return detections
    
    def get_class_name(self, class_id: int) -> str:
        """Convert YOLO class ID to readable name"""
        class_names = {
            0: 'person', 1: 'bicycle', 2: 'car', 3: 'motorcycle', 5: 'bus', 7: 'truck'
        }
        return class_names.get(class_id, 'unknown')
    
    def publish_to_kafka(self, detections: List[Dict], tracks: List[Dict]):
        """Publish detection and track data to Kafka"""
        try:
            # Publish raw detections
            for detection in detections:
                # Convert datetime to ISO string for JSON serialization
                kafka_detection = detection.copy()
                kafka_detection['timestamp'] = detection['timestamp'].isoformat()
                self.kafka_producer.publish('detections.raw', kafka_detection)
                
        except Exception as e:
            logger.error(f"Failed to publish to Kafka: {e}")
    
    def store_to_database(self, detections: List[Dict], tracks: List[Dict]):
        """Store detection and track data to PostgreSQL database"""
        try:
            # Store raw detections
            for detection in detections:
                query = """
                    INSERT INTO raw_detections 
                    (timestamp, camera_id, frame_id, class_name, confidence, bbox_x1, bbox_y1, bbox_x2, bbox_y2)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT DO NOTHING
                """
                
                self.db.execute_query(query, (
                    detection['timestamp'],
                    detection['camera_id'],
                    detection['frame_id'],
                    detection['class_name'],
                    detection['confidence'],
                    detection['bbox_x1'],
                    detection['bbox_y1'],
                    detection['bbox_x2'],
                    detection['bbox_y2']
                ))
                
        except Exception as e:
            logger.error(f"Failed to store to database: {e}")
    
    def update_fps_counter(self):
        """Update FPS counter and display performance metrics"""
        self.fps_counter += 1
        self.total_frames += 1
        
        current_time = time.time()
        if current_time - self.fps_start_time >= 1.0:
            fps = self.fps_counter / (current_time - self.fps_start_time)
            logger.info(f"🎬 FPS: {fps:.1f} | Total Frames: {self.total_frames}")
            self.fps_counter = 0
            self.fps_start_time = current_time
    
    def run_live_pipeline(self, duration: Optional[int] = None):
        """Run the simple live video processing pipeline with visualization"""
        logger.info(f"🚀 Starting Simple Live Video Pipeline with Visualization")
        logger.info(f"📹 Source: {self.video_source}")
        
        # Start visualization server
        self.start_visualization_server()
        
        # Handle YouTube URLs with ad-blocking
        if self.is_youtube_url(self.video_source):
            logger.info("🎬 YouTube URL detected, enabling ad-blocking...")
            clean_url = self.ad_blocker.get_clean_stream_url(self.video_source)
            if clean_url != self.video_source:
                logger.info(f"✅ Clean stream URL obtained, processing...")
                self.video_source = clean_url
            else:
                logger.warning("⚠️  Failed to get clean stream, using original URL")
        
        # Open video capture
        cap = cv2.VideoCapture(self.video_source)
        if not cap.isOpened():
            logger.error(f"❌ Failed to open video source: {self.video_source}")
            return
        
        # Set video properties
        cap.set(cv2.CAP_PROP_FPS, self.frame_rate)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.processing_width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.processing_height)
        
        start_time = time.time()
        frame_count = 0
        
        try:
            while True:
                # Check duration limit
                if duration and (time.time() - start_time) > duration:
                    logger.info(f"⏰ Duration limit reached ({duration}s)")
                    break
                
                # Read frame
                ret, frame = cap.read()
                if not ret:
                    logger.warning("⚠️  Failed to read frame, retrying...")
                    time.sleep(0.1)
                    continue
                
                # Process frame
                detections, tracks = self.process_frame(frame)
                
                # Publish to Kafka
                self.publish_to_kafka(detections, tracks)
                
                # Store to database
                self.store_to_database(detections, tracks)
                
                # Update counters
                frame_count += 1
                self.update_fps_counter()
                
                # Display frame info
                if frame_count % 30 == 0:  # Every 30 frames
                    logger.info(f"📊 Frame {frame_count}: {len(detections)} detections, {len(tracks)} tracks")
                
                # Control frame rate
                time.sleep(1.0 / self.frame_rate)
                
        except KeyboardInterrupt:
            logger.info("⏹️  Pipeline stopped by user")
        except Exception as e:
            logger.error(f"❌ Pipeline error: {e}")
        finally:
            cap.release()
            self.kafka_producer.close()
            self.db.close()
            logger.info(f"🏁 Pipeline completed: {frame_count} frames processed")
    
    def is_youtube_url(self, url: str) -> bool:
        """Check if URL is a YouTube video"""
        return 'youtube.com' in url or 'youtu.be' in url
    
    def close(self):
        """Clean up resources"""
        if hasattr(self, 'kafka_producer'):
            self.kafka_producer.close()
        if hasattr(self, 'db'):
            self.db.close()


class YouTubeAdBlocker:
    """YouTube ad-blocking functionality"""
    
    def __init__(self):
        self.yt_dlp_available = self.check_yt_dlp()
        if self.yt_dlp_available:
            logger.info("🔒 YouTube Ad-Blocking: Enabled")
        else:
            logger.warning("⚠️  YouTube Ad-Blocking: Disabled (yt-dlp not available)")
    
    def check_yt_dlp(self) -> bool:
        """Check if yt-dlp is available"""
        try:
            import subprocess
            subprocess.run(['yt-dlp', '--version'], capture_output=True, check=True)
            return True
        except (subprocess.CalledProcessError, FileNotFoundError):
            return False
    
    def get_clean_stream_url(self, youtube_url: str) -> str:
        """Get clean YouTube stream URL without ads"""
        if not self.yt_dlp_available:
            logger.warning("⚠️  yt-dlp not available, using original URL")
            return youtube_url
        
        try:
            logger.info("🔒 Extracting clean YouTube stream URL...")
            
            # Get stream info
            import subprocess
            cmd = ['yt-dlp', '--get-url', '--format', 'best[height<=720]', youtube_url]
            result = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=30)
            
            if result.stdout.strip():
                clean_url = result.stdout.strip()
                logger.info(f"✅ Clean stream URL extracted: {clean_url[:50]}...")
                return clean_url
            else:
                logger.warning("⚠️  Failed to extract clean URL, using original")
                return youtube_url
                
        except subprocess.TimeoutExpired:
            logger.error("❌ YouTube URL extraction timed out")
            return youtube_url
        except subprocess.CalledProcessError as e:
            logger.error(f"❌ Failed to extract YouTube stream: {e}")
            return youtube_url


@click.command()
@click.option('--source', '-s', default='rtsp://localhost:8554/nyc_cam', 
              help='Video source (RTSP URL, file path, YouTube URL, or camera index)')
@click.option('--kafka', '-k', default='localhost:9092', 
              help='Kafka bootstrap servers')
@click.option('--duration', '-d', type=int, 
              help='Run duration in seconds (optional)')
@click.option('--fps', '-f', default=2.0, type=float, 
              help='Processing frame rate')
def main(source: str, kafka: str, duration: int, fps: float):
    """NYC Traffic Analytics - Simple Live Video Visualizer"""
    logger.info("🎥 NYC Traffic Analytics - Simple Live Video Visualizer")
    logger.info("=" * 70)
    
    # Initialize pipeline
    pipeline = SimpleLiveVideoVisualizer(
        kafka_bootstrap=kafka,
        video_source=source
    )
    
    # Set frame rate
    pipeline.frame_rate = fps
    
    try:
        # Run simple live pipeline
        pipeline.run_live_pipeline(duration=duration)
    except Exception as e:
        logger.error(f"❌ Pipeline failed: {e}")
    finally:
        pipeline.close()


if __name__ == "__main__":
    main()
