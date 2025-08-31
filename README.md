# 🚦 NYC Traffic Analytics - Real-Time AI-Powered Traffic Monitoring System

[![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![OpenCV](https://img.shields.io/badge/OpenCV-4.8+-green.svg)](https://opencv.org/)
[![YOLOv8](https://img.shields.io/badge/YOLOv8-8.0+-red.svg)](https://ultralytics.com/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.28+-orange.svg)](https://streamlit.io/)
[![Docker](https://img.shields.io/badge/Docker-20.0+-blue.svg)](https://www.docker.com/)

> **Real-time traffic analytics powered by AI, featuring live video processing, object detection, and interactive dashboards.**

## 🎯 Project Overview

NYC Traffic Analytics is a comprehensive, real-time traffic monitoring system that combines computer vision, AI detection, and data analytics to provide live insights into traffic patterns. The system processes live video streams, detects vehicles and pedestrians using YOLOv8, and presents real-time analytics through interactive dashboards.

### ✨ Key Features

- 🎥 **Live Video Processing** - Real-time video streams with AI-powered object detection
- 🤖 **YOLOv8 Integration** - State-of-the-art object detection for vehicles, people, and traffic elements
- 📊 **Real-Time Analytics** - Live dashboards with traffic metrics and insights
- 🔄 **Continuous Operation** - Long-running video processing with no time limits
- 🌐 **Web-Based Interface** - Streamlit dashboard for real-time monitoring
- 📡 **Data Pipeline** - Kafka streaming and PostgreSQL storage for scalability
- 🐳 **Docker Support** - Containerized deployment for easy setup and scaling

## 🖼️ System Screenshots

### 📊 Real-Time Dashboard
![Dashboard](images/dashboard.png)
*Interactive Streamlit dashboard showing live traffic analytics, detection counts, and performance metrics.*

### 🎬 Live Video with AI Detection
![Live Window](images/live_window.png)
*Live video stream with real-time AI detection rectangles around detected objects (vehicles, pedestrians, etc.).*

## 🏗️ Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Video Source  │───▶│  AI Detection   │───▶│  Data Pipeline  │
│  (YouTube/RTSP) │    │   (YOLOv8)      │    │  (Kafka/DB)     │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         ▼                       ▼                       ▼
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│ Live Display    │    │  Object         │    │  Analytics      │
│ (OpenCV)        │    │  Tracking       │    │  Dashboard      │
└─────────────────┘    └─────────────────┘    └─────────────────┘
```

## 🚀 Quick Start

### Prerequisites

- **Python 3.8+**
- **Docker & Docker Compose**
- **FFmpeg** (for video processing)
- **yt-dlp** (for YouTube video extraction)

### 1. Clone the Repository

```bash
git clone https://github.com/yourusername/nyc-traffic-analytics.git
cd nyc-traffic-analytics
```

### 2. Install Dependencies

```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install Python packages
pip install -r requirements.txt
```

### 3. Start Infrastructure

```bash
# Start Kafka, PostgreSQL, and other services
docker-compose up -d
```

### 4. Run the System

```bash
# Start the complete system with YouTube video
./start_complete_system.sh "https://www.youtube.com/watch?v=YOUR_VIDEO_ID"

# Or run individual components:
python3 long_running_video_display.py --source "YOUR_VIDEO_URL" --fps 2.0
python3 streamlit_dashboard.py
```

## 🎮 Usage Examples

### Basic Video Display

```bash
# Display video with AI detection (runs indefinitely)
python3 long_running_video_display.py --source "0" --fps 2.0

# Process YouTube video
python3 long_running_video_display.py --source "https://www.youtube.com/watch?v=VIDEO_ID"

# Process local video file
python3 long_running_video_display.py --source "traffic_video.mp4"
```

### Interactive Controls

When the video window is open, use these keyboard controls:

- **`q`** - Quit the application
- **`d`** - Toggle detection rectangles on/off
- **`s`** - Save current frame as image
- **`+`** - Increase detection confidence threshold
- **`-`** - Decrease detection confidence threshold
- **`Ctrl+C`** - Graceful shutdown

### Dashboard Access

- **URL**: http://localhost:8501
- **Features**: Real-time metrics, detection counts, performance analytics
- **Updates**: Auto-refreshes every few seconds

## 🔧 Configuration

### Video Processing Settings

```python
# In long_running_video_display.py
self.fps = 2.0                    # Processing frame rate
self.detection_confidence = 0.5   # AI detection confidence threshold
self.processing_width = 800       # Processing resolution width
self.processing_height = 600      # Processing resolution height
```

### Database Configuration

```python
# In utils/db_connector.py
host = "localhost"
port = 5433
database = "traffic_analytics"
user = "admin"
password = "admin123"
```

### Kafka Settings

```python
# In utils/kafka_producer.py
bootstrap_servers = "localhost:9092"
topics = ["detections.raw", "tracks.enriched"]
```

## 📊 Performance Metrics

The system provides real-time performance monitoring:

- **FPS**: Frames processed per second
- **Detection Count**: Objects detected per frame
- **Processing Time**: Time per frame analysis
- **Uptime**: System running duration
- **Total Frames**: Cumulative frames processed

## 🏗️ System Components

### Core Modules

1. **`long_running_video_display.py`** - Main video processing engine
2. **`streamlit_dashboard.py`** - Real-time analytics dashboard
3. **`utils/`** - Utility modules for database, Kafka, and zone detection

### Infrastructure Services

- **Kafka** - Message streaming and data pipeline
- **PostgreSQL** - Data storage and analytics
- **Docker Compose** - Service orchestration

### AI & Computer Vision

- **YOLOv8** - Object detection and classification
- **OpenCV** - Video processing and display
- **DeepSORT** - Object tracking (optional)

## 🔍 Detection Classes

The system detects and tracks:

- 🚶 **Person** - Pedestrians and people
- 🚗 **Car** - Passenger vehicles
- 🚛 **Truck** - Commercial trucks
- 🚌 **Bus** - Public transportation
- 🏍️ **Motorcycle** - Two-wheeled vehicles
- 🚲 **Bicycle** - Bicycles and cyclists

## 📈 Analytics Features

### Real-Time Metrics

- **Live Detection Counts** - Objects detected per minute
- **Traffic Flow Analysis** - Vehicle movement patterns
- **Performance Monitoring** - System health and efficiency
- **Historical Data** - Trend analysis and reporting

### Dashboard Components

- **Live Video Feed** - Real-time video with overlays
- **Detection Statistics** - Counts and confidence levels
- **Performance Charts** - FPS and processing metrics
- **System Status** - Service health and connectivity

## 🚀 Advanced Features

### YouTube Integration

- **Ad-Blocking** - Clean video streams without advertisements
- **Format Selection** - Optimal quality and performance
- **Stream Extraction** - Direct HLS/RTMP stream processing

### Scalability Features

- **Multi-Camera Support** - Process multiple video sources
- **Load Balancing** - Distribute processing across nodes
- **Data Persistence** - Long-term storage and analysis
- **API Endpoints** - RESTful interfaces for integration

## 🐳 Docker Deployment

### Quick Start with Docker

```bash
# Start all services
docker-compose up -d

# View logs
docker-compose logs -f

# Stop services
docker-compose down
```

### Service Ports

- **Kafka**: 9092
- **PostgreSQL**: 5433
- **Streamlit**: 8501
- **Kafka UI**: 8080

## 🔧 Troubleshooting

### Common Issues

1. **Video Not Loading**
   - Check video source URL validity
   - Ensure FFmpeg is installed
   - Verify network connectivity

2. **Low Detection Accuracy**
   - Adjust confidence threshold
   - Check lighting conditions
   - Verify YOLOv8 model loading

3. **Performance Issues**
   - Reduce processing FPS
   - Lower video resolution
   - Check system resources

### Debug Mode

```bash
# Enable verbose logging
export LOG_LEVEL=DEBUG
python3 long_running_video_display.py --source "VIDEO_URL" --fps 1.0
```

## 📚 API Documentation

### Kafka Topics

- **`detections.raw`** - Raw detection data
- **`tracks.enriched`** - Enhanced tracking information
- **`analytics.zones`** - Zone-based analytics

### Data Schema

```json
{
  "timestamp": "2024-01-01T12:00:00Z",
  "camera_id": "nyc_cam_1",
  "frame_id": "frame_001",
  "class_name": "car",
  "confidence": 0.95,
  "bbox": [100, 150, 300, 250],
  "track_id": "track_001"
}
```

## 🤝 Contributing

We welcome contributions! Please see our [Contributing Guidelines](CONTRIBUTING.md) for details.

### Development Setup

```bash
# Install development dependencies
pip install -r requirements-dev.txt

# Run tests
python -m pytest tests/

# Code formatting
black .
isort .
```

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- **Ultralytics** - YOLOv8 implementation
- **OpenCV** - Computer vision library
- **Streamlit** - Web application framework
- **Apache Kafka** - Stream processing platform

## 📞 Support

- **Issues**: [GitHub Issues](https://github.com/yourusername/nyc-traffic-analytics/issues)
- **Discussions**: [GitHub Discussions](https://github.com/yourusername/nyc-traffic-analytics/discussions)
- **Documentation**: [Wiki](https://github.com/yourusername/nyc-traffic-analytics/wiki)

## 🚀 Roadmap

- [ ] **Multi-camera support**
- [ ] **Advanced tracking algorithms**
- [ ] **Machine learning model training**
- [ ] **Cloud deployment options**
- [ ] **Mobile application**
- [ ] **Real-time alerts and notifications**

---

**Made with ❤️ for smart city traffic management**

*Last updated: January 2025*
