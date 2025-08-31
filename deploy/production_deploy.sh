#!/bin/bash

echo "🚀 NYC Traffic Analytics - Production Deployment"
echo "================================================"

# Configuration
ENVIRONMENT=${1:-production}
SCALE_FACTOR=${2:-1}
GPU_ENABLED=${3:-false}

echo "Environment: $ENVIRONMENT"
echo "Scale Factor: $SCALE_FACTOR"
echo "GPU Enabled: $GPU_ENABLED"

# Create production configuration
echo "📝 Creating production configuration..."

# Create production docker-compose
cat > docker-compose.prod.yml << EOF
version: '3.8'

services:
  # Kafka Cluster (scaled)
  zookeeper:
    image: confluentinc/cp-zookeeper:7.4.0
    hostname: zookeeper
    container_name: zookeeper
    ports:
      - "2181:2181"
    environment:
      ZOOKEEPER_CLIENT_PORT: 2181
      ZOOKEEPER_TICK_TIME: 2000
    volumes:
      - zookeeper-data:/var/lib/zookeeper/data
      - zookeeper-logs:/var/lib/zookeeper/log
    restart: unless-stopped

  kafka:
    image: confluentinc/cp-kafka:7.4.0
    hostname: kafka
    container_name: kafka
    depends_on:
      - zookeeper
    ports:
      - "9092:9092"
      - "9101:9101"
    environment:
      KAFKA_BROKER_ID: 1
      KAFKA_ZOOKEEPER_CONNECT: 'zookeeper:2181'
      KAFKA_LISTENER_SECURITY_PROTOCOL_MAP: PLAINTEXT:PLAINTEXT,PLAINTEXT_HOST:PLAINTEXT
      KAFKA_ADVERTISED_LISTENERS: PLAINTEXT://kafka:29092,PLAINTEXT_HOST://localhost:9092
      KAFKA_OFFSETS_TOPIC_REPLICATION_FACTOR: 1
      KAFKA_TRANSACTION_STATE_LOG_MIN_ISR: 1
      KAFKA_TRANSACTION_STATE_LOG_REPLICATION_FACTOR: 1
      KAFKA_GROUP_INITIAL_REBALANCE_DELAY_MS: 0
      KAFKA_JMX_PORT: 9101
      KAFKA_JMX_HOSTNAME: localhost
      KAFKA_AUTO_CREATE_TOPICS_ENABLE: 'true'
      KAFKA_DELETE_TOPIC_ENABLE: 'true'
      KAFKA_LOG_RETENTION_HOURS: 24
      KAFKA_LOG_RETENTION_BYTES: 1073741824
    volumes:
      - kafka-data:/var/lib/kafka/data
    restart: unless-stopped

  # Kafka UI for monitoring
  kafka-ui:
    image: provectuslabs/kafka-ui:latest
    container_name: kafka-ui
    depends_on:
      - kafka
    ports:
      - "8080:8080"
    environment:
      KAFKA_CLUSTERS_0_NAME: production
      KAFKA_CLUSTERS_0_BOOTSTRAPSERVERS: kafka:29092
      KAFKA_CLUSTERS_0_ZOOKEEPER: zookeeper:2181
    restart: unless-stopped

  # PostgreSQL Database
  postgres:
    image: postgres:15
    container_name: postgres
    environment:
      POSTGRES_DB: traffic_analytics
      POSTGRES_USER: admin
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:-password123}
    ports:
      - "5432:5432"
    volumes:
      - postgres-data:/var/lib/postgresql/data
      - ./init.sql:/docker-entrypoint-initdb.d/init.sql
    restart: unless-stopped

  # RTSP Server (Mediamtx)
  mediamtx:
    image: aler9/mediamtx:latest
    container_name: mediamtx
    ports:
      - "8554:8554"
      - "8888:8888"
    volumes:
      - ./mediamtx.yml:/mediamtx.yml
    command: mediamtx /mediamtx.yml
    restart: unless-stopped

  # Apache Superset
  superset:
    image: apache/superset:latest
    container_name: superset
    depends_on:
      - postgres
    ports:
      - "8088:8088"
    environment:
      SUPERSET_SECRET_KEY: ${SUPERSET_SECRET_KEY:-your-secret-key-here}
      SUPERSET_CONFIG_PATH: /app/pythonpath/superset_config.py
    volumes:
      - superset-data:/app/superset_home
    restart: unless-stopped

  # Traffic Detector (scaled)
  detector:
    build:
      context: .
      dockerfile: Dockerfile.detector
    container_name: traffic-detector
    depends_on:
      - kafka
      - postgres
      - mediamtx
    environment:
      - KAFKA_BOOTSTRAP_SERVERS=kafka:29092
      - POSTGRES_HOST=postgres
      - POSTGRES_PORT=5432
      - POSTGRES_DB=traffic_analytics
      - POSTGRES_USER=admin
      - POSTGRES_PASSWORD=${POSTGRES_PASSWORD:-password123}
      - GPU_ENABLED=$GPU_ENABLED
    volumes:
      - ./models:/app/models
      - ./data:/app/data
    restart: unless-stopped
    deploy:
      replicas: $SCALE_FACTOR

  # Spark Master
  spark-master:
    image: bitnami/spark:3.5
    container_name: spark-master
    ports:
      - "8080:8080"
      - "7077:7077"
    environment:
      - SPARK_MODE=master
      - SPARK_RPC_AUTHENTICATION_ENABLED=no
      - SPARK_RPC_ENCRYPTION_ENABLED=no
      - SPARK_LOCAL_STORAGE_ENCRYPTION_ENABLED=no
      - SPARK_SSL_ENABLED=no
    volumes:
      - spark-data:/bitnami/spark
    restart: unless-stopped

  # Spark Worker
  spark-worker:
    image: bitnami/spark:3.5
    container_name: spark-worker
    depends_on:
      - spark-master
    environment:
      - SPARK_MODE=worker
      - SPARK_MASTER_URL=spark://spark-master:7077
      - SPARK_WORKER_MEMORY=1G
      - SPARK_WORKER_CORES=1
      - SPARK_RPC_AUTHENTICATION_ENABLED=no
      - SPARK_RPC_ENCRYPTION_ENABLED=no
      - SPARK_LOCAL_STORAGE_ENCRYPTION_ENABLED=no
      - SPARK_SSL_ENABLED=no
    volumes:
      - spark-data:/bitnami/spark
    restart: unless-stopped
    deploy:
      replicas: $SCALE_FACTOR

  # Monitoring (Prometheus + Grafana)
  prometheus:
    image: prom/prometheus:latest
    container_name: prometheus
    ports:
      - "9090:9090"
    volumes:
      - ./monitoring/prometheus.yml:/etc/prometheus/prometheus.yml
      - prometheus-data:/prometheus
    command:
      - '--config.file=/etc/prometheus/prometheus.yml'
      - '--storage.tsdb.path=/prometheus'
      - '--web.console.libraries=/etc/prometheus/console_libraries'
      - '--web.console.templates=/etc/prometheus/consoles'
      - '--storage.tsdb.retention.time=200h'
      - '--web.enable-lifecycle'
    restart: unless-stopped

  grafana:
    image: grafana/grafana:latest
    container_name: grafana
    ports:
      - "3000:3000"
    environment:
      - GF_SECURITY_ADMIN_PASSWORD=${GRAFANA_PASSWORD:-admin}
    volumes:
      - grafana-data:/var/lib/grafana
      - ./monitoring/grafana/dashboards:/etc/grafana/provisioning/dashboards
      - ./monitoring/grafana/datasources:/etc/grafana/provisioning/datasources
    restart: unless-stopped

