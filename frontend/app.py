import streamlit as st
from config import OPERATIONAL_SHIFTS
from api_client import fetch_hotspots, fetch_zone_metrics
from visuals import render_dynamic_map, render_dashboard_metrics

# -- Page Configuration --
st.set_page_config(
    page_title="ClearWay AI Command Center",
    page_icon="🚦",
    layout="wide",
    initial_sidebar_state="expanded"
)

# -- Initialization --
if "selected_shift" not in st.session_state:
    st.session_state.selected_shift = OPERATIONAL_SHIFTS[0]

# -- Sidebar Controls --
with st.sidebar:
    st.title("🚦 ClearWay AI")
    st.markdown("### Operational Controls")
    
    selected_shift = st.selectbox(
        "Select Operational Shift",
        options=OPERATIONAL_SHIFTS,
        index=OPERATIONAL_SHIFTS.index(st.session_state.selected_shift)
    )
    
    # Update state if changed
    if selected_shift != st.session_state.selected_shift:
        st.session_state.selected_shift = selected_shift
        
    st.markdown("---")
    st.markdown("### Legend")
    st.markdown("🔴 **Critical** (Score ≥ 80)")
    st.markdown("🟠 **High** (Score 60 - 79)")
    st.markdown("🟡 **Moderate** (Score 40 - 59)")
    st.markdown("🟢 **Low** (Score < 40)")

# -- Main Dashboard Area --
st.title(f"Dynamic Traffic State: {st.session_state.selected_shift}")

# Fetch data strictly via API for the selected time bin
with st.spinner("Synchronizing with Spatio-Temporal Engine..."):
    df_hotspots = fetch_hotspots(st.session_state.selected_shift)

# Render KPIs
render_dashboard_metrics(df_hotspots)
st.markdown("---")

# Layout: Map on left (70%), Inspection Panel on right (30%)
map_col, inspect_col = st.columns([7,3])

with map_col:
    render_dynamic_map(df_hotspots)

# -- Zone Inspection Panel --
with inspect_col:
    st.subheader("Zone Intelligence")
    if not df_hotspots.empty:
        # Create a dropdown for zone selection based on the current map state
        zone_options = df_hotspots['dynamic_zone_id'].tolist()
        selected_zone = st.selectbox("Select Zone to Inspect:", options=zone_options)
        
        if selected_zone:
            metrics = fetch_zone_metrics(selected_zone, st.session_state.selected_shift)
            
            if metrics:
                st.metric("Choke Score", metrics.get("choke_score", 0))
                st.caption(f"Road Capacity Constraint: {metrics.get('road_capacity_constraint', 'N/A')}")
                st.caption(f"Shift Duration: {metrics.get('time_bin_duration', 0)} hrs")
                
                st.markdown("#### Vehicle Breakdown")
                breakdown = metrics.get("vehicle_breakdown", {})
                
                # Sort breakdown by count descending
                sorted_breakdown = dict(
                    sorted(breakdown.items(), key=lambda item: item[1], reverse=True)
                )
                
                for v_type, count in sorted_breakdown.items():
                    st.write(f"- **{v_type}**: {count}")
            else:
                st.warning("Detailed metrics unavailable for this zone.")
    else:
        st.info("No zones available for inspection.")