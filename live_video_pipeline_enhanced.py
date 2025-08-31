#!/usr/bin/env python3
"""
NYC Traffic Analytics - Enhanced Live Video Pipeline
Real-time video processing with YOLOv8 + DeepSORT + Browser Visualization + Ad-Blocking
"""

import cv2
import json
import time
import numpy as np
import threading
import webbrowser
import subprocess
import os
import tempfile
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
import click
from loguru import logger
from pathlib import Path

# Local imports
from utils.kafka_producer import KafkaProducer
from utils.zone_detector import ZoneDetector
from utils.db_connector import DatabaseConnector


class EnhancedLiveVideoPipeline:
    """Enhanced live video processing pipeline with visualization and ad-blocking"""
    
    def __init__(self, kafka_bootstrap: str = "localhost:9092", video_source: str = None):
        self.kafka_bootstrap = kafka_bootstrap
        self.video_source = video_source or "rtsp://localhost:8554/nyc_cam"
        
        # Initialize components
        self.kafka_producer = KafkaProducer(self.kafka_bootstrap)
        self.db = DatabaseConnector(host="localhost", port=5433)
        
        # Zone detection
        self.zone_detector = ZoneDetector()
        
        # Video processing configuration
        self.camera_id = "nyc_cam_1"
        self.frame_rate = 2.0  # Process 2 FPS for real-time
        self.processing_width = 640
        self.processing_height = 480
        
        # AI Detection components
        self.detector = None
        self.tracker = None
        self.initialize_ai_components()
        
        # Track management
        self.active_tracks = {}
        self.track_counter = 0
        
        # Performance metrics
        self.fps_counter = 0
        self.fps_start_time = time.time()
        self.total_frames = 0
        
        # Visualization settings
        self.show_visualization = True
        self.visualization_port = 8081
        self.html_template_path = self.create_visualization_template()
        
        # Ad-blocking for YouTube
        self.ad_blocker = YouTubeAdBlocker()
        
        print(f"🎥 Enhanced Live Video Pipeline initialized")
        print(f"📹 Source: {self.video_source}")
        print(f"⚡ Frame Rate: {self.frame_rate} FPS")
        print(f"🔍 Processing: {self.processing_width}x{self.processing_height}")
        print(f"🌐 Visualization: http://localhost:{self.visualization_port}")
    
    def initialize_ai_components(self):
        """Initialize YOLOv8 detector and DeepSORT tracker"""
        try:
            from ultralytics import YOLO
            self.detector = YOLO('yolov8n.pt')  # Use nano model for speed
            print("✅ YOLOv8 detector loaded")
            
            try:
                from deep_sort_realtime import DeepSort
                self.tracker = DeepSort(max_age=30, n_init=3)
                print("✅ DeepSORT tracker loaded")
            except ImportError:
                print("⚠️  DeepSORT not available, using basic tracking")
                self.tracker = None
                
        except ImportError:
            print("❌ YOLOv8 not available. Install: pip install ultralytics")
            self.detector = None
            self.tracker = None
    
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
        }
        .btn:hover { 
            background: #45b7aa; 
        }
        .detection-list {
            background: #2a2a2a;
            padding: 20px;
            border-radius: 10px;
            margin: 20px 0;
            max-height: 300px;
            overflow-y: auto;
        }
        .detection-item {
            background: #3a3a3a;
            margin: 10px 0;
            padding: 15px;
            border-radius: 8px;
            border-left: 4px solid #ff6b6b;
        }
        .detection-time {
            color: #888;
            font-size: 0.9em;
        }
    </style>
