"""Combine mission, cargo and weather into HOLD, NEEDS REVIEW or GO.

Software checks only. This program does not control or clear an aircraft.
Run from the hive folder:  python -m safety.safety_check
"""
import csv
import math
from pathlib import Path

from app import check_mission, load_mission
from cargo.cargo_monitor import inspect_cargo

DATA = Path(__file__).resolve().parent.parent / "data" / "sample"
WEATHER_FIELDS = ["temperature", "wind_speed", "rainfall", "visibility"]


def is_number(value):
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def check_all(mission, cargo_rows, weather_rows):
    holds = []
    reviews = []

    valid, message = check_mission(mission)
    if not valid:
        holds.append(f"Mission: {message}")

    # Every cargo reading counts: one bad reading may mean damaged supplies
    if not cargo_rows:
        holds.append("Cargo: no readings.")
    for number, row in enumerate(cargo_rows, start=1):
        for alert in inspect_cargo(row):
            if alert != "NO ALERT":
                holds.append(f"Cargo reading {number}: {alert}")

    # Only the latest weather reading (the last row) is used
    latest = weather_rows[-1] if weather_rows else {}
    bad = [name for name in WEATHER_FIELDS if not is_number(latest.get(name))]
    if not latest.get("reading_id"):
        bad.insert(0, "reading_id")
    if bad:
        holds.append(f"Weather: missing or invalid {', '.join(bad)}.")

    if holds:
        return "HOLD", holds

    # A person accepts one specific reading, so new weather needs a new review
    if mission.get("weather_accepted_reading") != latest["reading_id"]:
        reviews.append(f"A person must review weather reading {latest['reading_id']}.")
    if mission["operator_approval"] is not True:
        reviews.append("Operator has not approved.")

    if reviews:
        return "NEEDS REVIEW", reviews

    return "GO", ["All software checks passed."]


def load_rows(name):
    with (DATA / name).open("r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def main():
    try:
        result, reasons = check_all(
            load_mission(),
            load_rows("cargo_data.csv"),
            load_rows("weather_data.csv"),
        )
    except (OSError, ValueError, csv.Error) as error:
        # If anything cannot be read, the safe answer is HOLD
        result, reasons = "HOLD", [f"Could not read data: {error}"]

    print("HIVE AI - SAFETY CHECK (TEST MODE)")
    print("Result:", result)
    for reason in reasons:
        print("-", reason)
    print("This program does not control an aircraft.")


if __name__ == "__main__":
    main()
