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
    display_name: Optional[str] = Field(None, description="Police-facing landmark label for the zone.")
    time_bin: TimeBinEnum
    choke_score: float = Field(..., description="Calculated severity score (0-100).")
    centroid_latitude: float
    centroid_longitude: float
    hotspot_rank: Optional[int] = Field(None, description="Rank based on choke score severity.")
    estimated_speed_kmph: Optional[float] = Field(None, description="Dataset-derived traffic flow proxy.")
    congestion_impact: Optional[str] = Field(None, description="Human-readable impact band.")
    landmark_tag: Optional[str] = Field(None, description="Nearest dataset-derived junction or location tag.")
    enforcement_priority: Optional[str] = Field(None, description="Recommended enforcement priority.")
    feedback_status: Optional[str] = Field(None, description="Current enforcement feedback state.")

class MetricsResponse(BaseModel):
    dynamic_zone_id: str
    display_name: Optional[str] = None
    time_bin: TimeBinEnum
    choke_score: float
    road_capacity_constraint: float
    time_bin_duration: float
    weighted_vehicle_load: float
    vehicle_breakdown: Dict[str, int] = Field(..., description="Count of vehicles by type.")
    estimated_speed_kmph: Optional[float] = None
    congestion_impact: Optional[str] = None
    landmark_tag: Optional[str] = None
    enforcement_priority: Optional[str] = None
    feedback_status: Optional[str] = None

class PatrolStop(BaseModel):
    sequence: int
    dynamic_zone_id: str
    display_name: Optional[str] = None
    time_bin: TimeBinEnum
    choke_score: float
    centroid_latitude: float
    centroid_longitude: float
    landmark_tag: Optional[str] = None
    enforcement_priority: Optional[str] = None

class PatrolRouteResponse(BaseModel):
    time_bin: TimeBinEnum
    stop_count: int
    total_priority_score: float
    stops: List[PatrolStop]
    path: List[List[float]] = Field(..., description="[longitude, latitude] coordinates for map rendering.")

class EnforcementFeedbackRequest(BaseModel):
    status: str = Field(..., description="Assigned, Cleared, Escalated, or Monitor.")
    notes: Optional[str] = Field(None, description="Optional patrol observation.")

class EnforcementFeedbackResponse(BaseModel):
    dynamic_zone_id: str
    time_bin: TimeBinEnum
    feedback_status: str
    feedback_notes: Optional[str] = None