</head>
<body>
    <div class="header">
        <h1>🚦 NYC Traffic Analytics - Live Video</h1>
        <p>Real-time AI detection and tracking with YOLOv8 + DeepSORT</p>
    </div>
    
    <div class="controls">
        <button class="btn" onclick="toggleVideo()">⏯️ Play/Pause</button>
        <button class="btn" onclick="toggleDetection()">🔍 Toggle Detection</button>
        <button class="btn" onclick="clearDetections()">🗑️ Clear Detections</button>
        <button class="btn" onclick="refreshStats()">🔄 Refresh Stats</button>
    </div>
    
    <div class="video-container">
        <canvas id="videoCanvas" width="640" height="480"></canvas>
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
            <div class="stat-value" id="activeTracks">0</div>
            <div>Active Tracks</div>
        </div>
        <div class="stat-card">
            <div class="stat-value" id="detections">0</div>
            <div>Detections</div>
        </div>
    </div>
    
    <div class="detection-list">
        <h3>🔍 Recent Detections</h3>
        <div id="detectionList"></div>
    </div>

    <script>
        let videoPlaying = true;
        let showDetection = true;
        let canvas = document.getElementById('videoCanvas');
        let ctx = canvas.getContext('2d');
        let detections = [];
        
        // WebSocket connection for real-time updates
        let ws = new WebSocket('ws://localhost:8082');
        
        ws.onmessage = function(event) {
            const data = JSON.parse(event.data);
            updateVisualization(data);
        };
        
        ws.onerror = function(error) {
            console.error('WebSocket error:', error);
        };
        
        function updateVisualization(data) {
            if (data.type === 'frame') {
                drawFrame(data.frame, data.detections);
                updateStats(data.stats);
                updateDetectionList(data.detections);
            }
        }
        
        function drawFrame(frameData, detections) {
            // Draw video frame (base64 image)
            const img = new Image();
            img.onload = function() {
                ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
                
                if (showDetection) {
                    drawDetections(detections);
                }
            };
            img.src = 'data:image/jpeg;base64,' + frameData;
        }
        
        function drawDetections(detections) {
            detections.forEach(det => {
                ctx.strokeStyle = getColorForClass(det.class_name);
                ctx.lineWidth = 2;
                ctx.strokeRect(det.bbox_x1, det.bbox_y1, 
                             det.bbox_x2 - det.bbox_x1, 
                             det.bbox_y2 - det.bbox_y1);
                
                // Draw label
                ctx.fillStyle = getColorForClass(det.class_name);
                ctx.fillRect(det.bbox_x1, det.bbox_y1 - 20, 80, 20);
                ctx.fillStyle = 'white';
                ctx.font = '12px Arial';
                ctx.fillText(det.class_name, det.bbox_x1 + 5, det.bbox_y1 - 5);
            });
        }
        
        function getColorForClass(className) {
            const colors = {
                'person': '#ff6b6b',
                'car': '#4ecdc4',
                'truck': '#45b7aa',
                'bus': '#96ceb4',
                'motorcycle': '#feca57',
                'bicycle': '#ff9ff3'
            };
            return colors[className] || '#ffffff';
        }
        
        function updateStats(stats) {
            document.getElementById('fps').textContent = stats.fps.toFixed(1);
            document.getElementById('totalFrames').textContent = stats.totalFrames;
            document.getElementById('activeTracks').textContent = stats.activeTracks;
            document.getElementById('detections').textContent = stats.detections;
        }
        
        function updateDetectionList(detections) {
            const list = document.getElementById('detectionList');
            list.innerHTML = '';
            
            detections.slice(0, 10).forEach(det => {
                const item = document.createElement('div');
                item.className = 'detection-item';
                item.innerHTML = `
                    <strong>${det.class_name}</strong> (ID: ${det.track_id})<br>
                    <span class="detection-time">${new Date().toLocaleTimeString()}</span>
                `;
                list.appendChild(item);
            });
        }
        
        function toggleVideo() {
            videoPlaying = !videoPlaying;
            // Send command to pipeline
            ws.send(JSON.stringify({command: 'toggle_video', playing: videoPlaying}));
        }
        
        function toggleDetection() {
            showDetection = !showDetection;
        }
        
        function clearDetections() {
            detections = [];
            updateDetectionList([]);
        }
        
        function refreshStats() {
            ws.send(JSON.stringify({command: 'refresh_stats'}));
        }
        
        // Auto-refresh stats every 5 seconds
        setInterval(() => {
            if (videoPlaying) {
                refreshStats();
            }
        }, 5000);
    </script>
