#!/bin/bash

# NYC Traffic Analytics - Live Video Pipeline Startup Script
# This script launches the complete live video processing system

set -e

echo "🚀 NYC Traffic Analytics - Live Video Pipeline"
echo "================================================"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if Docker is running
check_docker() {
    print_status "Checking Docker status..."
    if ! docker info > /dev/null 2>&1; then
        print_error "Docker is not running. Please start Docker first."
        exit 1
    fi
    print_success "Docker is running"
}

# Check if required tools are installed
check_dependencies() {
    print_status "Checking dependencies..."
    
    # Check FFmpeg
    if ! command -v ffmpeg &> /dev/null; then
        print_error "FFmpeg is not installed. Please install FFmpeg first."
        print_status "On macOS: brew install ffmpeg"
        print_status "On Ubuntu: sudo apt install ffmpeg"
        exit 1
    fi
    print_success "FFmpeg is available"
    
    # Check Python
    if ! command -v python3 &> /dev/null; then
        print_error "Python3 is not installed."
        exit 1
    fi
    print_success "Python3 is available"
}

# Start Docker services
start_services() {
    print_status "Starting Docker services..."
    
    if [ ! -f "docker-compose.yml" ]; then
        print_error "docker-compose.yml not found in current directory"
        exit 1
    fi
    
    # Start services in background
    docker-compose up -d
    
    # Wait for services to be ready
    print_status "Waiting for services to be ready..."
    sleep 10
    
    # Check if services are running
    if ! docker-compose ps | grep -q "Up"; then
        print_error "Failed to start Docker services"
        docker-compose logs
        exit 1
    fi
    
    print_success "Docker services started successfully"
}

# Wait for services to be fully ready
wait_for_services() {
    print_status "Waiting for services to be fully ready..."
    
    # Wait for PostgreSQL
    print_status "Waiting for PostgreSQL..."
    for i in {1..30}; do
        if docker exec postgres pg_isready -U admin -d traffic_analytics > /dev/null 2>&1; then
            print_success "PostgreSQL is ready"
            break
        fi
        if [ $i -eq 30 ]; then
            print_error "PostgreSQL failed to start within timeout"
            exit 1
        fi
        sleep 2
    done
    
    # Wait for Kafka
    print_status "Waiting for Kafka..."
    for i in {1..30}; do
        if docker exec kafka kafka-topics --bootstrap-server localhost:9092 --list > /dev/null 2>&1; then
            print_success "Kafka is ready"
            break
        fi
        if [ $i -eq 30 ]; then
            print_error "Kafka failed to start within timeout"
            exit 1
        fi
        sleep 2
    done
}

# Initialize database schema
init_database() {
    print_status "Initializing database schema..."
    
    # Check if tables exist
    if docker exec postgres psql -U admin -d traffic_analytics -c "\dt" 2>/dev/null | grep -q "enriched_tracks"; then
        print_success "Database schema already exists"
        return
    fi
    
    # Run database initialization
    if [ -f "init_db.py" ]; then
        print_status "Running database initialization..."
        PYTHONPATH=. python3 init_db.py
        print_success "Database initialized"
    else
        print_warning "Database initialization script not found, skipping..."
    fi
}

# Start EarthCam stream
start_earthcam() {
    print_status "Starting NYC EarthCam stream..."
    
    # Start EarthCam connector in background
    python3 connect_earthcam.py --duration 3600 &
    EARTHCAM_PID=$!
    
    # Wait for stream to start
    sleep 10
    
    # Check if stream is working
    if python3 connect_earthcam.py --status | grep -q "running"; then
        print_success "EarthCam stream started successfully"
    else
        print_warning "EarthCam stream may not be working, continuing anyway..."
    fi
    
    echo $EARTHCAM_PID > .earthcam.pid
}

# Start live video pipeline
start_video_pipeline() {
    print_status "Starting live video pipeline..."
    
    # Start video pipeline in background
    python3 live_video_pipeline.py --source rtsp://localhost:8554/nyc_cam --fps 2.0 &
    PIPELINE_PID=$!
    
    echo $PIPELINE_PID > .pipeline.pid
    print_success "Live video pipeline started (PID: $PIPELINE_PID)"
}

# Display status and URLs
show_status() {
    echo ""
    echo "🎉 NYC Traffic Analytics Pipeline is now LIVE!"
    echo "================================================"
    echo ""
    echo "📊 Dashboard URLs:"
    echo "   • Kafka UI: http://localhost:8080"
    echo "   • Superset: http://localhost:8088"
    echo ""
    echo "📹 Video Streams:"
    echo "   • RTSP: rtsp://localhost:8554/nyc_cam"
    echo "   • Source: NYC EarthCam (Times Square)"
    echo ""
    echo "🔍 Monitoring:"
    echo "   • Check logs: docker-compose logs -f"
    echo "   • Stop pipeline: ./stop_live_pipeline.sh"
    echo ""
    echo "📈 Real-time Analytics:"
    echo "   • Heatmaps: python3 features/heatmap_generator.py"
    echo "   • Alerts: python3 features/alert_system.py"
    echo ""
}

# Main execution
main() {
    echo "Starting NYC Traffic Analytics Live Pipeline..."
    echo ""
    
    # Check prerequisites
    check_docker
    check_dependencies
    
    # Start services
    start_services
    wait_for_services
    
    # Initialize database
    init_database
    
    # Start EarthCam stream
    start_earthcam
    
    # Start video pipeline
    start_video_pipeline
    
    # Show status
    show_status
    
    print_success "Pipeline startup completed successfully!"
    print_status "Press Ctrl+C to stop the pipeline"
    
    # Keep script running and monitor processes
    trap 'echo ""; print_status "Shutting down..."; exit 0' INT
    while true; do
        sleep 10
        
        # Check if processes are still running
        if [ -f ".pipeline.pid" ] && ! kill -0 $(cat .pipeline.pid) 2>/dev/null; then
            print_error "Video pipeline process died unexpectedly"
            break
        fi
        
        if [ -f ".earthcam.pid" ] && ! kill -0 $(cat .earthcam.pid) 2>/dev/null; then
            print_warning "EarthCam stream process died, restarting..."
            start_earthcam
        fi
    done
}

# Run main function
main "$@"
