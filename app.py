import json
from pathlib import Path

MISSION_FILE = Path(__file__).parent / "mission.json"
REQUIRED = ["mission_id", "destination", "cargo_type", "payload_kg", "operator_approval"]


def load_mission():
    with MISSION_FILE.open("r", encoding="utf-8") as file:
        return json.load(file)


def check_mission(mission):
    if not isinstance(mission, dict):
        return False, "Mission file must contain a JSON object."

    missing = [field for field in REQUIRED if field not in mission]
    if missing:
        return False, f"Missing information: {', '.join(missing)}"

    payload = mission["payload_kg"]
    # bool counts as int in Python, so reject it explicitly
    if isinstance(payload, bool) or not isinstance(payload, (int, float)):
        return False, "Payload must be numeric."
    if not payload > 0:
        return False, "Payload must be greater than zero."

    if not isinstance(mission["operator_approval"], bool):
        return False, "operator_approval must be true or false."

    return True, "Mission information is complete."


def main():
    try:
        mission = load_mission()
    except FileNotFoundError:
        print("mission.json was not found.")
        return
    except json.JSONDecodeError:
        print("mission.json contains invalid JSON.")
        return

    valid, message = check_mission(mission)
    info = mission if isinstance(mission, dict) else {}

    print("HIVE AI - TEST MODE")
    print("Mission:", info.get("mission_id", "Unknown"))
    print("Destination:", info.get("destination", "Not set"))
    print("Check:", "PASS" if valid else "FAIL", "-", message)
    print("Operator approval:", info.get("operator_approval", False))
    print("This program does not control an aircraft.")


if __name__ == "__main__":
    main()
