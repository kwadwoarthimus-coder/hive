import csv
import math

# Example storage limits for this exercise
MIN_TEMP = 2
MAX_TEMP = 8


def load_cargo_data():

    file_path = "data/sample/cargo_data.csv"

    with open(file_path, "r") as file:

        reader = csv.DictReader(file)

        return list(reader)


def inspect_cargo(reading):

    alerts = []

    # Check for missing or unreadable temperature
    try:
        temperature = float(reading.get("temperature"))
    except (TypeError, ValueError):
        temperature = math.nan

    if not math.isfinite(temperature):
        alerts.append("DATA MISSING")

    elif temperature < MIN_TEMP or temperature > MAX_TEMP:
        alerts.append("TEMPERATURE OUTSIDE EXAMPLE RANGE")

    # Only a clearly closed door is accepted
    door_status = reading.get("door_status")

    if door_status == "OPEN":
        alerts.append("COMPARTMENT DOOR OPEN")

    elif door_status != "CLOSED":
        alerts.append("DOOR STATUS UNKNOWN")

    if not alerts:
        alerts.append("NO ALERT")

    return alerts


def main():

    cargo_data = load_cargo_data()

    print("HIVE AI - CARGO MONITORING")
    print("--------------------------")

    for reading in cargo_data:

        alerts = inspect_cargo(reading)

        print("Timestamp:", reading["timestamp"])
        print("Cargo ID:", reading["cargo_id"])
        print("Temperature:", reading["temperature"])
        print("Door:", reading["door_status"])

        for alert in alerts:
            print("ALERT:", alert)

        print("--------------------------")


if __name__ == "__main__":
    main()
