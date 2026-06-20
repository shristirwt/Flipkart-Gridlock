from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import json

app = FastAPI(
    title="Traffic Hotspot API",
    description="Backend engine for the Parking Congestion Dashboard",
    version="1.0.0"
)

# CRITICAL: Allow Streamlit to talk to FastAPI
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # In production, restrict this to Streamlit's URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Load the database into memory when the server starts
def load_data():
    try:
        with open("final_hotspots.json", "r") as file:
            return json.load(file)
    except FileNotFoundError:
        return []

HOTSPOT_DATA = load_data()

@app.get("/")
def read_root():
    return {"status": "Online", "total_zones_loaded": len(HOTSPOT_DATA)}

@app.get("/api/v1/hotspots")
def get_all_hotspots():
    """Returns all map coordinates and scores for the main dashboard."""
    if not HOTSPOT_DATA:
        raise HTTPException(status_code=404, detail="Database not found")
    return HOTSPOT_DATA

@app.get("/api/v1/hotspots/{zone_id}")
def get_hotspot_details(zone_id: int):
    """Returns specific data for a single clicked zone."""
    for zone in HOTSPOT_DATA:
        if zone["zone_id"] == zone_id:
            return zone
    raise HTTPException(status_code=404, detail="Zone ID not found")