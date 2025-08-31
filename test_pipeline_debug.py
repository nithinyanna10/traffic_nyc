#!/usr/bin/env python3
"""
Debug Test for Enhanced Live Video Pipeline
Tests database storage with forced detections
"""

import time
from datetime import datetime
from loguru import logger

# Local imports
from utils.kafka_producer import KafkaProducer
from utils.db_connector import DatabaseConnector


def test_database_storage():
    """Test database storage with forced detections"""
    logger.info("🧪 Testing Database Storage...")
    
    # Initialize components
    kafka_producer = KafkaProducer("localhost:9092")
    db = DatabaseConnector(host="localhost", port=5433)
    
    try:
        # Create test detections
        test_detections = [
            {
                'timestamp': datetime.utcnow(),
                'camera_id': 'test_cam',
                'frame_id': 'debug_frame_001',
                'class_name': 'person',
                'confidence': 0.95,
                'bbox_x1': 100,
                'bbox_y1': 100,
                'bbox_x2': 200,
                'bbox_y2': 200
            },
            {
                'timestamp': datetime.utcnow(),
                'camera_id': 'test_cam',
                'frame_id': 'debug_frame_002',
                'class_name': 'car',
                'confidence': 0.87,
                'bbox_x1': 300,
                'bbox_y1': 150,
                'bbox_x2': 450,
                'bbox_y2': 250
            }
        ]
        
        # Store in database
        for detection in test_detections:
            query = """
                INSERT INTO raw_detections 
                (timestamp, camera_id, frame_id, class_name, confidence, bbox_x1, bbox_y1, bbox_x2, bbox_y2)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT DO NOTHING
            """
            
            result = db.execute_query(query, (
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
            
            logger.info(f"✅ Stored detection: {detection['class_name']} (confidence: {detection['confidence']:.2f})")
            logger.info(f"   Database result: {result}")
        
        # Publish to Kafka
        for detection in test_detections:
            kafka_producer.publish('detections.raw', detection)
            logger.info(f"📡 Published to Kafka: {detection['class_name']}")
        
        # Verify storage
        count_query = "SELECT COUNT(*) as total FROM raw_detections WHERE frame_id LIKE 'debug_frame_%'"
        result = db.execute_query(count_query)
        logger.info(f"📊 Total debug detections in database: {result[0]['total']}")
        
        # Show recent detections
        recent_query = "SELECT frame_id, class_name, confidence, timestamp FROM raw_detections ORDER BY timestamp DESC LIMIT 5"
        recent = db.execute_query(recent_query)
        logger.info("📋 Recent detections:")
        for row in recent:
            logger.info(f"   {row['frame_id']}: {row['class_name']} ({row['confidence']:.2f}) at {row['timestamp']}")
        
        logger.info("✅ Database storage test completed successfully!")
        
    except Exception as e:
        logger.error(f"❌ Database storage test failed: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        kafka_producer.close()
        db.close()


if __name__ == "__main__":
    test_database_storage()
