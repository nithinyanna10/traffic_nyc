#!/bin/bash

echo "🚦 Starting NYC Traffic Analytics Pipeline..."
echo "=============================================="

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    echo "❌ Docker is not running. Please start Docker and try again."
    exit 1
fi

# Check if FFmpeg is installed
if ! command -v ffmpeg &> /dev/null; then
    echo "❌ FFmpeg is not installed. Please install FFmpeg first:"
    echo "   macOS: brew install ffmpeg"
    echo "   Ubuntu: sudo apt install ffmpeg"
    exit 1
fi

echo "✅ Prerequisites check passed"

# Start infrastructure services
echo "🏗️  Starting infrastructure services..."
docker compose up -d

# Wait for services to be ready
echo "⏳ Waiting for services to be ready..."
sleep 30

# Check if services are running
echo "🔍 Checking service status..."
docker compose ps

echo ""
echo "🎯 Pipeline Status:"
echo "   Kafka: http://localhost:8080 (Kafka UI)"
echo "   PostgreSQL: localhost:5432"
echo "   RTSP Server: rtsp://localhost:8554/nyc_cam"
echo "   Superset: http://localhost:8088"
echo ""

echo "📋 Next Steps:"
echo "1. Start EarthCam stream:"
echo "   ffmpeg -i \"YOUR_EARTHCAM_URL\" -c copy -f rtsp rtsp://localhost:8554/nyc_cam"
echo ""
echo "2. Run AI detection pipeline:"
echo "   python detector.py --source rtsp://localhost:8554/nyc_cam"
echo ""
echo "3. Start analytics processing:"
echo "   spark-submit --packages org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.1 jobs/zone_analytics.py"
echo ""
echo "4. View dashboards at http://localhost:8088 (Superset)"
echo ""

echo "🚀 Pipeline startup complete! Check the services above and start streaming."
