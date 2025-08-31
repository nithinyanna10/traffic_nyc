#!/bin/bash

# NYC Traffic Analytics - Enhanced Live Video Pipeline Startup Script
# This script launches the enhanced live video processing system with YouTube ad-blocking

set -e

echo "🚀 NYC Traffic Analytics - Enhanced Live Video Pipeline"
echo "========================================================"
echo "🎥 Features: YOLOv8 + DeepSORT + YouTube Ad-Blocking + Real-time Processing"
echo ""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
PURPLE='\033[0;35m'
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

print_feature() {
    echo -e "${PURPLE}[FEATURE]${NC} $1"
}

# Check if Docker is running
check_docker() {
    print_status "Checking Docker status..."
    if ! docker info > /dev/null 2>&1; then
        print_error "Docker is not running. Starting Docker..."
        open -a Docker
        sleep 10
        if ! docker info > /dev/null 2>&1; then
            print_error "Failed to start Docker. Please start Docker manually and try again."
            exit 1
        fi
    fi
    print_success "Docker is running"
}

# Check if required services are running
check_services() {
    print_status "Checking required services..."
    
    # Check Kafka
    if ! docker ps | grep -q "kafka"; then
        print_error "Kafka is not running. Starting infrastructure..."
        docker-compose up -d zookeeper kafka postgres
        sleep 10
    fi
    
    # Check PostgreSQL
    if ! docker ps | grep -q "postgres"; then
        print_error "PostgreSQL is not running. Starting infrastructure..."
        docker-compose up -d postgres
        sleep 5
    fi
    
    print_success "All required services are running"
}

# Check if yt-dlp is installed
check_yt_dlp() {
    print_status "Checking YouTube ad-blocking capability..."
    if command -v yt-dlp >/dev/null 2>&1; then
        YT_DLP_VERSION=$(yt-dlp --version)
        print_success "yt-dlp is installed (version: $YT_DLP_VERSION)"
        print_feature "YouTube ad-blocking: ENABLED ✅"
    else
        print_warning "yt-dlp is not installed. YouTube ad-blocking will be disabled."
        print_status "To enable YouTube ad-blocking, install yt-dlp:"
        echo "   pip install yt-dlp"
        echo "   or"
        echo "   brew install yt-dlp"
    fi
}

# Check if required Python packages are installed
check_python_packages() {
    print_status "Checking Python dependencies..."
    
    local missing_packages=()
    
    # Check ultralytics (YOLOv8)
    if ! python3 -c "import ultralytics" 2>/dev/null; then
        missing_packages+=("ultralytics")
    fi
    
    # Check opencv
    if ! python3 -c "import cv2" 2>/dev/null; then
        missing_packages+=("opencv-python")
    fi
    
    # Check deep-sort-realtime
    if ! python3 -c "import deep_sort_realtime" 2>/dev/null; then
        missing_packages+=("deep-sort-realtime")
    fi
    
    if [ ${#missing_packages[@]} -gt 0 ]; then
        print_warning "Missing Python packages: ${missing_packages[*]}"
        print_status "Installing missing packages..."
        pip3 install "${missing_packages[@]}"
        print_success "Python packages installed"
    else
        print_success "All Python packages are available"
    fi
}

# Function to get video source from user
get_video_source() {
    echo ""
    print_status "Choose your video source:"
    echo "1. YouTube URL (with ad-blocking)"
    echo "2. Local video file"
    echo "3. RTSP stream (NYC EarthCam)"
    echo "4. Webcam"
    echo "5. Custom URL"
    echo ""
    
    read -p "Enter your choice (1-5): " choice
    
    case $choice in
        1)
            read -p "Enter YouTube URL: " youtube_url
            if [[ $youtube_url == *"youtube.com"* ]] || [[ $youtube_url == *"youtu.be"* ]]; then
                VIDEO_SOURCE="$youtube_url"
                print_feature "YouTube URL detected - Ad-blocking will be enabled!"
            else
                print_error "Invalid YouTube URL"
                exit 1
            fi
            ;;
        2)
            read -p "Enter path to video file: " video_file
            if [ -f "$video_file" ]; then
                VIDEO_SOURCE="$video_file"
                print_success "Video file: $video_file"
            else
                print_error "File not found: $video_file"
                exit 1
            fi
            ;;
        3)
            VIDEO_SOURCE="rtsp://localhost:8554/nyc_cam"
            print_success "RTSP stream: NYC EarthCam"
            ;;
        4)
            VIDEO_SOURCE="0"
            print_success "Webcam: Built-in camera"
            ;;
        5)
            read -p "Enter custom URL: " custom_url
            VIDEO_SOURCE="$custom_url"
            print_success "Custom URL: $custom_url"
            ;;
        *)
            print_error "Invalid choice"
            exit 1
            ;;
    esac
}

