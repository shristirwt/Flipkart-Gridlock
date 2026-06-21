import pandas as pd
import requests
import streamlit as st

from api_client import fetch_hotspots, fetch_zone_metrics, fetch_patrol_route, submit_feedback
from config import API_BASE_URL, OPERATIONAL_SHIFTS, get_severity_attributes
from visuals import render_dashboard_metrics, render_dynamic_map


def option_label(df: pd.DataFrame, zone_id: str) -> str:
    match = df[df["dynamic_zone_id"] == zone_id]
    if match.empty:
        return zone_id
    return match.iloc[0].get("display_name") or zone_id


def forecast_factor_weights(row: pd.Series) -> dict:
    score_component = max(0.05, min(0.75, row["choke_score"] / 140))
    capacity = float(row.get("road_capacity_constraint", 10) or 10)
    capacity_component = max(0.05, min(0.55, (45 - min(capacity, 45)) / 70))
    time_component = {
        "Morning Rush": 0.24,
        "Evening Rush": 0.22,
        "Midday": 0.14,
        "Night": 0.09,
    }.get(row.get("time_bin"), 0.12)
    total = score_component + capacity_component + time_component
    return {
        "Historical Pattern": score_component / total,
        "Road Capacity Constraint": capacity_component / total,
        "Time-of-Day Risk": time_component / total,
    }


st.set_page_config(
    page_title="ClearWay AI Command Center",
    page_icon=":traffic_light:",
    layout="wide",
    initial_sidebar_state="expanded"
)


@st.cache_data(ttl=60)
def fetch_forecasts(time_bin: str):
    response = requests.get(f"{API_BASE_URL}/forecast", params={"time_bin": time_bin})
    if response.status_code == 200:
        df = pd.DataFrame(response.json())
        if not df.empty:
            if "display_name" not in df.columns:
                df["display_name"] = df["dynamic_zone_id"]
            df = df.rename(columns={
                "predicted_choke_score": "choke_score",
                "predicted_risk_level": "severity"
            })
            df[["severity", "color", "radius"]] = df.apply(
                lambda row: pd.Series(get_severity_attributes(row["choke_score"])),
                axis=1
            )
        return df
    return pd.DataFrame()


with st.sidebar:
    st.title("ClearWay AI")
    st.markdown("### Platform Mode")
    app_mode = st.radio("Select View:", ["Historical Data", "Tomorrow's AI Forecast"])
    st.markdown("---")

    selected_shift = st.selectbox("Operational Shift", options=OPERATIONAL_SHIFTS)
    route_limit = st.slider("Patrol Stops", min_value=3, max_value=10, value=5)


if app_mode == "Historical Data":
    st.title(f"Descriptive State: {selected_shift}")
    df_render = fetch_hotspots(selected_shift)
    patrol_route = fetch_patrol_route(selected_shift, route_limit)
else:
    st.title(f"Predictive Forecast: {selected_shift}")
    df_render = fetch_forecasts(selected_shift)
    patrol_route = {}


render_dashboard_metrics(df_render)
st.markdown("---")

map_col, inspect_col = st.columns([3, 1])

with map_col:
    render_dynamic_map(df_render, patrol_route.get("path"))

with inspect_col:
    if app_mode == "Tomorrow's AI Forecast" and not df_render.empty:
        st.subheader("AI Forecast Inspection")
        forecast_zones = df_render["dynamic_zone_id"].tolist()
        selected_zone = st.selectbox(
            "Select Zone:",
            options=forecast_zones,
            format_func=lambda zone_id: option_label(df_render, zone_id),
        )

        if selected_zone:
            row = df_render[df_render["dynamic_zone_id"] == selected_zone].iloc[0]
            st.metric("Predicted Choke Score", f"{row['choke_score']:.1f}")
            st.warning(f"Predicted Risk: {row['severity']}")
            st.caption("AI Model: XGBoost Regressor")

            st.markdown("#### Top Predictive Factors")
            for label, weight in forecast_factor_weights(row).items():
                st.progress(float(weight), text=f"{label} ({weight * 100:.0f}% impact)")

    elif app_mode == "Historical Data":
        st.subheader("Zone Intelligence")
        if not df_render.empty:
            historical_zones = df_render["dynamic_zone_id"].tolist()
            selected_zone = st.selectbox(
                "Select Zone:",
                options=historical_zones,
                format_func=lambda zone_id: option_label(df_render, zone_id),
            )
            metrics = fetch_zone_metrics(selected_zone, selected_shift) if selected_zone else {}

            if metrics:
                st.metric("Choke Score", f"{metrics['choke_score']:.1f}")
                st.metric("Estimated Speed", f"{metrics.get('estimated_speed_kmph', 0):.1f} km/h")
                st.caption(metrics.get("congestion_impact", "Impact unavailable"))
                st.caption(f"Landmark: {metrics.get('landmark_tag', 'Dataset zone centroid')}")
                st.caption(f"Priority: {metrics.get('enforcement_priority', 'Monitor')}")
                st.caption(f"Feedback: {metrics.get('feedback_status', 'Pending patrol action')}")

                vehicle_counts = pd.Series(metrics.get("vehicle_breakdown", {}), name="count")
                if not vehicle_counts.empty:
                    st.bar_chart(vehicle_counts.sort_values(ascending=False))

                st.markdown("#### Enforcement Feedback")
                statuses = ["Assigned", "Cleared", "Escalated", "Monitor"]
                current_status = metrics.get("feedback_status")
                status_index = statuses.index(current_status) if current_status in statuses else 0
                feedback_status = st.selectbox("Update Status", statuses, index=status_index)
                feedback_notes = st.text_area("Patrol Notes", height=80)
                if st.button("Save Feedback", use_container_width=True):
                    saved = submit_feedback(selected_zone, selected_shift, feedback_status, feedback_notes)
                    if saved:
                        st.success(f"Saved: {saved['feedback_status']}")
                        st.rerun()

        if patrol_route:
            st.markdown("#### Patrol Route")
            for stop in patrol_route.get("stops", []):
                st.write(
                    f"{stop['sequence']}. {stop.get('display_name') or stop['dynamic_zone_id']} "
                    f"({stop['choke_score']:.1f})"
                )
