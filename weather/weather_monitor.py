import csv

def load_weather_data():

    file_path = "data/sample/weather_data.csv"

    with open(file_path, "r") as file:

        reader = csv.DictReader(file)

        return list(reader)


def inspect_weather(reading):

    if not reading["temperature"]:
        return "DATA MISSING"

    if not reading["wind_speed"]:
        return "DATA MISSING"

    if not reading["rainfall"]:
        return "DATA MISSING"

    if not reading["visibility"]:
        return "DATA MISSING"

    return "REVIEW REQUIRED"


def main():

    weather_data = load_weather_data()

    print("HIVE AI - WEATHER INTELLIGENCE")
    print("--------------------------------")

    for reading in weather_data:

        status = inspect_weather(reading)

        print("Reading:", reading["reading_id"])
        print("Temperature:", reading["temperature"])
        print("Wind speed:", reading["wind_speed"])
        print("Rainfall:", reading["rainfall"])
        print("Visibility:", reading["visibility"])
        print("Status:", status)

        print("--------------------------------")


if __name__ == "__main__":
    main()