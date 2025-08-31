#!/usr/bin/env python3
"""
NYC Traffic Analytics Pipeline Demo
Simulates the complete pipeline with sample data
"""

import json
import time
import random
from datetime import datetime, timedelta
from typing import Dict, List, Any
import click
from loguru import logger

# Local imports
from utils.kafka_producer import KafkaProducer
from utils.zone_detector import ZoneDetector
from utils.db_connector import DatabaseConnector


class PipelineDemo:
    """Demo class to simulate the complete traffic analytics pipeline"""
    
    def __init__(self, kafka_bootstrap: str = "localhost:9092", demo_mode: bool = True):
        self.kafka_bootstrap = kafka_bootstrap
        self.demo_mode = demo_mode
        
        # Only initialize Kafka if not in demo mode
        if not self.demo_mode:
            self.kafka_producer = KafkaProducer(kafka_bootstrap)
        else:
            self.kafka_producer = None
            print("🔧 Running in demo mode (Kafka disabled)")
        
        self.zone_detector = ZoneDetector()
        
        # Only initialize database if not in demo mode
        if not self.demo_mode:
            self.db = DatabaseConnector(host="localhost", port=5433)
        else:
            self.db = None
            print("🔧 Running in demo mode (Database disabled)")
        
        # Demo configuration
        self.camera_id = "nyc_cam_1"
        self.demo_duration = 300  # 5 minutes
        self.frame_rate = 1  # 1 FPS for demo
        
        # Sample objects for demo
        self.sample_objects = [
            {"class": "person", "count": 8, "speed": 0.5},
            {"class": "car", "count": 5, "speed": 2.0},
            {"class": "truck", "count": 2, "speed": 1.5},
            {"class": "bus", "count": 1, "speed": 1.8}
        ]
        
        # Track simulation state
        self.active_tracks = {}
        self.track_counter = 0
        
    def generate_demo_tracks(self) -> List[Dict[str, Any]]:
        """Generate realistic demo tracks"""
        
        tracks = []
        current_time = datetime.utcnow()
        
        for obj_type in self.sample_objects:
            for i in range(obj_type["count"]):
                track_id = f"{obj_type['class']}_{self.track_counter}_{i}"
                self.track_counter += 1
                
                # Generate random starting position
                start_x = random.randint(50, 450)
                start_y = random.randint(100, 400)
                
                # Create track with movement
                track = {
                    'track_id': track_id,
                    'class_name': obj_type['class'],
                    'start_x': start_x,
                    'start_y': start_y,
                    'current_x': start_x,
                    'current_y': start_y,
                    'speed': obj_type['speed'],
                    'direction_x': random.choice([-1, 1]),
                    'direction_y': random.choice([-1, 1]),
                    'created_at': current_time,
                    'last_update': current_time
                }
                
                self.active_tracks[track_id] = track
                tracks.append(track)
        
        return tracks
    
    def update_track_positions(self) -> List[Dict[str, Any]]:
        """Update track positions and generate detections"""
        
        current_time = datetime.utcnow()
        detections = []
        
        for track_id, track in list(self.active_tracks.items()):
            # Update position based on speed and direction
            time_diff = (current_time - track['last_update']).total_seconds()
            
            track['current_x'] += track['speed'] * track['direction_x'] * time_diff * 10
            track['current_y'] += track['speed'] * track['direction_y'] * time_diff * 10
            track['last_update'] = current_time
            
            # Bounce off boundaries
            if track['current_x'] <= 50 or track['current_x'] >= 450:
                track['direction_x'] *= -1
            if track['current_y'] <= 100 or track['current_y'] >= 400:
                track['direction_y'] *= -1
            
            # Generate bounding box
            bbox_size = 30 if track['class_name'] == 'person' else 60
            bbox = [
                track['current_x'] - bbox_size/2,
                track['current_y'] - bbox_size/2,
                track['current_x'] + bbox_size/2,
                track['current_y'] + bbox_size/2
            ]
            
            # Get zone information
            zone_info = self.zone_detector.get_zone_info(bbox, track['class_name'])
            
            # Create detection message
            detection = {
                'track_id': track_id,
                'timestamp': current_time.isoformat(),
                'camera_id': self.camera_id,
                'class_name': track['class_name'],
                'bbox_x1': int(bbox[0]),
                'bbox_y1': int(bbox[1]),
                'bbox_x2': int(bbox[2]),
                'bbox_y2': int(bbox[3]),
                'zone_id': zone_info.get('zone_id'),
                'zone_name': zone_info.get('zone_name'),
                'is_entering': zone_info.get('is_entering', False),
                'is_exiting': zone_info.get('is_exiting', False),
                'confidence': 0.85 + random.random() * 0.1
            }
            
            detections.append(detection)
            
            # Remove old tracks
            if (current_time - track['created_at']).total_seconds() > self.demo_duration:
                del self.active_tracks[track_id]
        
        return detections
    
    def publish_to_kafka(self, detections: List[Dict[str, Any]]):
        """Publish detections to Kafka topics"""
        
        if self.demo_mode or not self.kafka_producer:
            print(f"📡 Demo mode: Would publish {len(detections)} detections to Kafka")
            return
        
        for detection in detections:
            # Publish raw detection
            raw_detection = {
                'frame_id': f"demo_frame_{int(time.time())}",
                'timestamp': detection['timestamp'],
                'camera_id': detection['camera_id'],
                'class_name': detection['class_name'],
                'confidence': detection['confidence'],
                'bbox_x1': detection['bbox_x1'],
                'bbox_y1': detection['bbox_y1'],
                'bbox_x2': detection['bbox_x2'],
                'bbox_y2': detection['bbox_y2'],
                'track_id': detection['track_id']
            }
            
            self.kafka_producer.publish('detections.raw', raw_detection)
            
            # Publish enriched track
            enriched_track = {
                'track_id': detection['track_id'],
                'timestamp': detection['timestamp'],
                'camera_id': detection['camera_id'],
                'class_name': detection['class_name'],
                'bbox_x1': detection['bbox_x1'],
                'bbox_y1': detection['bbox_y1'],
                'bbox_x2': detection['bbox_x2'],
                'bbox_y2': detection['bbox_y2'],
                'zone_id': detection['zone_id'],
                'zone_name': detection['zone_name'],
                'is_entering': detection['is_entering'],
                'is_exiting': detection['is_exiting']
            }
            
            self.kafka_producer.publish('tracks.enriched', enriched_track)
    
    def store_to_database(self, detections: List[Dict[str, Any]]):
        """Store detections to PostgreSQL database"""
        
        if self.demo_mode or not self.db:
            print(f"🔧 Demo mode: Would store {len(detections)} detections to database")
            return
        
        for detection in detections:
            # Store raw detection
            raw_data = {
                'timestamp': detection['timestamp'],
                'camera_id': detection['camera_id'],
                'frame_id': f"demo_frame_{int(time.time())}",
                'class_name': detection['class_name'],
                'confidence': detection['confidence'],
                'bbox_x1': detection['bbox_x1'],
                'bbox_y1': detection['bbox_y1'],
                'bbox_x2': detection['bbox_x2'],
                'bbox_y2': detection['bbox_y2']
            }
            
            self.db.insert_raw_detection(raw_data)
            
            # Store enriched track
            track_data = {
                'track_id': detection['track_id'],
                'timestamp': detection['timestamp'],
                'camera_id': detection['camera_id'],
                'class_name': detection['class_name'],
                'bbox_x1': detection['bbox_x1'],
                'bbox_y1': detection['bbox_y1'],
                'bbox_x2': detection['bbox_x2'],
                'bbox_y2': detection['bbox_y2'],
                'zone_id': detection['zone_id'],
                'is_entering': detection['is_entering'],
                'is_exiting': detection['is_exiting']
            }
            
            self.db.insert_enriched_track(track_data)
    
    def run_demo(self):
        """Run the complete demo pipeline"""
        
        logger.info("🚦 Starting NYC Traffic Analytics Pipeline Demo")
        logger.info(f"Demo duration: {self.demo_duration} seconds")
        logger.info(f"Frame rate: {self.frame_rate} FPS")
        
        # Generate initial tracks
        initial_tracks = self.generate_demo_tracks()
        logger.info(f"Generated {len(initial_tracks)} initial tracks")
        
        start_time = time.time()
        frame_count = 0
        
        try:
            while time.time() - start_time < self.demo_duration:
                frame_start = time.time()
                frame_count += 1
                
                # Update track positions and generate detections
                detections = self.update_track_positions()
                
                if detections:
                    # Publish to Kafka
                    self.publish_to_kafka(detections)
                    
                    # Store to database
                    self.store_to_database(detections)
                    
                    # Log progress
                    logger.info(f"Frame {frame_count}: {len(detections)} detections, "
                              f"{len(self.active_tracks)} active tracks")
                    
                    # Show zone distribution
                    zone_counts = {}
                    for det in detections:
                        zone = det.get('zone_name', 'no_zone')
                        zone_counts[zone] = zone_counts.get(zone, 0) + 1
                    
                    logger.info(f"Zone distribution: {zone_counts}")
                
                # Maintain frame rate
                frame_time = time.time() - frame_start
                sleep_time = max(0, 1.0/self.frame_rate - frame_time)
                if sleep_time > 0:
                    time.sleep(sleep_time)
                
                # Add some new tracks periodically
                if frame_count % 30 == 0 and len(self.active_tracks) < 20:
                    new_tracks = self.generate_demo_tracks()
                    logger.info(f"Added {len(new_tracks)} new tracks")
        
        except KeyboardInterrupt:
            logger.info("Demo stopped by user")
        
        finally:
            # Cleanup
            if self.kafka_producer:
                self.kafka_producer.close()
            if self.db:
                self.db.close()
            
            logger.info(f"Demo completed: {frame_count} frames processed")
            logger.info("Check Kafka UI and PostgreSQL for results")


@click.command()
@click.option('--duration', default=300, help='Demo duration in seconds')
@click.option('--fps', default=1.0, type=float, help='Demo frame rate')
@click.option('--kafka', default='localhost:9092', help='Kafka bootstrap servers')
@click.option('--demo-mode', is_flag=True, help='Run in demo mode (no Kafka)')
def main(duration, fps, kafka, demo_mode):
    """NYC Traffic Analytics Pipeline Demo"""
    
    demo = PipelineDemo(kafka_bootstrap=kafka, demo_mode=demo_mode)
    demo.demo_duration = duration
    demo.frame_rate = fps
    
    demo.run_demo()


if __name__ == "__main__":
    main()
