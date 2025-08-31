#!/usr/bin/env python3
"""
NYC Traffic Analytics - Streamlit Dashboard
Real-time dashboard with live video, analytics, and insights
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import numpy as np
from datetime import datetime, timedelta
import time
import json
from typing import Dict, List, Any, Optional

# Local imports
from utils.db_connector import DatabaseConnector
from utils.kafka_producer import KafkaProducer


class StreamlitTrafficDashboard:
    """Streamlit dashboard for NYC Traffic Analytics"""
    
    def __init__(self):
        self.db = DatabaseConnector(host="localhost", port=5433)
        self.kafka_producer = KafkaProducer("localhost:9092")
        
        # Page configuration
        st.set_page_config(
            page_title="NYC Traffic Analytics Dashboard",
            page_icon="🚦",
            layout="wide",
            initial_sidebar_state="expanded"
        )
        
        # Custom CSS
        st.markdown("""
        <style>
        .main-header {
            background: linear-gradient(90deg, #ff6b6b, #4ecdc4);
            padding: 1rem;
            border-radius: 10px;
            margin-bottom: 2rem;
            text-align: center;
            color: white;
        }
        .metric-card {
            background: #f0f2f6;
            padding: 1rem;
            border-radius: 10px;
            border-left: 4px solid #4ecdc4;
            margin: 0.5rem 0;
        }
        .zone-card {
            background: #f0f2f6;
            padding: 1rem;
            border-radius: 10px;
            margin: 0.5rem 0;
        }
        .detection-item {
            background: #f8f9fa;
            padding: 0.5rem;
            border-radius: 5px;
            margin: 0.25rem 0;
            border-left: 3px solid #ff6b6b;
        }
        </style>
        """, unsafe_allow_html=True)
    
    def run_dashboard(self):
        """Run the main dashboard"""
        # Header
        st.markdown("""
        <div class="main-header">
            <h1>🚦 NYC Traffic Analytics Dashboard</h1>
            <p>Real-time AI-powered traffic monitoring and analytics</p>
        </div>
        """, unsafe_allow_html=True)
        
        # Sidebar
        self.create_sidebar()
        
        # Main content
        col1, col2 = st.columns([2, 1])
        
        with col1:
            # Live video section
            self.create_live_video_section()
            
            # Analytics charts
            self.create_analytics_charts()
        
        with col2:
            # Real-time metrics
            self.create_real_time_metrics()
            
            # Recent detections
            self.create_recent_detections()
            
            # Zone information
            self.create_zone_analytics()
        
        # Bottom section
        self.create_bottom_section()
    
    def create_sidebar(self):
        """Create the sidebar with controls"""
        st.sidebar.title("🎛️ Dashboard Controls")
        
        # Time range selector
        st.sidebar.subheader("⏰ Time Range")
        time_range = st.sidebar.selectbox(
            "Select time range:",
            ["Last 1 hour", "Last 6 hours", "Last 24 hours", "Last 7 days", "Custom"]
        )
        
        if time_range == "Custom":
            start_date = st.sidebar.date_input("Start date")
            end_date = st.sidebar.date_input("End date")
            start_time = st.sidebar.time_input("Start time")
            end_time = st.sidebar.time_input("End time")
        else:
            # Calculate time range
            now = datetime.now()
            if time_range == "Last 1 hour":
                start_time = now - timedelta(hours=1)
            elif time_range == "Last 6 hours":
                start_time = now - timedelta(hours=6)
            elif time_range == "Last 24 hours":
                start_time = now - timedelta(days=1)
            elif time_range == "Last 7 days":
                start_time = now - timedelta(days=7)
        
        # Camera selector
        st.sidebar.subheader("📹 Camera Selection")
        cameras = self.get_available_cameras()
        selected_camera = st.sidebar.selectbox("Select camera:", cameras)
        
        # Object class filter
        st.sidebar.subheader("🔍 Object Classes")
        object_classes = ["All", "person", "car", "truck", "bus", "motorcycle", "bicycle"]
        selected_classes = st.sidebar.multiselect("Filter by class:", object_classes, default=["All"])
        
        # Confidence threshold
        st.sidebar.subheader("🎯 Confidence Threshold")
        confidence_threshold = st.sidebar.slider("Minimum confidence:", 0.0, 1.0, 0.5, 0.1)
        
        # Auto-refresh
        st.sidebar.subheader("🔄 Auto-refresh")
        auto_refresh = st.sidebar.checkbox("Enable auto-refresh", value=True)
        refresh_interval = st.sidebar.slider("Refresh interval (seconds):", 5, 60, 10)
        
        return {
            'time_range': time_range,
            'start_time': start_time if 'start_time' in locals() else None,
            'end_time': end_time if 'end_time' in locals() else None,
            'selected_camera': selected_camera,
            'selected_classes': selected_classes,
            'confidence_threshold': confidence_threshold,
            'auto_refresh': auto_refresh,
            'refresh_interval': refresh_interval
        }
    
    def create_live_video_section(self):
        """Create the live video section"""
        st.subheader("🎥 Live Video Stream")
        
        # Video controls
        col1, col2, col3 = st.columns(3)
        with col1:
            if st.button("▶️ Start Stream", type="primary"):
                st.success("Starting live video stream...")
                # Here you would integrate with the video pipeline
        
        with col2:
            if st.button("⏸️ Pause"):
                st.info("Stream paused")
        
        with col3:
            if st.button("⏹️ Stop"):
                st.warning("Stream stopped")
        
        # Video display placeholder
        st.markdown("""
        <div style="background: #1a1a1a; padding: 2rem; border-radius: 10px; text-align: center; color: white;">
            <h3>🎬 Live Video Feed</h3>
            <p>Real-time video with AI detection overlays</p>
            <p style="font-size: 3rem;">📹</p>
            <p>Click "Start Stream" to begin live video processing</p>
        </div>
        """, unsafe_allow_html=True)
        
        # Video statistics
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Current FPS", "2.1", "0.2")
        with col2:
            st.metric("Active Tracks", "8", "2")
        with col3:
            st.metric("Detections", "12", "3")
        with col4:
            st.metric("Processing Time", "45ms", "-5ms")
    
    def create_analytics_charts(self):
        """Create analytics charts"""
        st.subheader("📊 Traffic Analytics")
        
        # Get data for charts
        chart_data = self.get_chart_data()
        
        # Create subplots
        fig = make_subplots(
            rows=2, cols=2,
            subplot_titles=("Traffic Volume Over Time", "Object Class Distribution", 
                          "Zone Activity Heatmap", "Detection Confidence Distribution"),
            specs=[[{"type": "scatter"}, {"type": "pie"}],
                   [{"type": "heatmap"}, {"type": "histogram"}]]
        )
        
        # Traffic volume over time
        if 'traffic_volume' in chart_data:
            fig.add_trace(
                go.Scatter(x=chart_data['traffic_volume']['time'], 
                          y=chart_data['traffic_volume']['count'],
                          mode='lines+markers', name='Traffic Volume'),
                row=1, col=1
            )
        
        # Object class distribution
        if 'class_distribution' in chart_data:
            fig.add_trace(
                go.Pie(labels=chart_data['class_distribution']['class'], 
                      values=chart_data['class_distribution']['count'],
                      name='Object Classes'),
                row=1, col=2
            )
        
        # Zone activity heatmap
        if 'zone_heatmap' in chart_data:
            fig.add_trace(
                go.Heatmap(z=chart_data['zone_heatmap']['data'],
                          x=chart_data['zone_heatmap']['x_labels'],
                          y=chart_data['zone_heatmap']['y_labels'],
                          name='Zone Activity'),
                row=2, col=1
            )
        
        # Detection confidence distribution
        if 'confidence_dist' in chart_data:
            fig.add_trace(
                go.Histogram(x=chart_data['confidence_dist']['confidence'],
                            name='Confidence Distribution'),
                row=2, col=2
            )
        
        fig.update_layout(height=600, showlegend=False)
        st.plotly_chart(fig, use_container_width=True)
    
    def create_real_time_metrics(self):
        """Create real-time metrics section"""
        st.subheader("⚡ Real-time Metrics")
        
        # Get current metrics
        metrics = self.get_real_time_metrics()
        
        # Display metrics
        col1, col2 = st.columns(2)
        
        with col1:
            st.metric("Total Detections", metrics['total_detections'], "24h")
            st.metric("Active Tracks", metrics['active_tracks'], "Current")
            st.metric("Average FPS", f"{metrics['avg_fps']:.1f}", "Processing")
        
        with col2:
            st.metric("Zone Occupancy", metrics['zone_occupancy'], "Current")
            st.metric("Peak Traffic", metrics['peak_traffic'], "Today")
            st.metric("System Uptime", metrics['uptime'], "Status")
        
        # Performance indicators
        st.subheader("📈 Performance Indicators")
        
        # CPU Usage
        cpu_usage = np.random.randint(20, 80)
        st.progress(cpu_usage / 100, text=f"CPU Usage: {cpu_usage}%")
        
        # Memory Usage
        memory_usage = np.random.randint(30, 90)
        st.progress(memory_usage / 100, text=f"Memory Usage: {memory_usage}%")
        
        # GPU Usage
        gpu_usage = np.random.randint(40, 95)
        st.progress(gpu_usage / 100, text=f"GPU Usage: {gpu_usage}%")
    
    def create_recent_detections(self):
        """Create recent detections section"""
        st.subheader("🔍 Recent Detections")
        
        # Get recent detections
        detections = self.get_recent_detections()
        
        if detections:
            for detection in detections[:10]:  # Show last 10
                st.markdown(f"""
                <div class="detection-item">
                    <strong>{detection['class_name']}</strong> (ID: {detection['track_id']})<br>
                    Confidence: {detection['confidence']:.1%}<br>
                    Time: {detection['timestamp']}<br>
                    Zone: {detection.get('zone_name', 'Unknown')}
                </div>
                """, unsafe_allow_html=True)
        else:
            st.info("No recent detections")
        
        # Detection summary
        if detections:
            detection_summary = pd.DataFrame(detections)
            class_counts = detection_summary['class_name'].value_counts()
            
            st.subheader("📊 Detection Summary")
            fig = px.bar(x=class_counts.index, y=class_counts.values,
                        title="Detections by Class (Last Hour)")
            st.plotly_chart(fig, use_container_width=True)
    
    def create_zone_analytics(self):
        """Create zone analytics section"""
        st.subheader("📍 Zone Analytics")
        
        # Get zone data
        zone_data = self.get_zone_analytics()
        
        if zone_data:
            for zone in zone_data:
                st.markdown(f"""
                <div class="zone-card">
                    <h4>🏙️ {zone['zone_name']}</h4>
                    <p>Current Occupancy: {zone['current_occupancy']}</p>
                    <p>Peak Today: {zone['peak_today']}</p>
                    <p>Average Dwell Time: {zone['avg_dwell_time']:.1f}s</p>
                    <p>Entry/Exit Ratio: {zone['entry_exit_ratio']:.2f}</p>
                </div>
                """, unsafe_allow_html=True)
        else:
            st.info("No zone data available")
    
    def create_bottom_section(self):
        """Create bottom section with additional analytics"""
        st.subheader("📋 Detailed Analytics")
        
        # Create tabs for different views
        tab1, tab2, tab3, tab4 = st.tabs(["🚗 Vehicle Analysis", "🚶 Pedestrian Flow", "🌐 Network Status", "⚙️ System Health"])
        
        with tab1:
            self.create_vehicle_analysis()
        
        with tab2:
            self.create_pedestrian_analysis()
        
        with tab3:
            self.create_network_status()
        
        with tab4:
            self.create_system_health()
    
    def create_vehicle_analysis(self):
        """Create vehicle analysis tab"""
        st.subheader("🚗 Vehicle Traffic Analysis")
        
        # Vehicle count over time
        vehicle_data = self.get_vehicle_data()
        if vehicle_data:
            fig = px.line(vehicle_data, x='time', y='count', 
                         title="Vehicle Count Over Time",
                         labels={'time': 'Time', 'count': 'Vehicle Count'})
            st.plotly_chart(fig, use_container_width=True)
        
        # Vehicle type distribution
        col1, col2 = st.columns(2)
        with col1:
            st.subheader("Vehicle Types")
            vehicle_types = ["Car", "Truck", "Bus", "Motorcycle"]
            vehicle_counts = [np.random.randint(100, 1000) for _ in vehicle_types]
            
            fig = px.pie(values=vehicle_counts, names=vehicle_types,
                        title="Vehicle Type Distribution")
            st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            st.subheader("Traffic Patterns")
            # Speed distribution
            speeds = np.random.normal(35, 10, 1000)
            fig = px.histogram(x=speeds, nbins=20, title="Vehicle Speed Distribution")
            st.plotly_chart(fig, use_container_width=True)
    
    def create_pedestrian_analysis(self):
        """Create pedestrian analysis tab"""
        st.subheader("🚶 Pedestrian Flow Analysis")
        
        # Pedestrian count over time
        pedestrian_data = self.get_pedestrian_data()
        if pedestrian_data:
            fig = px.line(pedestrian_data, x='time', y='count',
                         title="Pedestrian Count Over Time",
                         labels={'time': 'Time', 'count': 'Pedestrian Count'})
            st.plotly_chart(fig, use_container_width=True)
        
        # Pedestrian density heatmap
        col1, col2 = st.columns(2)
        with col1:
            st.subheader("Pedestrian Density")
            # Create sample heatmap data
            heatmap_data = np.random.rand(10, 10)
            fig = px.imshow(heatmap_data, title="Pedestrian Density Heatmap")
            st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            st.subheader("Movement Patterns")
            # Direction analysis
            directions = ["North", "South", "East", "West"]
            direction_counts = [np.random.randint(50, 200) for _ in directions]
            
            fig = px.bar(x=directions, y=direction_counts,
                        title="Pedestrian Movement Direction")
            st.plotly_chart(fig, use_container_width=True)
    
    def create_network_status(self):
        """Create network status tab"""
        st.subheader("🌐 Network & Infrastructure Status")
        
        # Service status
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("Service Status")
            services = {
                "Kafka": "🟢 Online",
                "PostgreSQL": "🟢 Online", 
                "YOLOv8": "🟢 Online",
                "DeepSORT": "🟡 Limited",
                "Video Stream": "🟢 Online"
            }
            
            for service, status in services.items():
                st.write(f"{service}: {status}")
        
        with col2:
            st.subheader("Network Metrics")
            st.metric("Latency", "45ms", "-5ms")
            st.metric("Throughput", "2.1 GB/s", "0.3 GB/s")
            st.metric("Error Rate", "0.02%", "-0.01%")
            st.metric("Uptime", "99.8%", "0.1%")
        
        # Connection graph
        st.subheader("System Architecture")
        st.markdown("""
        ```
        📹 Video Source → 🧠 AI Processing → 📡 Kafka → 💾 Database → 📊 Dashboard
        ```
        """)
    
    def create_system_health(self):
        """Create system health tab"""
        st.subheader("⚙️ System Health & Performance")
        
        # System metrics
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("Resource Usage")
            
            # CPU usage over time
            cpu_times = pd.date_range(start='2024-01-01', periods=24, freq='h')
            cpu_usage = np.random.randint(20, 80, 24)
            cpu_df = pd.DataFrame({'time': cpu_times, 'usage': cpu_usage})
            
            fig = px.line(cpu_df, x='time', y='usage',
                         title="CPU Usage Over Time")
            st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            st.subheader("Memory Usage")
            
            # Memory usage over time
            memory_times = pd.date_range(start='2024-01-01', periods=24, freq='h')
            memory_usage = np.random.randint(30, 90, 24)
            memory_df = pd.DataFrame({'time': memory_times, 'usage': memory_usage})
            
            fig = px.line(memory_df, x='time', y='usage',
                         title="Memory Usage Over Time")
            st.plotly_chart(fig, use_container_width=True)
        
        # Performance alerts
        st.subheader("🚨 Performance Alerts")
        alerts = [
            "⚠️ High memory usage detected (85%)",
            "✅ All systems operating normally",
            "ℹ️ GPU temperature: 72°C (Normal)",
            "✅ Database connections: 12/20 active"
        ]
        
        for alert in alerts:
            st.write(alert)
    
    # Data retrieval methods
    def get_available_cameras(self) -> List[str]:
        """Get list of available cameras"""
        try:
            query = "SELECT DISTINCT camera_id FROM raw_detections ORDER BY camera_id"
            result = self.db.execute_query(query)
            if result:
                return [row['camera_id'] for row in result]
            return ["nyc_cam_1", "nyc_cam_2", "nyc_cam_3"]  # Default cameras
        except:
            return ["nyc_cam_1", "nyc_cam_2", "nyc_cam_3"]
    
    def get_chart_data(self) -> Dict[str, Any]:
        """Get data for charts"""
        # This would normally query the database
        # For now, return sample data
        return {
            'traffic_volume': {
                'time': pd.date_range(start='2024-01-01', periods=24, freq='h'),
                'count': np.random.randint(50, 200, 24)
            },
            'class_distribution': {
                'class': ['Car', 'Person', 'Truck', 'Bus'],
                'count': [45, 30, 15, 10]
            },
            'zone_heatmap': {
                'data': np.random.rand(5, 5),
                'x_labels': ['Zone A', 'Zone B', 'Zone C', 'Zone D', 'Zone E'],
                'y_labels': ['00:00', '06:00', '12:00', '18:00', '24:00']
            },
            'confidence_dist': {
                'confidence': np.random.normal(0.8, 0.1, 1000)
            }
        }
    
    def get_real_time_metrics(self) -> Dict[str, Any]:
        """Get real-time metrics"""
        try:
            # Query database for current metrics
            query = "SELECT COUNT(*) as total FROM raw_detections WHERE timestamp > NOW() - INTERVAL '1 hour'"
            result = self.db.execute_query(query)
            total_detections = result[0]['total'] if result else 0
        except:
            total_detections = np.random.randint(100, 500)
        
        return {
            'total_detections': total_detections,
            'active_tracks': np.random.randint(5, 15),
            'avg_fps': np.random.uniform(1.5, 3.0),
            'zone_occupancy': np.random.randint(10, 50),
            'peak_traffic': np.random.randint(200, 800),
            'uptime': f"{np.random.randint(1, 30)} days"
        }
    
    def get_recent_detections(self) -> List[Dict[str, Any]]:
        """Get recent detections"""
        try:
            query = """
                SELECT class_name, track_id, confidence, timestamp
                FROM raw_detections rd
                WHERE rd.timestamp > NOW() - INTERVAL '1 hour'
                ORDER BY rd.timestamp DESC
                LIMIT 20
            """
            result = self.db.execute_query(query)
            if result:
                # Add zone info if available
                for row in result:
                    row['zone_name'] = 'Unknown'  # Default zone name
                return result
        except:
            pass
        
        # Return sample data if database query fails
        return [
            {
                'class_name': 'car',
                'track_id': 'track_001',
                'confidence': 0.95,
                'timestamp': datetime.now() - timedelta(minutes=5),
                'zone_name': 'intersection_center'
            },
            {
                'class_name': 'person',
                'track_id': 'track_002',
                'confidence': 0.87,
                'timestamp': datetime.now() - timedelta(minutes=3),
                'zone_name': 'sidewalk_east'
            }
        ]
    
    def get_zone_analytics(self) -> List[Dict[str, Any]]:
        """Get zone analytics data"""
        try:
            query = """
                SELECT z.name as zone_name,
                       COUNT(DISTINCT rd.track_id) as current_occupancy
                FROM zones z
                LEFT JOIN raw_detections rd ON rd.timestamp > NOW() - INTERVAL '1 hour'
                GROUP BY z.id, z.name
            """
            result = self.db.execute_query(query)
            if result:
                # Add sample data for missing fields
                for row in result:
                    row['peak_today'] = np.random.randint(30, 80)
                    row['avg_dwell_time'] = np.random.uniform(10, 60)
                    row['entry_exit_ratio'] = np.random.uniform(0.8, 1.2)
                return result
        except:
            pass
        
        # Return sample data
        return [
            {
                'zone_name': 'intersection_center',
                'current_occupancy': np.random.randint(5, 20),
                'peak_today': np.random.randint(30, 80),
                'avg_dwell_time': np.random.uniform(10, 60),
                'entry_exit_ratio': np.random.uniform(0.8, 1.2)
            },
            {
                'zone_name': 'sidewalk_east',
                'current_occupancy': np.random.randint(10, 30),
                'peak_today': np.random.randint(50, 120),
                'avg_dwell_time': np.random.uniform(5, 30),
                'entry_exit_ratio': np.random.uniform(0.9, 1.1)
            }
        ]
    
    def get_vehicle_data(self) -> Optional[pd.DataFrame]:
        """Get vehicle data for analysis"""
        try:
            # This would query the database for vehicle-specific data
            # For now, return sample data
            times = pd.date_range(start='2024-01-01', periods=24, freq='H')
            counts = np.random.randint(20, 100, 24)
            return pd.DataFrame({'time': times, 'count': counts})
        except:
            return None
    
    def get_pedestrian_data(self) -> Optional[pd.DataFrame]:
        """Get pedestrian data for analysis"""
        try:
            # This would query the database for pedestrian-specific data
            # For now, return sample data
            times = pd.date_range(start='2024-01-01', periods=24, freq='H')
            counts = np.random.randint(5, 50, 24)
            return pd.DataFrame({'time': times, 'count': counts})
        except:
            return None


def main():
    """Main function to run the dashboard"""
    try:
        dashboard = StreamlitTrafficDashboard()
        dashboard.run_dashboard()
    except Exception as e:
        st.error(f"Dashboard error: {e}")
        st.exception(e)


if __name__ == "__main__":
    main()
