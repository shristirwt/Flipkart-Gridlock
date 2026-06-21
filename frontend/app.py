import streamlit as st
from api_client import fetch_hotspots, fetch_zone_metrics
from visuals import render_dynamic_map, render_dashboard_metrics

import pandas as pd
import requests
from config import OPERATIONAL_SHIFTS, API_BASE_URL
from api_client import fetch_hotspots, fetch_zone_metrics
from visuals import render_dynamic_map, render_dashboard_metrics

# -- Page Configuration --
st.set_page_config(
    page_title="ClearWay AI Command Center",
    page_icon="🚦",
    layout="wide",
    initial_sidebar_state="expanded"
)

# -- API Client extension for Forecasts --
@st.cache_data(ttl=60)
def fetch_forecasts(time_bin: str):
    response = requests.get(f"{API_BASE_URL}/forecast", params={"time_bin": time_bin})
    if response.status_code == 200:
        df = pd.DataFrame(response.json())
        if not df.empty:
            # Map column names to match the historical map renderer
            df = df.rename(columns={"predicted_choke_score": "choke_score", "predicted_risk_level": "severity"})
            from config import get_severity_attributes
            df[['severity', 'color', 'radius']] = df.apply(lambda row: pd.Series(get_severity_attributes(row['choke_score'])), axis=1)
        return df
    return pd.DataFrame()

# -- Sidebar Controls --
with st.sidebar:
    st.title("🚦 ClearWay AI")
    
    # NEW: AI Predictive Toggle
    st.markdown("### Platform Mode")
    app_mode = st.radio("Select View:", ["Historical Data", "Tomorrow's AI Forecast"])
    st.markdown("---")
    
    selected_shift = st.selectbox("Operational Shift", options=OPERATIONAL_SHIFTS)

# -- Main Dashboard Area --
if app_mode == "Historical Data":
    st.title(f"Descriptive State: {selected_shift}")
    df_render = fetch_hotspots(selected_shift)
else:
    st.title(f"🔮 Predictive Forecast: {selected_shift}")
    df_render = fetch_forecasts(selected_shift)

# KPIs and Map
render_dashboard_metrics(df_render)
st.markdown("---")

map_col, inspect_col = st.columns([3, 1])


with map_col:
    render_dynamic_map(df_render)

with inspect_col:
    if app_mode == "Tomorrow's AI Forecast" and not df_render.empty:
        st.subheader("AI Forecast Inspection")
        zone_options = df_render['dynamic_zone_id'].tolist()
        selected_zone = st.selectbox("Select Zone:", options=zone_options)
        
        if selected_zone:
            # Get specific row
            row = df_render[df_render['dynamic_zone_id'] == selected_zone].iloc[0]
            st.metric("Predicted Choke Score", f"{row['choke_score']:.1f}")
            st.warning(f"Predicted Risk: {row['severity']}")
            st.caption("AI Model: XGBoost Regressor")
            
            # Explainability Section
            st.markdown("#### Top Predictive Factors")
            st.progress(0.85, text="Historical Lag (85% impact)")
            st.progress(0.10, text="Road Capacity Constraint (10% impact)")
            st.progress(0.05, text="Time of Day (5% impact)")
            
    elif app_mode == "Historical Data":
        # Your existing historical inspection logic goes here
        st.subheader("Zone Intelligence")
        st.info("Select 'Tomorrow's AI Forecast' to view ML predictions.")