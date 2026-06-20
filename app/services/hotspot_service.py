from typing import List, Optional
from fastapi import HTTPException
from app.schemas.hotspot import TimeBinEnum, HotspotResponse, MetricsResponse
from app.db.repository import HotspotRepository

class HotspotService:
    def __init__(self, repository: HotspotRepository):
        self.repo = repository

    def get_hotspots(self, time_bin: Optional[TimeBinEnum]) -> List[HotspotResponse]:
        data = self.repo.get_all()
        
        # Filter by time_bin if provided
        if time_bin:
            data = [d for d in data if d.get("time_bin") == time_bin.value]
            
        # Sort by choke score descending to assign ranks
        data_sorted = sorted(data, key=lambda x: x.get("choke_score", 0), reverse=True)
        
        responses = []
        for rank, record in enumerate(data_sorted, start=1):
            responses.append(
                HotspotResponse(
                    dynamic_zone_id=record["dynamic_zone_id"],
                    time_bin=record["time_bin"],
                    choke_score=record["choke_score"],
                    # Note: Assumes Phase 2 injected coords, or defaults to 0.0 if omitted
                    centroid_latitude=record.get("center_latitude", 12.9716), 
                    centroid_longitude=record.get("center_longitude", 77.5946),
                    hotspot_rank=rank
                )
            )
        return responses

    def get_zone_metrics(self, zone_id: str, time_bin: TimeBinEnum) -> MetricsResponse:
        record = self.repo.get_by_zone_and_time(zone_id, time_bin.value)
        
        if not record:
            raise HTTPException(
                status_code=404, 
                detail=f"Metrics not found for zone '{zone_id}' during '{time_bin.value}'."
            )
            
        return MetricsResponse(
            dynamic_zone_id=record["dynamic_zone_id"],
            time_bin=record["time_bin"],
            choke_score=record["choke_score"],
            road_capacity_constraint=record["road_capacity_constraint"],
            time_bin_duration=record["time_bin_duration"],
            weighted_vehicle_load=record["weighted_vehicle_load"],
            vehicle_breakdown=record.get("vehicle_type_counts", {})
        )