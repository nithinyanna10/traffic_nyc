#!/bin/bash

# NYC Traffic Analytics - Complete System Startup Script
# Launches Live Video Visualizer + Streamlit Dashboard

set -e

echo "🚀 NYC Traffic Analytics - Complete System"
echo "============================================"
echo "🎥 Live Video Visualizer + 📊 Streamlit Dashboard"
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

# Check if required Python packages are installed
check_python_packages() {
    print_status "Checking Python dependencies..."
    
    local missing_packages=()
    
    # Check streamlit
    if ! python3 -c "import streamlit" 2>/dev/null; then
        missing_packages+=("streamlit")
    fi
    
    # Check plotly
    if ! python3 -c "import plotly" 2>/dev/null; then
        missing_packages+=("plotly")
    fi
    
    # Check ultralytics (YOLOv8)
    if ! python3 -c "import ultralytics" 2>/dev/null; then
        missing_packages+=("ultralytics")
    fi
    
    # Check opencv
    if ! python3 -c "import cv2" 2>/dev/null; then
        missing_packages+=("opencv-python")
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
    
    # Check if user provided a direct YouTube URL as argument
    if [[ "$1" == *"youtube.com"* ]] || [[ "$1" == *"youtu.be"* ]]; then
        print_feature "YouTube URL detected as argument - Ad-blocking will be enabled!"
        VIDEO_SOURCE="$1"
        return
    fi
    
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
            print_error "Invalid choice: $choice"
            print_error "Please enter a number between 1 and 5"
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
    
    print_success "Frame rate: ${FPS} FPS"
    print_success "Duration: ${DURATION}s (unlimited if 0)"
}

# Function to start the complete system
start_complete_system() {
    echo ""
    print_status "Starting Complete NYC Traffic Analytics System..."
    echo "========================================================"
    print_feature "Video Source: $VIDEO_SOURCE"
    print_feature "Frame Rate: $FPS FPS"
    print_feature "Duration: $DURATION seconds"
    print_feature "Features: Live Video + Detection + Dashboard"
    echo ""
    
            # Start long-running video display in background
        print_status "🚀 Starting Long Running Video Display..."
        python3 long_running_video_display.py --source "$VIDEO_SOURCE" --fps $FPS &
    
    VIDEO_PID=$!
    print_success "Video Visualizer started (PID: $VIDEO_PID)"
    
    # Wait a moment for video system to initialize
    sleep 5
    
    # Start Streamlit dashboard
    print_status "📊 Starting Streamlit Dashboard..."
    print_status "Dashboard will open in your browser at: http://localhost:8501"
    
    # Start Streamlit in background
    streamlit run streamlit_dashboard.py --server.port 8501 --server.headless true &
    DASHBOARD_PID=$!
    print_success "Streamlit Dashboard started (PID: $DASHBOARD_PID)"
    
    # Save PIDs for later cleanup
    echo $VIDEO_PID > .video.pid
    echo $DASHBOARD_PID > .dashboard.pid
    
    echo ""
    print_success "🎉 Complete System Started Successfully!"
    echo ""
    print_status "🌐 Access Points:"
    print_status "   📹 Live Video: http://localhost:8081"
    print_status "   📊 Dashboard: http://localhost:8501"
    print_status "   📡 Kafka UI: http://localhost:8080"
    print_status "   🗄️  Superset: http://localhost:8088"
    echo ""
    print_status "📋 System Status:"
    print_status "   🎥 Video Visualizer: Running (PID: $VIDEO_PID)"
    print_status "   📊 Streamlit Dashboard: Running (PID: $DASHBOARD_PID)"
    print_status "   🔄 Kafka: Running"
    print_status "   💾 PostgreSQL: Running"
    echo ""
    print_warning "Press Ctrl+C to stop the system"
    
    # Wait for user to stop
    wait
}

