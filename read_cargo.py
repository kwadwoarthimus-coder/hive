import csv
from pathlib import Path

CARGO_FILE = Path(__file__).parent / "data/sample/cargo_data.csv"
# Example range for refrigerated items; confirm the range for each cargo type
MIN_C, MAX_C = 2.0, 8.0


def inspect_cargo(row):
    problems = []
    try:
        temperature = float(row["temperature"])
    except (TypeError, ValueError):
        problems.append("TEMPERATURE MISSING OR INVALID")
    else:
        if not MIN_C <= temperature <= MAX_C:
            problems.append("TEMPERATURE OUT OF RANGE")
    if row["door_status"] != "CLOSED":
        problems.append("DOOR NOT CLOSED")
    return ", ".join(problems) or "OK"


def main():
    with CARGO_FILE.open("r", encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            print(row["timestamp"], row["cargo_id"], row["temperature"] or "-",
                  row["door_status"], "->", inspect_cargo(row))


if __name__ == "__main__":
    main()
