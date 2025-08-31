#!/usr/bin/env python3
"""
Working Video Display - Shows actual video with detection rectangles
"""

import cv2
import numpy as np
import time
import subprocess
import os
from datetime import datetime

def get_youtube_stream_url(youtube_url):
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

def test_video_display():
    """Test video display with detection rectangles"""
    print("🎥 Working Video Display - Real Video with Detection Rectangles")
    print("=" * 70)
    
    # Try different video sources
    video_sources = [
        ("0", "Webcam"),
        ("test_video.mp4", "Local Video File"),
    ]
    
    # Try YouTube if yt-dlp is available
    youtube_url = "https://www.youtube.com/watch?v=rnXIjl_Rzy4"
    if os.system("which yt-dlp > /dev/null 2>&1") == 0:
        stream_url = get_youtube_stream_url(youtube_url)
        if stream_url:
            video_sources.insert(0, (stream_url, "YouTube Stream"))
    
    print("🔍 Testing video sources...")
    
    for source, description in video_sources:
        print(f"\n📹 Trying: {description}")
        print(f"🔗 Source: {source}")
        
        try:
            # Open video capture
            cap = cv2.VideoCapture(source)
            
            if not cap.isOpened():
                print(f"❌ Failed to open: {source}")
                continue
            
            print(f"✅ Successfully opened: {description}")
            
            # Get video properties
            fps = cap.get(cv2.CAP_PROP_FPS)
            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            
            print(f"📊 Video Info: {width}x{height} @ {fps:.1f} FPS")
            
            # Read frames and display
            frame_count = 0
            max_frames = 20
            
            print("🎬 Starting video playback with detection rectangles...")
            print("💡 Press 'q' to stop, 's' to save frame, 'd' to toggle detections")
            
            show_detections = True
            
            while frame_count < max_frames:
                ret, frame = cap.read()
                if not ret:
                    print(f"❌ Failed to read frame {frame_count}")
                    break
                
                # Create a copy for drawing
                display_frame = frame.copy()
                
                if show_detections:
                    # Simulate AI detections (rectangles)
                    detections = [
                        {'class': 'person', 'bbox': [100, 100, 200, 300], 'confidence': 0.95, 'color': (0, 0, 255)},
                        {'class': 'car', 'bbox': [300, 150, 500, 250], 'confidence': 0.87, 'color': (0, 255, 0)},
                        {'class': 'truck', 'bbox': [50, 200, 150, 280], 'confidence': 0.92, 'color': (255, 0, 0)},
                        {'class': 'bus', 'bbox': [400, 100, 600, 200], 'confidence': 0.89, 'color': (255, 255, 0)},
                        {'class': 'motorcycle', 'bbox': [150, 300, 250, 350], 'confidence': 0.78, 'color': (255, 0, 255)}
                    ]
                    
                    # Draw detection rectangles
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
                        track_id = f"ID: {frame_count}_{detections.index(det)}"
                        cv2.putText(display_frame, track_id, (x2 - 80, y1 + 20), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
                
                # Add frame info overlay
                cv2.putText(display_frame, f"Frame: {frame_count}", (10, 30), 
                           cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
                cv2.putText(display_frame, f"Source: {description}", (10, 70), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
                cv2.putText(display_frame, f"FPS: {fps:.1f}", (10, 110), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
                cv2.putText(display_frame, f"Detections: {'ON' if show_detections else 'OFF'}", (10, 150), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
                
                # Add timestamp
                timestamp = datetime.now().strftime("%H:%M:%S")
                cv2.putText(display_frame, timestamp, (width - 150, 30), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
                
                # Display the frame
                window_name = f'NYC Traffic Analytics - {description}'
                cv2.imshow(window_name, display_frame)
                
                # Handle key presses
                key = cv2.waitKey(100) & 0xFF  # Wait 100ms
                
                if key == ord('q'):
                    print("⏹️  User stopped playback")
                    break
                elif key == ord('s'):
                    # Save current frame
                    filename = f"frame_{frame_count:03d}.jpg"
                    cv2.imwrite(filename, display_frame)
                    print(f"💾 Saved frame as {filename}")
                elif key == ord('d'):
                    # Toggle detections
                    show_detections = not show_detections
                    print(f"🔍 Detections: {'ON' if show_detections else 'OFF'}")
                
                frame_count += 1
                
                # Control playback speed
                if fps > 0:
                    time.sleep(1.0 / fps)
                else:
                    time.sleep(0.1)  # Default delay
            
            # Clean up
            cap.release()
            cv2.destroyAllWindows()
            
            print(f"✅ Successfully processed {frame_count} frames from {description}")
            return True
            
        except Exception as e:
            print(f"❌ Error with {description}: {e}")
            import traceback
            traceback.print_exc()
            continue
    
    print("\n❌ No working video sources found")
    return False

def test_webcam_simple():
    """Simple webcam test"""
    print("\n📹 Simple Webcam Test...")
    
    try:
        # Try different webcam indices
        for i in range(3):
            print(f"🔍 Trying webcam index {i}...")
            cap = cv2.VideoCapture(i)
            
            if cap.isOpened():
                print(f"✅ Webcam {i} opened successfully")
                
                # Read one frame
                ret, frame = cap.read()
                if ret:
                    # Draw test rectangle
                    cv2.rectangle(frame, (100, 100), (300, 200), (0, 255, 0), 3)
                    cv2.putText(frame, f"Webcam {i} Test", (50, 50), 
                               cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
                    
                    cv2.imshow(f'Webcam {i} Test', frame)
                    print("✅ Press any key to continue...")
                    cv2.waitKey(0)
                    cv2.destroyAllWindows()
                    
                    cap.release()
                    return True
                else:
                    print(f"❌ Failed to capture frame from webcam {i}")
                    cap.release()
            else:
                print(f"❌ Webcam {i} not available")
        
        print("❌ No working webcams found")
        return False
        
    except Exception as e:
        print(f"❌ Webcam error: {e}")
        return False

if __name__ == "__main__":
    print("🚀 NYC Traffic Analytics - Working Video Display")
    print("=" * 70)
    
    # Test video display
    if test_video_display():
        print("\n🎉 Video display test completed successfully!")
    else:
        print("\n⚠️  Video display failed, trying simple webcam...")
        test_webcam_simple()
    
    print("\n✅ Test completed!")
    print("\n💡 What you should have seen:")
    print("   🎥 Real video playing in a window")
    print("   🔴 Red rectangles around 'people'")
    print("   🟢 Green rectangles around 'cars'")
    print("   🔵 Blue rectangles around 'trucks'")
    print("   📊 Frame counter and source info")
    print("   ⌨️  Controls: q=quit, s=save, d=toggle detections")
