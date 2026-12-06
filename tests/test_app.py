import unittest
from unittest.mock import MagicMock

from hive_app.core import check_delivery, load_route, to_gps
from hive_app.simlink import ALTITUDE_M, SimLink


def ready_link():
    """A SimLink talking to a pretend connection."""
    link = SimLink(master=MagicMock())
    link.connected = link.is_sim = link.gps_ok = True
    link.vehicle_type, link.battery = 2, 90
    link.position, link.last_heartbeat = (5.6, -0.2), 100.0
    return link


def tick(link, now):
    link.last_heartbeat = now
    link.tick(now)


class GateTests(unittest.TestCase):
    def test_problem_box_always_holds(self):
        self.assertEqual(check_delivery("Box with problems", True, True)[0], "HOLD")

    def test_good_box_needs_both_ticks(self):
        self.assertEqual(check_delivery("Good practice box", False, False)[0], "NEEDS REVIEW")
        self.assertEqual(check_delivery("Good practice box", True, False)[0], "NEEDS REVIEW")
        self.assertEqual(check_delivery("Good practice box", True, True)[0], "GO")


class LinkTests(unittest.TestCase):
    def test_never_flies_unless_confirmed_simulator(self):
        link = ready_link()
        link.is_sim = False
        link.start_delivery(load_route()["points"], 8)
        link.come_home()
        link.tick(100)
        self.assertEqual(link.phase, "IDLE")
        link.master.mav.command_long_send.assert_not_called()
        link.master.set_mode.assert_not_called()

    def test_low_battery_cannot_start(self):
        link = ready_link()
        link.battery = 20
        self.assertIsNotNone(link.ready_problem(100))

    def test_full_delivery(self):
        link = ready_link()
        link.start_delivery(load_route()["points"], 8)
        tick(link, 100)
        link.mode = "GUIDED"
        tick(link, 101)
        self.assertEqual(link.phase, "ARMING")
        link.armed = True
        tick(link, 102)
        tick(link, 103)
        link.height = ALTITUDE_M
        tick(link, 104)
        self.assertEqual(link.phase, "FLYING")
        for step, point in enumerate(link.route[1:]):
            link.position = point
            tick(link, 105 + step)
        self.assertEqual(link.phase, "LANDING")
        link.mode = "LAND"
        tick(link, 110)
        link.armed = False
        tick(link, 111)
        self.assertEqual(link.phase, "DONE")

    def test_lets_go_when_someone_else_takes_over(self):
        for phase, mode in (("FLYING", "LOITER"), ("RETURNING", "RTL")):
            link = ready_link()
            link.armed, link.mode, link.route = True, "GUIDED", [(5.6, -0.2), (5.61, -0.2)]
            link.leg = 1
            link.set_phase(phase, "", 100)
            link.mode = mode
            tick(link, 105)
            link.mode = "LOITER"
            tick(link, 110)
            self.assertEqual(link.phase, "TAKEN_OVER")

    def test_low_battery_in_flight_comes_home(self):
        link = ready_link()
        link.armed, link.mode, link.battery = True, "GUIDED", 10
        link.set_phase("FLYING", "", 100)
        tick(link, 101)
        self.assertEqual(link.phase, "RETURNING")

    def test_lost_contact_stops_orders(self):
        link = ready_link()
        link.set_phase("FLYING", "", 100)
        link.tick(110)
        self.assertEqual(link.phase, "LOST")

    def test_route_starts_at_home(self):
        self.assertEqual(to_gps((5.6, -0.2), load_route()["points"])[0], (5.6, -0.2))


if __name__ == "__main__":
    unittest.main()
