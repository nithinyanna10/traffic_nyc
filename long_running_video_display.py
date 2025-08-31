#!/usr/bin/env python3
"""
Long Running Video Display - Shows video with detections for unlimited time
"""

import cv2
import numpy as np
import time
import subprocess
import os
import threading
import signal
import sys
from datetime import datetime
from typing import Optional

class LongRunningVideoDisplay:
    """Long-running video display with detection rectangles"""
    
    def __init__(self, video_source: str, fps: float = 2.0):
        self.video_source = video_source
        self.fps = fps
        self.running = True
        self.cap = None
        self.detector = None
        
        # Performance tracking
        self.frame_count = 0
        self.start_time = time.time()
        self.last_fps_time = time.time()
        self.fps_counter = 0
        
        # Detection settings
        self.show_detections = True
        self.detection_confidence = 0.5
        
        # Signal handling for graceful shutdown
        signal.signal(signal.SIGINT, self.signal_handler)
        signal.signal(signal.SIGTERM, self.signal_handler)
        
        print(f"🎥 Long Running Video Display initialized")
        print(f"📹 Source: {video_source}")
        print(f"⚡ Frame Rate: {fps} FPS")
        print(f"🔍 Detection Confidence: {self.detection_confidence}")
        print(f"💡 Controls: q=quit, d=toggle detections, s=save frame, +/-=adjust confidence")
        print(f"⏰ Press Ctrl+C to stop gracefully")
    
    def signal_handler(self, signum, frame):
        """Handle shutdown signals gracefully"""
        print(f"\n🛑 Received signal {signum}, shutting down gracefully...")
        self.running = False
    
    def initialize_ai_detector(self):
        """Initialize YOLOv8 detector"""
        try:
            from ultralytics import YOLO
            print("🔍 Loading YOLOv8 detector...")
            self.detector = YOLO('yolov8n.pt')
            print("✅ YOLOv8 detector loaded successfully")
            return True
        except ImportError:
            print("❌ YOLOv8 not available, using simulated detections")
            return False
        except Exception as e:
            print(f"❌ Failed to load YOLOv8: {e}")
            return False
    
    def get_youtube_stream_url(self, youtube_url: str) -> Optional[str]:
        """Get direct stream URL from YouTube using yt-dlp"""
        try:
            print("🔒 Extracting YouTube stream URL...")
            cmd = ['yt-dlp', '--get-url', '--format', 'best[height<=720]', youtube_url]
            result = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=30)
            
            if result.stdout.strip():
                stream_url = result.stdout.strip()
                print(f"✅ YouTube stream URL extracted: {stream_url[:50]}...")
                return stream_url
            else:
                print("⚠️  Failed to extract YouTube stream URL")
                return None
                
        except (subprocess.TimeoutExpired, subprocess.CalledProcessError, FileNotFoundError) as e:
            print(f"❌ YouTube extraction failed: {e}")
            return None
    
    def open_video_source(self) -> bool:
        """Open video source with fallback options"""
        # Handle YouTube URLs
        if 'youtube.com' in self.video_source or 'youtu.be' in self.video_source:
            stream_url = self.get_youtube_stream_url(self.video_source)
            if stream_url:
                self.video_source = stream_url
            else:
                print("❌ Failed to get YouTube stream, trying original URL")
        
        # Try to open video source
        print(f"📹 Opening video source: {self.video_source}")
        self.cap = cv2.VideoCapture(self.video_source)
        
        if not self.cap.isOpened():
            print(f"❌ Failed to open video source: {self.video_source}")
            return False
        
        # Get video properties
        fps = self.cap.get(cv2.CAP_PROP_FPS)
        width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        
        print(f"✅ Video opened successfully")
        print(f"📊 Properties: {width}x{height} @ {fps:.1f} FPS")
        
        # Set processing parameters
        self.cap.set(cv2.CAP_PROP_FPS, self.fps)
        
        return True
    
    def get_simulated_detections(self, frame: np.ndarray) -> list:
        """Generate simulated detections for demonstration"""
        height, width = frame.shape[:2]
        
        # Create simulated detections that move around
        time_offset = time.time() * 0.5
        
        detections = [
            {
                'class': 'person',
                'bbox': [
                    int(100 + 50 * np.sin(time_offset)),
                    int(100 + 30 * np.cos(time_offset * 0.7)),
                    int(200 + 50 * np.sin(time_offset)),
                    int(300 + 30 * np.cos(time_offset * 0.7))
                ],
                'confidence': 0.95,
                'color': (0, 0, 255)  # Red
            },
            {
                'class': 'car',
                'bbox': [
                    int(300 + 40 * np.sin(time_offset * 1.2)),
                    int(150 + 20 * np.cos(time_offset * 0.5)),
                    int(500 + 40 * np.sin(time_offset * 1.2)),
                    int(250 + 20 * np.cos(time_offset * 0.5))
                ],
                'confidence': 0.87,
                'color': (0, 255, 0)  # Green
            },
            {
                'class': 'truck',
                'bbox': [
                    int(50 + 30 * np.sin(time_offset * 0.8)),
                    int(200 + 25 * np.cos(time_offset * 1.1)),
                    int(150 + 30 * np.sin(time_offset * 0.8)),
                    int(280 + 25 * np.cos(time_offset * 1.1))
                ],
                'confidence': 0.92,
                'color': (255, 0, 0)  # Blue
            },
            {
                'class': 'bus',
                'bbox': [
                    int(400 + 35 * np.sin(time_offset * 1.5)),
                    int(100 + 15 * np.cos(time_offset * 0.9)),
                    int(600 + 35 * np.sin(time_offset * 1.5)),
                    int(200 + 15 * np.cos(time_offset * 0.9))
                ],
                'confidence': 0.89,
                'color': (255, 255, 0)  # Yellow
            }
        ]
        
        return detections
    
    def get_ai_detections(self, frame: np.ndarray) -> list:
        """Get real AI detections using YOLOv8"""
        if self.detector is None:
            return []
        
        try:
            # Run detection
            results = self.detector(frame, verbose=False)
            
            detections = []
            if len(results) > 0:
                result = results[0]
                boxes = result.boxes
                
                if boxes is not None:
                    for box in boxes:
                        x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                        conf = box.conf[0].cpu().numpy()
                        cls = int(box.cls[0].cpu().numpy())
                        
                        if conf > self.detection_confidence:
                            class_name = self.get_class_name(cls)
                            color = self.get_color_for_class(class_name)
                            
                            detection = {
                                'class': class_name,
                                'bbox': [int(x1), int(y1), int(x2), int(y2)],
                                'confidence': float(conf),
                                'color': color
                            }
                            detections.append(detection)
            
            return detections
            
        except Exception as e:
            print(f"❌ AI detection error: {e}")
            return []
    
    def get_class_name(self, class_id: int) -> str:
        """Convert YOLO class ID to readable name"""
        class_names = {
            0: 'person', 1: 'bicycle', 2: 'car', 3: 'motorcycle', 
            5: 'bus', 7: 'truck', 8: 'truck'
        }
        return class_names.get(class_id, 'unknown')
    
    def get_color_for_class(self, class_name: str) -> tuple:
        """Get color for object class"""
        colors = {
            'person': (0, 0, 255),      # Red
            'car': (0, 255, 0),         # Green
            'truck': (255, 0, 0),       # Blue
            'bus': (255, 255, 0),       # Yellow
            'motorcycle': (255, 0, 255), # Magenta
            'bicycle': (255, 165, 0),   # Orange
            'unknown': (255, 255, 255)  # White
        }
        return colors.get(class_name, (255, 255, 255))
    
    def draw_detections(self, frame: np.ndarray, detections: list) -> np.ndarray:
        """Draw detection rectangles and labels on frame"""
        display_frame = frame.copy()
        
        for det in detections:
            x1, y1, x2, y2 = det['bbox']
            class_name = det['class']
            confidence = det['confidence']
            color = det['color']
            
            # Draw bounding box
            cv2.rectangle(display_frame, (x1, y1), (x2, y2), color, 3)
            
            # Draw label background
            label = f"{class_name} {confidence:.2f}"
            (label_width, label_height), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.7, 2)
            cv2.rectangle(display_frame, (x1, y1 - label_height - 10), (x1 + label_width, y1), color, -1)
            
            # Draw label text
            cv2.putText(display_frame, label, (x1, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
            
            # Draw track ID (simulated)
            track_id = f"ID: {self.frame_count}_{detections.index(det)}"
            cv2.putText(display_frame, track_id, (x2 - 80, y1 + 20), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        return display_frame
    
    def draw_overlay_info(self, frame: np.ndarray) -> np.ndarray:
        """Draw overlay information on frame"""
        height, width = frame.shape[:2]
        
        # Create overlay background
        overlay = frame.copy()
        cv2.rectangle(overlay, (0, 0), (400, 200), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.7, frame, 0.3, 0, frame)
        
        # Draw system info
        current_time = datetime.now().strftime("%H:%M:%S")
        uptime = time.time() - self.start_time
        
        cv2.putText(frame, f"NYC Traffic Analytics", (10, 30), 
                   cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
        cv2.putText(frame, f"Time: {current_time}", (10, 60), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        cv2.putText(frame, f"Uptime: {uptime:.0f}s", (10, 85), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        cv2.putText(frame, f"Frames: {self.frame_count}", (10, 110), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        cv2.putText(frame, f"FPS: {self.fps:.1f}", (10, 135), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        cv2.putText(frame, f"Detections: {'ON' if self.show_detections else 'OFF'}", (10, 160), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        cv2.putText(frame, f"Confidence: {self.detection_confidence:.1f}", (10, 185), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        
        # Draw controls info
        cv2.putText(frame, "Controls: q=quit, d=toggle, s=save, +/-=confidence", (width - 500, height - 20), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        return frame
    
    def update_fps_counter(self):
        """Update FPS counter"""
        self.fps_counter += 1
        current_time = time.time()
        
        if current_time - self.last_fps_time >= 1.0:
            fps = self.fps_counter / (current_time - self.last_fps_time)
            print(f"🎬 FPS: {fps:.1f} | Total Frames: {self.frame_count} | Uptime: {current_time - self.start_time:.0f}s")
            self.fps_counter = 0
            self.last_fps_time = current_time
    
    def run_video_loop(self):
        """Main video processing loop"""
        print("🚀 Starting video processing loop...")
        print("💡 Video will run indefinitely until you press 'q' or Ctrl+C")
        
        while self.running:
            try:
                # Read frame
                ret, frame = self.cap.read()
                if not ret:
                    print("⚠️  End of video stream, restarting...")
                    self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)  # Restart from beginning
                    continue
                
                # Get detections
                if self.detector and self.show_detections:
                    detections = self.get_ai_detections(frame)
                else:
                    detections = self.get_simulated_detections(frame) if self.show_detections else []
                
                # Draw detections
                if self.show_detections:
                    frame = self.draw_detections(frame, detections)
                
                # Draw overlay info
                frame = self.draw_overlay_info(frame)
                
                # Display frame
                cv2.imshow('NYC Traffic Analytics - Long Running Video', frame)
                
                # Handle key presses
                key = cv2.waitKey(1) & 0xFF
                
                if key == ord('q'):
                    print("⏹️  User requested quit")
                    break
                elif key == ord('d'):
                    self.show_detections = not self.show_detections
                    print(f"🔍 Detections: {'ON' if self.show_detections else 'OFF'}")
                elif key == ord('s'):
                    filename = f"frame_{self.frame_count:06d}.jpg"
                    cv2.imwrite(filename, frame)
                    print(f"💾 Saved frame as {filename}")
                elif key == ord('+') or key == ord('='):
                    self.detection_confidence = min(1.0, self.detection_confidence + 0.1)
                    print(f"🔍 Confidence: {self.detection_confidence:.1f}")
                elif key == ord('-') or key == ord('_'):
                    self.detection_confidence = max(0.1, self.detection_confidence - 0.1)
                    print(f"🔍 Confidence: {self.detection_confidence:.1f}")
                
                # Update counters
                self.frame_count += 1
                self.update_fps_counter()
                
                # Control frame rate
                time.sleep(1.0 / self.fps)
                
            except KeyboardInterrupt:
                print("\n🛑 Keyboard interrupt received")
                break
            except Exception as e:
                print(f"❌ Error in video loop: {e}")
                time.sleep(1)  # Wait before retrying
                continue
        
        print("🏁 Video loop ended")
    
    def cleanup(self):
        """Clean up resources"""
        print("🧹 Cleaning up resources...")
        
        if self.cap:
            self.cap.release()
        
        cv2.destroyAllWindows()
        
        # Print final statistics
        total_time = time.time() - self.start_time
        avg_fps = self.frame_count / total_time if total_time > 0 else 0
        
        print(f"\n📊 Final Statistics:")
        print(f"   Total Frames: {self.frame_count}")
        print(f"   Total Time: {total_time:.1f} seconds")
        print(f"   Average FPS: {avg_fps:.1f}")
        print(f"   Video Source: {self.video_source}")
    
    def run(self):
        """Main run method"""
        try:
            # Initialize AI detector
            self.initialize_ai_detector()
            
            # Open video source
            if not self.open_video_source():
                print("❌ Failed to open video source")
                return
            
            # Run video loop
            self.run_video_loop()
            
        except Exception as e:
            print(f"❌ Fatal error: {e}")
            import traceback
            traceback.print_exc()
        finally:
            self.cleanup()


def main():
    """Main function"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Long Running Video Display")
    parser.add_argument('--source', '-s', required=True, 
                       help='Video source (YouTube URL, file path, or camera index)')
    parser.add_argument('--fps', '-f', type=float, default=2.0,
                       help='Processing frame rate (default: 2.0)')
    
    args = parser.parse_args()
    
    print("🚀 NYC Traffic Analytics - Long Running Video Display")
    print("=" * 70)
    
    # Create and run video display
    display = LongRunningVideoDisplay(args.source, args.fps)
    display.run()


if __name__ == "__main__":
    main()
