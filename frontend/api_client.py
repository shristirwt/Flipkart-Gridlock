import requests
import streamlit as st
import pandas as pd
from config import API_BASE_URL, get_severity_attributes

@st.cache_data(ttl=60, show_spinner=False)
def fetch_hotspots(time_bin: str) -> pd.DataFrame:
    """Fetches hotspots from FastAPI and formats them for Pydeck."""
    try:
        response = requests.get(f"{API_BASE_URL}/hotspots", params={"time_bin": time_bin})
        response.raise_for_status()
        data = response.json()
        
        if not data:
            return pd.DataFrame()
            
        df = pd.DataFrame(data)
        if "display_name" not in df.columns:
            df["display_name"] = df["dynamic_zone_id"]
        
        # Apply severity configuration dynamically
        df[['severity', 'color', 'radius']] = df.apply(
            lambda row: pd.Series(get_severity_attributes(row['choke_score'])), axis=1
        )
        return df
        
    except requests.exceptions.RequestException as e:
        st.error(f"API Connection Failed: {e}")
        return pd.DataFrame()

@st.cache_data(ttl=60, show_spinner=False)
def fetch_zone_metrics(zone_id: str, time_bin: str) -> dict:
    """Fetches deep metrics for a specific zone."""
    try:
        response = requests.get(f"{API_BASE_URL}/metrics/{zone_id}", params={"time_bin": time_bin})
        if response.status_code == 404:
            return {}
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        st.error(f"Failed to fetch metrics: {e}")
        return {}

@st.cache_data(ttl=60, show_spinner=False)
def fetch_patrol_route(time_bin: str, limit: int = 5) -> dict:
    """Fetches the ranked patrol route for high-impact zones."""
    try:
        response = requests.get(
            f"{API_BASE_URL}/patrol-route",
            params={"time_bin": time_bin, "limit": limit}
        )
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        st.error(f"Failed to fetch patrol route: {e}")
        return {}

def submit_feedback(zone_id: str, time_bin: str, status: str, notes: str = "") -> dict:
    """Submits enforcement feedback for the selected hotspot."""
    try:
        response = requests.post(
            f"{API_BASE_URL}/feedback/{zone_id}",
            params={"time_bin": time_bin},
            json={"status": status, "notes": notes or None}
        )
        response.raise_for_status()
        fetch_hotspots.clear()
        fetch_zone_metrics.clear()
        fetch_patrol_route.clear()
        return response.json()
    except requests.exceptions.RequestException as e:
        st.error(f"Failed to submit feedback: {e}")
        return {}
