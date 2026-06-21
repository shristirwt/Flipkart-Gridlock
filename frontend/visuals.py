# frontend/visuals.py

import pydeck as pdk
import streamlit as st
import pandas as pd

def render_dynamic_map(df: pd.DataFrame, route_path=None):
    """Generates an interactive 3D Scatterplot using Pydeck."""
    
    # 1. Check if DataFrame is empty
    if df.empty:
        st.warning("No traffic hotspots recorded for this operational shift.")
        return

    # 2. ROBUSTNESS FIX: Normalize coordinate column names
    # Automatically fixes the mismatch between Phase 2 (center_) and Phase 4 (centroid_)
    if "center_latitude" in df.columns:
        df = df.rename(columns={"center_latitude": "centroid_latitude"})
    if "center_longitude" in df.columns:
        df = df.rename(columns={"center_longitude": "centroid_longitude"})

    # 3. SAFETY CHECK: Ensure we actually have the coordinates now
    if "centroid_latitude" not in df.columns:
        st.error("Data Format Error: The API did not return geographic coordinates.")
        st.write("Raw data received:", df.head(1)) # Helps with debugging if the API sent an error message
        return

    # Calculate map center dynamically
    center_lat = df["centroid_latitude"].mean()
    center_lon = df["centroid_longitude"].mean()

    view_state = pdk.ViewState(
        latitude=center_lat,
        longitude=center_lon,
        zoom=11.5,
        pitch=45,
        bearing=0
    )

    hotspot_layer = pdk.Layer(
        "ScatterplotLayer",
        data=df,
        get_position=["centroid_longitude", "centroid_latitude"],
        get_fill_color="color",
        get_radius="radius",
        pickable=True,
        auto_highlight=True,
        opacity=0.8
    )

    layers = [hotspot_layer]
    if route_path and len(route_path) > 1:
        route_layer = pdk.Layer(
            "PathLayer",
            data=[{"path": route_path}],
            get_path="path",
            get_color=[0, 180, 255, 220],
            width_min_pixels=4,
            rounded=True,
            pickable=False,
        )
        layers.append(route_layer)

    # Tooltip configuration mapping directly to the API response
    tooltip = {
        "html": "<b>Zone:</b> {display_name} <br/>"
                "<b>Severity:</b> {severity} <br/>"
                "<b>Choke Score:</b> {choke_score}",
        "style": {
            "backgroundColor": "steelblue",
            "color": "white"
        }
    }

    r = pdk.Deck(
        layers=layers,
        initial_view_state=view_state,
        map_style="mapbox://styles/mapbox/dark-v11",
        tooltip=tooltip
    )
    
    st.pydeck_chart(r)

def render_dashboard_metrics(df: pd.DataFrame):
    """Renders the top-level KPI cards."""
    if df.empty:
        return
        
    total_hotspots = len(df)
    critical_hotspots = len(df[df['severity'] == 'Critical'])
    avg_score = df['choke_score'].mean()
    max_score = df['choke_score'].max()

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Active Hotspots", total_hotspots)
    c2.metric("Critical Zones", critical_hotspots, delta_color="inverse")
    c3.metric("Avg Choke Score", f"{avg_score:.1f}")
    c4.metric("Max Choke Score", f"{max_score:.1f}")
