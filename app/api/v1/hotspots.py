from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from app.schemas.hotspot import (
    EnforcementFeedbackRequest,
    EnforcementFeedbackResponse,
    HotspotResponse,
    MetricsResponse,
    PatrolRouteResponse,
    TimeBinEnum,
)
from app.services.hotspot_service import HotspotService
from app.api.dependencies import get_hotspot_service

router = APIRouter(tags=["Hotspots & Metrics"])

@router.get(
    "/hotspots", 
    response_model=List[HotspotResponse],
    summary="Retrieve Spatio-Temporal Hotspots"
)
def fetch_hotspots(
    time_bin: Optional[TimeBinEnum] = Query(None, description="Filter hotspots by operational shift."),
    service: HotspotService = Depends(get_hotspot_service)
):
    """Returns a ranked list of congestion hotspots. Optionally filterable by time bin."""
    return service.get_hotspots(time_bin)


@router.get(
    "/metrics/{zone_id}", 
    response_model=MetricsResponse,
    summary="Retrieve Zone-Specific Metrics"
)
def fetch_zone_metrics(
    zone_id: str,
    time_bin: TimeBinEnum = Query(..., description="The operational shift to query."),
    service: HotspotService = Depends(get_hotspot_service)
):
    """Returns the mathematically calculated choke score and vehicle breakdown for a specific zone and time."""
    return service.get_zone_metrics(zone_id, time_bin)


@router.get(
    "/patrol-route",
    response_model=PatrolRouteResponse,
    summary="Generate Ranked Patrol Route"
)
def fetch_patrol_route(
    time_bin: TimeBinEnum = Query(..., description="The operational shift to route."),
    limit: int = Query(5, ge=1, le=10, description="Number of high-impact hotspots to include."),
    service: HotspotService = Depends(get_hotspot_service)
):
    """Returns a nearest-neighbor route through the highest-impact enforcement zones."""
    return service.get_patrol_route(time_bin, limit)


@router.post(
    "/feedback/{zone_id}",
    response_model=EnforcementFeedbackResponse,
    summary="Record Enforcement Feedback"
)
def record_enforcement_feedback(
    zone_id: str,
    payload: EnforcementFeedbackRequest,
    time_bin: TimeBinEnum = Query(..., description="The operational shift being updated."),
    service: HotspotService = Depends(get_hotspot_service)
):
    """Records patrol feedback for a hotspot in memory during the current API session."""
    return service.update_feedback(zone_id, time_bin, payload.status, payload.notes)