# Function to get processing parameters
get_processing_params() {
    echo ""
    print_status "Processing parameters:"
    
    read -p "Frame rate (FPS) [2.0]: " fps
    FPS=${fps:-2.0}
    
    read -p "Duration in seconds (0 for unlimited) [0]: " duration
    DURATION=${duration:-0}
    
    read -p "Enable real-time visualization? (y/n) [y]: " viz_choice
    VIZ_CHOICE=${viz_choice:-y}
    
    print_success "Frame rate: ${FPS} FPS"
    print_success "Duration: ${DURATION}s (unlimited if 0)"
    print_success "Visualization: ${VIZ_CHOICE}"
}

# Function to start the enhanced pipeline
start_enhanced_pipeline() {
    echo ""
    print_status "Starting Enhanced Live Video Pipeline..."
    echo "================================================"
    print_feature "Video Source: $VIDEO_SOURCE"
    print_feature "Frame Rate: $FPS FPS"
    print_feature "Duration: $DURATION seconds"
    print_feature "Ad-Blocking: $(if command -v yt-dlp >/dev/null 2>&1; then echo "ENABLED ✅"; else echo "DISABLED ⚠️"; fi)"
    echo ""
    
    # Build command
    local cmd="python3 live_video_pipeline_simple.py --source \"$VIDEO_SOURCE\" --fps $FPS"
    
    if [ "$DURATION" -gt 0 ]; then
        cmd="$cmd --duration $DURATION"
    fi
    
    print_status "Running command: $cmd"
    echo ""
    
    # Run the pipeline
    eval $cmd
}

# Function to show usage examples
show_examples() {
    echo ""
    print_feature "Usage Examples:"
    echo "=================="
    echo ""
    echo "🎬 YouTube Video (with ad-blocking):"
    echo "   python3 live_video_pipeline_simple.py --source 'https://youtube.com/watch?v=VIDEO_ID'"
    echo ""
    echo "📁 Local Video File:"
    echo "   python3 live_video_pipeline_simple.py --source video.mp4 --fps 3.0"
    echo ""
    echo "🌐 RTSP Stream:"
    echo "   python3 live_video_pipeline_simple.py --source 'rtsp://camera-ip:554/stream'"
    echo ""
    echo "📹 Webcam:"
    echo "   python3 live_video_pipeline_simple.py --source 0 --fps 5.0"
    echo ""
    echo "⏱️  Limited Duration:"
    echo "   python3 live_video_pipeline_simple.py --source video.mp4 --duration 60 --fps 2.0"
    echo ""
}

# Main function
main() {
    echo "🎥 NYC Traffic Analytics - Enhanced Live Video Pipeline"
    echo "========================================================"
    echo ""
    
    # Check prerequisites
    check_docker
    check_services
    check_yt_dlp
    check_python_packages
    
    # Get user input
    get_video_source
    get_processing_params
    
    # Start pipeline
    start_enhanced_pipeline
}

# Show help if requested
if [ "$1" = "--help" ] || [ "$1" = "-h" ]; then
    echo "🎥 NYC Traffic Analytics - Enhanced Live Video Pipeline"
    echo "========================================================"
    echo ""
    echo "Usage: $0 [options]"
    echo ""
    echo "Options:"
    echo "  --help, -h     Show this help message"
    echo "  --examples     Show usage examples"
    echo ""
    echo "Features:"
    echo "  ✅ YOLOv8 AI Detection"
    echo "  ✅ DeepSORT Object Tracking"
    echo "  ✅ YouTube Ad-Blocking"
    echo "  ✅ Real-time Processing"
    echo "  ✅ Kafka Streaming"
    echo "  ✅ PostgreSQL Storage"
    echo "  ✅ Zone-based Analytics"
    echo ""
    exit 0
fi

if [ "$1" = "--examples" ]; then
    show_examples
    exit 0
fi

# Run main function
main "$@"
