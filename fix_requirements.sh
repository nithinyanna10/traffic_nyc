#!/bin/bash

echo "🔧 Fixing Python Requirements Installation Issues..."
echo "=================================================="

# Check Python version
python_version=$(python3 --version 2>&1 | awk '{print $2}' | cut -d. -f1,2)
echo "Python version: $(python3 --version)"

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "📦 Creating new virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
echo "🔌 Activating virtual environment..."
source venv/bin/activate

# Upgrade pip and setuptools
echo "⬆️  Upgrading pip and setuptools..."
pip install --upgrade pip setuptools wheel

# Install core dependencies first
echo "📥 Installing core dependencies..."
pip install numpy pandas

# Install ML dependencies
echo "🤖 Installing ML dependencies..."
pip install ultralytics opencv-python Pillow

# Install tracking dependencies
echo "🎯 Installing tracking dependencies..."
pip install deep-sort-realtime filterpy

# Install streaming dependencies
echo "📡 Installing streaming dependencies..."
pip install kafka-python confluent-kafka

# Install database dependencies
echo "🗄️  Installing database dependencies..."
pip install psycopg2-binary sqlalchemy

# Install utility dependencies
echo "🛠️  Installing utility dependencies..."
pip install python-dotenv click tqdm loguru

# Install spatial dependencies
echo "🗺️  Installing spatial dependencies..."
pip install shapely

echo ""
echo "✅ Dependencies installation complete!"
echo ""
echo "🔍 Testing imports..."
python3 -c "
try:
    import cv2
    print('✅ OpenCV imported successfully')
except ImportError as e:
    print(f'❌ OpenCV import failed: {e}')

try:
    import ultralytics
    print('✅ Ultralytics imported successfully')
except ImportError as e:
    print(f'❌ Ultralytics import failed: {e}')

try:
    import deep_sort_realtime
    print('✅ DeepSORT imported successfully')
except ImportError as e:
    print(f'❌ DeepSORT import failed: {e}')

try:
    from kafka import KafkaProducer
    print('✅ Kafka imported successfully')
except ImportError as e:
    print(f'❌ Kafka import failed: {e}')

try:
    import psycopg2
    print('✅ PostgreSQL driver imported successfully')
except ImportError as e:
    print(f'❌ PostgreSQL driver import failed: {e}')

print('\\n🎉 Import test complete!')
"

echo ""
echo "🚀 Next steps:"
echo "1. Test the setup: python3 test_setup.py"
echo "2. Start the pipeline: ./start_pipeline.sh"
echo "3. Run the demo: python3 demo_pipeline.py"