volumes:
  zookeeper-data:
  zookeeper-logs:
  kafka-data:
  postgres-data:
  superset-data:
  spark-data:
  prometheus-data:
  grafana-data:
EOF

# Create production environment file
cat > .env.production << EOF
# Production Environment Variables
ENVIRONMENT=production
SCALE_FACTOR=$SCALE_FACTOR
GPU_ENABLED=$GPU_ENABLED

# Database
POSTGRES_PASSWORD=${POSTGRES_PASSWORD:-password123}
POSTGRES_HOST=postgres
POSTGRES_PORT=5432
POSTGRES_DB=traffic_analytics
POSTGRES_USER=admin

# Kafka
KAFKA_BOOTSTRAP_SERVERS=kafka:29092
KAFKA_TOPIC_DETECTIONS=detections.raw
KAFKA_TOPIC_TRACKS=tracks.enriched

# Superset
SUPERSET_SECRET_KEY=${SUPERSET_SECRET_KEY:-your-secret-key-here}
SUPERSET_ADMIN_PASSWORD=${SUPERSET_ADMIN_PASSWORD:-admin}

# Grafana
GRAFANA_PASSWORD=${GRAFANA_PASSWORD:-admin}

# Monitoring
PROMETHEUS_RETENTION_DAYS=7
GRAFANA_DASHBOARDS_ENABLED=true
EOF

