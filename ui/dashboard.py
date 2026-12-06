"""HIVE dashboard (read-only, test mode).

Run from the hive folder:  python -m ui.dashboard
Then open http://127.0.0.1:8000
"""
import json
import math
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from app import check_mission, load_mission
from cargo.cargo_monitor import inspect_cargo
from safety.safety_check import DATA, WEATHER_FIELDS, check_all, is_number, load_rows

# Alert from the cargo monitor -> words anyone can read
SIMPLE_WORDS = {
    "DATA MISSING": "A temperature reading is missing",
    "TEMPERATURE OUTSIDE EXAMPLE RANGE": "The box got too hot or too cold",
    "COMPARTMENT DOOR OPEN": "The box door was opened",
    "DOOR STATUS UNKNOWN": "We don't know if the box door was shut",
}

BANNERS = {
    "HOLD": ("hold", "&#9995; STOP", "The drone should not go yet."),
    "NEEDS REVIEW": ("review", "&#9203; WAIT", "A grown-up needs to check first."),
    "GO": ("go", "&#9989; READY", "All practice checks passed."),
}

STYLE = """
body{margin:0;padding:20px;background:#eef6fd;color:#17324d;font:18px/1.5 Segoe UI,system-ui,sans-serif}
main{max-width:760px;margin:auto}
h1{margin:0;font-size:30px}h2{margin:0 0 10px;font-size:22px}
.tag{display:inline-block;background:#fff3c4;border-radius:20px;padding:2px 14px;font-size:15px}
section{background:#fff;border-radius:18px;padding:18px;margin-top:16px;box-shadow:0 2px 8px #0000000f}
.banner{text-align:center;color:#fff}
.banner strong{display:block;font-size:48px}
.hold{background:#d93a49}.review{background:#a86400}.go{background:#177a48}
ul{list-style:none;margin:0;padding:0}
li{padding:10px 0;border-bottom:1px solid #e3edf5}
li b{display:inline-block;width:34px}
small{display:block;margin-left:34px;color:#b3232f}
.big{font-size:34px;font-weight:700}
svg{width:100%;height:auto;background:#dff3df;border-radius:12px}
"""


def load_route(destination):
    """Return (start, points, km, minutes), or None if there is no usable route."""
    try:
        with (DATA / "route.json").open(encoding="utf-8-sig") as file:
            route = json.load(file)
        points = [(float(x), float(y)) for x, y in route["points_km"]]
        speed = float(route["speed_kmh"])
        km = sum(math.dist(a, b) for a, b in zip(points, points[1:]))
        if route["destination"] != destination or not (speed > 0 and 0 < km < math.inf):
            return None
        return str(route["start"]), points, km, math.ceil(km / speed * 60)
    except (OSError, ValueError, TypeError, KeyError, OverflowError):
        return None


def draw_map(start, destination, points):
    xs, ys = [x for x, _ in points], [y for _, y in points]
    wide = max(xs) - min(xs) or 1
    tall = max(ys) - min(ys) or 1
    spots = [(70 + (x - min(xs)) / wide * 460, 230 - (y - min(ys)) / tall * 170)
             for x, y in points]
    line = " ".join(f"{x:.0f},{y:.0f}" for x, y in spots)
    (ax, ay), (bx, by) = spots[0], spots[-1]
    return f"""<svg viewBox="0 0 600 280" role="img" aria-label="Planned flight path">
<polyline points="{line}" fill="none" stroke="#1c6fd1" stroke-width="5" stroke-dasharray="12 9"/>
<circle cx="{ax:.0f}" cy="{ay:.0f}" r="14" fill="#1c6fd1"/>
<circle cx="{bx:.0f}" cy="{by:.0f}" r="14" fill="#d93a49"/>
<text x="{ax:.0f}" y="{ay + 36:.0f}" text-anchor="middle" font-size="18">Start: {escape(start)}</text>
<text x="{bx:.0f}" y="{by - 24:.0f}" text-anchor="middle" font-size="18">{escape(destination)}</text>
</svg>"""


def check_list(mission, cargo, weather):
    """Each item is (done, name, problems)."""
    form_ok, message = check_mission(mission)
    mission = mission if isinstance(mission, dict) else {}

    problems = []
    for row in cargo:
        for alert in inspect_cargo(row):
            words = SIMPLE_WORDS.get(alert)
            if words and words not in problems:
                problems.append(words)
    if not cargo:
        problems.append("There are no readings from the box")

    latest = weather[-1] if weather else {}
    weather_ok = bool(latest.get("reading_id")) and all(
        is_number(latest.get(name)) for name in WEATHER_FIELDS)
    accepted = weather_ok and mission.get("weather_accepted_reading") == latest["reading_id"]
    approved = mission.get("operator_approval") is True

    return [
        (form_ok, "Delivery form is filled in", [] if form_ok else [message]),
        (not problems, "Medicine box stayed safe", problems),
        (weather_ok, "We have the weather information",
         [] if weather_ok else ["Some weather information is missing"]),
        (accepted, "A person checked the weather", []),
        (approved, "The person in charge said yes", []),
    ]


def build_page():
    mission, checks = {}, []
    try:
        mission = load_mission()
        cargo = load_rows("cargo_data.csv")
        weather = load_rows("weather_data.csv")
        result, _ = check_all(mission, cargo, weather)
        checks = check_list(mission, cargo, weather)
    except Exception as error:
        # Anything unexpected means HOLD
        print("Could not check data:", error)
        result = "HOLD"

    if not isinstance(mission, dict):
        mission = {}
    destination = str(mission.get("destination", "Unknown place"))
    colour, title, meaning = BANNERS[result]

    items = ""
    for done, name, problems in checks:
        icon = "&#9989;" if done else "&#10060;"
        status = "" if done else " - <i>not yet</i>"
        details = "".join(f"<small>{escape(p)}</small>" for p in problems)
        items += f"<li><b>{icon}</b>{name}{status}{details}</li>"
    if not checks:
        items = "<li>We could not read the information, so the drone should not go.</li>"
    done_count = sum(1 for done, _, _ in checks if done)

    route = load_route(destination)
    if route:
        start, points, km, minutes = route
        path = draw_map(start, destination, points)
        waiting = "" if result == "GO" else "<br><b>The clock has not started. The drone is not going yet.</b>"
        timing = (f"<div class='big'>About {minutes} minutes</div>"
                  f"flying time for {km:.1f} km, not counting take-off and landing.{waiting}")
    else:
        path = "<p>No map for this place yet.</p>"
        timing = "<div class='big'>Not known yet</div>"

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="5">
<title>HIVE Delivery</title><style>{STYLE}</style></head>
<body><main>
<h1>&#128230; Medicine delivery to {escape(destination)}</h1>
<span class="tag">Practice only. No real drone is flying.</span>
<section class="banner {colour}"><strong>{title}</strong>{meaning}</section>
<section><h2>Safety checks: {done_count} of 5 done</h2><ul>{items}</ul></section>
<section><h2>How long will it take?</h2>{timing}</section>
<section><h2>Where would it fly?</h2>{path}
<p>A pretend map showing the planned path, not where a drone is now.</p></section>
</main></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/":
            self.send_error(404)
            return
        body = build_page().encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def main():
    # 127.0.0.1 means only this computer can open the page
    server = ThreadingHTTPServer(("127.0.0.1", 8000), Handler)
    print("HIVE dashboard: http://127.0.0.1:8000  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
