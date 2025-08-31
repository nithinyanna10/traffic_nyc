#!/usr/bin/env python3
"""
Heatmap Generator for NYC Traffic Analytics
Creates visual heatmaps from traffic data
"""

import cv2
import numpy as np
import json
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Any
import matplotlib.pyplot as plt
import seaborn as sns
from loguru import logger

# Local imports
from utils.db_connector import DatabaseConnector


class HeatmapGenerator:
    """Generate heatmaps from traffic analytics data"""
    
    def __init__(self, db_host: str = "localhost", db_port: int = 5433):
        self.db = DatabaseConnector(host=db_host, port=db_port)
        self.frame_width = 800
        self.frame_height = 600
        
    def generate_density_heatmap(self, start_time: datetime, end_time: datetime, 
                                zone_id: int = None) -> np.ndarray:
        """Generate density heatmap from track data"""
        
        try:
            # Get track data for the time period
            tracks = self.db.execute_query("""
                SELECT bbox_x1, bbox_y1, bbox_x2, bbox_y2, class_name, timestamp
                FROM enriched_tracks 
                WHERE timestamp BETWEEN %s AND %s
                AND zone_id IS NOT NULL
            """, (start_time, end_time))
            
            if not tracks:
                logger.warning("No track data found for heatmap generation")
                return np.zeros((self.frame_height, self.frame_width, 3), dtype=np.uint8)
            
            # Create heatmap matrix
            heatmap = np.zeros((self.frame_height, self.frame_width), dtype=np.float32)
            
            # Process each track position
            for track in tracks:
                # Calculate center point
                center_x = int((track['bbox_x1'] + track['bbox_x2']) / 2)
                center_y = int((track['bbox_y1'] + track['bbox_y2']) / 2)
                
                # Ensure coordinates are within bounds
                center_x = max(0, min(center_x, self.frame_width - 1))
                center_y = max(0, min(center_y, self.frame_height - 1))
                
                # Add Gaussian kernel for smooth heatmap
                self._add_gaussian_kernel(heatmap, center_x, center_y, sigma=20)
            
            # Normalize heatmap
            if heatmap.max() > 0:
                heatmap = heatmap / heatmap.max()
            
            # Convert to RGB heatmap
            heatmap_rgb = self._heatmap_to_rgb(heatmap)
            
            return heatmap_rgb
            
        except Exception as e:
            logger.error(f"Error generating density heatmap: {e}")
            return np.zeros((self.frame_height, self.frame_width, 3), dtype=np.uint8)
    
    def _add_gaussian_kernel(self, heatmap: np.ndarray, x: int, y: int, sigma: float = 20):
        """Add Gaussian kernel to heatmap at specific position"""
        
        # Create Gaussian kernel
        kernel_size = int(sigma * 3)
        if kernel_size % 2 == 0:
            kernel_size += 1
        
        y_coords, x_coords = np.ogrid[-kernel_size//2:kernel_size//2+1, 
                                      -kernel_size//2:kernel_size//2+1]
        
        kernel = np.exp(-(x_coords**2 + y_coords**2) / (2 * sigma**2))
        
        # Calculate kernel bounds
        y_start = max(0, y - kernel_size//2)
        y_end = min(heatmap.shape[0], y + kernel_size//2 + 1)
        x_start = max(0, x - kernel_size//2)
        x_end = min(heatmap.shape[1], x + kernel_size//2 + 1)
        
        # Calculate kernel bounds
        k_y_start = max(0, kernel_size//2 - y)
        k_y_end = kernel_size - max(0, y + kernel_size//2 + 1 - heatmap.shape[0])
        k_x_start = max(0, kernel_size//2 - x)
        k_x_end = kernel_size - max(0, x + kernel_size//2 + 1 - heatmap.shape[1])
        
        # Add kernel to heatmap
        heatmap[y_start:y_end, x_start:x_end] += kernel[k_y_start:k_y_end, k_x_start:k_x_end]
    
    def _heatmap_to_rgb(self, heatmap: np.ndarray) -> np.ndarray:
        """Convert heatmap to RGB visualization"""
        
        # Apply colormap
        heatmap_colored = plt.cm.hot(heatmap)
        heatmap_rgb = (heatmap_colored[:, :, :3] * 255).astype(np.uint8)
        
        return heatmap_rgb
    
    def generate_zone_heatmap(self, start_time: datetime, end_time: datetime) -> np.ndarray:
        """Generate zone-based heatmap showing activity in different zones"""
        
        try:
            # Get zone metrics
            zone_metrics = self.db.get_zone_metrics(start_time, end_time)
            
            if not zone_metrics:
                logger.warning("No zone metrics found for heatmap generation")
                return np.zeros((self.frame_height, self.frame_width, 3), dtype=np.uint8)
            
            # Create zone heatmap
            heatmap = np.zeros((self.frame_height, self.frame_width, 3), dtype=np.uint8)
            
            # Define zone colors and positions (simplified)
            zone_colors = {
                'crosswalk_north': (0, 255, 255),    # Yellow
                'sidewalk_east': (255, 0, 255),      # Magenta
                'intersection_center': (255, 255, 0)  # Cyan
            }
            
            zone_positions = {
                'crosswalk_north': (200, 225, 100, 300),
                'sidewalk_east': (375, 250, 350, 400),
                'intersection_center': (250, 200, 200, 300)
            }
            
            # Draw zones with intensity based on activity
            for metric in zone_metrics:
                zone_name = metric.get('zone_name')
                if zone_name in zone_positions:
                    x1, y1, x2, y2 = zone_positions[zone_name]
                    color = zone_colors.get(zone_name, (128, 128, 128))
                    
                    # Scale intensity based on activity
                    intensity = min(255, metric.get('unique_persons', 0) * 50)
                    scaled_color = tuple(int(c * intensity / 255) for c in color)
                    
                    cv2.rectangle(heatmap, (x1, y1), (x2, y2), scaled_color, -1)
                    
                    # Add zone label
                    cv2.putText(heatmap, zone_name, (x1, y1 - 10),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            
            return heatmap
            
        except Exception as e:
            logger.error(f"Error generating zone heatmap: {e}")
            return np.zeros((self.frame_height, self.frame_width, 3), dtype=np.uint8)
    
    def generate_class_heatmap(self, start_time: datetime, end_time: datetime) -> np.ndarray:
        """Generate heatmap showing distribution of different object classes"""
        
        try:
            # Get class distribution data
            class_data = self.db.execute_query("""
                SELECT class_name, COUNT(*) as count, 
                       AVG((bbox_x1 + bbox_x2) / 2) as avg_x,
                       AVG((bbox_y1 + bbox_y2) / 2) as avg_y
                FROM enriched_tracks 
                WHERE timestamp BETWEEN %s AND %s
                GROUP BY class_name
            """, (start_time, end_time))
            
            if not class_data:
                logger.warning("No class data found for heatmap generation")
                return np.zeros((self.frame_height, self.frame_width, 3), dtype=np.uint8)
            
            # Create class heatmap
            heatmap = np.zeros((self.frame_height, self.frame_width, 3), dtype=np.uint8)
            
            # Define class colors
            class_colors = {
                'person': (0, 255, 0),      # Green
                'car': (255, 0, 0),         # Blue
                'truck': (0, 0, 255),       # Red
                'bus': (255, 165, 0)        # Orange
            }
            
            # Draw class distributions
            for item in class_data:
                class_name = item['class_name']
                count = item['count']
                avg_x = int(item['avg_x'] or 0)
                avg_y = int(item['avg_y'] or 0)
                
                if class_name in class_colors and avg_x > 0 and avg_y > 0:
                    color = class_colors[class_name]
                    
                    # Draw circle with size based on count
                    radius = min(50, max(10, count * 5))
                    cv2.circle(heatmap, (avg_x, avg_y), radius, color, -1)
                    
                    # Add class label
                    cv2.putText(heatmap, f"{class_name}: {count}", 
                               (avg_x - 30, avg_y - radius - 10),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)
            
            return heatmap
            
        except Exception as e:
            logger.error(f"Error generating class heatmap: {e}")
            return np.zeros((self.frame_height, self.frame_width, 3), dtype=np.uint8)
    
    def save_heatmap(self, heatmap: np.ndarray, filename: str):
        """Save heatmap to file"""
        
        try:
            # Convert BGR to RGB for saving
            heatmap_rgb = cv2.cvtColor(heatmap, cv2.COLOR_BGR2RGB)
            cv2.imwrite(filename, heatmap_rgb)
            logger.info(f"Heatmap saved to: {filename}")
        except Exception as e:
            logger.error(f"Error saving heatmap: {e}")
    
    def create_animated_heatmap(self, start_time: datetime, end_time: datetime, 
                               interval_minutes: int = 5, output_dir: str = "heatmaps"):
        """Create animated heatmap showing traffic evolution over time"""
        
        try:
            import os
            os.makedirs(output_dir, exist_ok=True)
            
            current_time = start_time
            frame_count = 0
            
            while current_time < end_time:
                next_time = current_time + timedelta(minutes=interval_minutes)
                
                # Generate heatmap for this time interval
                heatmap = self.generate_density_heatmap(current_time, next_time)
                
                # Save frame
                filename = f"{output_dir}/frame_{frame_count:04d}.png"
                self.save_heatmap(heatmap, filename)
                
                current_time = next_time
                frame_count += 1
            
            logger.info(f"Animated heatmap created with {frame_count} frames")
            
            # Create video from frames
            self._create_video_from_frames(output_dir, f"{output_dir}/traffic_evolution.mp4")
            
        except Exception as e:
            logger.error(f"Error creating animated heatmap: {e}")
    
    def _create_video_from_frames(self, frames_dir: str, output_video: str):
        """Create video from sequence of frame images"""
        
        try:
            import glob
            
            # Get all frame files
            frame_files = sorted(glob.glob(f"{frames_dir}/frame_*.png"))
            
            if not frame_files:
                logger.warning("No frame files found for video creation")
                return
            
            # Read first frame to get dimensions
            first_frame = cv2.imread(frame_files[0])
            height, width, _ = first_frame.shape
            
            # Create video writer
            fourcc = cv2.VideoWriter_fourcc(*'mp4v')
            video_writer = cv2.VideoWriter(output_video, fourcc, 2.0, (width, height))
            
            # Add frames to video
            for frame_file in frame_files:
                frame = cv2.imread(frame_file)
                video_writer.write(frame)
            
            video_writer.release()
            logger.info(f"Video created: {output_video}")
            
        except Exception as e:
            logger.error(f"Error creating video from frames: {e}")


def main():
    """Main function for heatmap generation"""
    
    print("🔥 NYC Traffic Analytics - Heatmap Generator")
    print("=" * 50)
    
    # Initialize generator
    generator = HeatmapGenerator()
    
    # Generate heatmaps for last hour
    end_time = datetime.utcnow()
    start_time = end_time - timedelta(hours=1)
    
    print(f"Generating heatmaps for period: {start_time} to {end_time}")
    
    # Generate different types of heatmaps
    print("\n📊 Generating density heatmap...")
    density_heatmap = generator.generate_density_heatmap(start_time, end_time)
    generator.save_heatmap(density_heatmap, "density_heatmap.png")
    
    print("🗺️  Generating zone heatmap...")
    zone_heatmap = generator.generate_zone_heatmap(start_time, end_time)
    generator.save_heatmap(zone_heatmap, "zone_heatmap.png")
    
    print("🚗 Generating class heatmap...")
    class_heatmap = generator.generate_class_heatmap(start_time, end_time)
    generator.save_heatmap(class_heatmap, "class_heatmap.png")
    
    print("\n✅ Heatmap generation complete!")
    print("📁 Generated files:")
    print("   - density_heatmap.png: Overall traffic density")
    print("   - zone_heatmap.png: Zone-based activity")
    print("   - class_heatmap.png: Object class distribution")


if __name__ == "__main__":
    main()
