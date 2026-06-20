from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from app.schemas.hotspot import HotspotResponse, MetricsResponse, TimeBinEnum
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