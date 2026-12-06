import unittest

from safety.safety_check import check_all

MISSION = {
    "mission_id": "T-1", "destination": "Clinic Alpha",
    "cargo_type": "medical_supplies", "payload_kg": 1.5,
    "operator_approval": True, "weather_accepted_reading": "1",
}
CARGO = {"temperature": "5.0", "door_status": "CLOSED"}
WEATHER = {"reading_id": "1", "temperature": "28", "wind_speed": "12",
           "rainfall": "0", "visibility": "10"}


def result(mission=None, cargo=None, weather=None):
    return check_all(
        {**MISSION, **(mission or {})},
        [{**CARGO, **(cargo or {})}],
        [{**WEATHER, **(weather or {})}],
    )[0]


class SafetyTests(unittest.TestCase):
    def test_everything_good_is_go(self):
        self.assertEqual(result(), "GO")

    def test_no_approval_needs_review(self):
        self.assertEqual(result(mission={"operator_approval": False}), "NEEDS REVIEW")

    def test_old_weather_acceptance_needs_review(self):
        self.assertEqual(result(weather={"reading_id": "2"}), "NEEDS REVIEW")

    def test_bad_mission_holds(self):
        self.assertEqual(result(mission={"payload_kg": -1}), "HOLD")

    def test_bad_cargo_holds_even_with_approval(self):
        for change in ({"temperature": ""}, {"temperature": "nan"},
                       {"temperature": "hot"}, {"temperature": "9.5"},
                       {"door_status": "OPEN"}, {"door_status": ""}):
            with self.subTest(change=change):
                self.assertEqual(result(cargo=change), "HOLD")

    def test_bad_weather_holds(self):
        for change in ({"wind_speed": ""}, {"visibility": "abc"},
                       {"rainfall": None}, {"reading_id": ""}):
            with self.subTest(change=change):
                self.assertEqual(result(weather=change), "HOLD")

    def test_no_data_holds(self):
        self.assertEqual(check_all(MISSION, [], [WEATHER])[0], "HOLD")
        self.assertEqual(check_all(MISSION, [CARGO], [])[0], "HOLD")


if __name__ == "__main__":
    unittest.main()
