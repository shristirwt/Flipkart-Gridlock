import logging
import string
import pandas as pd
import numpy as np
import hdbscan
from typing import Dict, Any, List
from dataclasses import dataclass

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - [%(name)s] - %(message)s'
)
logger = logging.getLogger("SpatioTemporalEngine")

@dataclass
class ClusteringConfig:
    """Configuration parameters for HDBSCAN clustering."""
    min_cluster_size: int = 50
    min_samples: int = 15
    metric: str = 'haversine'
    cluster_selection_method: str = 'eom'

class SpatioTemporalDataEngine:
    """
    Offline Data Engine for cleaning, time-binning, and spatio-temporal 
    clustering of parking violation data.
    """
    
    TIME_BINS = {
        "Morning Rush": range(7, 11),   # 07:00 - 10:59
        "Midday": range(11, 16),        # 11:00 - 15:59
        "Evening Rush": range(16, 21),  # 16:00 - 20:59
        "Night": list(range(21, 24)) + list(range(0, 7)) # 21:00 - 06:59
    }
    
    def __init__(self, config: ClusteringConfig):
        self.config = config

    def _get_zone_label(self, cluster_id: int) -> str:
        """
        Converts a numeric cluster ID into an alphabetical zone identifier (A, B... Z, AA, AB...).
        Noise points (-1) are returned as 'Noise'.
        """
        if cluster_id == -1:
            return "Noise"
            
        label = ""
        index = cluster_id
        while index >= 0:
            label = string.ascii_uppercase[index % 26] + label
            index = index // 26 - 1
        return f"Zone {label}"

    def ingest_and_clean(self, filepath: str) -> pd.DataFrame:
        """
        Loads the dataset, filters for approved status, converts UTC timestamps to IST, 
        and extracts the accurate local hour.
        """
        logger.info(f"Initiating data ingestion from {filepath}")
        try:
            df = pd.read_csv(filepath)
        except Exception as e:
            logger.error(f"Failed to read file {filepath}: {e}")
            raise

        initial_count = len(df)
        logger.info(f"Initial record count: {initial_count}")

        # Ensure required columns exist (removed violation_hour from required since we build it now)
        required_cols = ['validation_status', 'latitude', 'longitude', 'created_datetime']
        missing_cols = [col for col in required_cols if col not in df.columns]
        if missing_cols:
            raise ValueError(f"Missing required columns in dataset: {missing_cols}")

        # 1. Filter by validation status
        df_clean = df[df['validation_status'].astype(str).str.lower() == 'approved'].copy()
        approved_count = len(df_clean)
        logger.info(f"Removed {initial_count - approved_count} records failing 'approved' status check.")

        # 2. Timezone Conversion (UTC -> IST)
        logger.info("Converting UTC timestamps to Asia/Kolkata (IST)...")
        # Parse the string into a timezone-aware pandas datetime object
        df_clean['created_datetime'] = pd.to_datetime(df_clean['created_datetime'], utc=True)
        
        # Convert to Indian Standard Time
        df_clean['created_datetime_ist'] = df_clean['created_datetime'].dt.tz_convert('Asia/Kolkata')
        
        # Extract the correct local hour for the time bins
        df_clean['violation_hour'] = df_clean['created_datetime_ist'].dt.hour

        # 3. Drop nulls in clustering features
        df_clean = df_clean.dropna(subset=['latitude', 'longitude', 'violation_hour'])
        final_count = len(df_clean)
        logger.info(f"Removed {approved_count - final_count} records with null coordinates or hours.")
        
        return df_clean

    def engineer_time_bins(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Maps violation_hour to categorical time bins based on operational shifts.
        """
        logger.info("Engineering time-bin features.")
        
        # Boundary Validation
        invalid_hours = df[~df['violation_hour'].between(0, 23)]
        if not invalid_hours.empty:
            logger.warning(f"Found {len(invalid_hours)} records with invalid violation_hour. Dropping them.")
            df = df[df['violation_hour'].between(0, 23)]

        # Reverse mapping for efficient pandas apply
        hour_to_bin = {}
        for bin_name, hours in self.TIME_BINS.items():
            for h in hours:
                hour_to_bin[h] = bin_name

        df['time_bin'] = df['violation_hour'].map(hour_to_bin)
        
        # Sanity check to ensure no unmapped hours
        unmapped = df['time_bin'].isna().sum()
        if unmapped > 0:
            raise ValueError(f"Failed to map {unmapped} records to a time bin. Check shift definitions.")

        return df

    def run_spatio_temporal_clustering(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Executes HDBSCAN clustering independently for each time bin.
        """
        logger.info("Initiating independent clustering per time bin.")
        processed_frames = []

        for current_bin in df['time_bin'].unique():
            logger.info(f"Clustering subset for shift: {current_bin}")
            
            # Isolate data for the current time bin
            bin_mask = df['time_bin'] == current_bin
            bin_df = df[bin_mask].copy()
            
            if len(bin_df) < self.config.min_samples:
                logger.warning(f"Insufficient data ({len(bin_df)} rows) in {current_bin} to cluster. Marking as noise.")
                bin_df['cluster_label'] = -1
                bin_df['dynamic_zone_id'] = f"Noise - {current_bin}"
                processed_frames.append(bin_df)
                continue

            # Haversine metric requires coordinates in radians
            coordinates = np.radians(bin_df[['latitude', 'longitude']])
            
            clusterer = hdbscan.HDBSCAN(
                min_cluster_size=self.config.min_cluster_size,
                min_samples=self.config.min_samples,
                metric=self.config.metric,
                cluster_selection_method=self.config.cluster_selection_method
            )
            
            cluster_labels = clusterer.fit_predict(coordinates)
            bin_df['cluster_label'] = cluster_labels
            
            # Generate human-readable dynamic zone identifiers
            zone_identifiers = [
                f"{self._get_zone_label(label)} - {current_bin}" if label != -1 else f"Noise - {current_bin}"
                for label in cluster_labels
            ]
            bin_df['dynamic_zone_id'] = zone_identifiers
            
            unique_clusters = len(set(cluster_labels)) - (1 if -1 in cluster_labels else 0)
            logger.info(f"Identified {unique_clusters} distinct zones in {current_bin}.")
            
            processed_frames.append(bin_df)

        # Recombine all time bins
        final_df = pd.concat(processed_frames, ignore_index=True)
        return final_df

    def execute_pipeline(self, input_path: str, output_path: str) -> None:
        """
        Orchestrates the end-to-end data engine pipeline.
        """
        try:
            df = self.ingest_and_clean(input_path)
            df = self.engineer_time_bins(df)
            df_clustered = self.run_spatio_temporal_clustering(df)
            
            logger.info(f"Exporting processed dataset to {output_path}")
            df_clustered.to_csv(output_path, index=False)
            logger.info("Pipeline execution completed successfully.")
            
        except Exception as e:
            logger.error(f"Pipeline execution failed: {e}")
            raise

if __name__ == "__main__":
    # Dependency Injection of Configuration
    config = ClusteringConfig(
        min_cluster_size=50,
        min_samples=15
    )
    
    engine = SpatioTemporalDataEngine(config)
    engine.execute_pipeline(
        input_path="./dataset/traffic_dataset.csv",
        output_path="./dataset/spatio_temporal_hotspots.csv"
    )