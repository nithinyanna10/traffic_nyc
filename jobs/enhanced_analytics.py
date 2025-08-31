#!/usr/bin/env python3
"""
Enhanced Analytics Spark Streaming Job
Advanced real-time traffic analytics with heatmaps, dwell time, and anomaly detection
"""

import sys
import json
from datetime import datetime, timedelta
from typing import Dict, Any, List
from pyspark.sql import SparkSession
from pyspark.sql.functions import *
from pyspark.sql.types import *
from pyspark.sql.streaming import Trigger
from pyspark.sql.window import Window
import numpy as np


def create_spark_session(app_name: str = "EnhancedAnalytics") -> SparkSession:
    """Create and configure Spark session for enhanced analytics"""
    
    return (SparkSession.builder
            .appName(app_name)
            .config("spark.sql.streaming.checkpointLocation", "/tmp/checkpoints/enhanced_analytics")
            .config("spark.sql.adaptive.enabled", "true")
            .config("spark.sql.adaptive.coalescePartitions.enabled", "true")
            .config("spark.sql.adaptive.skewJoin.enabled", "true")
            .config("spark.sql.streaming.minBatchesToRetain", "10")
            .config("spark.sql.streaming.maxRetainedBatches", "100")
            .getOrCreate())


def define_enhanced_schema() -> StructType:
    """Define enhanced schema for enriched track messages"""
    
    return StructType([
        StructField("track_id", StringType(), False),
        StructField("timestamp", StringType(), False),
        StructField("camera_id", StringType(), False),
        StructField("class_name", StringType(), False),
        StructField("bbox_x1", IntegerType(), True),
        StructField("bbox_y1", IntegerType(), True),
        StructField("bbox_x2", IntegerType(), True),
        StructField("bbox_y2", IntegerType(), True),
        StructField("zone_id", IntegerType(), True),
        StructField("zone_name", StringType(), True),
        StructField("is_entering", BooleanType(), True),
        StructField("is_exiting", BooleanType(), True)
    ])


def process_enhanced_stream(spark: SparkSession, kafka_bootstrap: str):
    """Process enriched tracks stream with enhanced analytics"""
    
    # Read from Kafka
    tracks_df = (spark
                 .readStream
                 .format("kafka")
                 .option("kafka.bootstrap.servers", kafka_bootstrap)
                 .option("subscribe", "tracks.enriched")
                 .option("startingOffsets", "latest")
                 .option("failOnDataLoss", "false")
                 .load())
    
    # Parse JSON messages
    schema = define_enhanced_schema()
    parsed_df = (tracks_df
                 .select(from_json(col("value").cast("string"), schema).alias("data"))
                 .select("data.*")
                 .withColumn("timestamp", to_timestamp("timestamp"))
                 .withColumn("minute", window("timestamp", "1 minute"))
                 .withColumn("hour", window("timestamp", "1 hour"))
                 .withColumn("date", date_trunc("day", "timestamp"))
                 .withWatermark("timestamp", "5 minutes"))
    
    return parsed_df


def calculate_dwell_time_metrics(tracks_df):
    """Calculate dwell time metrics for objects in zones"""
    
    # Calculate center point of bounding box
    tracks_with_center = tracks_df.withColumn(
        "center_x", (col("bbox_x1") + col("bbox_x2")) / 2
    ).withColumn(
        "center_y", (col("bbox_y1") + col("bbox_y2")) / 2
    )
    
    # Group by track_id and zone to calculate dwell time
    dwell_metrics = (tracks_with_center
                     .groupBy("track_id", "zone_id", "zone_name", "class_name")
                     .agg(
                         min("timestamp").alias("entry_time"),
                         max("timestamp").alias("exit_time"),
                         count("*").alias("frame_count"),
                         avg("center_x").alias("avg_center_x"),
                         avg("center_y").alias("avg_center_y")
                     )
                     .withColumn("dwell_seconds", 
                               unix_timestamp("exit_time") - unix_timestamp("entry_time"))
                     .withColumn("dwell_minutes", col("dwell_seconds") / 60)
                     .filter(col("dwell_seconds") > 0))
    
    return dwell_metrics


