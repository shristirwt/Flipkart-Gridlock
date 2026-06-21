import os
import logging
import pandas as pd
import numpy as np
import osmnx as ox
from typing import Dict, Any
from dataclasses import dataclass, field
import time
# import geopandas as gpd
# from shapely.geometry import Point

# Configure Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - [%(name)s] - %(message)s'
)
logger = logging.getLogger("Phase2_ChokeScoring")

@dataclass
class ScoringConfig:
    """Centralized configuration for scoring parameters and weights."""
    
    # Graph caching parameters
    graph_place: str = "Bengaluru, Karnataka, India"
    graph_network_type: str = "drive"
    graph_filepath: str = "bengaluru_network.graphml"
    
    # Time bin durations (H_t) in hours
    time_bin_durations: Dict[str, float] = field(default_factory=lambda: {
        "Morning Rush": 4.0,
        "Midday": 5.0,
        "Evening Rush": 5.0,
        "Night": 10.0
    })
    
    # Vehicle congestion weights (W_v)
    vehicle_weights: Dict[str, float] = field(default_factory=lambda: {
        'TANKER': 5.0, 'HGV': 4.5, 'LORRY/GOODS VEHICLE': 4.0, 
        'PRIVATE BUS': 4.0, 'BUS (BMTC/KSRTC)': 4.0, 'MAXI-CAB': 3.0, 
        'TEMPO': 2.5, 'TRACTOR': 2.5, 'CAR': 2.0, 'JEEP': 2.0, 'VAN': 2.0, 
        'PASSENGER AUTO': 1.0, 'GOODS AUTO': 1.5, 'SCOOTER': 0.3, 
        'MOTOR CYCLE': 0.3, 'MOPED': 0.2
    })
    
    # Default weight for unmapped vehicle types
    default_vehicle_weight: float = 1.0
    
    # Road capacity constraints (R_z) based on OSM 'highway' tags
    road_capacities: Dict[str, float] = field(default_factory=lambda: {
        'trunk': 50.0, 'trunk_link': 45.0, 'primary': 40.0, 
        'primary_link': 35.0, 'secondary': 30.0, 'secondary_link': 25.0, 
        'tertiary': 20.0, 'tertiary_link': 15.0, 'residential': 10.0, 
        'unclassified': 10.0
    })
    
    # Default capacity for unmapped or null road types
    default_road_capacity: float = 10.0


class RoadNetworkManager:
    """Manages OSMnx graph acquisition, caching, and spatial queries."""
    
    def __init__(self, config: ScoringConfig):
        self.config = config
        self.G = self._acquire_graph()

    def _acquire_graph(self) -> Any:
        """Loads the graph from local cache or downloads it if missing."""
        if os.path.exists(self.config.graph_filepath):
            logger.info(f"Loading cached road network from {self.config.graph_filepath}")
            return ox.load_graphml(self.config.graph_filepath)
        
        logger.info(f"Downloading road network for {self.config.graph_place}. This may take a while...")
        G = ox.graph_from_place(
            self.config.graph_place, 
            network_type=self.config.graph_network_type
        )
        logger.info(f"Saving downloaded network to {self.config.graph_filepath}")
        ox.save_graphml(G, self.config.graph_filepath)
        return G

    def get_zone_capacity(self, lats: pd.Series, lons: pd.Series) -> pd.Series:
        """Finds road capacity using hyper-fast nearest-node mapping."""
        logger.info("Executing ultra-fast node-based spatial augmentation...")
        
        # 1. Find the nearest intersection/node (Executes in milliseconds via BallTree)
        t0 = time.time()
        nearest_nodes = ox.nearest_nodes(self.G, X=lons.values, Y=lats.values)
        logger.info(f"BallTree spatial index & mapping completed in {time.time() - t0:.4f} seconds.")
        
        capacities = []
        
        total_nodes = len(nearest_nodes)
        
        for idx, node_id in enumerate(nearest_nodes):
            # Instrumentation: Print a heartbeat every 500 iterations to prove it's not frozen
            if idx % 500 == 0 and idx > 0:
                logger.info(f"Processed {idx}/{total_nodes} nodes...")
                
            edges = self.G.out_edges(node_id, data=True)
            
            # If it's a dead-end with no out_edges, grab the incoming roads
            if not edges:
                edges = self.G.in_edges(node_id, data=True)
                
            # If completely isolated (rare), apply default capacity
            if not edges:
                capacities.append(self.config.default_road_capacity)
                continue
                
            # 3. Grab the first connected road to check its capacity
            _, _, edge_data = list(edges)[0]
            
            hw_type = edge_data.get('highway', 'unclassified')
            
            # Unwrap lists if multiple tags exist on the same road
            if isinstance(hw_type, list):
                hw_type = hw_type
                
            hw_type = str(hw_type)
            capacity = self.config.road_capacities.get(hw_type, self.config.default_road_capacity)
            capacities.append(capacity)
            
        return pd.Series(capacities, index=lats.index)


