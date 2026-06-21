from pydantic import BaseModel, Field
from typing import Optional
from app.schemas.hotspot import TimeBinEnum

class ForecastResponse(BaseModel):
    dynamic_zone_id: str
    display_name: Optional[str] = None
    landmark_tag: Optional[str] = None
    time_bin: TimeBinEnum
    predicted_choke_score: float
    predicted_risk_level: str
    centroid_latitude: float = Field(alias="center_latitude")
    centroid_longitude: float = Field(alias="center_longitude")
    road_capacity_constraint: float

    class Config:
        populate_by_name = True
