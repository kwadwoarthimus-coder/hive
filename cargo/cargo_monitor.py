import csv

# Example storage limits for this exercise
MIN_TEMP = 2
MAX_TEMP = 8


def load_cargo_data():

    file_path = "data/sample/cargo_data.csv"

    with open(file_path, "r") as file:

        reader = csv.DictReader(file)

        return list(reader)


def inspect_cargo(reading):

    temperature = reading["temperature"]
    door_status = reading["door_status"]

    alerts = []

    # Check for missing temperature
    if not temperature:
        alerts.append("DATA MISSING")

    else:
        temperature = float(temperature)

        if temperature < MIN_TEMP or temperature > MAX_TEMP:
            alerts.append("TEMPERATURE OUTSIDE EXAMPLE RANGE")

    # Check compartment door
    if door_status == "OPEN":
        alerts.append("COMPARTMENT DOOR OPEN")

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