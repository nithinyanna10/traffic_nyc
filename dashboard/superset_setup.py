#!/usr/bin/env python3
"""
Superset Dashboard Setup for NYC Traffic Analytics
Configures dashboards, charts, and data sources
"""

import json
import requests
from datetime import datetime, timedelta
from typing import Dict, Any, List
import time


class SupersetSetup:
    """Setup Superset dashboards for traffic analytics"""
    
    def __init__(self, base_url: str = "http://localhost:8088", 
                 username: str = "admin", password: str = "admin"):
        self.base_url = base_url
        self.username = username
        self.password = password
        self.session = requests.Session()
        self.csrf_token = None
        
    def login(self):
        """Login to Superset and get CSRF token"""
        try:
            # Get login page to get CSRF token
            login_page = self.session.get(f"{self.base_url}/login/")
            
            # Extract CSRF token (simplified approach)
            if 'csrf_token' in login_page.text:
                # This is a simplified approach - in production you'd parse HTML properly
                self.csrf_token = "dummy_token"
            
            # Login
            login_data = {
                'username': self.username,
                'password': self.password,
                'csrf_token': self.csrf_token
            }
            
            response = self.session.post(f"{self.base_url}/login/", data=login_data)
            
            if response.status_code == 200:
                print("✅ Successfully logged into Superset")
                return True
            else:
                print(f"❌ Login failed: {response.status_code}")
                return False
                
        except Exception as e:
            print(f"❌ Login error: {e}")
            return False
    
    def create_database_connection(self):
        """Create PostgreSQL database connection"""
        try:
            db_config = {
                'database_name': 'traffic_analytics',
                'sqlalchemy_uri': 'postgresql://admin:password123@postgres:5432/traffic_analytics',
                'cache_timeout': 0,
                'expose_in_sqllab': True
            }
            
            response = self.session.post(
                f"{self.base_url}/api/v1/database/",
                json=db_config,
                headers={'Content-Type': 'application/json'}
            )
            
            if response.status_code == 201:
                print("✅ Database connection created")
                return response.json()['id']
            else:
                print(f"❌ Database connection failed: {response.status_code}")
                return None
                
        except Exception as e:
            print(f"❌ Database connection error: {e}")
            return None
    
    def create_dataset(self, database_id: int, table_name: str, schema: str = "public"):
        """Create dataset for a table"""
        try:
            dataset_config = {
                'database': database_id,
                'table_name': table_name,
                'schema': schema,
                'is_physical': True
            }
            
            response = self.session.post(
                f"{self.base_url}/api/v1/dataset/",
                json=dataset_config,
                headers={'Content-Type': 'application/json'}
            )
            
            if response.status_code == 201:
                print(f"✅ Dataset created for {table_name}")
                return response.json()['id']
            else:
                print(f"❌ Dataset creation failed for {table_name}: {response.status_code}")
                return None
                
        except Exception as e:
            print(f"❌ Dataset creation error for {table_name}: {e}")
            return None
    
    def create_chart(self, dataset_id: int, chart_type: str, title: str, 
                     query: str, viz_type: str = "table"):
        """Create a chart"""
        try:
            chart_config = {
                'dataset_id': dataset_id,
                'slice_name': title,
                'viz_type': viz_type,
                'query_context': query,
                'form_data': {
                    'datasource': f"{dataset_id}__table",
                    'viz_type': viz_type,
                    'slice_id': 0,
                    'url_params': {},
                    'time_range': 'Last 24 hours',
                    'granularity_sqla': 'minute',
                    'time_grain_sqla': 'PT1M',
                    'metrics': ['count'],
                    'columns': [],
                    'rows': ['zone_name'],
                    'filters': []
                }
            }
            
            response = self.session.post(
                f"{self.base_url}/api/v1/chart/",
                json=chart_config,
                headers={'Content-Type': 'application/json'}
            )
            
            if response.status_code == 201:
                print(f"✅ Chart created: {title}")
                return response.json()['id']
            else:
                print(f"❌ Chart creation failed for {title}: {response.status_code}")
                return None
                
        except Exception as e:
            print(f"❌ Chart creation error for {title}: {e}")
            return None
    
    def create_dashboard(self, title: str, chart_ids: List[int]):
        """Create a dashboard with charts"""
        try:
            dashboard_config = {
                'dashboard_title': title,
                'slug': title.lower().replace(' ', '_'),
                'position_json': self._generate_dashboard_layout(chart_ids),
                'metadata': {
                    'chart_configuration': {},
                    'global_chart_configuration': {},
                    'global_slice_configuration': {},
                    'chart_configuration_map': {}
                }
            }
            
            response = self.session.post(
                f"{self.base_url}/api/v1/dashboard/",
                json=dashboard_config,
                headers={'Content-Type': 'application/json'}
            )
            
            if response.status_code == 201:
                print(f"✅ Dashboard created: {title}")
                return response.json()['id']
            else:
                print(f"❌ Dashboard creation failed for {title}: {response.status_code}")
                return None
                
        except Exception as e:
            print(f"❌ Dashboard creation error for {title}: {e}")
            return None
    
    def _generate_dashboard_layout(self, chart_ids: List[int]) -> str:
        """Generate dashboard layout JSON"""
        layout = {}
        
        for i, chart_id in enumerate(chart_ids):
            row = i // 2
            col = i % 2
            
            layout[f"{chart_id}"] = {
                'id': chart_id,
                'meta': {
                    'width': 6,
                    'height': 8
                },
                'type': 'CHART',
                'children': [],
                'position': {
                    'x': col * 6,
                    'y': row * 8,
                    'w': 6,
                    'h': 8
                }
            }
        
        return json.dumps(layout)
    
    def setup_traffic_dashboard(self):
        """Setup complete traffic analytics dashboard"""
        print("🚦 Setting up NYC Traffic Analytics Dashboard...")
        
        # Login
        if not self.login():
            return False
        
        # Create database connection
        db_id = self.create_database_connection()
        if not db_id:
            return False
        
        # Create datasets for main tables
        datasets = {}
        tables = ['zone_minute_metrics', 'enriched_tracks', 'raw_detections']
        
        for table in tables:
            dataset_id = self.create_dataset(db_id, table)
            if dataset_id:
                datasets[table] = dataset_id
        
        # Create charts
        charts = {}
        
        # Zone metrics chart
        if 'zone_minute_metrics' in datasets:
            zone_chart = self.create_chart(
                datasets['zone_minute_metrics'],
                'table',
                'Zone Traffic Metrics',
                'SELECT * FROM zone_minute_metrics ORDER BY minute DESC LIMIT 100',
                'table'
            )
            if zone_chart:
                charts['zone_metrics'] = zone_chart
        
        # Traffic flow chart
        if 'enriched_tracks' in datasets:
            flow_chart = self.create_chart(
                datasets['enriched_tracks'],
                'line',
                'Traffic Flow Over Time',
                'SELECT timestamp, COUNT(*) as track_count FROM enriched_tracks GROUP BY timestamp ORDER BY timestamp',
                'line'
            )
            if flow_chart:
                charts['traffic_flow'] = flow_chart
        
        # Object distribution chart
        if 'raw_detections' in datasets:
            dist_chart = self.create_chart(
                datasets['raw_detections'],
                'pie',
                'Object Class Distribution',
                'SELECT class_name, COUNT(*) as count FROM raw_detections GROUP BY class_name',
                'pie'
            )
            if dist_chart:
                charts['object_distribution'] = dist_chart
        
        # Create main dashboard
        if charts:
            dashboard_id = self.create_dashboard(
                'NYC Traffic Analytics',
                list(charts.values())
            )
            
            if dashboard_id:
                print(f"🎉 Dashboard created successfully! ID: {dashboard_id}")
                print(f"🌐 View at: {self.base_url}/superset/dashboard/{dashboard_id}")
                return True
        
        return False


