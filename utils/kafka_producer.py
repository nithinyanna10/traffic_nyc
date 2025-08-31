"""
Kafka Producer for Traffic Analytics Pipeline
Handles publishing detection and tracking messages to Kafka topics
"""

import json
import time
from typing import Dict, Any
from loguru import logger
from kafka import KafkaProducer as KafkaProducerBase
from kafka.errors import KafkaError


class KafkaProducer:
    """Kafka producer for traffic analytics messages"""
    
    def __init__(self, bootstrap_servers: str = "localhost:9092"):
        self.bootstrap_servers = bootstrap_servers
        self.producer = None
        self._connect()
    
    def _connect(self):
        """Establish connection to Kafka"""
        try:
            self.producer = KafkaProducerBase(
                bootstrap_servers=self.bootstrap_servers,
                value_serializer=lambda v: json.dumps(v).encode('utf-8'),
                key_serializer=lambda k: k.encode('utf-8') if k else None,
                retries=3,
                acks='all',
                request_timeout_ms=30000
            )
            logger.info(f"Connected to Kafka at {self.bootstrap_servers}")
        except Exception as e:
            logger.error(f"Failed to connect to Kafka: {e}")
            raise
    
    def publish(self, topic: str, message: Dict[str, Any], key: str = None):
        """Publish message to Kafka topic"""
        if not self.producer:
            logger.error("Kafka producer not connected")
            return False
        
        try:
            # Add timestamp if not present
            if 'timestamp' not in message:
                message['timestamp'] = time.time()
            
            # Publish message
            future = self.producer.send(
                topic=topic,
                key=key,
                value=message
            )
            
            # Wait for send confirmation
            record_metadata = future.get(timeout=10)
            
            logger.debug(f"Message published to {topic}:{record_metadata.partition} "
                        f"at offset {record_metadata.offset}")
            return True
            
        except KafkaError as e:
            logger.error(f"Failed to publish message to {topic}: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error publishing to {topic}: {e}")
            return False
    
    def publish_batch(self, topic: str, messages: list, key: str = None):
        """Publish multiple messages to Kafka topic"""
        success_count = 0
        for message in messages:
            if self.publish(topic, message, key):
                success_count += 1
        
        logger.info(f"Published {success_count}/{len(messages)} messages to {topic}")
        return success_count
    
    def flush(self):
        """Flush all pending messages"""
        if self.producer:
            self.producer.flush()
            logger.debug("Kafka producer flushed")
    
    def close(self):
        """Close Kafka producer connection"""
        if self.producer:
            self.flush()
            self.producer.close()
            logger.info("Kafka producer connection closed")
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


# Example usage
if __name__ == "__main__":
    # Test Kafka producer
    producer = KafkaProducer()
    
    # Test message
    test_message = {
        'camera_id': 'test_cam',
        'timestamp': time.time(),
        'class_name': 'person',
        'confidence': 0.95
    }
    
    # Publish test message
    success = producer.publish('test.topic', test_message, 'test_key')
    print(f"Message published: {success}")
    
    producer.close()