# Create production detector Dockerfile
cat > Dockerfile.detector << EOF
FROM python:3.11-slim

# Install system dependencies
RUN apt-get update && apt-get install -y \\
    libgl1-mesa-glx \\
    libglib2.0-0 \\
    libsm6 \\
    libxext6 \\
    libxrender-dev \\
    libgomp1 \\
    libgthread-2.0-0 \\
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create necessary directories
RUN mkdir -p /app/models /app/data /app/logs

# Set environment variables
ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \\
    CMD python -c "import requests; requests.get('http://localhost:8000/health')" || exit 1

# Run the detector
CMD ["python", "detector.py", "--source", "rtsp://mediamtx:8554/nyc_cam", "--gpu"]
EOF

# Create monitoring configuration
mkdir -p monitoring

cat > monitoring/prometheus.yml << EOF
global:
  scrape_interval: 15s
  evaluation_interval: 15s

rule_files:
  # - "first_rules.yml"
  # - "second_rules.yml"

scrape_configs:
  - job_name: 'prometheus'
    static_configs:
      - targets: ['localhost:9090']

  - job_name: 'traffic-detector'
    static_configs:
      - targets: ['detector:8000']
    metrics_path: /metrics
    scrape_interval: 5s

  - job_name: 'kafka'
    static_configs:
      - targets: ['kafka:9101']
    metrics_path: /metrics
    scrape_interval: 10s

  - job_name: 'postgres'
    static_configs:
      - targets: ['postgres:5432']
    metrics_path: /metrics
    scrape_interval: 30s
EOF

# Create production startup script
cat > start_production.sh << 'EOF'
#!/bin/bash

echo "🚀 Starting NYC Traffic Analytics Production System..."
echo "===================================================="

# Load environment variables
source .env.production

# Check prerequisites
echo "🔍 Checking prerequisites..."
if ! command -v docker &> /dev/null; then
    echo "❌ Docker is not installed"
    exit 1
fi

if ! command -v docker-compose &> /dev/null; then
    echo "❌ Docker Compose is not installed"
    exit 1
fi

# Start infrastructure
echo "🏗️  Starting infrastructure services..."
docker-compose -f docker-compose.prod.yml up -d zookeeper kafka postgres mediamtx

# Wait for services to be ready
echo "⏳ Waiting for services to be ready..."
sleep 60

# Start monitoring
echo "📊 Starting monitoring services..."
docker-compose -f docker-compose.prod.yml up -d prometheus grafana

# Start Spark cluster
echo "⚡ Starting Spark cluster..."
docker-compose -f docker-compose.prod.yml up -d spark-master spark-worker

