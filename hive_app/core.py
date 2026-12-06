"""Safety gate and route maths for the HIVE simulation app."""
import json
import math

from app import load_mission
from safety.safety_check import DATA, check_all, load_rows
from ui.dashboard import check_list

CARGO_CHOICES = {
    "Box with problems": "cargo_data.csv",
    "Good practice box": "cargo_data_good.csv",
}


def check_delivery(cargo_choice, weather_ok, approved):
    """Return (result, checklist, weather_id). Any error means HOLD."""
    try:
        mission = load_mission()
        cargo = load_rows(CARGO_CHOICES[cargo_choice])
        weather = load_rows("weather_data.csv")
        latest = weather[-1].get("reading_id") if weather else None
        if isinstance(mission, dict):
            # Only the ticks in the app count, never values saved in the file
            mission = {**mission, "operator_approval": bool(approved),
                       "weather_accepted_reading": latest if weather_ok else None}
        result, _ = check_all(mission, cargo, weather)
        return result, check_list(mission, cargo, weather), latest
    except Exception as error:
        return "HOLD", [(False, "Could not read the information", [str(error)])], None


def load_route():
    with (DATA / "sim_route.json").open(encoding="utf-8-sig") as file:
        route = json.load(file)
    points = [(float(x), float(y)) for x, y in route["points_km"]]
    speed = float(route["speed_kmh"])
    if len(points) < 2 or not 0 < speed <= 60:
        raise ValueError("The route needs 2 or more points and a speed up to 60 km/h")
    # Keep practice flights within 2 km of the start
    if not all(math.dist(points[0], point) <= 2 for point in points):
        raise ValueError("Route points must be within 2 km of the start")
    return {"start": str(route["start"]), "destination": str(route["destination"]),
            "points": points, "speed_ms": speed / 3.6}


def to_gps(home, points):
    """Turn (east km, north km) points into (lat, lon), starting at home."""
    lat, lon = home
    first_x, first_y = points[0]
    return [(lat + (y - first_y) / 111.32,
             lon + (x - first_x) / (111.32 * math.cos(math.radians(lat))))
            for x, y in points]


def metres(a, b):
    north = (b[0] - a[0]) * 111320
    east = (b[1] - a[1]) * 111320 * math.cos(math.radians(a[0]))
    return math.hypot(north, east)