# Function to show usage examples
show_examples() {
    echo ""
    print_feature "Usage Examples:"
    echo "=================="
    echo ""
    echo "🎬 YouTube Video (with ad-blocking):"
    echo "   python3 live_video_visualizer.py --source 'https://youtube.com/watch?v=VIDEO_ID'"
    echo ""
    echo "📁 Local Video File:"
    echo "   python3 live_video_visualizer.py --source video.mp4 --fps 3.0"
    echo ""
    echo "🌐 RTSP Stream:"
    echo "   python3 live_video_visualizer.py --source 'rtsp://camera-ip:554/stream'"
    echo ""
    echo "📹 Webcam:"
    echo "   python3 live_video_visualizer.py --source 0 --fps 5.0"
    echo ""
    echo "📊 Streamlit Dashboard Only:"
    echo "   streamlit run streamlit_dashboard.py"
    echo ""
}

# Function to stop the system
stop_system() {
    echo ""
    print_status "Stopping NYC Traffic Analytics System..."
    
    # Stop video visualizer
    if [ -f ".video.pid" ]; then
        VIDEO_PID=$(cat .video.pid)
        if kill -0 $VIDEO_PID 2>/dev/null; then
            print_status "Stopping Video Visualizer (PID: $VIDEO_PID)..."
            kill $VIDEO_PID
            print_success "Video Visualizer stopped"
        fi
        rm -f .video.pid
    fi
    
    # Stop Streamlit dashboard
    if [ -f ".dashboard.pid" ]; then
        DASHBOARD_PID=$(cat .dashboard.pid)
        if kill -0 $DASHBOARD_PID 2>/dev/null; then
            print_status "Stopping Streamlit Dashboard (PID: $DASHBOARD_PID)..."
            kill $DASHBOARD_PID
            print_success "Streamlit Dashboard stopped"
        fi
        rm -f .dashboard.pid
    fi
    
    print_success "System stopped successfully"
}

# Main function
main() {
    echo "🎥 NYC Traffic Analytics - Complete System"
    echo "============================================"
    echo ""
    
    # Check prerequisites
    check_docker
    check_services
    check_python_packages
    
    # Check if video source was provided as argument
    if [ -n "$1" ]; then
        print_status "Video source provided as argument: $1"
        if [[ "$1" == *"youtube.com"* ]] || [[ "$1" == *"youtu.be"* ]]; then
            VIDEO_SOURCE="$1"
            print_feature "YouTube URL detected - Ad-blocking will be enabled!"
        elif [ -f "$1" ]; then
            VIDEO_SOURCE="$1"
            print_success "Video file: $1"
        elif [[ "$1" == "0" ]]; then
            VIDEO_SOURCE="0"
            print_success "Webcam: Built-in camera"
        else
            VIDEO_SOURCE="$1"
            print_success "Custom source: $1"
        fi
    else
        # Get user input
        get_video_source
    fi
    
    get_processing_params
    
    # Start system
    start_complete_system
}

# Show help if requested
if [ "$1" = "--help" ] || [ "$1" = "-h" ]; then
    echo "🎥 NYC Traffic Analytics - Complete System"
    echo "============================================"
    echo ""
    echo "Usage: $0 [options]"
    echo ""
    echo "Options:"
    echo "  --help, -h     Show this help message"
    echo "  --examples     Show usage examples"
    echo "  --stop         Stop running system"
    echo ""
    echo "Quick Start Examples:"
    echo "  $0 'https://youtube.com/watch?v=VIDEO_ID'  # Direct YouTube URL"
    echo "  $0 video.mp4                               # Direct video file"
    echo "  $0 0                                       # Direct webcam"
    echo ""
    echo "Features:"
    echo "  ✅ Live Video Processing with YOLOv8"
    echo "  ✅ Real-time Detection Visualization"
    echo "  ✅ YouTube Ad-Blocking"
    echo "  ✅ Streamlit Dashboard"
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

if [ "$1" = "--stop" ]; then
    stop_system
    exit 0
fi

# Trap Ctrl+C to stop the system gracefully
trap 'echo ""; print_warning "Received interrupt signal"; stop_system; exit 0' INT

# Run main function
main "$@"
