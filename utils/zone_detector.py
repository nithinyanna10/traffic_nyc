"""
Zone Detection for Traffic Analytics
Handles zone intersection logic and zone-based analytics
"""

import cv2
import numpy as np
from typing import Dict, List, Tuple, Any
from shapely.geometry import Polygon, Point
import json
from loguru import logger


class ZoneDetector:
    """Detects which traffic zones objects are located in"""
    
    def __init__(self):
        # Define default zones (these would typically come from database)
        self.zones = self._load_default_zones()
        self.zone_colors = {
            'crosswalk_north': (0, 255, 255),    # Yellow
            'sidewalk_east': (255, 0, 255),      # Magenta
            'intersection_center': (255, 255, 0)  # Cyan
        }
        
        # Track object positions for entry/exit detection
        self.object_positions = {}  # track_id -> list of (timestamp, zone_id, position)
    
    def _load_default_zones(self) -> Dict[str, Dict]:
        """Load default zone definitions"""
        return {
            'crosswalk_north': {
                'id': 1,
                'name': 'crosswalk_north',
                'description': 'North crosswalk area',
                'polygon': Polygon([(100, 200), (300, 200), (300, 250), (100, 250)]),
                'color': (0, 255, 255)
            },
            'sidewalk_east': {
                'id': 2,
                'name': 'sidewalk_east',
                'description': 'East sidewalk area',
                'polygon': Polygon([(350, 150), (400, 150), (400, 350), (350, 350)]),
                'color': (255, 0, 255)
            },
            'intersection_center': {
                'id': 3,
                'name': 'intersection_center',
                'description': 'Center intersection area',
                'polygon': Polygon([(200, 150), (300, 150), (300, 250), (200, 250)]),
                'color': (255, 255, 0)
            }
        }
    
    def get_zone_info(self, bbox: np.ndarray, class_name: str) -> Dict[str, Any]:
        """Get zone information for a detected object"""
        
        # Calculate center point of bounding box
        center_x = (bbox[0] + bbox[2]) / 2
        center_y = (bbox[1] + bbox[3]) / 2
        center_point = Point(center_x, center_y)
        
        # Find which zone the object is in
        current_zone = None
        for zone_name, zone_data in self.zones.items():
            if zone_data['polygon'].contains(center_point):
                current_zone = zone_data
                break
        
        if not current_zone:
            return {
                'zone_id': None,
                'zone_name': None,
                'is_entering': False,
                'is_exiting': False
            }
        
        return {
            'zone_id': current_zone['id'],
            'zone_name': current_zone['name'],
            'is_entering': False,  # Will be determined by tracking history
            'is_exiting': False    # Will be determined by tracking history
        }
    
    def update_track_position(self, track_id: str, timestamp: float, 
                            zone_id: int, position: Tuple[float, float]):
        """Update tracking history for entry/exit detection"""
        
        if track_id not in self.object_positions:
            self.object_positions[track_id] = []
        
        self.object_positions[track_id].append({
            'timestamp': timestamp,
            'zone_id': zone_id,
            'position': position
        })
        
        # Keep only last 10 positions to avoid memory bloat
        if len(self.object_positions[track_id]) > 10:
            self.object_positions[track_id] = self.object_positions[track_id][-10:]
    
    def detect_zone_transitions(self, track_id: str) -> Dict[str, bool]:
        """Detect if object is entering or exiting zones"""
        
        if track_id not in self.object_positions:
            return {'is_entering': False, 'is_exiting': False}
        
        positions = self.object_positions[track_id]
        if len(positions) < 2:
            return {'is_entering': False, 'is_exiting': False}
        
        # Get current and previous zone
        current = positions[-1]
        previous = positions[-2]
        
        # Detect zone transitions
        is_entering = (previous['zone_id'] is None and current['zone_id'] is not None)
        is_exiting = (previous['zone_id'] is not None and current['zone_id'] is None)
        
        return {
            'is_entering': is_entering,
            'is_exiting': is_exiting
        }
    
    def draw_zones(self, frame: np.ndarray):
        """Draw zone boundaries on frame"""
        
        for zone_name, zone_data in self.zones.items():
            # Convert polygon coordinates to integer points
            coords = list(zone_data['polygon'].exterior.coords)
            points = np.array([[int(x), int(y)] for x, y in coords], dtype=np.int32)
            
            # Draw zone boundary
            cv2.polylines(frame, [points], True, zone_data['color'], 2)
            
            # Draw zone label
            centroid = zone_data['polygon'].centroid
            label_x, label_y = int(centroid.x), int(centroid.y)
            cv2.putText(frame, zone_data['name'], (label_x, label_y),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, zone_data['color'], 2)
    
    def add_zone(self, name: str, polygon_coords: List[Tuple[float, float]], 
                 description: str = ""):
        """Add a new zone dynamically"""
        
        try:
            polygon = Polygon(polygon_coords)
            zone_id = max([z['id'] for z in self.zones.values()]) + 1
            
            self.zones[name] = {
                'id': zone_id,
                'name': name,
                'description': description,
                'polygon': polygon,
                'color': self._generate_color(zone_id)
            }
            
            logger.info(f"Added new zone: {name} (ID: {zone_id})")
            return True
            
        except Exception as e:
            logger.error(f"Failed to add zone {name}: {e}")
            return False
    
    def remove_zone(self, name: str):
        """Remove a zone"""
        if name in self.zones:
            del self.zones[name]
            logger.info(f"Removed zone: {name}")
            return True
        return False
    
    def _generate_color(self, zone_id: int) -> Tuple[int, int, int]:
        """Generate a unique color for a zone"""
        # Simple color generation based on zone ID
        colors = [
            (0, 255, 255),    # Yellow
            (255, 0, 255),    # Magenta
            (255, 255, 0),    # Cyan
            (0, 255, 0),      # Green
            (255, 0, 0),      # Blue
            (0, 0, 255),      # Red
            (128, 0, 128),    # Purple
            (255, 165, 0),    # Orange
        ]
        return colors[zone_id % len(colors)]
    
    def get_zone_statistics(self) -> Dict[str, Any]:
        """Get statistics about all zones"""
        stats = {}
        for zone_name, zone_data in self.zones.items():
            stats[zone_name] = {
                'id': zone_data['id'],
                'area': zone_data['polygon'].area,
                'description': zone_data['description']
            }
        return stats


# Example usage
if __name__ == "__main__":
    # Test zone detector
    detector = ZoneDetector()
    
    # Test zone intersection
    test_bbox = np.array([150, 220, 200, 270])  # Should be in crosswalk_north
    zone_info = detector.get_zone_info(test_bbox, 'person')
    print(f"Zone info: {zone_info}")
    
    # Test statistics
    stats = detector.get_zone_statistics()
    print(f"Zone statistics: {stats}")
