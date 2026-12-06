"""The HIVE window. Simulation only."""
import math
import tkinter as tk
from pathlib import Path
from tkinter import messagebox

from hive_app.core import CARGO_CHOICES, check_delivery, load_route
from hive_app.simlink import FLYING_PHASES, SimLink

ICON = Path(__file__).with_name("hive.ico")
LOGO = Path(__file__).with_name("logo.png")
BACK, CARD, TEXT, BLUE = "#eef6fd", "#ffffff", "#17324d", "#1c6fd1"
BANNERS = {
    "HOLD": ("STOP - the drone should not go", "#d93a49"),
    "NEEDS REVIEW": ("WAIT - a grown-up needs to check", "#a86400"),
    "GO": ("READY - all practice checks passed", "#177a48"),
}


def label(parent, text="", size=11, bold=False, **extra):
    extra.setdefault("bg", parent["bg"])
    extra.setdefault("fg", TEXT)
    font = ("Segoe UI", size, "bold" if bold else "normal")
    return tk.Label(parent, text=text, font=font, **extra)


class HiveWindow:
    def __init__(self, root):
        self.root = root
        self.link = None
        self.result = "HOLD"
        self.weather_id = None
        self.last_phase = "IDLE"
        self.route = load_route()

        root.title("HIVE - Simulation")
        root.configure(bg=BACK)
        root.minsize(960, 640)
        try:
            root.iconbitmap(ICON)
        except tk.TclError:
            pass

        header = tk.Frame(root, bg=BACK)
        header.pack(fill="x", padx=16, pady=10)
        try:
            self.logo = tk.PhotoImage(file=LOGO)
            tk.Label(header, image=self.logo, bg=BACK).pack(side="left", padx=(0, 10))
        except tk.TclError:
            pass
        label(header, "HIVE", 22, True).pack(side="left")
        label(header, "  SIMULATION ONLY - no real drone", 11, True,
              fg="#8a5a00").pack(side="left")

        self.banner = label(root, "", 18, True, fg="white", pady=12)
        self.banner.pack(fill="x", padx=16)

        body = tk.Frame(root, bg=BACK)
        body.pack(fill="both", expand=True, padx=16, pady=12)
        left = tk.Frame(body, bg=CARD, padx=14, pady=12)
        left.pack(side="left", fill="y")
        right = tk.Frame(body, bg=CARD, padx=14, pady=12)
        right.pack(side="left", fill="both", expand=True, padx=(12, 0))

        label(left, "1. Choose the medicine box", 12, True).pack(anchor="w")
        self.cargo = tk.StringVar(value="Box with problems")
        for name in CARGO_CHOICES:
            tk.Radiobutton(left, text=name, value=name, variable=self.cargo, bg=CARD,
                           command=self.new_box).pack(anchor="w")

        label(left, "2. Safety checks", 12, True).pack(anchor="w", pady=(8, 0))
        self.checks = label(left, justify="left", anchor="w", wraplength=330)
        self.checks.pack(anchor="w", fill="x")

        label(left, "3. A person decides", 12, True).pack(anchor="w", pady=(8, 0))
        self.weather_ok = tk.BooleanVar()
        self.approved = tk.BooleanVar()
        self.weather_text = tk.Checkbutton(left, variable=self.weather_ok, bg=CARD,
                                           command=self.refresh_checks)
        self.weather_text.pack(anchor="w")
        tk.Checkbutton(left, text="I am in charge and I say yes", variable=self.approved,
                       bg=CARD, command=self.refresh_checks).pack(anchor="w")

        label(left, "4. Fly", 12, True).pack(anchor="w", pady=(8, 4))
        self.connect_button = tk.Button(left, text="Connect to simulator",
                                        command=self.connect)
        self.connect_button.pack(fill="x")
        self.start_button = tk.Button(left, text="START DELIVERY", bg="#177a48",
                                      fg="white", command=self.start)
        self.start_button.pack(fill="x", pady=4)
        self.home_button = tk.Button(left, text="COME HOME", bg="#d93a49", fg="white",
                                     command=self.come_home)
        self.home_button.pack(fill="x")

        self.status = label(right, "Not connected", 14, True)
        self.status.pack(anchor="w")
        self.numbers = label(right, "")
        self.numbers.pack(anchor="w")
        self.map = tk.Canvas(right, bg="#dff3df", highlightthickness=0,
                             width=480, height=360)
        self.map.pack(fill="both", expand=True, pady=(8, 0))
        label(right, f"Practice route from {self.route['start']} to "
                     f"{self.route['destination']}", 10).pack(anchor="w")

        root.protocol("WM_DELETE_WINDOW", self.close)
        self.update_screen()
        self.update_checks_loop()

    def new_box(self):
        self.weather_ok.set(False)
        self.approved.set(False)
        self.refresh_checks()

    def refresh_checks(self):
        result, checks, latest = check_delivery(
            self.cargo.get(), self.weather_ok.get(), self.approved.get())
        # New weather means a person must look again
        if self.weather_id is not None and latest != self.weather_id:
            self.weather_ok.set(False)
            self.approved.set(False)
            result, checks, latest = check_delivery(self.cargo.get(), False, False)
        self.weather_id = latest
        self.result = result

        lines = []
        for done, name, problems in checks:
            lines.append(("✔  " if done else "✘  ") + name)
            lines += [f"       {problem}" for problem in problems]
        self.checks.config(text="\n".join(lines))
        self.weather_text.config(text=f"I checked weather reading {latest or '?'}")
        text, colour = BANNERS[result]
        self.banner.config(text=text, bg=colour)

    def update_checks_loop(self):
        self.refresh_checks()
        self.root.after(3000, self.update_checks_loop)

    def connect(self):
        if self.link is None or not self.link.is_alive():
            self.link = SimLink()
            self.link.start()

    def start(self):
        self.refresh_checks()  # check again at the moment of pressing Start
        if self.result != "GO" or self.link is None or self.link.ready_problem():
            return
        self.start_button.config(state="disabled")
        self.link.start_delivery(self.route["points"], self.route["speed_ms"])

    def come_home(self):
        if self.link is not None:
            self.link.come_home()

    def update_screen(self):
        link = self.link
        problem = link.ready_problem() if link else "Press Connect to simulator"
        phase = link.phase if link else "IDLE"

        # Each flight needs a fresh yes
        if phase != self.last_phase and phase in ("DONE", "HOME", "FAILED",
                                                  "TAKEN_OVER", "LOST"):
            self.weather_ok.set(False)
            self.approved.set(False)
            self.refresh_checks()
        self.last_phase = phase

        can_start = self.result == "GO" and problem is None
        self.start_button.config(state="normal" if can_start else "disabled")
        alive = bool(link and link.is_alive())
        self.connect_button.config(state="disabled" if alive else "normal")
        self.home_button.config(
            state="normal" if alive and link.armed and link.is_sim else "disabled")

        if link is None:
            self.status.config(text=problem)
        elif phase == "IDLE":
            self.status.config(text=problem or "Simulator ready" if link.connected
                               else link.message)
        else:
            self.status.config(text=link.message)

        numbers = []
        if link and link.connected:
            battery = "?" if link.battery is None else f"{link.battery}%"
            numbers.append(f"Battery {battery}    Height {link.height:.0f} m")
            left = link.remaining_metres()
            if left is not None and phase == "FLYING":
                seconds = math.ceil(left / self.route["speed_ms"])
                numbers.append(f"About {seconds // 60} min {seconds % 60} s to the clinic")
            if self.result != "GO" and phase in FLYING_PHASES:
                numbers.append("WARNING: a safety check changed. Consider COME HOME.")
        self.numbers.config(text="\n".join(numbers))
        self.draw_map()
        self.root.after(300, self.update_screen)

    def draw_map(self):
        canvas = self.map
        canvas.delete("all")
        wide, tall = max(canvas.winfo_width(), 300), max(canvas.winfo_height(), 240)
        points = self.route["points"]
        xs, ys = [x for x, _ in points], [y for _, y in points]
        span = max(max(xs) - min(xs), max(ys) - min(ys), 0.1)
        scale = (min(wide, tall) - 90) / span
        middle_x = (max(xs) + min(xs)) / 2
        middle_y = (max(ys) + min(ys)) / 2

        def screen(x, y):
            return wide / 2 + (x - middle_x) * scale, tall / 2 - (y - middle_y) * scale

        spots = [screen(x, y) for x, y in points]
        canvas.create_line(*[v for spot in spots for v in spot],
                           fill=BLUE, width=4, dash=(8, 6))
        for (x, y), colour, name in ((spots[0], BLUE, self.route["start"]),
                                     (spots[-1], "#d93a49", self.route["destination"])):
            canvas.create_oval(x - 10, y - 10, x + 10, y + 10, fill=colour, outline="")
            canvas.create_text(x, y + 24, text=name, fill=TEXT)

        link = self.link
        if link and link.position and link.route:
            lat, lon = link.route[0]
            x = points[0][0] + (link.position[1] - lon) * 111.32 * math.cos(math.radians(lat))
            y = points[0][1] + (link.position[0] - lat) * 111.32
            px, py = screen(x, y)
        else:
            px, py = spots[0]
        for dx in (-12, 12):
            for dy in (-12, 12):
                canvas.create_line(px, py, px + dx, py + dy, width=3, fill=TEXT)
                canvas.create_oval(px + dx - 7, py + dy - 7, px + dx + 7, py + dy + 7,
                                   outline=TEXT, width=2)
        canvas.create_oval(px - 6, py - 6, px + 6, py + 6, fill="#ffb300", outline=TEXT)

    def close(self):
        if self.link and self.link.armed:
            if not messagebox.askyesno(
                    "Drone is still flying",
                    "Close HIVE anyway? The simulated drone will no longer get orders."):
                return
        if self.link:
            self.link.stop()
        self.root.destroy()


def main():
    root = tk.Tk()
    try:
        HiveWindow(root)
    except Exception as error:
        root.withdraw()
        messagebox.showerror("HIVE could not start", str(error))
        return
    root.mainloop()


if __name__ == "__main__":
    main()
