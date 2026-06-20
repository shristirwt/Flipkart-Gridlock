from enum import Enum
from typing import Dict, List, Optional
from pydantic import BaseModel, Field

class TimeBinEnum(str, Enum):
    MORNING_RUSH = "Morning Rush"
    MIDDAY = "Midday"
    EVENING_RUSH = "Evening Rush"
    NIGHT = "Night"

class HotspotResponse(BaseModel):
    dynamic_zone_id: str = Field(..., description="Unique identifier for the zone and time shift.")
    time_bin: TimeBinEnum
    choke_score: float = Field(..., description="Calculated severity score (0-100).")
    centroid_latitude: float
    centroid_longitude: float
    hotspot_rank: Optional[int] = Field(None, description="Rank based on choke score severity.")

class MetricsResponse(BaseModel):
    dynamic_zone_id: str
    time_bin: TimeBinEnum
    choke_score: float
    road_capacity_constraint: float
    time_bin_duration: float
    weighted_vehicle_load: float
    vehicle_breakdown: Dict[str, int] = Field(..., description="Count of vehicles by type.")