def main():
    """Main setup function"""
    
    print("🚦 NYC Traffic Analytics - Superset Dashboard Setup")
    print("=" * 50)
    
    # Wait for Superset to be ready
    print("⏳ Waiting for Superset to be ready...")
    time.sleep(30)
    
    # Setup dashboard
    setup = SupersetSetup()
    success = setup.setup_traffic_dashboard()
    
    if success:
        print("\n✅ Dashboard setup complete!")
        print("\n📊 Available Dashboards:")
        print("   - NYC Traffic Analytics: Main dashboard with zone metrics, traffic flow, and object distribution")
        print("\n🔧 Manual Setup (if automatic setup fails):")
        print("   1. Login to Superset: http://localhost:8088")
        print("   2. Add database: postgresql://admin:password123@postgres:5432/traffic_analytics")
        print("   3. Create datasets for: zone_minute_metrics, enriched_tracks, raw_detections")
        print("   4. Build charts and dashboards")
    else:
        print("\n❌ Dashboard setup failed. Please check Superset logs and try manual setup.")
        print("\n💡 Manual Setup Steps:")
        print("   1. Start Superset: docker compose up superset")
        print("   2. Login: http://localhost:8088 (admin/admin)")
        print("   3. Add PostgreSQL database connection")
        print("   4. Create datasets and charts manually")


if __name__ == "__main__":
    main()
