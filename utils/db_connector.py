"""
Database Connector for Traffic Analytics
Handles PostgreSQL connections and operations
"""

import psycopg2
import psycopg2.extras
from psycopg2.extras import RealDictCursor
from typing import Dict, List, Any, Optional
from loguru import logger
import json
from datetime import datetime, timedelta


class DatabaseConnector:
    """PostgreSQL connector for traffic analytics"""
    
    def __init__(self, 
                 host: str = "localhost",
                 port: int = 5432,
                 database: str = "traffic_analytics",
                 user: str = "admin",
                 password: str = "password123"):
        
        self.connection_params = {
            'host': host,
            'port': port,
            'database': database,
            'user': user,
            'password': password
        }
        self.conn = None
        self._connect()
    
    def _connect(self):
        """Establish database connection"""
        try:
            self.conn = psycopg2.connect(**self.connection_params)
            self.conn.autocommit = True
            logger.info(f"Connected to PostgreSQL at {self.connection_params['host']}:{self.connection_params['port']}")
        except Exception as e:
            logger.error(f"Failed to connect to PostgreSQL: {e}")
            raise
    
    def _ensure_connection(self):
        """Ensure database connection is active"""
        if not self.conn or self.conn.closed:
            self._connect()
    
    def insert_raw_detection(self, detection_data: Dict[str, Any]) -> bool:
        """Insert raw detection data"""
        self._ensure_connection()
        
        query = """
        INSERT INTO raw_detections 
        (timestamp, camera_id, frame_id, class_name, confidence, 
         bbox_x1, bbox_y1, bbox_x2, bbox_y2)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        
        try:
            with self.conn.cursor() as cursor:
                cursor.execute(query, (
                    detection_data['timestamp'],
                    detection_data['camera_id'],
                    detection_data.get('frame_id'),
                    detection_data['class_name'],
                    detection_data['confidence'],
                    detection_data['bbox_x1'],
                    detection_data['bbox_y1'],
                    detection_data['bbox_x2'],
                    detection_data['bbox_y2']
                ))
            return True
        except Exception as e:
            logger.error(f"Failed to insert raw detection: {e}")
            return False
    
    def insert_enriched_track(self, track_data: Dict[str, Any]) -> bool:
        """Insert enriched track data"""
        self._ensure_connection()
        
        query = """
        INSERT INTO enriched_tracks 
        (track_id, timestamp, camera_id, class_name, 
         bbox_x1, bbox_y1, bbox_x2, bbox_y2, 
         zone_id, is_entering, is_exiting)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        
        try:
            with self.conn.cursor() as cursor:
                cursor.execute(query, (
                    track_data['track_id'],
                    track_data['timestamp'],
                    track_data['camera_id'],
                    track_data['class_name'],
                    track_data['bbox_x1'],
                    track_data['bbox_y1'],
                    track_data['bbox_x2'],
                    track_data['bbox_y2'],
                    track_data.get('zone_id'),
                    track_data.get('is_entering', False),
                    track_data.get('is_exiting', False)
                ))
            return True
        except Exception as e:
            logger.error(f"Failed to insert enriched track: {e}")
            return False
    
    def upsert_zone_metrics(self, metrics_data: Dict[str, Any]) -> bool:
        """Insert or update zone minute metrics"""
        self._ensure_connection()
        
        query = """
        INSERT INTO zone_minute_metrics 
        (minute, camera_id, zone_id, zone_name, unique_persons, 
         unique_cars, entries, exits, avg_dwell_seconds)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (minute, camera_id, zone_id) 
        DO UPDATE SET
            unique_persons = EXCLUDED.unique_persons,
            unique_cars = EXCLUDED.unique_cars,
            entries = EXCLUDED.entries,
            exits = EXCLUDED.exits,
            avg_dwell_seconds = EXCLUDED.avg_dwell_seconds
        """
        
        try:
            with self.conn.cursor() as cursor:
                cursor.execute(query, (
                    metrics_data['minute'],
                    metrics_data['camera_id'],
                    metrics_data['zone_id'],
                    metrics_data['zone_name'],
                    metrics_data.get('unique_persons', 0),
                    metrics_data.get('unique_cars', 0),
                    metrics_data.get('entries', 0),
                    metrics_data.get('exits', 0),
                    metrics_data.get('avg_dwell_seconds')
                ))
            return True
        except Exception as e:
            logger.error(f"Failed to upsert zone metrics: {e}")
            return False
    
    def get_zone_metrics(self, 
                        start_time: datetime,
                        end_time: datetime,
                        zone_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """Get zone metrics for a time range"""
        self._ensure_connection()
        
        query = """
        SELECT minute, camera_id, zone_id, zone_name, 
               unique_persons, unique_cars, entries, exits, avg_dwell_seconds
        FROM zone_minute_metrics
        WHERE minute BETWEEN %s AND %s
        """
        params = [start_time, end_time]
        
        if zone_id:
            query += " AND zone_id = %s"
            params.append(zone_id)
        
        query += " ORDER BY minute DESC"
        
        try:
            with self.conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(query, params)
                results = cursor.fetchall()
                return [dict(row) for row in results]
        except Exception as e:
            logger.error(f"Failed to get zone metrics: {e}")
            return []
    
    def get_recent_detections(self, 
                             minutes: int = 15,
                             class_name: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get recent detections from the last N minutes"""
        self._ensure_connection()
        
        query = """
        SELECT timestamp, camera_id, class_name, confidence,
               bbox_x1, bbox_y1, bbox_x2, bbox_y2
        FROM raw_detections
        WHERE timestamp >= %s
        """
        params = [datetime.utcnow() - timedelta(minutes=minutes)]
        
        if class_name:
            query += " AND class_name = %s"
            params.append(class_name)
        
        query += " ORDER BY timestamp DESC LIMIT 1000"
        
        try:
            with self.conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(query, params)
                results = cursor.fetchall()
                return [dict(row) for row in results]
        except Exception as e:
            logger.error(f"Failed to get recent detections: {e}")
            return []
    
    def get_zone_summary(self) -> Dict[str, Any]:
        """Get summary statistics for all zones"""
        self._ensure_connection()
        
        query = """
        SELECT 
            z.name as zone_name,
            z.description,
            COUNT(DISTINCT et.track_id) as total_tracks,
            COUNT(CASE WHEN et.class_name = 'person' THEN 1 END) as person_count,
            COUNT(CASE WHEN et.class_name IN ('car', 'truck', 'bus') THEN 1 END) as vehicle_count
        FROM zones z
        LEFT JOIN enriched_tracks et ON z.id = et.zone_id 
            AND et.timestamp >= NOW() - INTERVAL '1 hour'
        GROUP BY z.id, z.name, z.description
        ORDER BY z.id
        """
        
        try:
            with self.conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(query)
                results = cursor.fetchall()
                return [dict(row) for row in results]
        except Exception as e:
            logger.error(f"Failed to get zone summary: {e}")
            return []
    
    def execute_query(self, query: str, params: tuple = None) -> List[Dict[str, Any]]:
        """Execute a custom query"""
        self._ensure_connection()
        
        try:
            with self.conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(query, params or ())
                if query.strip().upper().startswith('SELECT'):
                    results = cursor.fetchall()
                    return [dict(row) for row in results]
                else:
                    return [{'affected_rows': cursor.rowcount}]
        except Exception as e:
            logger.error(f"Failed to execute query: {e}")
            return []
    
    def close(self):
        """Close database connection"""
        if self.conn and not self.conn.closed:
            self.conn.close()
            logger.info("PostgreSQL connection closed")
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


# Example usage
if __name__ == "__main__":
    # Test database connector
    db = DatabaseConnector()
    
    # Test zone summary
    summary = db.get_zone_summary()
    print(f"Zone summary: {summary}")
    
    # Test recent detections
    detections = db.get_recent_detections(minutes=60)
    print(f"Recent detections: {len(detections)}")
    
    db.close()
