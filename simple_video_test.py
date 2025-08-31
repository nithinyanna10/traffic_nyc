#!/usr/bin/env python3
"""
Simple Video Test - Shows actual video with detection rectangles
"""

import cv2
import numpy as np
import time
from datetime import datetime

def test_video_display():
    """Test video display with detection rectangles"""
    print("🎥 Simple Video Test - Real Video with Detection Rectangles")
    print("=" * 60)
    
    # Try different video sources
    video_sources = [
        "https://www.youtube.com/watch?v=rnXIjl_Rzy4",  # YouTube
        "0",  # Webcam
        "test_video.mp4"  # Local file (if exists)
    ]
    
    print("🔍 Testing video sources...")
    
    for source in video_sources:
        print(f"\n📹 Trying source: {source}")
        
        try:
            # Open video capture
            cap = cv2.VideoCapture(source)
            
            if not cap.isOpened():
                print(f"❌ Failed to open: {source}")
                continue
            
            print(f"✅ Successfully opened: {source}")
            
            # Get video properties
            fps = cap.get(cv2.CAP_PROP_FPS)
            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(cap.get(cv2.CAP_PROP_PROP_FRAME_HEIGHT))
            
            print(f"📊 Video Info: {width}x{height} @ {fps:.1f} FPS")
            
            # Read a few frames to test
            frame_count = 0
            max_frames = 10
            
            while frame_count < max_frames:
                ret, frame = cap.read()
                if not ret:
                    print(f"❌ Failed to read frame {frame_count}")
                    break
                
                # Create a copy for drawing
                display_frame = frame.copy()
                
                # Simulate some detections (rectangles)
                detections = [
                    {'class': 'person', 'bbox': [100, 100, 200, 300], 'confidence': 0.95},
                    {'class': 'car', 'bbox': [300, 150, 500, 250], 'confidence': 0.87},
                    {'class': 'truck', 'bbox': [50, 200, 150, 280], 'confidence': 0.92}
                ]
                
                # Draw detection rectangles
                for det in detections:
                    x1, y1, x2, y2 = det['bbox']
                    class_name = det['class']
                    confidence = det['confidence']
                    
                    # Choose color based on class
                    if class_name == 'person':
                        color = (0, 0, 255)  # Red
                    elif class_name == 'car':
                        color = (0, 255, 0)  # Green
                    else:
                        color = (255, 0, 0)  # Blue
                    
                    # Draw bounding box
                    cv2.rectangle(display_frame, (x1, y1), (x2, y2), color, 3)
                    
                    # Draw label background
                    label = f"{class_name} {confidence:.2f}"
                    (label_width, label_height), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.7, 2)
                    cv2.rectangle(display_frame, (x1, y1 - label_height - 10), (x1 + label_width, y1), color, -1)
                    
                    # Draw label text
                    cv2.putText(display_frame, label, (x1, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
                
                # Add frame info
                cv2.putText(display_frame, f"Frame: {frame_count}", (10, 30), 
                           cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
                cv2.putText(display_frame, f"Source: {source}", (10, 70), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
                
                # Display the frame
                cv2.imshow('NYC Traffic Analytics - Video Test', display_frame)
                
                # Wait for key press or timeout
                key = cv2.waitKey(1000) & 0xFF  # Wait 1 second
                if key == ord('q'):
                    print("⏹️  User stopped playback")
                    break
                
                frame_count += 1
                print(f"✅ Processed frame {frame_count}")
            
            # Clean up
            cap.release()
            cv2.destroyAllWindows()
            
            print(f"✅ Successfully processed {frame_count} frames from {source}")
            return True
            
        except Exception as e:
            print(f"❌ Error with {source}: {e}")
            continue
    
    print("\n❌ No working video sources found")
    return False

def test_webcam():
    """Test webcam specifically"""
    print("\n📹 Testing Webcam...")
    
    try:
        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            print("❌ Webcam not available")
            return False
        
        print("✅ Webcam opened successfully")
        
        # Read a few frames
        for i in range(5):
            ret, frame = cap.read()
            if ret:
                # Draw test rectangle
                cv2.rectangle(frame, (100, 100), (300, 200), (0, 255, 0), 3)
                cv2.putText(frame, f"Webcam Test Frame {i+1}", (50, 50), 
                           cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
                
                cv2.imshow('Webcam Test', frame)
                cv2.waitKey(1000)
                print(f"✅ Webcam frame {i+1} captured")
            else:
                print(f"❌ Failed to capture webcam frame {i+1}")
        
        cap.release()
        cv2.destroyAllWindows()
        return True
        
    except Exception as e:
        print(f"❌ Webcam error: {e}")
        return False

if __name__ == "__main__":
    print("🚀 NYC Traffic Analytics - Video Test System")
    print("=" * 60)
    
    # Test video display
    if test_video_display():
        print("\n🎉 Video test completed successfully!")
    else:
        print("\n⚠️  Video test failed, trying webcam...")
        test_webcam()
    
    print("\n✅ Test completed!")
    print("💡 If you saw video with colored rectangles, the system is working!")
    print("💡 Press 'q' to stop video playback early")
