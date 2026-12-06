"""Link between HIVE and the Mission Planner SIMULATOR.

It only connects to this computer, and sends no flight command unless the
vehicle reports that it is a simulator.
"""
import queue
import threading
import time

from hive_app.core import metres, to_gps

ADDRESS = "tcp:127.0.0.1:5762"
ALTITUDE_M = 30

# MAVLink numbers
ARM_DISARM, TAKEOFF, CHANGE_SPEED = 400, 22, 178
MULTICOPTERS = {2, 13, 14}
ARMED_FLAG = 128
FLYING_PHASES = {"STARTING", "ARMING", "TAKEOFF", "FLYING", "LANDING"}


class SimLink(threading.Thread):
    def __init__(self, master=None):
        super().__init__(daemon=True)
        self.master = master
        self.commands = queue.Queue()
        self.running = True
        self.reset()

    def reset(self):
        self.connected = False
        self.is_sim = False
        self.vehicle_type = None
        self.armed = False
        self.mode = ""
        self.position = None
        self.height = 0.0
        self.battery = None
        self.gps_ok = False
        self.last_heartbeat = 0.0
        self.phase = "IDLE"
        self.message = "Not connected"
        self.route = []
        self.leg = 0
        self.speed = 8.0
        self.next_send = 0.0
        self.phase_started = 0.0
        self.mode_reached = False

    # ---- called by the window ----
    def start_delivery(self, points_km, speed_ms):
        self.commands.put(("start", points_km, speed_ms))

    def come_home(self):
        self.commands.put(("home",))

    def stop(self):
        self.running = False

    def ready_problem(self, now=None):
        """Why a delivery cannot start, or None if it can."""
        now = time.monotonic() if now is None else now
        if not self.connected or now - self.last_heartbeat > 5:
            return "Not connected to the simulator"
        if not self.is_sim:
            return "This is not confirmed to be a simulator"
        if self.vehicle_type not in MULTICOPTERS:
            return "Choose Multirotor in Mission Planner"
        if self.armed or self.phase in FLYING_PHASES or self.phase == "RETURNING":
            return "The drone is already busy"
        if not self.gps_ok or self.position is None:
            return "Waiting for GPS"
        if self.battery is None or self.battery < 30:
            return "Battery is low or unknown"
        return None

    def remaining_metres(self):
        if self.phase not in FLYING_PHASES or not self.route or self.position is None:
            return None
        if self.leg >= len(self.route):
            return 0.0
        total = metres(self.position, self.route[self.leg])
        for a, b in zip(self.route[self.leg:], self.route[self.leg + 1:]):
            total += metres(a, b)
        return total

    # ---- background work ----
    def run(self):
        try:
            if self.master is None:
                from pymavlink import mavutil
                self.message = "Looking for the simulator..."
                self.master = mavutil.mavlink_connection(ADDRESS)
            if self.master.wait_heartbeat(timeout=15) is None:
                self.message = "No simulator found. Start it in Mission Planner."
                return
            self.connected = True
            self.last_heartbeat = time.monotonic()
            self.message = "Connected"
            self.master.mav.request_data_stream_send(
                self.master.target_system, self.master.target_component, 0, 4, 1)
            last_beat = 0.0
            while self.running:
                message = self.master.recv_match(blocking=True, timeout=0.2)
                now = time.monotonic()
                if message is not None:
                    self.read(message, now)
                if now - last_beat >= 1:
                    self.master.mav.heartbeat_send(6, 8, 0, 0, 0)
                    last_beat = now
                self.tick(now)
        except ImportError:
            self.message = "pymavlink is not installed"
        except Exception as error:
            self.message = f"Connection problem: {error}"
        finally:
            self.connected = False
            if self.master is not None:
                self.master.close()

    def read(self, message, now):
        if (message.get_srcSystem() != self.master.target_system
                or message.get_srcComponent() != 1):
            return
        kind = message.get_type()
        if kind == "HEARTBEAT":
            self.last_heartbeat = now
            self.vehicle_type = message.type
            self.armed = bool(message.base_mode & ARMED_FLAG)
            self.mode = self.master.flightmode
        elif kind in ("SIMSTATE", "SIM_STATE"):
            self.is_sim = True
        elif kind == "GLOBAL_POSITION_INT":
            if message.lat or message.lon:
                self.position = (message.lat / 1e7, message.lon / 1e7)
                self.height = message.relative_alt / 1000
        elif kind == "GPS_RAW_INT":
            self.gps_ok = message.fix_type >= 3
        elif kind == "SYS_STATUS":
            left = message.battery_remaining
            self.battery = left if left >= 0 else None

    def set_phase(self, phase, text, now):
        self.phase, self.message = phase, text
        self.phase_started, self.next_send = now, now
        self.mode_reached = False

    def command(self, number, *values):
        values = list(values) + [0] * (7 - len(values))
        self.master.mav.command_long_send(
            self.master.target_system, self.master.target_component, number, 0, *values)

    def set_mode(self, name):
        self.master.set_mode(self.master.mode_mapping()[name])

    def go_to(self, point):
        self.master.mav.set_position_target_global_int_send(
            0, self.master.target_system, self.master.target_component,
            6, 0b0000111111111000,
            int(point[0] * 1e7), int(point[1] * 1e7), ALTITUDE_M,
            0, 0, 0, 0, 0, 0, 0, 0)

    def handle(self, order, now):
        if order[0] == "start":
            problem = self.ready_problem(now)
            if problem:
                self.message = problem
                return
            self.route = to_gps(self.position, order[1])
            self.speed, self.leg = order[2], 1
            self.set_phase("STARTING", "Getting ready", now)
        elif order[0] == "home" and self.is_sim and self.armed:
            self.set_phase("RETURNING", "Coming home", now)

    def tick(self, now):
        while not self.commands.empty():
            self.handle(self.commands.get(), now)

        active = self.phase in FLYING_PHASES or self.phase == "RETURNING"
        if not active:
            return
        if now - self.last_heartbeat > 5:
            self.set_phase("LOST", "Lost contact. Check Mission Planner.", now)
            return

        waited = now - self.phase_started
        send = now >= self.next_send
        if send:
            self.next_send = now + 2

        # If someone changes the mode in Mission Planner, HIVE stops giving orders
        if self.phase in ("TAKEOFF", "FLYING") and self.mode != "GUIDED" and waited > 3:
            self.set_phase("TAKEN_OVER", f"Mode changed to {self.mode}. HIVE let go.", now)
            return
        if (self.phase in ("TAKEOFF", "FLYING", "LANDING")
                and self.battery is not None and self.battery < 20):
            self.set_phase("RETURNING", "Low battery. Coming home.", now)
            return

        if self.phase == "STARTING":
            if self.mode == "GUIDED":
                self.set_phase("ARMING", "Starting the motors", now)
            elif waited > 20:
                self.set_phase("FAILED", "Could not switch to GUIDED mode", now)
            elif send:
                self.set_mode("GUIDED")
        elif self.phase == "ARMING":
            if self.armed:
                self.set_phase("TAKEOFF", "Taking off", now)
            elif waited > 60:
                self.set_phase("FAILED", "Motors would not start. See Mission Planner.", now)
            elif send:
                self.command(ARM_DISARM, 1)
        elif self.phase == "TAKEOFF":
            if self.height >= ALTITUDE_M - 2:
                self.command(CHANGE_SPEED, 1, self.speed, -1)
                self.set_phase("FLYING", "Flying to the clinic", now)
            elif waited > 60:
                self.set_phase("RETURNING", "Take-off failed. Coming home.", now)
            elif send and self.height < 2:
                self.command(TAKEOFF, 0, 0, 0, 0, 0, 0, ALTITUDE_M)
        elif self.phase == "FLYING":
            if metres(self.position, self.route[self.leg]) < 4:
                self.leg += 1
                self.next_send = now
                send = True
            if self.leg >= len(self.route):
                self.set_phase("LANDING", "Landing at the clinic", now)
            elif send:
                self.go_to(self.route[self.leg])
        elif self.phase == "LANDING":
            if not self.armed:
                self.set_phase("DONE", "Delivered! (simulation)", now)
            else:
                self.hold_mode("LAND", ("LAND",), send, now)
        elif self.phase == "RETURNING":
            if not self.armed:
                self.set_phase("HOME", "Back home", now)
            else:
                self.hold_mode("RTL", ("RTL", "LAND"), send, now)

    def hold_mode(self, wanted, accepted, send, now):
        """Ask for a mode until it takes. If someone then changes it, let go."""
        if self.mode in accepted:
            self.mode_reached = True
        elif self.mode_reached:
            self.set_phase("TAKEN_OVER", f"Mode changed to {self.mode}. HIVE let go.", now)
        elif send:
            self.set_mode(wanted)
