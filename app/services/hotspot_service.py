from math import asin, cos, exp, radians, sin, sqrt
from typing import Dict, List, Optional
from fastapi import HTTPException
from app.schemas.hotspot import (
    EnforcementFeedbackResponse,
    MetricsResponse,
    PatrolRouteResponse,
    PatrolStop,
    HotspotResponse,
    TimeBinEnum,
)
from app.db.repository import HotspotRepository

class HotspotService:
    def __init__(self, repository: HotspotRepository):
        self.repo = repository

    def _display_name(self, record: Dict) -> str:
        landmark = (
            record.get("landmark_tag")
            or record.get("junction_name")
            or record.get("police_station")
            or "Dataset zone centroid"
        )
        lat = float(record.get("center_latitude", record.get("centroid_latitude", 0)) or 0)
        lon = float(record.get("center_longitude", record.get("centroid_longitude", 0)) or 0)
        return f"{landmark} ({lat:.4f}, {lon:.4f}) | {record.get('time_bin', '')}"

    def _impact_fields(self, record: Dict) -> Dict:
        score = float(record.get("choke_score", 0))
        capacity = float(record.get("road_capacity_constraint", 10) or 10)
        duration = float(record.get("time_bin_duration", 1) or 1)
        weighted_load = float(record.get("weighted_vehicle_load", 0) or 0)
        pressure = weighted_load / max(capacity * duration, 1)
        free_flow_speed = 48 if capacity >= 40 else 38 if capacity >= 25 else 30 if capacity >= 15 else 24
        estimated_speed = max(3.0, free_flow_speed * exp(-0.17 * pressure))

        if score >= 80:
            impact = "Severe flow restriction"
            priority = "Immediate enforcement"
        elif score >= 60:
            impact = "High delay risk"
            priority = "High priority patrol"
        elif score >= 40:
            impact = "Moderate slowdown"
            priority = "Scheduled patrol"
        else:
            impact = "Low observed impact"
            priority = "Monitor"

        landmark = (
            record.get("landmark_tag")
            or record.get("junction_name")
            or record.get("police_station")
            or "Dataset zone centroid"
        )

        return {
            "estimated_speed_kmph": round(estimated_speed, 1),
            "congestion_impact": impact,
            "landmark_tag": landmark,
            "enforcement_priority": priority,
            "feedback_status": record.get("feedback_status", "Pending patrol action"),
        }

    def _distance_km(self, a: Dict, b: Dict) -> float:
        lat1 = radians(float(a.get("center_latitude", a.get("centroid_latitude", 0))))
        lon1 = radians(float(a.get("center_longitude", a.get("centroid_longitude", 0))))
        lat2 = radians(float(b.get("center_latitude", b.get("centroid_latitude", 0))))
        lon2 = radians(float(b.get("center_longitude", b.get("centroid_longitude", 0))))
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        h = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
        return 6371 * 2 * asin(sqrt(h))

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
                    display_name=self._display_name(record),
                    time_bin=record["time_bin"],
                    choke_score=record["choke_score"],
                    # Note: Assumes Phase 2 injected coords, or defaults to 0.0 if omitted
                    centroid_latitude=record.get("center_latitude", 12.9716), 
                    centroid_longitude=record.get("center_longitude", 77.5946),
                    hotspot_rank=rank,
                    **self._impact_fields(record)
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
            display_name=self._display_name(record),
            time_bin=record["time_bin"],
            choke_score=record["choke_score"],
            road_capacity_constraint=record["road_capacity_constraint"],
            time_bin_duration=record["time_bin_duration"],
            weighted_vehicle_load=record["weighted_vehicle_load"],
            vehicle_breakdown=record.get("vehicle_type_counts", {}),
            **self._impact_fields(record)
        )

    def get_patrol_route(self, time_bin: TimeBinEnum, limit: int = 5) -> PatrolRouteResponse:
        data = [d for d in self.repo.get_all() if d.get("time_bin") == time_bin.value]
        ranked = sorted(data, key=lambda x: x.get("choke_score", 0), reverse=True)[:limit]

        if not ranked:
            raise HTTPException(status_code=404, detail=f"No hotspots found for '{time_bin.value}'.")

        remaining = ranked[:]
        route = [remaining.pop(0)]
        while remaining:
            current = route[-1]
            next_stop = min(remaining, key=lambda item: self._distance_km(current, item))
            route.append(next_stop)
            remaining.remove(next_stop)

        stops = []
        path = []
        for sequence, record in enumerate(route, start=1):
            fields = self._impact_fields(record)
            lat = record.get("center_latitude", 12.9716)
            lon = record.get("center_longitude", 77.5946)
            path.append([lon, lat])
            stops.append(
                PatrolStop(
                    sequence=sequence,
                    dynamic_zone_id=record["dynamic_zone_id"],
                    display_name=self._display_name(record),
                    time_bin=record["time_bin"],
                    choke_score=record["choke_score"],
                    centroid_latitude=lat,
                    centroid_longitude=lon,
                    landmark_tag=fields["landmark_tag"],
                    enforcement_priority=fields["enforcement_priority"],
                )
            )

        return PatrolRouteResponse(
            time_bin=time_bin,
            stop_count=len(stops),
            total_priority_score=round(sum(s.choke_score for s in stops), 2),
            stops=stops,
            path=path,
        )

    def update_feedback(
        self,
        zone_id: str,
        time_bin: TimeBinEnum,
        status: str,
        notes: Optional[str] = None
    ) -> EnforcementFeedbackResponse:
        allowed = {"Assigned", "Cleared", "Escalated", "Monitor"}
        if status not in allowed:
            raise HTTPException(status_code=400, detail=f"Status must be one of: {', '.join(sorted(allowed))}.")

        record = self.repo.update_feedback(zone_id, time_bin.value, status, notes)
        if not record:
            raise HTTPException(
                status_code=404,
                detail=f"Hotspot '{zone_id}' not found during '{time_bin.value}'."
            )

        return EnforcementFeedbackResponse(
            dynamic_zone_id=record["dynamic_zone_id"],
            time_bin=record["time_bin"],
            feedback_status=record["feedback_status"],
            feedback_notes=record.get("feedback_notes"),
        )