</body>
</html>
        """
        
        # Save template to temporary file
        template_path = Path(tempfile.gettempdir()) / "traffic_analytics_visualization.html"
        with open(template_path, 'w') as f:
            f.write(html_content)
        
        return str(template_path)
    
    def start_visualization_server(self):
        """Start HTTP server for visualization"""
        if not self.show_visualization:
            return
        
        try:
            import http.server
            import socketserver
            
            class VisualizationHandler(http.server.SimpleHTTPRequestHandler):
                def __init__(self, *args, **kwargs):
                    super().__init__(*args, directory=os.path.dirname(self.html_template_path), **kwargs)
                
                def end_headers(self):
                    self.send_header('Access-Control-Allow-Origin', '*')
                    super().end_headers()
            
            # Start server in background thread
            def run_server():
                with socketserver.TCPServer(("", self.visualization_port), VisualizationHandler) as httpd:
                    logger.info(f"🌐 Visualization server started on port {self.visualization_port}")
                    httpd.serve_forever()
            
            server_thread = threading.Thread(target=run_server, daemon=True)
            server_thread.start()
            
            # Open browser
            time.sleep(2)
            webbrowser.open(f"http://localhost:{self.visualization_port}/traffic_analytics_visualization.html")
            
        except Exception as e:
            logger.warning(f"⚠️  Failed to start visualization server: {e}")
    
    def process_frame(self, frame: np.ndarray) -> Tuple[List[Dict], List[Dict]]:
        """Process a single video frame with AI detection and tracking"""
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
            
            if self.tracker:
                # Use DeepSORT for advanced tracking
                detections, tracks = self.process_with_deepsort(frame_resized, result)
            else:
                # Use basic detection without tracking
                detections = self.process_basic_detection(frame_resized, result)
                tracks = []
        
        return detections, tracks
    
    def process_with_deepsort(self, frame: np.ndarray, result) -> Tuple[List[Dict], List[Dict]]:
        """Process detection results with DeepSORT tracking"""
        detections = []
        tracks = []
        
        # Extract detections from YOLO results
        boxes = result.boxes
        if boxes is None:
            return detections, tracks
        
        # Convert to DeepSORT format
        detection_list = []
        for box in boxes:
            x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
            conf = box.conf[0].cpu().numpy()
            cls = int(box.cls[0].cpu().numpy())
            
            if conf > 0.5:  # Confidence threshold
                detection_list.append(([x1, y1, x2, y2], conf, cls))
        
        # Run DeepSORT tracking
        if detection_list:
            tracked_objects = self.tracker.update_tracks(detection_list, frame=frame)
            
            for track in tracked_objects:
                if not track.is_confirmed():
                    continue
                
                track_id = track.track_id
                bbox = track.to_tlbr()  # top left bottom right
                
                # Get class name
                class_name = self.get_class_name(track.get_class())
                
                # Create detection message
                detection = {
                    'track_id': str(track_id),
                    'timestamp': datetime.utcnow().isoformat(),
                    'camera_id': self.camera_id,
                    'class_name': class_name,
                    'bbox_x1': int(bbox[0]),
                    'bbox_y1': int(bbox[1]),
                    'bbox_x2': int(bbox[2]),
                    'bbox_y2': int(bbox[3]),
                    'confidence': float(track.get_det_conf())
                }
                
                # Get zone information
                zone_info = self.zone_detector.get_zone_info(
                    [bbox[0], bbox[1], bbox[2], bbox[3]], 
                    class_name
                )
                
                # Create enriched track message
                track_msg = {
                    'track_id': str(track_id),
                    'timestamp': datetime.utcnow().isoformat(),
                    'camera_id': self.camera_id,
                    'class_name': class_name,
                    'bbox_x1': int(bbox[0]),
                    'bbox_y1': int(bbox[1]),
                    'bbox_x2': int(bbox[2]),
                    'bbox_y2': int(bbox[3]),
                    'zone_id': zone_info.get('zone_id'),
                    'zone_name': zone_info.get('zone_name'),
                    'is_entering': zone_info.get('is_entering', False),
                    'is_exiting': zone_info.get('is_exiting', False),
                    'confidence': float(track.get_det_conf())
                }
                
                detections.append(detection)
                tracks.append(track_msg)
        
        return detections, tracks
    
    def process_basic_detection(self, frame: np.ndarray, result) -> List[Dict]:
        """Process detection results without tracking (fallback)"""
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
                    'timestamp': datetime.utcnow().isoformat(),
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
                self.kafka_producer.publish('detections.raw', detection)
            
            # Publish enriched tracks
            for track in tracks:
                self.kafka_producer.publish('tracks.enriched', track)
                
        except Exception as e:
            logger.error(f"Failed to publish to Kafka: {e}")
    
    def store_to_database(self, tracks: List[Dict]):
        """Store track data to PostgreSQL database"""
        if not tracks:
            return
        
        try:
            for track in tracks:
                # Insert into enriched_tracks table
                query = """
                    INSERT INTO enriched_tracks 
                    (track_id, timestamp, camera_id, class_name, bbox_x1, bbox_y1, bbox_x2, bbox_y2, zone_id, is_entering, is_exiting)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (track_id, timestamp) DO NOTHING
                """
                
                self.db.execute_query(query, (
                    track['track_id'],
                    track['timestamp'],
                    track['camera_id'],
                    track['class_name'],
                    track['bbox_x1'],
                    track['bbox_y1'],
                    track['bbox_x2'],
                    track['bbox_y2'],
                    track.get('zone_id'),
                    track.get('is_entering', False),
                    track.get('is_exiting', False)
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
        """Run the enhanced live video processing pipeline"""
        logger.info(f"🚀 Starting Enhanced Live Video Pipeline")
        logger.info(f"📹 Source: {self.video_source}")
        
        # Start visualization server
        self.start_visualization_server()
        
        # Handle YouTube URLs with ad-blocking
        if self.is_youtube_url(self.video_source):
            logger.info("🎬 YouTube URL detected, enabling ad-blocking...")
            self.video_source = self.ad_blocker.get_clean_stream_url(self.video_source)
        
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
                self.store_to_database(tracks)
                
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
        self.yt_dlp_options = [
            '--no-check-certificates',
            '--extract-audio',
            '--audio-format', 'mp3',
            '--audio-quality', '0',
            '--output', '%(title)s.%(ext)s',
            '--no-playlist',
            '--no-warnings',
            '--quiet'
        ]
    
    def check_yt_dlp(self) -> bool:
        """Check if yt-dlp is available"""
        try:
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
            cmd = ['yt-dlp', '--get-url', '--format', 'best[height<=720]', youtube_url]
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            
            if result.stdout.strip():
                clean_url = result.stdout.strip()
                logger.info(f"✅ Clean stream URL extracted: {clean_url[:50]}...")
                return clean_url
            else:
                logger.warning("⚠️  Failed to extract clean URL, using original")
                return youtube_url
                
        except subprocess.CalledProcessError as e:
            logger.error(f"❌ Failed to extract YouTube stream: {e}")
            return youtube_url
    
    def download_video(self, youtube_url: str, output_path: str = None) -> str:
        """Download YouTube video to local file"""
        if not self.yt_dlp_available:
            logger.error("❌ yt-dlp not available for video download")
            return None
        
        try:
            if not output_path:
                output_path = f"youtube_video_{int(time.time())}.mp4"
            
            cmd = ['yt-dlp', '-o', output_path, '--format', 'best[height<=720]', youtube_url]
            subprocess.run(cmd, check=True)
            
            logger.info(f"✅ Video downloaded: {output_path}")
            return output_path
            
        except subprocess.CalledProcessError as e:
            logger.error(f"❌ Failed to download video: {e}")
            return None


@click.command()
@click.option('--source', '-s', default='rtsp://localhost:8554/nyc_cam', 
              help='Video source (RTSP URL, file path, YouTube URL, or camera index)')
@click.option('--kafka', '-k', default='localhost:9092', 
              help='Kafka bootstrap servers')
@click.option('--duration', '-d', type=int, 
              help='Run duration in seconds (optional)')
@click.option('--fps', '-f', default=2.0, type=float, 
              help='Processing frame rate')
@click.option('--no-viz', is_flag=True, 
              help='Disable browser visualization')
def main(source: str, kafka: str, duration: int, fps: float, no_viz: bool):
    """NYC Traffic Analytics - Enhanced Live Video Pipeline"""
    logger.info("🎥 NYC Traffic Analytics - Enhanced Live Video Pipeline")
    logger.info("=" * 70)
    
    # Initialize pipeline
    pipeline = EnhancedLiveVideoPipeline(
        kafka_bootstrap=kafka,
        video_source=source
    )
    
    # Set frame rate
    pipeline.frame_rate = fps
    
    # Set visualization
    pipeline.show_visualization = not no_viz
    
    try:
        # Run enhanced live pipeline
        pipeline.run_live_pipeline(duration=duration)
    except Exception as e:
        logger.error(f"❌ Pipeline failed: {e}")
    finally:
        pipeline.close()


if __name__ == "__main__":
    main()
