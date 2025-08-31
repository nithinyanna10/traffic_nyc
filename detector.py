#!/usr/bin/env python3
"""
Real-time Traffic Detection Pipeline
Combines YOLOv8 object detection with DeepSORT tracking
"""

import cv2
import numpy as np
import json
import time
from datetime import datetime
from typing import List, Dict, Any
import click
from loguru import logger
import argparse

# YOLO and DeepSORT imports
from ultralytics import YOLO
from utils.deepsort_fix import DeepSort

# Local imports
from utils.kafka_producer import KafkaProducer
from utils.zone_detector import ZoneDetector
from utils.db_connector import DatabaseConnector


class TrafficDetector:
    """Main traffic detection and tracking pipeline"""
    
    def __init__(self, 
                 source: str,
                 kafka_bootstrap: str = "localhost:9092",
                 confidence: float = 0.25,
                 classes: List[str] = None,
                 model_size: str = "n",
                 gpu: bool = False,
                 save_video: bool = False):
        
        self.source = source
        self.confidence = confidence
        self.classes = classes or ["person", "car", "truck", "bus"]
        self.model_size = model_size
        self.gpu = gpu
        self.save_video = save_video
        
        # Initialize YOLO model
        logger.info(f"Loading YOLOv8{model_size} model...")
        model_path = f"yolov8{model_size}.pt"
        self.model = YOLO(model_path)
        
        # Set device
        if self.gpu:
            self.model.to('cuda')
            logger.info("Model loaded on GPU")
        else:
            self.model.to('cpu')
            logger.info("Model loaded on CPU")
        
        # Initialize DeepSORT tracker
        logger.info("Initializing DeepSORT tracker...")
        self.tracker = DeepSort(
            max_age=30,
            n_init=3,
            nms_max_overlap=1.0,
            max_cosine_distance=0.2,
            nn_budget=None
        )
        
        # Initialize Kafka producer
        try:
            self.kafka_producer = KafkaProducer(kafka_bootstrap)
            logger.info("Kafka producer initialized")
        except Exception as e:
            logger.warning(f"Kafka producer failed: {e}")
            self.kafka_producer = None
        
        # Initialize zone detector
        self.zone_detector = ZoneDetector()
        
        # Initialize database connector
        try:
            self.db = DatabaseConnector()
            logger.info("Database connector initialized")
        except Exception as e:
            logger.warning(f"Database connector failed: {e}")
            self.db = None
        
        # Tracking state
        self.track_history = {}  # track_id -> list of positions
        self.frame_count = 0
        self.fps_counter = 0
        self.fps_start_time = time.time()
        
        # Video writer for saving
        self.video_writer = None
        
        # Performance metrics
        self.processing_times = []
        self.detection_counts = []
        
    def process_frame(self, frame: np.ndarray) -> np.ndarray:
        """Process a single frame through YOLO + DeepSORT"""
        
        start_time = time.time()
        
        # Run YOLO detection
        results = self.model(frame, conf=self.confidence, classes=self.classes, verbose=False)
        
        # Extract detections
        detections = []
        for result in results:
            boxes = result.boxes
            if boxes is not None:
                for box in boxes:
                    x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                    conf = box.conf[0].cpu().numpy()
                    cls = int(box.cls[0].cpu().numpy())
                    class_name = self.model.names[cls]
                    
                    detections.append(([x1, y1, x2, y2], conf, class_name))
        
        # Update DeepSORT tracker
        tracks = self.tracker.update_tracks(detections, frame=frame)
        
        # Process tracks and publish to Kafka
        self._process_tracks(tracks, frame)
        
        # Draw results on frame
        annotated_frame = self._draw_results(frame, tracks)
        
        # Performance tracking
        processing_time = time.time() - start_time
        self.processing_times.append(processing_time)
        self.detection_counts.append(len(detections))
        
        # Update FPS counter
        self.fps_counter += 1
        if self.fps_counter % 30 == 0:
            current_time = time.time()
            elapsed = current_time - self.fps_start_time
            fps = 30 / elapsed
            logger.info(f"FPS: {fps:.2f}, Processing time: {np.mean(self.processing_times[-30:]):.3f}s")
            self.fps_start_time = current_time
        
        return annotated_frame
    
    def _process_tracks(self, tracks: List, frame: np.ndarray):
        """Process tracking results and publish to Kafka"""
        
        timestamp = datetime.utcnow().isoformat()
        frame_id = f"frame_{self.frame_count}_{int(time.time())}"
        
        # Process each track
        for track in tracks:
            if not track.is_confirmed():
                continue
                
            track_id = track.track_id
            bbox = track.to_tlbr()  # top left bottom right
            class_name = track.get_class()
            
            # Get zone information
            zone_info = self.zone_detector.get_zone_info(bbox, class_name)
            
            # Update track history
            if track_id not in self.track_history:
                self.track_history[track_id] = []
            
            self.track_history[track_id].append({
                'timestamp': timestamp,
                'bbox': bbox.tolist(),
                'zone_id': zone_info.get('zone_id'),
                'zone_name': zone_info.get('zone_name')
            })
            
            # Publish to Kafka if available
            if self.kafka_producer:
                # Publish raw detection
                detection_msg = {
                    'frame_id': frame_id,
                    'timestamp': timestamp,
                    'camera_id': 'nyc_cam_1',
                    'class_name': class_name,
                    'confidence': float(track.get_det_conf()),
                    'bbox_x1': int(bbox[0]),
                    'bbox_y1': int(bbox[1]),
                    'bbox_x2': int(bbox[2]),
                    'bbox_y2': int(bbox[3]),
                    'track_id': track_id
                }
                
                self.kafka_producer.publish('detections.raw', detection_msg)
                
                # Publish enriched track data
                track_msg = {
                    'track_id': track_id,
                    'timestamp': timestamp,
                    'camera_id': 'nyc_cam_1',
                    'class_name': class_name,
                    'bbox_x1': int(bbox[0]),
                    'bbox_y1': int(bbox[1]),
                    'bbox_x2': int(bbox[2]),
                    'bbox_y2': int(bbox[3]),
                    'zone_id': zone_info.get('zone_id'),
                    'zone_name': zone_info.get('zone_name'),
                    'is_entering': zone_info.get('is_entering', False),
                    'is_exiting': zone_info.get('is_exiting', False)
                }
                
                self.kafka_producer.publish('tracks.enriched', track_msg)
            
            # Store to database if available
            if self.db:
                try:
                    # Store raw detection
                    raw_data = {
                        'timestamp': timestamp,
                        'camera_id': 'nyc_cam_1',
                        'frame_id': frame_id,
                        'class_name': class_name,
                        'confidence': float(track.get_det_conf()),
                        'bbox_x1': int(bbox[0]),
                        'bbox_y1': int(bbox[1]),
                        'bbox_x2': int(bbox[2]),
                        'bbox_y2': int(bbox[3])
                    }
                    self.db.insert_raw_detection(raw_data)
                    
                    # Store enriched track
                    track_data = {
                        'track_id': track_id,
                        'timestamp': timestamp,
                        'camera_id': 'nyc_cam_1',
                        'class_name': class_name,
                        'bbox_x1': int(bbox[0]),
                        'bbox_y1': int(bbox[1]),
                        'bbox_x2': int(bbox[2]),
                        'bbox_y2': int(bbox[3]),
                        'zone_id': zone_info.get('zone_id'),
                        'is_entering': zone_info.get('is_entering', False),
                        'is_exiting': zone_info.get('is_exiting', False)
                    }
                    self.db.insert_enriched_track(track_data)
                except Exception as e:
                    logger.warning(f"Database insert failed: {e}")
        
        self.frame_count += 1
    
    def _draw_results(self, frame: np.ndarray, tracks: List) -> np.ndarray:
        """Draw detection and tracking results on frame"""
        
        annotated_frame = frame.copy()
        
        # Draw zones
        self.zone_detector.draw_zones(annotated_frame)
        
        # Draw tracks
        for track in tracks:
            if not track.is_confirmed():
                continue
                
            bbox = track.to_tlbr()
            track_id = track.track_id
            class_name = track.get_class()
            
            # Draw bounding box
            color = (0, 255, 0) if class_name == 'person' else (255, 0, 0)
            cv2.rectangle(annotated_frame, 
                         (int(bbox[0]), int(bbox[1])), 
                         (int(bbox[2]), int(bbox[3])), 
                         color, 2)
            
            # Draw label
            label = f"{class_name} {track_id}"
            cv2.putText(annotated_frame, label, 
                       (int(bbox[0]), int(bbox[1] - 10)),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
        
        # Draw frame info
        cv2.putText(annotated_frame, f"Frame: {self.frame_count}", 
                   (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
        
        # Draw FPS
        if len(self.processing_times) > 0:
            avg_time = np.mean(self.processing_times[-10:])
            fps = 1.0 / avg_time if avg_time > 0 else 0
            cv2.putText(annotated_frame, f"FPS: {fps:.1f}", 
                       (10, 70), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
        
        # Draw detection count
        if len(self.detection_counts) > 0:
            recent_count = self.detection_counts[-1]
            cv2.putText(annotated_frame, f"Detections: {recent_count}", 
                       (10, 110), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
        
        return annotated_frame
    
    def run(self):
        """Main detection loop"""
        
        logger.info(f"Starting detection pipeline on {self.source}")
        
        # Open video source
        if self.source.startswith('rtsp://'):
            cap = cv2.VideoCapture(self.source)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # Reduce latency
        else:
            cap = cv2.VideoCapture(0 if self.source == '0' else self.source)
        
        if not cap.isOpened():
            logger.error(f"Failed to open video source: {self.source}")
            return
        
        # Get video properties
        fps = cap.get(cv2.CAP_PROP_FPS)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        
        logger.info(f"Video: {width}x{height} @ {fps} FPS")
        
        # Initialize video writer if saving
        if self.save_video:
            fourcc = cv2.VideoWriter_fourcc(*'mp4v')
            output_path = f"output_{int(time.time())}.mp4"
            self.video_writer = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
            logger.info(f"Saving video to: {output_path}")
        
        try:
            while True:
                ret, frame = cap.read()
                if not ret:
                    logger.warning("Failed to read frame")
                    break
                
                # Process frame
                processed_frame = self.process_frame(frame)
                
                # Save frame if recording
                if self.video_writer:
                    self.video_writer.write(processed_frame)
                
                # Display result
                cv2.imshow('Traffic Detection', processed_frame)
                
                # Break on 'q' key
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break
                    
        except KeyboardInterrupt:
            logger.info("Detection pipeline stopped by user")
        finally:
            cap.release()
            if self.video_writer:
                self.video_writer.release()
            cv2.destroyAllWindows()
            
            if self.kafka_producer:
                self.kafka_producer.close()
            
            # Print performance summary
            if self.processing_times:
                avg_time = np.mean(self.processing_times)
                avg_fps = 1.0 / avg_time if avg_time > 0 else 0
                logger.info(f"Performance: Avg FPS: {avg_fps:.2f}, Avg processing time: {avg_time:.3f}s")
            
            logger.info("Detection pipeline shutdown complete")


def main():
    """Real-time Traffic Detection Pipeline"""
    
    parser = argparse.ArgumentParser(description='Real-time Traffic Detection Pipeline')
    parser.add_argument('--source', default='rtsp://localhost:8554/nyc_cam', 
                       help='Video source (RTSP URL, file path, or camera index)')
    parser.add_argument('--kafka-bootstrap', default='localhost:9092',
                       help='Kafka bootstrap servers')
    parser.add_argument('--conf', default=0.25, type=float,
                       help='YOLO confidence threshold')
    parser.add_argument('--classes', default='person,car,truck,bus',
                       help='Comma-separated list of classes to detect')
    parser.add_argument('--model-size', default='n', choices=['n', 's', 'm', 'l', 'x'],
                       help='YOLOv8 model size (n=nano, s=small, m=medium, l=large, x=xlarge)')
    parser.add_argument('--gpu', action='store_true',
                       help='Use GPU acceleration if available')
    parser.add_argument('--save-video', action='store_true',
                       help='Save processed video to file')
    
    args = parser.parse_args()
    
    # Parse classes
    class_list = [c.strip() for c in args.classes.split(',')]
    
    # Initialize and run detector
    detector = TrafficDetector(
        source=args.source,
        kafka_bootstrap=args.kafka_bootstrap,
        confidence=args.conf,
        classes=class_list,
        model_size=args.model_size,
        gpu=args.gpu,
        save_video=args.save_video
    )
    
    detector.run()


if __name__ == "__main__":
    main()
