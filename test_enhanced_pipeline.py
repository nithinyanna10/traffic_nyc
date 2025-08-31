#!/usr/bin/env python3
"""
Test Enhanced Live Video Pipeline
Demonstrates YouTube ad-blocking and browser visualization
"""

import time
import subprocess
from loguru import logger

def test_youtube_ad_blocking():
    """Test YouTube ad-blocking functionality"""
    logger.info("🧪 Testing YouTube Ad-Blocking...")
    
    # Test YouTube URL
    test_url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"  # Rick Roll for testing
    
    try:
        # Test yt-dlp
        result = subprocess.run(['yt-dlp', '--version'], capture_output=True, text=True, check=True)
        logger.info(f"✅ yt-dlp version: {result.stdout.strip()}")
        
        # Test URL extraction
        cmd = ['yt-dlp', '--get-url', '--format', 'best[height<=720]', test_url]
        result = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=30)
        
        if result.stdout.strip():
            clean_url = result.stdout.strip()
            logger.info(f"✅ Clean stream URL extracted: {clean_url[:100]}...")
            return True
        else:
            logger.warning("⚠️  No stream URL extracted")
            return False
            
    except subprocess.TimeoutExpired:
        logger.error("❌ YouTube URL extraction timed out")
        return False
    except subprocess.CalledProcessError as e:
        logger.error(f"❌ YouTube URL extraction failed: {e}")
        return False
    except Exception as e:
        logger.error(f"❌ Unexpected error: {e}")
        return False

def test_enhanced_pipeline():
    """Test the enhanced pipeline with a sample video"""
    logger.info("🧪 Testing Enhanced Pipeline...")
    
    # Test with local video file
    test_video = "test_video.mp4"
    
    try:
        # Check if test video exists
        import os
        if not os.path.exists(test_video):
            logger.warning(f"⚠️  Test video {test_video} not found, creating one...")
            
            # Create test video
            import cv2
            import numpy as np
            
            fourcc = cv2.VideoWriter_fourcc(*'mp4v')
            out = cv2.VideoWriter(test_video, fourcc, 2.0, (640, 480))
            
            for i in range(60):  # 30 seconds at 2 FPS
                frame = np.zeros((480, 640, 3), dtype=np.uint8)
                
                # Add moving rectangles
                x = int(50 + i * 5) % 540
                y = int(100 + i * 3) % 380
                
                cv2.rectangle(frame, (x, y), (x + 80, y + 60), (0, 255, 0), -1)
                cv2.rectangle(frame, (y, x), (y + 40, x + 30), (255, 0, 0), -1)
                
                out.write(frame)
            
            out.release()
            logger.info(f"✅ Test video created: {test_video}")
        
        # Test enhanced pipeline
        logger.info("🚀 Testing Enhanced Pipeline with visualization...")
        
        # Import and test pipeline
        from live_video_pipeline_enhanced import EnhancedLiveVideoPipeline
        
        # Create pipeline instance
        pipeline = EnhancedLiveVideoPipeline(
            kafka_bootstrap="localhost:9092",
            video_source=test_video
        )
        
        # Test for a short duration
        logger.info("🎬 Running enhanced pipeline for 10 seconds...")
        pipeline.run_live_pipeline(duration=10)
        
        logger.info("✅ Enhanced pipeline test completed successfully!")
        return True
        
    except ImportError as e:
        logger.error(f"❌ Import error: {e}")
        return False
    except Exception as e:
        logger.error(f"❌ Pipeline test failed: {e}")
        return False

def main():
    """Main test function"""
    logger.info("🧪 Enhanced Live Video Pipeline Test Suite")
    logger.info("=" * 50)
    
    # Test 1: YouTube Ad-Blocking
    logger.info("\n🔒 Test 1: YouTube Ad-Blocking")
    ad_blocking_success = test_youtube_ad_blocking()
    
    # Test 2: Enhanced Pipeline
    logger.info("\n🎥 Test 2: Enhanced Pipeline")
    pipeline_success = test_enhanced_pipeline()
    
    # Results
    logger.info("\n📊 Test Results:")
    logger.info(f"   YouTube Ad-Blocking: {'✅ PASS' if ad_blocking_success else '❌ FAIL'}")
    logger.info(f"   Enhanced Pipeline: {'✅ PASS' if pipeline_success else '❌ FAIL'}")
    
    if ad_blocking_success and pipeline_success:
        logger.info("\n🎉 All tests passed! Enhanced pipeline is ready to use.")
        logger.info("\n🚀 Usage Examples:")
        logger.info("   # YouTube video with ad-blocking:")
        logger.info("   python3 live_video_pipeline_enhanced.py --source 'https://youtube.com/watch?v=VIDEO_ID'")
        logger.info("   # Local video file:")
        logger.info("   python3 live_video_pipeline_enhanced.py --source video.mp4")
        logger.info("   # Disable visualization:")
        logger.info("   python3 live_video_pipeline_enhanced.py --source video.mp4 --no-viz")
    else:
        logger.error("\n❌ Some tests failed. Please check the errors above.")

if __name__ == "__main__":
    main()
