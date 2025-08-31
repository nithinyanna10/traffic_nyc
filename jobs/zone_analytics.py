#!/usr/bin/env python3
"""
Zone Analytics Spark Streaming Job
Processes enriched track data from Kafka and generates zone-based metrics
"""

import sys
import json
from datetime import datetime, timedelta
from typing import Dict, Any
from pyspark.sql import SparkSession
from pyspark.sql.functions import *
from pyspark.sql.types import *
from pyspark.sql.streaming import Trigger


def create_spark_session(app_name: str = "ZoneAnalytics") -> SparkSession:
    """Create and configure Spark session"""
    
    return (SparkSession.builder
            .appName(app_name)
            .config("spark.sql.streaming.checkpointLocation", "/tmp/checkpoints/zone_analytics")
            .config("spark.sql.adaptive.enabled", "true")
            .config("spark.sql.adaptive.coalescePartitions.enabled", "true")
            .config("spark.sql.adaptive.skewJoin.enabled", "true")
            .getOrCreate())


def define_schema() -> StructType:
    """Define schema for enriched track messages"""
    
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


def process_tracks_stream(spark: SparkSession, kafka_bootstrap: str):
    """Process enriched tracks stream from Kafka"""
    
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
    schema = define_schema()
    parsed_df = (tracks_df
                 .select(from_json(col("value").cast("string"), schema).alias("data"))
                 .select("data.*")
                 .withColumn("timestamp", to_timestamp("timestamp"))
                 .withColumn("minute", window("timestamp", "1 minute"))
                 .withWatermark("timestamp", "2 minutes"))
    
    return parsed_df


def aggregate_zone_metrics(tracks_df):
    """Aggregate tracks by zone and minute"""
    
    # Group by minute, camera, zone and aggregate
    zone_metrics = (tracks_df
                    .groupBy("minute", "camera_id", "zone_id", "zone_name")
                    .agg(
                        countDistinct("track_id").alias("unique_tracks"),
                        countDistinct(when(col("class_name") == "person", col("track_id"))).alias("unique_persons"),
                        countDistinct(when(col("class_name").isin("car", "truck", "bus"), col("track_id"))).alias("unique_cars"),
                        sum(when(col("is_entering"), 1).otherwise(0)).alias("entries"),
                        sum(when(col("is_exiting"), 1).otherwise(0)).alias("exits"),
                        avg(when(col("class_name") == "person", 
                               unix_timestamp("timestamp")).otherwise(None)).alias("avg_timestamp")
                    )
                    .withColumn("minute_start", col("minute.start"))
                    .drop("minute"))
    
    return zone_metrics


def write_to_postgres(df, epoch_id):
    """Write zone metrics to PostgreSQL"""
    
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
                    'unique_cars': int(row['unique_cars']),
                    'entries': int(row['entries']),
                    'exits': int(row['exits']),
                    'avg_dwell_seconds': float(row['avg_timestamp']) if pd.notna(row['avg_timestamp']) else None
                }
                
                db.upsert_zone_metrics(metrics_data)
            
            db.close()
            print(f"Epoch {epoch_id}: Wrote {len(pdf)} zone metrics to PostgreSQL")
            
        except Exception as e:
            print(f"Epoch {epoch_id}: Error writing to PostgreSQL: {e}")


def write_to_parquet(df, epoch_id):
    """Write zone metrics to Parquet files"""
    
    # Write to partitioned Parquet files
    (df.write
       .mode("append")
       .partitionBy("camera_id", "zone_id")
       .parquet("data/lake/zone_minute_metrics"))
    
    print(f"Epoch {epoch_id}: Wrote zone metrics to Parquet")


def main():
    """Main streaming job"""
    
    # Configuration
    kafka_bootstrap = "localhost:9092"
    checkpoint_location = "/tmp/checkpoints/zone_analytics"
    
    # Create Spark session
    spark = create_spark_session("ZoneAnalytics")
    
    try:
        # Process tracks stream
        tracks_df = process_tracks_stream(spark, kafka_bootstrap)
        
        # Aggregate zone metrics
        zone_metrics = aggregate_zone_metrics(tracks_df)
        
        # Write to PostgreSQL
        postgres_query = (zone_metrics
                         .writeStream
                         .foreachBatch(write_to_postgres)
                         .outputMode("update")
                         .trigger(Trigger.ProcessingTime("1 minute"))
                         .start())
        
        # Write to Parquet (optional)
        parquet_query = (zone_metrics
                        .writeStream
                        .foreachBatch(write_to_parquet)
                        .outputMode("update")
                        .trigger(Trigger.ProcessingTime("1 minute"))
                        .start())
        
        # Wait for termination
        spark.streams.awaitAnyTermination()
        
    except KeyboardInterrupt:
        print("Stopping streaming job...")
        spark.stop()
    except Exception as e:
        print(f"Error in streaming job: {e}")
        spark.stop()
        sys.exit(1)


if __name__ == "__main__":
    main()
