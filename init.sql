-- Traffic Analytics Database Schema

-- Zone definitions for traffic analysis
CREATE TABLE zones (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    description TEXT,
    polygon_coords JSONB NOT NULL, -- GeoJSON polygon coordinates
    camera_id VARCHAR(50),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Raw detections from YOLO
CREATE TABLE raw_detections (
    id SERIAL PRIMARY KEY,
    timestamp TIMESTAMPTZ NOT NULL,
    camera_id VARCHAR(50) NOT NULL,
    frame_id VARCHAR(100),
    class_name VARCHAR(50) NOT NULL,
    confidence DECIMAL(5,4),
    bbox_x1 INTEGER,
    bbox_y1 INTEGER,
    bbox_x2 INTEGER,
    bbox_y2 INTEGER,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Enriched tracks with DeepSORT
CREATE TABLE enriched_tracks (
    id SERIAL PRIMARY KEY,
    track_id VARCHAR(100) NOT NULL,
    timestamp TIMESTAMPTZ NOT NULL,
    camera_id VARCHAR(50) NOT NULL,
    class_name VARCHAR(50) NOT NULL,
    bbox_x1 INTEGER,
    bbox_y1 INTEGER,
    bbox_x2 INTEGER,
    bbox_y2 INTEGER,
    zone_id INTEGER REFERENCES zones(id),
    is_entering BOOLEAN,
    is_exiting BOOLEAN,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Zone-based minute-level metrics
CREATE TABLE zone_minute_metrics (
    id SERIAL PRIMARY KEY,
    minute TIMESTAMPTZ NOT NULL,
    camera_id VARCHAR(50) NOT NULL,
    zone_id INTEGER REFERENCES zones(id),
    zone_name VARCHAR(100),
    unique_persons INTEGER DEFAULT 0,
    unique_cars INTEGER DEFAULT 0,
    entries INTEGER DEFAULT 0,
    exits INTEGER DEFAULT 0,
    avg_dwell_seconds DECIMAL(10,2),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(minute, camera_id, zone_id)
);

-- Create indexes for performance
CREATE INDEX idx_raw_detections_timestamp ON raw_detections(timestamp);
CREATE INDEX idx_raw_detections_camera ON raw_detections(camera_id);
CREATE INDEX idx_enriched_tracks_track_id ON enriched_tracks(track_id);
CREATE INDEX idx_enriched_tracks_timestamp ON enriched_tracks(timestamp);
CREATE INDEX idx_zone_metrics_minute ON zone_minute_metrics(minute);
CREATE INDEX idx_zone_metrics_zone ON zone_minute_metrics(zone_id);

-- Insert sample zones
INSERT INTO zones (name, description, polygon_coords, camera_id) VALUES
('crosswalk_north', 'North crosswalk area', '{"type": "Polygon", "coordinates": [[[100, 200], [300, 200], [300, 250], [100, 250], [100, 200]]]}', 'nyc_cam_1'),
('sidewalk_east', 'East sidewalk area', '{"type": "Polygon", "coordinates": [[[350, 150], [400, 150], [400, 350], [350, 350], [350, 150]]]}', 'nyc_cam_1'),
('intersection_center', 'Center intersection area', '{"type": "Polygon", "coordinates": [[[200, 150], [300, 150], [300, 250], [200, 250], [200, 150]]]}', 'nyc_cam_1');