# Wait for Spark to be ready
sleep 30

# Start traffic detector
echo "🤖 Starting traffic detector..."
docker-compose -f docker-compose.prod.yml up -d detector

# Start Superset
echo "📈 Starting Superset..."
docker-compose -f docker-compose.prod.yml up -d superset

# Wait for all services
echo "⏳ Waiting for all services to be ready..."
sleep 60

# Check service status
echo "🔍 Checking service status..."
docker-compose -f docker-compose.prod.yml ps

echo ""
echo "🎉 Production system started successfully!"
echo ""
echo "🌐 Service URLs:"
echo "   Kafka UI: http://localhost:8080"
echo "   Superset: http://localhost:8088"
echo "   Grafana: http://localhost:3000 (admin/admin)"
echo "   Prometheus: http://localhost:9090"
echo "   Spark Master: http://localhost:8080"
echo ""
echo "📊 Next Steps:"
echo "   1. Configure camera stream: ffmpeg -i 'YOUR_CAMERA_URL' -c copy -f rtsp rtsp://localhost:8554/nyc_cam"
echo "   2. Start Spark jobs: docker exec spark-master spark-submit --master spark://spark-master:7077 /app/jobs/enhanced_analytics.py"
echo "   3. View dashboards: http://localhost:8088"
echo "   4. Monitor metrics: http://localhost:3000"
EOF

chmod +x start_production.sh

# Create production stop script
cat > stop_production.sh << 'EOF'
#!/bin/bash

echo "🛑 Stopping NYC Traffic Analytics Production System..."
echo "===================================================="

# Stop all services
docker-compose -f docker-compose.prod.yml down

# Remove volumes (optional - uncomment to clean data)
# docker-compose -f docker-compose.prod.yml down -v

echo "✅ Production system stopped"
EOF

chmod +x stop_production.sh

# Create production monitoring script
cat > monitor_production.sh << 'EOF'
#!/bin/bash

echo "📊 NYC Traffic Analytics - Production Monitoring"
echo "================================================"

# Check service status
echo "🔍 Service Status:"
docker-compose -f docker-compose.prod.yml ps

echo ""
echo "📈 Resource Usage:"
docker stats --no-stream --format "table {{.Container}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.NetIO}}"

echo ""
echo "🌐 Service Health:"
echo "   Kafka: $(curl -s http://localhost:8080/api/clusters | jq -r '.clusters[0].status' 2>/dev/null || echo 'Unknown')"
echo "   Postgres: $(docker exec postgres pg_isready -U admin >/dev/null 2>&1 && echo 'Healthy' || echo 'Unhealthy')"
echo "   Superset: $(curl -s http://localhost:8088/health | jq -r '.status' 2>/dev/null || echo 'Unknown')"
echo "   Grafana: $(curl -s http://localhost:3000/api/health | jq -r '.database' 2>/dev/null || echo 'Unknown')"

echo ""
echo "📊 Recent Logs:"
docker-compose -f docker-compose.prod.yml logs --tail=10 detector
EOF

chmod +x monitor_production.sh

echo "✅ Production deployment configuration created!"
echo ""
echo "📁 Files created:"
echo "   - docker-compose.prod.yml: Production Docker Compose"
echo "   - .env.production: Production environment variables"
echo "   - Dockerfile.detector: Detector container image"
echo "   - monitoring/prometheus.yml: Prometheus configuration"
echo "   - start_production.sh: Production startup script"
echo "   - stop_production.sh: Production shutdown script"
echo "   - monitor_production.sh: Production monitoring script"
echo ""
echo "🚀 To deploy:"
echo "   1. Set environment variables: export POSTGRES_PASSWORD=your_password"
echo "   2. Start production: ./start_production.sh"
echo "   3. Monitor: ./monitor_production.sh"
echo "   4. Stop: ./stop_production.sh"
