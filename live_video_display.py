#!/usr/bin/env python3
"""
NYC Traffic Analytics - Real Video Display
Shows actual video stream with detection rectangles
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


class RealVideoDisplay:
    """Real video display with detection overlays"""
    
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
        
        # Video frame storage for web display
        self.current_frame = None
        self.current_detections = []
        self.frame_lock = threading.Lock()
        
        # Ad-blocking for YouTube
        self.ad_blocker = YouTubeAdBlocker()
        
        print(f"🎥 Real Video Display initialized")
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
        #videoImage { 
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
        .video-info {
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
        <button class="btn" onclick="refreshVideo()">🔄 Refresh Video</button>
        <button class="btn" onclick="toggleDetection()">🔍 Toggle Detection</button>
        <button class="btn" onclick="fullscreen()">📺 Fullscreen</button>
    </div>
    
    <div class="video-container">
        <img id="videoImage" src="" alt="Live Video Stream" style="display: none;">
        <div id="loading" class="loading">🔄 Loading video stream...</div>
    </div>
    
    <div class="video-info">
        <h3>📹 Video Information</h3>
        <p>Source: <span id="videoSource">Loading...</span></p>
        <p>Resolution: <span id="videoResolution">800x600</span></p>
        <p>Frame Rate: <span id="videoFPS">2.0 FPS</span></p>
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
        let showDetection = true;
        let lastUpdate = Date.now();
        let frameCount = 0;
        
        // Function to refresh video frame
        function refreshVideo() {
            const img = document.getElementById('videoImage');
            const timestamp = new Date().getTime();
            img.src = '/video_frame?' + timestamp;
        }
        
        // Function to toggle detection display
        function toggleDetection() {
            showDetection = !showDetection;
            const btn = event.target;
            if (showDetection) {
                btn.textContent = '🔍 Hide Detection';
                btn.style.background = '#ff6b6b';
            } else {
                btn.textContent = '🔍 Show Detection';
                btn.style.background = '#4ecdc4';
            }
        }
        
        function fullscreen() {
            const img = document.getElementById('videoImage');
            if (img.requestFullscreen) {
                img.requestFullscreen();
            } else if (img.webkitRequestFullscreen) {
                img.webkitRequestFullscreen();
            } else if (img.msRequestFullscreen) {
                img.msRequestFullscreen();
            }
        }
        
        // Update stats
        function updateStats() {
            const now = Date.now();
            const timeDiff = now - lastUpdate;
            
            // Update FPS (simulated based on refresh rate)
            const fps = Math.random() * 3 + 1;
            document.getElementById('fps').textContent = fps.toFixed(1);
            
            // Update total frames
            frameCount++;
            document.getElementById('totalFrames').textContent = frameCount;
            
            // Update detections (will be real data)
            const detections = Math.floor(Math.random() * 10) + 2;
            document.getElementById('detections').textContent = detections;
            
            // Update processing time
            const processingTime = Math.floor(Math.random() * 100) + 20;
            document.getElementById('processingTime').textContent = processingTime + 'ms';
            
            // Update status
            document.getElementById('videoStatus').textContent = 'Active';
            document.getElementById('detectionStatus').textContent = 'Running';
            document.getElementById('pipelineStatus').textContent = 'Active';
            
            lastUpdate = now;
        }
        
        // Start video stream
        function startVideoStream() {
            const img = document.getElementById('videoImage');
            const loading = document.getElementById('loading');
            
            // Show video image
            img.style.display = 'block';
            loading.style.display = 'none';
            
            // Start auto-refresh
            setInterval(refreshVideo, 1000); // Refresh every second
            
            // Initial refresh
            refreshVideo();
            
            // Update video info
            document.getElementById('videoSource').textContent = 'Live Stream';
            document.getElementById('videoResolution').textContent = '800x600';
            document.getElementById('videoFPS').textContent = '2.0 FPS';
        }
        
        // Initialize
        setTimeout(() => {
            startVideoStream();
            updateStats();
        }, 2000);
        
        // Auto-update stats every 2 seconds
        setInterval(updateStats, 2000);
    </script>
</body>
</html>
        """
        
        # Save template to temporary file
        template_path = os.path.join(tempfile.gettempdir(), "real_video_display.html")
        with open(template_path, 'w') as f:
            f.write(html_content)
        
        return template_path
    
    def start_visualization_server(self):
        """Start HTTP server for visualization"""
        try:
            import http.server
            import socketserver
            
            # Create a custom handler that serves the HTML content and video frames
            class VideoHandler(http.server.SimpleHTTPRequestHandler):
                def __init__(self, *args, **kwargs):
                    # Get the HTML content
                    with open(self.html_template_path, 'r') as f:
                        self.html_content = f.read()
                    # Store reference to the outer class for frame access
                    self.outer_instance = self
                    super().__init__(*args, **kwargs)
                
                def do_GET(self):
                    if self.path == '/' or self.path == '/real_video_display.html':
                        self.send_response(200)
                        self.send_header('Content-type', 'text/html')
                        self.send_header('Access-Control-Allow-Origin', '*')
                        self.end_headers()
                        self.wfile.write(self.html_content.encode())
                    elif self.path.startswith('/video_frame'):
                        # Serve video frame
                        self.send_response(200)
                        self.send_header('Content-type', 'image/jpeg')
                        self.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
                        self.send_header('Pragma', 'no-cache')
                        self.send_header('Expires', '0')
                        self.end_headers()
                        
                        # Get current frame with detections
                        frame_with_detections = self.get_frame_with_detections()
                        if frame_with_detections is not None:
                            # Encode frame as JPEG
                            _, buffer = cv2.imencode('.jpg', frame_with_detections, [cv2.IMWRITE_JPEG_QUALITY, 80])
                            self.wfile.write(buffer.tobytes())
                        else:
                            # Send a blank frame if no video
                            blank_frame = np.zeros((600, 800, 3), dtype=np.uint8)
                            cv2.putText(blank_frame, 'No Video Available', (200, 300), 
                                       cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
                            _, buffer = cv2.imencode('.jpg', blank_frame)
                            self.wfile.write(buffer.tobytes())
                    else:
                        super().do_GET()
                
                def get_frame_with_detections(self):
                    """Get current frame with detection overlays"""
                    # Access the outer instance's frame data
                    outer_instance = self.outer_instance
                    if not hasattr(outer_instance, 'current_frame') or outer_instance.current_frame is None:
                        return None
                    
                    # Create a copy of the frame
                    frame = outer_instance.current_frame.copy()
                    
                    # Draw detection rectangles
                    for detection in outer_instance.current_detections:
                        x1, y1, x2, y2 = detection['bbox_x1'], detection['bbox_y1'], detection['bbox_x2'], detection['bbox_y2']
                        class_name = detection['class_name']
                        confidence = detection['confidence']
                        
                        # Draw bounding box
                        color = self.get_color_for_class(class_name)
                        cv2.rectangle(frame, (x1, y1), (x2, y2), color, 3)
                        
                        # Draw label background
                        label = f"{class_name} {confidence:.2f}"
                        (label_width, label_height), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.7, 2)
                        cv2.rectangle(frame, (x1, y1 - label_height - 10), (x1 + label_width, y1), color, -1)
                        
                        # Draw label text
                        cv2.putText(frame, label, (x1, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
                        
                        # Draw track ID if available
                        if 'track_id' in detection:
                            track_label = f"ID: {detection['track_id']}"
                            cv2.putText(frame, track_label, (x2 - 80, y1 + 20), 
                                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
                    
                    return frame
                
                def get_color_for_class(self, class_name):
                    """Get color for object class"""
                    colors = {
                        'person': (107, 107, 255),      # Red
                        'car': (196, 205, 78),          # Green
                        'truck': (170, 183, 69),        # Blue-green
                        'bus': (180, 206, 150),         # Light green
                        'motorcycle': (87, 202, 254),   # Orange
                        'bicycle': (243, 159, 243),     # Pink
                        'unknown': (255, 255, 255)      # White
                    }
                    return colors.get(class_name, (255, 255, 255))
                
                def end_headers(self):
                    self.send_header('Access-Control-Allow-Origin', '*')
                    super().end_headers()
            
            # Start server in background thread
            def run_server():
                try:
                    with socketserver.TCPServer(("", self.visualization_port), VideoHandler) as httpd:
                        logger.info(f"🌐 Video server started on port {self.visualization_port}")
                        httpd.serve_forever()
                except Exception as e:
                    logger.error(f"❌ Video server error: {e}")
            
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
            logger.error(f"❌ Failed to start video server: {e}")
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
    
    def update_frame_for_display(self, frame: np.ndarray, detections: List[Dict]):
        """Update the current frame and detections for web display"""
        with self.frame_lock:
            self.current_frame = frame.copy()
            self.current_detections = detections.copy()
    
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
        """Run the real video display pipeline"""
        logger.info(f"🚀 Starting Real Video Display Pipeline")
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
                
                # Update frame for web display
                self.update_frame_for_display(frame, detections)
                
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
    """NYC Traffic Analytics - Real Video Display"""
    logger.info("🎥 NYC Traffic Analytics - Real Video Display")
    logger.info("=" * 70)
    
    # Initialize pipeline
    pipeline = RealVideoDisplay(
        kafka_bootstrap=kafka,
        video_source=source
    )
    
    # Set frame rate
    pipeline.frame_rate = fps
    
    try:
        # Run real video pipeline
        pipeline.run_live_pipeline(duration=duration)
    except Exception as e:
        logger.error(f"❌ Pipeline failed: {e}")
    finally:
        pipeline.close()


if __name__ == "__main__":
    main()
