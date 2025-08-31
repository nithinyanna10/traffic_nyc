"""
DeepSORT Compatibility Fix
Handles import issues and provides fallback tracking
"""

import numpy as np
from typing import List, Tuple, Any


class SimpleTrack:
    """Simple track object for fallback tracking"""
    
    def __init__(self, track_id: str, bbox: List[float], class_name: str, confidence: float):
        self.track_id = track_id
        self.bbox = np.array(bbox)
        self.class_name = class_name
        self.confidence = confidence
        self.age = 0
        self.hits = 1
    
    def is_confirmed(self) -> bool:
        """Check if track is confirmed"""
        return self.hits >= 3
    
    def to_tlbr(self) -> np.ndarray:
        """Get bounding box as top-left, bottom-right format"""
        return self.bbox
    
    def get_class(self) -> str:
        """Get object class name"""
        return self.class_name
    
    def get_det_conf(self) -> float:
        """Get detection confidence"""
        return self.confidence


class SimpleTracker:
    """Simple object tracker as DeepSORT fallback"""
    
    def __init__(self, max_age: int = 30, n_init: int = 3, **kwargs):
        self.max_age = max_age
        self.n_init = n_init
        self.tracks = {}
        self.track_id_counter = 0
        self.frame_count = 0
    
    def update_tracks(self, detections: List[Tuple], frame=None) -> List[SimpleTrack]:
        """Update tracks with new detections"""
        self.frame_count += 1
        
        # Create new tracks for current detections
        current_tracks = []
        for bbox, conf, class_name in detections:
            track_id = f"track_{self.track_id_counter}"
            self.track_id_counter += 1
            
            track = SimpleTrack(track_id, bbox, class_name, conf)
            current_tracks.append(track)
            
            # Store track
            self.tracks[track_id] = {
                'track': track,
                'age': 0,
                'hits': 1,
                'last_seen': self.frame_count
            }
        
        # Update existing tracks
        for track_id, track_info in list(self.tracks.items()):
            track_info['age'] += 1
            track_info['last_seen'] = self.frame_count
            
            # Remove old tracks
            if track_info['age'] > self.max_age:
                del self.tracks[track_id]
            else:
                # Update hits for confirmed tracks
                if track_info['hits'] >= self.n_init:
                    track_info['track'].hits = track_info['hits']
                    current_tracks.append(track_info['track'])
        
        return current_tracks


def get_deepsort_tracker(**kwargs):
    """Get DeepSORT tracker with fallback"""
    
    # Try to import DeepSORT
    try:
        from deep_sort_realtime import DeepSort
        print("✅ Using DeepSORT tracker")
        return DeepSort(**kwargs)
    except ImportError:
        try:
            from deep_sort_realtime.deep_sort import DeepSort
            print("✅ Using DeepSORT tracker (method 2)")
            return DeepSort(**kwargs)
        except ImportError:
            try:
                from deep_sort_realtime.deep_sort.deep_sort import DeepSort
                print("✅ Using DeepSORT tracker (method 3)")
                return DeepSort(**kwargs)
            except ImportError:
                print("⚠️  DeepSORT not available, using simple tracker fallback")
                return SimpleTracker(**kwargs)


# Export the main tracker class
DeepSort = get_deepsort_tracker
