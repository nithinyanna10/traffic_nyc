#!/bin/bash

# NYC Traffic Analytics - Image Addition Helper Script

echo "🖼️  NYC Traffic Analytics - Image Addition Helper"
echo "=================================================="

# Check if images folder exists
if [ ! -d "images" ]; then
    echo "❌ Images folder not found. Creating it..."
    mkdir -p images
fi

echo ""
echo "📸 Required Images:"
echo "1. dashboard.png - Streamlit dashboard screenshot"
echo "2. live_window.png - Live video with detection rectangles"
echo ""

echo "🎯 How to capture these images:"
echo ""
echo "📊 Dashboard Screenshot:"
echo "1. Run: python3 streamlit_dashboard.py"
echo "2. Open: http://localhost:8501"
echo "3. Take screenshot of the analytics dashboard"
echo "4. Save as: images/dashboard.png"
echo ""

echo "🎬 Live Window Screenshot:"
echo "1. Run: python3 long_running_video_display.py --source 'YOUR_VIDEO_URL'"
echo "2. When video window opens with detection rectangles"
echo "3. Take screenshot showing live video with colored boxes"
echo "4. Save as: images/live_window.png"
echo ""

echo "💡 Image Requirements:"
echo "- Format: PNG or JPG"
echo "- Resolution: At least 1280x720"
echo "- Content: Clear system functionality"
echo "- File Size: Under 2MB"
echo ""

echo "🔄 After adding images:"
echo "1. git add images/*.png"
echo "2. git commit -m 'Add system screenshots'"
echo "3. git push origin main"
echo ""

echo "✅ Ready to capture images!"
echo "📁 Images folder: $(pwd)/images"
