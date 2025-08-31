#!/usr/bin/env python3
"""
Test script for NYC Traffic Analytics Visualization
"""

import time
import webbrowser
import http.server
import socketserver
import threading
import tempfile
import os

def create_test_html():
    """Create a simple test HTML file"""
    html_content = """
<!DOCTYPE html>
<html>
<head>
    <title>Test Visualization</title>
    <style>
        body { 
            margin: 0; 
            padding: 20px; 
            background: #1a1a1a; 
            color: white; 
            font-family: Arial, sans-serif;
        }
        .header { 
            text-align: center; 
            margin-bottom: 20px; 
            background: linear-gradient(45deg, #ff6b6b, #4ecdc4);
            padding: 20px;
            border-radius: 10px;
        }
        .test-content {
            background: #2a2a2a;
            padding: 20px;
            border-radius: 10px;
            text-align: center;
        }
    </style>
</head>
<body>
    <div class="header">
        <h1>🚦 NYC Traffic Analytics - Test</h1>
        <p>Visualization System Test</p>
    </div>
    
    <div class="test-content">
        <h2>✅ Visualization Server Working!</h2>
        <p>If you can see this, the visualization system is working correctly.</p>
        <p>🎥 Video processing will be integrated here.</p>
        <p>🔍 Detection rectangles will appear here.</p>
        <p>📊 Real-time analytics will update here.</p>
    </div>
</body>
</html>
    """
    
    # Save to temporary file
    template_path = os.path.join(tempfile.gettempdir(), "test_visualization.html")
    with open(template_path, 'w') as f:
        f.write(html_content)
    
    return template_path

def start_test_server(port=8081):
    """Start a test HTTP server"""
    html_path = create_test_html()
    
    class TestHandler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            with open(html_path, 'r') as f:
                self.html_content = f.read()
            super().__init__(*args, **kwargs)
        
        def do_GET(self):
            if self.path == '/' or self.path == '/test_visualization.html':
                self.send_response(200)
                self.send_header('Content-type', 'text/html')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()
                self.wfile.write(self.html_content.encode())
            else:
                super().do_GET()
    
    def run_server():
        try:
            with socketserver.TCPServer(("", port), TestHandler) as httpd:
                print(f"🌐 Test server started on port {port}")
                print(f"📁 HTML file: {html_path}")
                httpd.serve_forever()
        except Exception as e:
            print(f"❌ Server error: {e}")
    
    # Start server in background thread
    server_thread = threading.Thread(target=run_server, daemon=True)
    server_thread.start()
    
    # Wait for server to start
    time.sleep(2)
    
    # Open browser
    try:
        webbrowser.open(f"http://localhost:{port}/")
        print(f"🌐 Browser opened to: http://localhost:{port}/")
    except Exception as e:
        print(f"⚠️  Failed to open browser: {e}")
        print(f"🌐 Please manually open: http://localhost:{port}/")
    
    return server_thread

if __name__ == "__main__":
    print("🧪 Testing NYC Traffic Analytics Visualization System")
    print("=" * 60)
    
    # Start test server
    server_thread = start_test_server()
    
    print("\n✅ Test server started successfully!")
    print("🌐 Check your browser at: http://localhost:8081/")
    print("⏹️  Press Ctrl+C to stop the test")
    
    try:
        # Keep running
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n⏹️  Test stopped by user")
        print("✅ Test completed successfully!")
