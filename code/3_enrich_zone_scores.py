import json
import pandas as pd


HOTSPOTS_PATH = "./dataset/spatio_temporal_hotspots.csv"
SCORES_PATH = "./dataset/dynamic_zone_scores.json"
FORECAST_PATH = "./dataset/forecast_scores.json"


def first_mode(series):
    values = series.dropna()
    if values.empty:
        return None
    mode = values.mode()
    return mode.iat[0] if not mode.empty else values.iat[0]


def choose_landmark(row):
    junction = row.get("junction_name")
    if pd.notna(junction) and str(junction).strip().lower() != "no junction":
        return junction

    station = row.get("police_station")
    if pd.notna(station):
        return station

    location = row.get("location")
    if pd.notna(location):
        return location

    return "Dataset zone centroid"


def main():
    hotspots = pd.read_csv(HOTSPOTS_PATH)
    with open(SCORES_PATH, "r") as f:
        scores = json.load(f)

    valid = hotspots[~hotspots["dynamic_zone_id"].astype(str).str.contains("Noise", na=False)].copy()
    tags = valid.groupby("dynamic_zone_id").agg(
        police_station=("police_station", first_mode),
        junction_name=("junction_name", first_mode),
        location=("location", first_mode),
    ).reset_index()
    tags["landmark_tag"] = tags.apply(choose_landmark, axis=1)

    tag_lookup = tags.set_index("dynamic_zone_id").to_dict(orient="index")
    for record in scores:
        metadata = tag_lookup.get(record.get("dynamic_zone_id"), {})
        record["landmark_tag"] = metadata.get("landmark_tag", "Dataset zone centroid")
        record["police_station"] = metadata.get("police_station")
        record["junction_name"] = metadata.get("junction_name")
        record["display_name"] = (
            f"{record['landmark_tag']} "
            f"({record.get('center_latitude', 0):.4f}, {record.get('center_longitude', 0):.4f}) "
            f"| {record.get('time_bin', '')}"
        )
        record.setdefault("feedback_status", "Pending patrol action")

    with open(SCORES_PATH, "w") as f:
        json.dump(scores, f, indent=2)

    try:
        with open(FORECAST_PATH, "r") as f:
            forecasts = json.load(f)
    except FileNotFoundError:
        forecasts = []

    for record in forecasts:
        metadata = tag_lookup.get(record.get("dynamic_zone_id"), {})
        record["landmark_tag"] = metadata.get("landmark_tag", "Dataset zone centroid")
        record["display_name"] = (
            f"{record['landmark_tag']} "
            f"({record.get('center_latitude', 0):.4f}, {record.get('center_longitude', 0):.4f}) "
            f"| {record.get('time_bin', '')}"
        )

    if forecasts:
        with open(FORECAST_PATH, "w") as f:
            json.dump(forecasts, f, indent=2)

    print(f"Enriched {len(scores)} scored zones with dataset-derived landmark tags.")


if __name__ == "__main__":
    main()
