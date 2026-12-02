import tkinter as tk
from tkinter import ttk
import serial
import time
import math
from collections import deque

import matplotlib
matplotlib.use("TkAgg")

import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.patches import Arc

# ---------------- CONFIGURATION ----------------

PORT = "COM8"
BAUD = 9600

MAX_DISTANCE = 100
ALERT_DISTANCE = 25

# ---------------- COLORS ----------------

BG = "#080e12"
PANEL = "#101b20"
GREEN = "#00ff88"
DIM_GREEN = "#087c50"
WHITE = "#d8e8e5"
RED = "#ff4545"
YELLOW = "#ffc857"

# ---------------- APPLICATION ----------------

class RadarApp:

    def __init__(self, root):

        self.root = root
        self.root.title("RADAR SYSTEM V2.0")
        self.root.geometry("1250x820")
        self.root.configure(bg=BG)

        self.arduino = None
        self.scanning = False

        self.current_angle = 90
        self.current_distance = 0
        self.previous_angle = 15

        self.targets = {}
        self.history = deque(maxlen=100)

        self.total_readings = 0
        self.detected_readings = 0

        self.create_ui()
        self.connect_arduino()

        self.root.after(30, self.update_radar)

    # ---------------- UI ----------------

    def create_ui(self):

        header = tk.Frame(self.root, bg=PANEL, height=75)
        header.pack(fill="x")

        tk.Label(
            header,
            text="RADAR SYSTEM",
            font=("Consolas", 25, "bold"),
            fg=GREEN,
            bg=PANEL
        ).pack(side="left", padx=25, pady=15)

        tk.Label(
            header,
            text="ULTRASONIC DETECTION  |  V2.0",
            font=("Consolas", 11),
            fg=WHITE,
            bg=PANEL
        ).pack(side="right", padx=25)

        # Status cards

        cards = tk.Frame(self.root, bg=BG)
        cards.pack(fill="x", padx=15, pady=12)

        self.angle_label = self.make_card(
            cards, "SERVO ANGLE", "90°"
        )

        self.distance_label = self.make_card(
            cards, "DISTANCE", "-- cm"
        )

        self.objects_label = self.make_card(
            cards, "DETECTION POINTS", "0"
        )

        self.connection_label = self.make_card(
            cards, "CONNECTION", "OFFLINE"
        )

        # Main display

        display = tk.Frame(self.root, bg=BG)
        display.pack(fill="both", expand=True, padx=15)

        self.figure = plt.Figure(
            figsize=(10, 5.5),
            dpi=100,
            facecolor=BG
        )

        self.radar_ax = self.figure.add_subplot(121)
        self.graph_ax = self.figure.add_subplot(122)

        self.setup_radar()
        self.setup_graph()

        self.canvas = FigureCanvasTkAgg(
            self.figure,
            master=display
        )

        self.canvas.get_tk_widget().pack(
            fill="both",
            expand=True
        )

        # Controls

        controls = tk.Frame(self.root, bg=PANEL)
        controls.pack(fill="x", padx=15, pady=10)

        style = ttk.Style()
        style.theme_use("clam")

        style.configure(
            "TButton",
            font=("Consolas", 11, "bold"),
            padding=10,
            background="#19352c",
            foreground=GREEN
        )

        style.map(
            "TButton",
            background=[("active", "#285441")]
        )

        ttk.Button(
            controls,
            text="START SCAN",
            command=self.start_scan
        ).pack(side="left", padx=12, pady=10)

        ttk.Button(
            controls,
            text="STOP SCAN",
            command=self.stop_scan
        ).pack(side="left", padx=12)

        ttk.Button(
            controls,
            text="CLEAR TARGETS",
            command=self.clear_targets
        ).pack(side="left", padx=12)

        ttk.Button(
            controls,
            text="RECONNECT",
            command=self.connect_arduino
        ).pack(side="left", padx=12)

        self.alert_label = tk.Label(
            controls,
            text="SYSTEM READY",
            font=("Consolas", 12, "bold"),
            fg=GREEN,
            bg=PANEL
        )

        self.alert_label.pack(side="right", padx=20)

    def make_card(self, parent, title, value):

        frame = tk.Frame(
            parent,
            bg=PANEL,
            padx=20,
            pady=12
        )

        frame.pack(
            side="left",
            fill="both",
            expand=True,
            padx=5
        )

        tk.Label(
            frame,
            text=title,
            fg=WHITE,
            bg=PANEL,
            font=("Consolas", 10)
        ).pack()

        label = tk.Label(
            frame,
            text=value,
            fg=GREEN,
            bg=PANEL,
            font=("Consolas", 19, "bold")
        )

        label.pack(pady=5)

        return label

    # ---------------- RADAR GRAPH ----------------

    def setup_radar(self):

        ax = self.radar_ax

        ax.set_facecolor(BG)
        ax.set_xlim(-MAX_DISTANCE, MAX_DISTANCE)
        ax.set_ylim(0, MAX_DISTANCE)
        ax.set_aspect("equal")

        ax.set_title(
            "LIVE RADAR SCANNER",
            color=GREEN,
            fontsize=14,
            pad=15
        )

        ax.axis("off")

        # Radar semicircle rings

        for radius in [20, 40, 60, 80, 100]:

            arc = Arc(
                (0, 0),
                radius * 2,
                radius * 2,
                theta1=0,
                theta2=180,
                color=DIM_GREEN,
                linewidth=1
            )

            ax.add_patch(arc)

            ax.text(
                2, radius,
                str(radius),
                color=GREEN,
                fontsize=8
            )

        # Radar angle lines

        for angle in range(0, 181, 30):

            rad = math.radians(angle)

            x = MAX_DISTANCE * math.cos(rad)
            y = MAX_DISTANCE * math.sin(rad)

            ax.plot(
                [0, x],
                [0, y],
                color=DIM_GREEN,
                linewidth=0.7
            )

        # Scanning line

        self.scan_line, = ax.plot(
            [], [],
            color=GREEN,
            linewidth=2
        )

        # Detected objects

        self.target_points = ax.scatter(
            [], [],
            color=RED,
            s=45,
            edgecolors="white",
            linewidths=0.5
        )

    # ---------------- DISTANCE GRAPH ----------------

    def setup_graph(self):

        ax = self.graph_ax

        ax.set_facecolor(PANEL)

        ax.set_title(
            "DISTANCE HISTORY",
            color=GREEN,
            fontsize=14
        )

        ax.set_xlabel(
            "Recent readings",
            color=WHITE
        )

        ax.set_ylabel(
            "Distance (cm)",
            color=WHITE
        )

        ax.tick_params(colors=WHITE)

        for spine in ax.spines.values():
            spine.set_color(DIM_GREEN)

        ax.set_ylim(0, MAX_DISTANCE)
        ax.set_xlim(0, 100)

        ax.grid(
            color=DIM_GREEN,
            alpha=0.4
        )

        self.history_line, = ax.plot(
            [],
            [],
            color=GREEN,
            linewidth=2
        )

    # ---------------- ARDUINO ----------------

    def connect_arduino(self):

        try:

            if self.arduino and self.arduino.is_open:
                self.arduino.close()

            self.arduino = serial.Serial(
                PORT,
                BAUD,
                timeout=0.001
            )

            time.sleep(2)

            self.arduino.reset_input_buffer()

            self.connection_label.config(
                text="CONNECTED",
                fg=GREEN
            )

            self.alert_label.config(
                text="ARDUINO ONLINE",
                fg=GREEN
            )

            self.scanning = True

            self.arduino.write(b"S")

        except serial.SerialException as error:

            self.arduino = None

            self.connection_label.config(
                text="OFFLINE",
                fg=RED
            )

            self.alert_label.config(
                text="CONNECTION ERROR",
                fg=RED
            )

            print("Arduino connection error:", error)

    def start_scan(self):

        if self.arduino and self.arduino.is_open:

            self.arduino.write(b"S")
            self.scanning = True

            self.alert_label.config(
                text="SCANNING ACTIVE",
                fg=GREEN
            )

    def stop_scan(self):

        if self.arduino and self.arduino.is_open:

            self.arduino.write(b"P")
            self.scanning = False

            self.alert_label.config(
                text="SCANNING PAUSED",
                fg=YELLOW
            )

    def clear_targets(self):

        self.targets.clear()
        self.history.clear()

        self.detected_readings = 0

        self.alert_label.config(
            text="TARGETS CLEARED",
            fg=GREEN
        )

    # ---------------- DATA PROCESSING ----------------

    def update_radar(self):

        if self.arduino and self.arduino.is_open:

            try:

                while self.arduino.in_waiting:

                    data = self.arduino.readline().decode(
                        "utf-8",
                        errors="ignore"
                    ).strip()

                    if "," not in data:
                        continue

                    angle, distance = map(
                        int,
                        data.split(",")
                    )

                    if not 15 <= angle <= 165:
                        continue

                    if not 0 <= distance <= 400:
                        continue

                    # New sweep begins

                    if angle < self.previous_angle:
                        self.targets.clear()

                    self.previous_angle = angle

                    self.current_angle = angle
                    self.current_distance = distance

                    self.total_readings += 1

                    if 0 < distance <= MAX_DISTANCE:

                        self.targets[angle] = distance

                        self.history.append(distance)

                    else:

                        self.targets.pop(angle, None)

                self.update_display()

            except (ValueError, serial.SerialException) as error:

                print("Radar reading error:", error)

        self.root.after(30, self.update_radar)

    # ---------------- DISPLAY UPDATE ----------------

    def update_display(self):

        angle = self.current_angle
        distance = self.current_distance

        self.angle_label.config(
            text=f"{angle}°"
        )

        if 0 < distance <= MAX_DISTANCE:

            self.distance_label.config(
                text=f"{distance} cm"
            )

        else:

            self.distance_label.config(
                text="NO ECHO"
            )

        self.objects_label.config(
            text=str(len(self.targets))
        )

        # Radar scanning line

        rad = math.radians(angle)

        x = MAX_DISTANCE * math.cos(rad)
        y = MAX_DISTANCE * math.sin(rad)

        self.scan_line.set_data(
            [0, x],
            [0, y]
        )

        # Target coordinates

        points = []

        for a, d in self.targets.items():

            theta = math.radians(a)

            px = d * math.cos(theta)
            py = d * math.sin(theta)

            points.append([px, py])

        if points:

            self.target_points.set_offsets(points)

        else:

            self.target_points.set_offsets(
                [[0, 0]]
            )

            self.target_points.set_sizes([0])

        # Distance history

        values = list(self.history)

        self.history_line.set_data(
            range(len(values)),
            values
        )

        self.graph_ax.set_xlim(
            0,
            max(100, len(values))
        )

        self.canvas.draw_idle()

        # Nearby object warning

        if 0 < distance <= ALERT_DISTANCE:

            self.alert_label.config(
                text="WARNING: NEAR OBJECT!",
                fg=RED
            )

        elif self.scanning:

            self.alert_label.config(
                text="SCANNING ACTIVE",
                fg=GREEN
            )

    # ---------------- CLOSE ----------------

    def close(self):

        if self.arduino and self.arduino.is_open:

            try:
                self.arduino.write(b"P")
                self.arduino.close()

            except serial.SerialException:
                pass

        self.root.destroy()


# ---------------- RUN APPLICATION ----------------

root = tk.Tk()

app = RadarApp(root)

root.protocol("WM_DELETE_WINDOW", app.close)

root.mainloop()