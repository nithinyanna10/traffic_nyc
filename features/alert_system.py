#!/usr/bin/env python3
"""
Alert System for NYC Traffic Analytics
Monitors traffic conditions and sends alerts for unusual events
"""

import json
import time
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from loguru import logger
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import requests

# Local imports
from utils.db_connector import DatabaseConnector


class TrafficAlert:
    """Represents a traffic alert"""
    
    def __init__(self, alert_type: str, message: str, severity: str, 
                 timestamp: datetime, data: Dict[str, Any]):
        self.alert_type = alert_type
        self.message = message
        self.severity = severity  # low, medium, high, critical
        self.timestamp = timestamp
        self.data = data
        self.id = f"{alert_type}_{int(timestamp.timestamp())}"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert alert to dictionary"""
        return {
            'id': self.id,
            'type': self.alert_type,
            'message': self.message,
            'severity': self.severity,
            'timestamp': self.timestamp.isoformat(),
            'data': self.data
        }
    
    def __str__(self) -> str:
        return f"[{self.severity.upper()}] {self.alert_type}: {self.message}"


class AlertSystem:
    """Traffic alert monitoring and notification system"""
    
    def __init__(self, db_host: str = "localhost", db_port: int = 5433):
        self.db = DatabaseConnector(host=db_host, port=db_port)
        self.alerts = []
        self.alert_rules = self._load_default_rules()
        self.notification_channels = {}
        
        # Alert thresholds
        self.thresholds = {
            'high_density': 20,      # People per zone
            'long_dwell': 300,       # Seconds
            'anomalous_speed': 50,   # Pixels per frame
            'zone_congestion': 0.8   # 80% zone capacity
        }
    
    def _load_default_rules(self) -> Dict[str, Dict[str, Any]]:
        """Load default alert rules"""
        return {
            'high_traffic_density': {
                'description': 'High traffic density in zone',
                'severity': 'medium',
                'enabled': True
            },
            'long_dwell_time': {
                'description': 'Objects staying too long in zone',
                'severity': 'low',
                'enabled': True
            },
            'anomalous_movement': {
                'description': 'Unusual movement patterns detected',
                'severity': 'high',
                'enabled': True
            },
            'zone_congestion': {
                'description': 'Zone approaching capacity',
                'severity': 'high',
                'enabled': True
            },
            'pedestrian_jaywalking': {
                'description': 'Pedestrians outside designated zones',
                'severity': 'medium',
                'enabled': True
            }
        }
    
    def add_notification_channel(self, channel_type: str, config: Dict[str, Any]):
        """Add notification channel (email, webhook, etc.)"""
        self.notification_channels[channel_type] = config
        logger.info(f"Added notification channel: {channel_type}")
    
    def check_traffic_density_alerts(self) -> List[TrafficAlert]:
        """Check for high traffic density alerts"""
        alerts = []
        
        try:
            # Get recent zone metrics
            end_time = datetime.utcnow()
            start_time = end_time - timedelta(minutes=5)
            
            # Query zone metrics directly with proper JOIN
            query = """
                SELECT z.name as zone_name, COUNT(DISTINCT et.track_id) as unique_persons
                FROM enriched_tracks et
                JOIN zones z ON et.zone_id = z.id
                WHERE et.timestamp BETWEEN %s AND %s
                AND et.zone_id IS NOT NULL
                GROUP BY z.name
            """
            
            zone_metrics = self.db.execute_query(query, (start_time, end_time))
            
            for metric in zone_metrics:
                zone_name = metric.get('zone_name')
                person_count = metric.get('unique_persons', 0)
                
                if person_count > self.thresholds['high_density']:
                    alert = TrafficAlert(
                        alert_type='high_traffic_density',
                        message=f"High traffic density in {zone_name}: {person_count} people",
                        severity='medium',
                        timestamp=datetime.utcnow(),
                        data={
                            'zone_name': zone_name,
                            'person_count': person_count,
                            'threshold': self.thresholds['high_density']
                        }
                    )
                    alerts.append(alert)
            
        except Exception as e:
            logger.error(f"Error checking traffic density alerts: {e}")
        
        return alerts
    
    def check_dwell_time_alerts(self) -> List[TrafficAlert]:
        """Check for long dwell time alerts"""
        alerts = []
        
        try:
            # Query for long dwell times
            query = """
                SELECT z.name as zone_name, dwell_times.class_name, 
                       MAX(EXTRACT(EPOCH FROM (exit_time - entry_time))) as max_dwell
                FROM (
                    SELECT zone_id, class_name,
                           MIN(timestamp) as entry_time,
                           MAX(timestamp) as exit_time
                    FROM enriched_tracks 
                    WHERE zone_id IS NOT NULL
                    GROUP BY track_id, zone_id, class_name
                ) dwell_times
                JOIN zones z ON dwell_times.zone_id = z.id
                GROUP BY z.name, dwell_times.class_name
                HAVING MAX(EXTRACT(EPOCH FROM (exit_time - entry_time))) > %s
            """
            
            results = self.db.execute_query(query, (self.thresholds['long_dwell'],))
            
            for result in results:
                zone_name = result['zone_name']
                class_name = result['class_name']
                dwell_time = result['max_dwell']
                
                alert = TrafficAlert(
                    alert_type='long_dwell_time',
                    message=f"Long dwell time in {zone_name}: {class_name} for {dwell_time:.0f}s",
                    severity='low',
                    timestamp=datetime.utcnow(),
                    data={
                        'zone_name': zone_name,
                        'class_name': class_name,
                        'dwell_time': dwell_time,
                        'threshold': self.thresholds['long_dwell']
                    }
                )
                alerts.append(alert)
            
        except Exception as e:
            logger.error(f"Error checking dwell time alerts: {e}")
        
        return alerts
    
    def check_anomalous_movement_alerts(self) -> List[TrafficAlert]:
        """Check for anomalous movement patterns"""
        alerts = []
        
        try:
            # Query for anomalous movement
            query = """
                SELECT track_id, class_name, 
                       STDDEV((bbox_x1 + bbox_x2) / 2) as x_movement,
                       STDDEV((bbox_y1 + bbox_y2) / 2) as y_movement,
                       COUNT(*) as frame_count
                FROM enriched_tracks 
                WHERE timestamp >= NOW() - INTERVAL '5 minutes'
                GROUP BY track_id, class_name
                HAVING SQRT(POWER(STDDEV((bbox_x1 + bbox_x2) / 2), 2) + 
                           POWER(STDDEV((bbox_y1 + bbox_y2) / 2), 2)) > %s
            """
            
            results = self.db.execute_query(query, (self.thresholds['anomalous_speed'],))
            
            for result in results:
                track_id = result['track_id']
                class_name = result['class_name']
                movement = result['x_movement'] + result['y_movement']
                
                alert = TrafficAlert(
                    alert_type='anomalous_movement',
                    message=f"Anomalous movement detected: {class_name} {track_id}",
                    severity='high',
                    timestamp=datetime.utcnow(),
                    data={
                        'track_id': track_id,
                        'class_name': class_name,
                        'movement': movement,
                        'threshold': self.thresholds['anomalous_speed']
                    }
                )
                alerts.append(alert)
            
        except Exception as e:
            logger.error(f"Error checking anomalous movement alerts: {e}")
        
        return alerts
    
    def check_zone_congestion_alerts(self) -> List[TrafficAlert]:
        """Check for zone congestion alerts"""
        alerts = []
        
        try:
            # Get current zone occupancy
            query = """
                SELECT z.name as zone_name, COUNT(DISTINCT et.track_id) as current_occupancy
                FROM enriched_tracks et
                JOIN zones z ON et.zone_id = z.id
                WHERE et.timestamp >= NOW() - INTERVAL '1 minute'
                AND et.zone_id IS NOT NULL
                GROUP BY z.name
            """
            
            results = self.db.execute_query(query)
            
            # Zone capacity estimates (simplified)
            zone_capacities = {
                'crosswalk_north': 15,
                'sidewalk_east': 25,
                'intersection_center': 20
            }
            
            for result in results:
                zone_name = result['zone_name']
                current_occupancy = result['current_occupancy']
                capacity = zone_capacities.get(zone_name, 20)
                
                occupancy_ratio = current_occupancy / capacity
                
                if occupancy_ratio > self.thresholds['zone_congestion']:
                    alert = TrafficAlert(
                        alert_type='zone_congestion',
                        message=f"Zone {zone_name} approaching capacity: {current_occupancy}/{capacity}",
                        severity='high',
                        timestamp=datetime.utcnow(),
                        data={
                            'zone_name': zone_name,
                            'current_occupancy': current_occupancy,
                            'capacity': capacity,
                            'occupancy_ratio': occupancy_ratio
                        }
                    )
                    alerts.append(alert)
            
        except Exception as e:
            logger.error(f"Error checking zone congestion alerts: {e}")
        
        return alerts
    
    def run_alert_checks(self) -> List[TrafficAlert]:
        """Run all alert checks"""
        all_alerts = []
        
        logger.info("Running traffic alert checks...")
        
        # Run each alert check
        all_alerts.extend(self.check_traffic_density_alerts())
        all_alerts.extend(self.check_dwell_time_alerts())
        all_alerts.extend(self.check_anomalous_movement_alerts())
        all_alerts.extend(self.check_zone_congestion_alerts())
        
        # Store alerts
        self.alerts.extend(all_alerts)
        
        # Send notifications for new alerts
        if all_alerts:
            self._send_notifications(all_alerts)
        
        logger.info(f"Generated {len(all_alerts)} alerts")
        return all_alerts
    
    def _send_notifications(self, alerts: List[TrafficAlert]):
        """Send notifications through configured channels"""
        
        for alert in alerts:
            # Send email notifications
            if 'email' in self.notification_channels:
                self._send_email_alert(alert)
            
            # Send webhook notifications
            if 'webhook' in self.notification_channels:
                self._send_webhook_alert(alert)
            
            # Send Slack notifications
            if 'slack' in self.notification_channels:
                self._send_slack_alert(alert)
    
    def _send_email_alert(self, alert: TrafficAlert):
        """Send email alert"""
        try:
            config = self.notification_channels['email']
            
            msg = MIMEMultipart()
            msg['From'] = config['from_email']
            msg['To'] = config['to_email']
            msg['Subject'] = f"Traffic Alert: {alert.alert_type}"
            
            body = f"""
            Traffic Alert Detected
            
            Type: {alert.alert_type}
            Severity: {alert.severity}
            Message: {alert.message}
            Time: {alert.timestamp}
            
            Details: {json.dumps(alert.data, indent=2)}
            """
            
            msg.attach(MIMEText(body, 'plain'))
            
            # Send email
            server = smtplib.SMTP(config['smtp_server'], config['smtp_port'])
            server.starttls()
            server.login(config['username'], config['password'])
            server.send_message(msg)
            server.quit()
            
            logger.info(f"Email alert sent: {alert.alert_type}")
            
        except Exception as e:
            logger.error(f"Error sending email alert: {e}")
    
    def _send_webhook_alert(self, alert: TrafficAlert):
        """Send webhook alert"""
        try:
            config = self.notification_channels['webhook']
            
            payload = alert.to_dict()
            
            response = requests.post(
                config['url'],
                json=payload,
                headers={'Content-Type': 'application/json'},
                timeout=10
            )
            
            if response.status_code == 200:
                logger.info(f"Webhook alert sent: {alert.alert_type}")
            else:
                logger.warning(f"Webhook alert failed: {response.status_code}")
                
        except Exception as e:
            logger.error(f"Error sending webhook alert: {e}")
    
    def _send_slack_alert(self, alert: TrafficAlert):
        """Send Slack alert"""
        try:
            config = self.notification_channels['slack']
            
            payload = {
                'text': f"🚦 *Traffic Alert*: {alert.message}",
                'attachments': [{
                    'color': self._get_severity_color(alert.severity),
                    'fields': [
                        {'title': 'Type', 'value': alert.alert_type, 'short': True},
                        {'title': 'Severity', 'value': alert.severity, 'short': True},
                        {'title': 'Time', 'value': alert.timestamp.strftime('%H:%M:%S'), 'short': True},
                        {'title': 'Details', 'value': json.dumps(alert.data, indent=2), 'short': False}
                    ]
                }]
            }
            
            response = requests.post(
                config['webhook_url'],
                json=payload,
                timeout=10
            )
            
            if response.status_code == 200:
                logger.info(f"Slack alert sent: {alert.alert_type}")
            else:
                logger.warning(f"Slack alert failed: {response.status_code}")
                
        except Exception as e:
            logger.error(f"Error sending Slack alert: {e}")
    
    def _get_severity_color(self, severity: str) -> str:
        """Get color for severity level"""
        colors = {
            'low': '#36a64f',      # Green
            'medium': '#ffa500',   # Orange
            'high': '#ff0000',     # Red
            'critical': '#8b0000'  # Dark Red
        }
        return colors.get(severity, '#808080')
    
    def get_recent_alerts(self, hours: int = 24) -> List[TrafficAlert]:
        """Get recent alerts from the last N hours"""
        cutoff_time = datetime.utcnow() - timedelta(hours=hours)
        return [alert for alert in self.alerts if alert.timestamp > cutoff_time]
    
    def get_alert_summary(self) -> Dict[str, Any]:
        """Get summary of recent alerts"""
        recent_alerts = self.get_recent_alerts(24)
        
        summary = {
            'total_alerts': len(recent_alerts),
            'by_severity': {},
            'by_type': {},
            'recent_alerts': [alert.to_dict() for alert in recent_alerts[-10:]]
        }
        
        # Count by severity
        for alert in recent_alerts:
            summary['by_severity'][alert.severity] = summary['by_severity'].get(alert.severity, 0) + 1
            summary['by_type'][alert.alert_type] = summary['by_type'].get(alert.alert_type, 0) + 1
        
        return summary


def main():
    """Main function for alert system"""
    
    print("🚨 NYC Traffic Analytics - Alert System")
    print("=" * 50)
    
    # Initialize alert system
    alert_system = AlertSystem()
    
    # Add notification channels (example configurations)
    alert_system.add_notification_channel('email', {
        'smtp_server': 'smtp.gmail.com',
        'smtp_port': 587,
        'username': 'your_email@gmail.com',
        'password': 'your_app_password',
        'from_email': 'alerts@traffic.com',
        'to_email': 'admin@traffic.com'
    })
    
    alert_system.add_notification_channel('webhook', {
        'url': 'https://your-webhook-url.com/alerts'
    })
    
    alert_system.add_notification_channel('slack', {
        'webhook_url': 'https://hooks.slack.com/services/YOUR/SLACK/WEBHOOK'
    })
    
    print("✅ Alert system initialized")
    print("🔔 Notification channels configured")
    
    # Run alert checks
    print("\n🔍 Running alert checks...")
    alerts = alert_system.run_alert_checks()
    
    if alerts:
        print(f"\n🚨 Generated {len(alerts)} alerts:")
        for alert in alerts:
            print(f"   {alert}")
    else:
        print("\n✅ No alerts generated")
    
    # Show alert summary
    summary = alert_system.get_alert_summary()
    print(f"\n📊 Alert Summary (24h):")
    print(f"   Total alerts: {summary['total_alerts']}")
    print(f"   By severity: {summary['by_severity']}")
    print(f"   By type: {summary['by_type']}")


if __name__ == "__main__":
    main()
