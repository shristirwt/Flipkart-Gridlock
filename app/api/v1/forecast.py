from typing import List, Optional
from fastapi import APIRouter, HTTPException, Query
from app.schemas.forecast import ForecastResponse
from app.schemas.hotspot import TimeBinEnum
import app.main as main_app # Access the memory cache

router = APIRouter(tags=["Predictive Intelligence"])

@router.get("/forecast", response_model=List[ForecastResponse])
def get_forecasts(time_bin: Optional[TimeBinEnum] = None):
    data = main_app.FORECAST_DATA
    if time_bin:
        data = [d for d in data if d.get("time_bin") == time_bin.value]
    return data

@router.get("/forecast/{zone_id}", response_model=ForecastResponse)
def get_zone_forecast(zone_id: str, time_bin: TimeBinEnum):
    for record in main_app.FORECAST_DATA:
        if zone_id in record.get("dynamic_zone_id") and record.get("time_bin") == time_bin.value:
            return record
    raise HTTPException(status_code=404, detail="Forecast not found.")