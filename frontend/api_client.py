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