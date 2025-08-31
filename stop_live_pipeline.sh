#!/bin/bash

# NYC Traffic Analytics - Stop Live Video Pipeline
# This script gracefully shuts down the live video processing system

echo "⏹️  Stopping NYC Traffic Analytics Live Pipeline"
echo "================================================"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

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

# Stop video pipeline process
stop_video_pipeline() {
    if [ -f ".pipeline.pid" ]; then
        PIPELINE_PID=$(cat .pipeline.pid)
        if kill -0 $PIPELINE_PID 2>/dev/null; then
            print_status "Stopping video pipeline process (PID: $PIPELINE_PID)..."
            kill $PIPELINE_PID
            
            # Wait for graceful shutdown
            for i in {1..10}; do
                if ! kill -0 $PIPELINE_PID 2>/dev/null; then
                    print_success "Video pipeline stopped gracefully"
                    break
                fi
                sleep 1
            done
            
            # Force kill if still running
            if kill -0 $PIPELINE_PID 2>/dev/null; then
                print_warning "Force killing video pipeline process..."
                kill -9 $PIPELINE_PID
            fi
        else
            print_warning "Video pipeline process not running"
        fi
        rm -f .pipeline.pid
    else
        print_warning "No video pipeline PID file found"
    fi
}

# Stop EarthCam stream process
stop_earthcam() {
    if [ -f ".earthcam.pid" ]; then
        EARTHCAM_PID=$(cat .earthcam.pid)
        if kill -0 $EARTHCAM_PID 2>/dev/null; then
            print_status "Stopping EarthCam stream process (PID: $EARTHCAM_PID)..."
            kill $EARTHCAM_PID
            
            # Wait for graceful shutdown
            for i in {1..10}; do
                if ! kill -0 $EARTHCAM_PID 2>/dev/null; then
                    print_success "EarthCam stream stopped gracefully"
                    break
                fi
                sleep 1
            done
            
            # Force kill if still running
            if kill -0 $EARTHCAM_PID 2>/dev/null; then
                print_warning "Force killing EarthCam stream process..."
                kill -9 $EARTHCAM_PID
            fi
        else
            print_warning "EarthCam stream process not running"
        fi
        rm -f .earthcam.pid
    else
        print_warning "No EarthCam PID file found"
    fi
}

# Stop Docker services
stop_docker_services() {
    print_status "Stopping Docker services..."
    
    if [ -f "docker-compose.yml" ]; then
        docker-compose down
        print_success "Docker services stopped"
    else
        print_warning "docker-compose.yml not found"
    fi
}

# Clean up temporary files
cleanup() {
    print_status "Cleaning up temporary files..."
    
    # Remove PID files
    rm -f .pipeline.pid .earthcam.pid
    
    # Remove test video if it exists
    if [ -f "test_video.mp4" ]; then
        rm -f test_video.mp4
        print_status "Removed test video file"
    fi
    
    print_success "Cleanup completed"
}

# Main execution
main() {
    print_status "Shutting down live video pipeline..."
    
    # Stop processes
    stop_video_pipeline
    stop_earthcam
    
    # Stop Docker services
    stop_docker_services
    
    # Cleanup
    cleanup
    
    echo ""
    print_success "🎉 NYC Traffic Analytics Live Pipeline stopped successfully!"
    print_status "All processes and services have been shut down"
}

# Run main function
main "$@"