def detect_anomalies(tracks_df):
    """Detect anomalous behavior patterns"""
    
    # Calculate movement patterns
    movement_metrics = (tracks_df
                       .withColumn("center_x", (col("bbox_x1") + col("bbox_x2")) / 2)
                       .withColumn("center_y", (col("bbox_y1") + col("bbox_y2")) / 2)
                       .groupBy("track_id", "class_name")
                       .agg(
                           count("*").alias("frame_count"),
                           stddev("center_x").alias("x_movement"),
                           stddev("center_y").alias("y_movement"),
                           max("timestamp").alias("last_seen"),
                           min("timestamp").alias("first_seen")
                       )
                       .withColumn("total_time", 
                                 unix_timestamp("last_seen") - unix_timestamp("first_seen"))
                       .withColumn("movement_speed", 
                                 sqrt(pow(col("x_movement"), 2) + pow(col("y_movement"), 2)))
    
    # Detect anomalies
    anomalies = (movement_metrics
                 .filter(
                     (col("frame_count") > 100) |  # Very long tracks
                     (col("movement_speed") > 50) |  # Very fast movement
                     (col("total_time") > 300)      # Very long duration
                 )
                 .withColumn("anomaly_type", 
                           when(col("frame_count") > 100, "long_track")
                           .when(col("movement_speed") > 50, "fast_movement")
                           .when(col("total_time") > 300, "long_duration")
                           .otherwise("unknown")))
    
    return anomalies


def generate_heatmap_data(tracks_df):
    """Generate heatmap data for visualization"""
    
    # Create grid-based heatmap
    heatmap_data = (tracks_df
                    .withColumn("center_x", (col("bbox_x1") + col("bbox_x2")) / 2)
                    .withColumn("center_y", (col("bbox_y1") + col("bbox_y2")) / 2)
                    .withColumn("grid_x", floor(col("center_x") / 20))  # 20px grid
                    .withColumn("grid_y", floor(col("center_y") / 20))
                    .groupBy("grid_x", "grid_y", "class_name", "minute")
                    .agg(
                        count("*").alias("density"),
                        avg("center_x").alias("avg_x"),
                        avg("center_y").alias("avg_y")
                    )
                    .withColumn("heatmap_value", 
                              when(col("density") > 10, "high")
                              .when(col("density") > 5, "medium")
                              .otherwise("low")))
    
    return heatmap_data


def calculate_flow_patterns(tracks_df):
    """Calculate traffic flow patterns between zones"""
    
    # Track zone transitions
    window_spec = Window.partitionBy("track_id").orderBy("timestamp")
    
    flow_patterns = (tracks_df
                     .withColumn("prev_zone", lag("zone_id").over(window_spec))
                     .withColumn("prev_zone_name", lag("zone_name").over(window_spec))
                     .filter(col("prev_zone").isNotNull())
                     .groupBy("prev_zone", "prev_zone_name", "zone_id", "zone_name", "class_name")
                     .agg(
                         count("*").alias("flow_count"),
                         avg(unix_timestamp("timestamp") - unix_timestamp(lag("timestamp").over(window_spec))).alias("avg_transition_time")
                     )
                     .filter(col("flow_count") > 1))
    
    return flow_patterns


def aggregate_enhanced_metrics(tracks_df):
    """Aggregate enhanced metrics by time and zone"""
    
    # Basic zone metrics
    zone_metrics = (tracks_df
                    .groupBy("minute", "camera_id", "zone_id", "zone_name")
                    .agg(
                        countDistinct("track_id").alias("unique_tracks"),
                        countDistinct(when(col("class_name") == "person", col("track_id"))).alias("unique_persons"),
                        countDistinct(when(col("class_name").isin("car", "truck", "bus"), col("track_id"))).alias("unique_vehicles"),
                        sum(when(col("is_entering"), 1).otherwise(0)).alias("entries"),
                        sum(when(col("is_exiting"), 1).otherwise(0)).alias("exits"),
                        avg(when(col("class_name") == "person", 
                               unix_timestamp("timestamp")).otherwise(None)).alias("avg_timestamp")
                    )
                    .withColumn("minute_start", col("minute.start"))
                    .withColumn("traffic_density", col("unique_tracks") / 100)  # Normalize by zone size
                    .drop("minute"))
    
    return zone_metrics


def write_enhanced_metrics_to_postgres(df, epoch_id):
    """Write enhanced metrics to PostgreSQL"""
    
    # Convert to Pandas for easier database operations
    pdf = df.toPandas()
    
    if not pdf.empty:
        try:
            # Import here to avoid Spark serialization issues
            from utils.db_connector import DatabaseConnector
            
            db = DatabaseConnector()
            
            for _, row in pdf.iterrows():
                metrics_data = {
                    'minute': row['minute_start'],
                    'camera_id': row['camera_id'],
                    'zone_id': row['zone_id'],
                    'zone_name': row['zone_name'],
                    'unique_persons': int(row['unique_persons']),
                    'unique_vehicles': int(row['unique_vehicles']),
                    'entries': int(row['entries']),
                    'exits': int(row['exits']),
                    'traffic_density': float(row['traffic_density'])
                }
                
                db.upsert_zone_metrics(metrics_data)
            
            db.close()
            print(f"Epoch {epoch_id}: Wrote {len(pdf)} enhanced metrics to PostgreSQL")
            
        except Exception as e:
            print(f"Epoch {epoch_id}: Error writing to PostgreSQL: {e}")


def write_heatmap_to_parquet(df, epoch_id):
    """Write heatmap data to Parquet files"""
    
    # Write to partitioned Parquet files
    (df.write
       .mode("append")
       .partitionBy("class_name", "date")
       .parquet("data/lake/heatmap_data"))
    
    print(f"Epoch {epoch_id}: Wrote heatmap data to Parquet")


def write_anomalies_to_parquet(df, epoch_id):
    """Write anomaly data to Parquet files"""
    
    # Write to partitioned Parquet files
    (df.write
       .mode("append")
       .partitionBy("anomaly_type", "class_name")
       .parquet("data/lake/anomaly_data"))
    
    print(f"Epoch {epoch_id}: Wrote anomaly data to Parquet")


def main():
    """Main enhanced analytics streaming job"""
    
    # Configuration
    kafka_bootstrap = "localhost:9092"
    checkpoint_location = "/tmp/checkpoints/enhanced_analytics"
    
    # Create Spark session
    spark = create_spark_session("EnhancedAnalytics")
    
    try:
        # Process tracks stream
        tracks_df = process_enhanced_stream(spark, kafka_bootstrap)
        
        # Calculate enhanced metrics
        zone_metrics = aggregate_enhanced_metrics(tracks_df)
        dwell_metrics = calculate_dwell_time_metrics(tracks_df)
        anomalies = detect_anomalies(tracks_df)
        heatmap_data = generate_heatmap_data(tracks_df)
        flow_patterns = calculate_flow_patterns(tracks_df)
        
        # Write zone metrics to PostgreSQL
        postgres_query = (zone_metrics
                         .writeStream
                         .foreachBatch(write_enhanced_metrics_to_postgres)
                         .outputMode("update")
                         .trigger(Trigger.ProcessingTime("1 minute"))
                         .start())
        
        # Write heatmap data to Parquet
        heatmap_query = (heatmap_data
                        .writeStream
                        .foreachBatch(write_heatmap_to_parquet)
                        .outputMode("update")
                        .trigger(Trigger.ProcessingTime("1 minute"))
                        .start())
        
        # Write anomaly data to Parquet
        anomaly_query = (anomalies
                        .writeStream
                        .foreachBatch(write_anomalies_to_parquet)
                        .outputMode("update")
                        .trigger(Trigger.ProcessingTime("1 minute"))
                        .start())
        
        # Wait for termination
        spark.streams.awaitAnyTermination()
        
    except KeyboardInterrupt:
        print("Stopping enhanced analytics job...")
        spark.stop()
    except Exception as e:
        print(f"Error in enhanced analytics job: {e}")
        spark.stop()
        sys.exit(1)


if __name__ == "__main__":
    main()
