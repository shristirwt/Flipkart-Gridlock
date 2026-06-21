# frontend/config.py
import os

API_BASE_URL = os.getenv("API_BASE_URL", "http://backend:8000/api")

# Operational Shifts matching the FastAPI TimeBinEnum
OPERATIONAL_SHIFTS = [
    "Morning Rush",
    "Midday",
    "Evening Rush",
    "Night"
]

# Configurable Severity Mapping: (Min Score, Label, Color [R, G, B, A], Radius Multiplier)
SEVERITY_BANDS = [
    (80, "Critical", (255, 0, 0, 255), 15),
    (60, "High", (255, 165, 0, 255), 12),
    (40, "Moderate", (255, 255, 0, 255), 8),
    (0, "Low", (0, 255, 0, 255), 5)
]

def get_severity_attributes(score: float) -> tuple:
    """Returns (severity_label, color_rgba, radius) based on the choke score."""
    for threshold, label, color, radius_mult in SEVERITY_BANDS:
        if score >= threshold:
            # Scale the physical map radius by the severity multiplier
            return label, color, score * radius_mult
    return "Low", (0, 255, 0, 255), score * 5