class DynamicChokeScorer:
    """Computes time-aware choke scores for spatial zones."""
    
    def __init__(self, config: ScoringConfig, network_manager: RoadNetworkManager):
        self.config = config
        self.network = network_manager

    def compute_scores(self, df: pd.DataFrame) -> pd.DataFrame:
        """Executes the contextual augmentation and mathematical scoring workflow."""
        logger.info("Initiating dynamic choke score computation.")
        
        # 1. Filter out noise points explicitly (assuming Phase 1 labelled them with 'Noise')
        valid_zones = df[~df['dynamic_zone_id'].str.contains("Noise", na=False)].copy()
        
        if valid_zones.empty:
            raise ValueError("No valid dynamic zones found. All points evaluated as noise.")

        # 2. Extract Zone Centroids
        logger.info("Calculating zone centroids.")
        centroids = valid_zones.groupby('dynamic_zone_id').agg(
            center_latitude=('latitude', 'mean'),
            center_longitude=('longitude', 'mean'),
            police_station=('police_station', lambda x: x.dropna().mode().iat[0] if not x.dropna().mode().empty else None),
            junction_name=('junction_name', lambda x: x.dropna().mode().iat[0] if not x.dropna().mode().empty else None),
            location=('location', lambda x: x.dropna().mode().iat[0] if not x.dropna().mode().empty else None),
            time_bin=('time_bin', 'first') # Time bin is consistent within a dynamic zone
        ).reset_index()
        centroids['landmark_tag'] = centroids.apply(
            lambda row: row['junction_name']
            if pd.notna(row['junction_name']) and str(row['junction_name']).lower() != 'no junction'
            else row['police_station'] if pd.notna(row['police_station'])
            else row['location'],
            axis=1
        )

        # 3. Contextual Augmentation (R_z)
        centroids['road_capacity_constraint'] = self.network.get_zone_capacity(
            centroids['center_latitude'], 
            centroids['center_longitude']
        )
        
        # 4. Map Time Bin Durations (H_t)
        centroids['time_bin_duration'] = centroids['time_bin'].map(self.config.time_bin_durations)

        # 5. Calculate Dynamic Vehicle Loads
        logger.info("Aggregating dynamic vehicle counts and calculating weighted load.")
        
        def calculate_load_and_counts(group: pd.DataFrame) -> pd.Series:
            counts = group['vehicle_type'].value_counts()
            
            load = sum(
                count * self.config.vehicle_weights.get(v_type.upper(), self.config.default_vehicle_weight)
                for v_type, count in counts.items()
            )
            return pd.Series({
                'vehicle_type_counts': counts.to_dict(),
                'weighted_vehicle_load': load
            })

        vehicle_stats = valid_zones.groupby('dynamic_zone_id').apply(calculate_load_and_counts).reset_index()
        
        # 6. Merge Data for Scoring
        final_df = pd.merge(centroids, vehicle_stats, on='dynamic_zone_id')
        
        # 7. Apply Mathematical Choke Score Formula
        logger.info("Applying mathematically rigorous Choke Score calculation.")
        
        # Prevent division by zero mathematically
        denominator = final_df['road_capacity_constraint'] * final_df['time_bin_duration']
        denominator = denominator.replace(0, np.nan)
        
        raw_score = (final_df['weighted_vehicle_load'] / denominator) * 100
        
        # Cap at 100 and fill NaN (from division by zero) with 0
        final_df['choke_score'] = raw_score.clip(upper=100.0).fillna(0.0).round(2)
        
        # Select required output columns
        output_columns = [
            'dynamic_zone_id', 'time_bin', 'center_latitude', 'center_longitude', # <--- Added coords
            'landmark_tag', 'police_station', 'junction_name',
            'road_capacity_constraint', 'time_bin_duration', 'vehicle_type_counts', 
            'weighted_vehicle_load', 'choke_score'
        ]
        
        logger.info("Choke scoring workflow complete.")
        return final_df[output_columns]


if __name__ == "__main__":
    # Execution entry point
    config = ScoringConfig()
    network_manager = RoadNetworkManager(config)
    scorer = DynamicChokeScorer(config, network_manager)
    
    try:
        # Expected input from Phase 1 output
        input_filepath = "./dataset/spatio_temporal_hotspots.csv"
        output_filepath = "./dataset/dynamic_zone_scores.json"
        
        logger.info(f"Loading input data from {input_filepath}")
        df_input = pd.read_csv(input_filepath)
        
        scored_zones = scorer.compute_scores(df_input)
        
        logger.info(f"Exporting scored dataset to {output_filepath}")
        scored_zones.to_json(output_filepath, orient='records', indent=2)
        
        logger.info("Phase 2 Execution Successful.")
        
    except FileNotFoundError as e:
        logger.error(f"Input file missing: {e}. Please ensure Phase 1 has completed.")
    except Exception as e:
        logger.error(f"Execution failed: {e}")
