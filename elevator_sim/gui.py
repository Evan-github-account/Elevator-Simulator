"""tkinter GUI."""
from __future__ import annotations

import random
import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk

from .benchmark import COLUMNS, format_row, run_benchmark
from .building import Building, SimConfig
from .elevator import ElevatorConfig, ElevatorState
from .models import Direction, HallCall
from .schedulers import SCHEDULERS, create_scheduler, key_from_label
from .traffic import TrafficGenerator, TrafficPattern

PALETTE = ["#4C8BF5", "#F5A623", "#34C38F", "#E5534B", "#A06CD5", "#00B8D9", "#F06292", "#A1887F"]
BG = "#1b1f2b"
SHAFT_BG = "#272d3d"
ZONE_BG = "#2f3850"
LINE = "#343b50"
TEXT = "#e6e9f0"
MUTED = "#5d6680"
DOOR_LIGHT = "#fbefc0"
FONT = "Segoe UI"

BTN_X = {Direction.UP: 68, Direction.DOWN: 108}   # x of the hall call buttons on the left
FRAME_MS = 30
MAX_STEP = 0.05


def _blend(c1: str, c2: str, t: float) -> str:
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


class ElevatorApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Elevator Group Control Simulator")
        self.geometry("1360x860")
        self.minsize(1100, 680)
        self.configure(bg=BG)

        self.var_algo = tk.StringVar(value=SCHEDULERS["eta"].label)
        self.var_floors = tk.IntVar(value=12)
        self.var_elevs = tk.IntVar(value=4)
        self.var_pattern = tk.StringVar(value=TrafficPattern.UNIFORM.value)
        self.var_rate = tk.DoubleVar(value=12.0)
        self.var_speed = tk.DoubleVar(value=3.0)
        self.var_mode = tk.StringVar(value="auto")
        self.var_car = tk.IntVar(value=0)   # elevator operated by the manual car panel
        self.var_bench_dur = tk.IntVar(value=1800)
        self.running = True
        self.frame = 0
        self._log_seen = -1
        self.stat_vars: dict[str, tk.StringVar] = {}

        self._setup_style()
        self._build_ui()
        self._new_building()
        self._last = time.perf_counter()
        self.after(FRAME_MS, self._loop)

    # ================================================================ UI
    def _setup_style(self) -> None:
        st = ttk.Style(self)
        st.theme_use("clam")
        panel = "#232838"
        st.configure(".", background=panel, foreground=TEXT, font=(FONT, 10),
                     fieldbackground="#2d3346", bordercolor="#3a4158")
        st.configure("TFrame", background=panel)
        st.configure("TLabel", background=panel, foreground=TEXT)
        st.configure("Muted.TLabel", foreground="#9aa3b8", font=(FONT, 9))
        st.configure("Head.TLabel", font=(FONT, 11, "bold"))
        st.configure("Stat.TLabel", font=("Consolas", 11, "bold"), foreground="#8fd3ff")
        st.configure("TButton", background="#34405e", foreground=TEXT, padding=(8, 5))
        st.map("TButton", background=[("active", "#46557c")])
        st.configure("Accent.TButton", background="#3d6fd9")
        st.map("Accent.TButton", background=[("active", "#5585ea")])
        st.configure("TCombobox", arrowcolor=TEXT, foreground=TEXT)
        st.map("TCombobox", fieldbackground=[("readonly", "#2d3346")],
               foreground=[("readonly", TEXT)], selectbackground=[("readonly", "#2d3346")])
        self.option_add("*TCombobox*Listbox.background", "#2d3346")
        self.option_add("*TCombobox*Listbox.foreground", TEXT)
        st.configure("TSpinbox", arrowcolor=TEXT, foreground=TEXT)
        st.configure("Horizontal.TScale", background=panel, troughcolor="#2d3346")
        st.configure("TLabelframe", background=panel, bordercolor="#3a4158")
        st.configure("TLabelframe.Label", background=panel, foreground="#9fc1ff", font=(FONT, 10, "bold"))
        st.configure("Treeview", background="#262c3c", fieldbackground="#262c3c", foreground=TEXT,
                     rowheight=22, font=(FONT, 9))
        st.configure("TNotebook", background=panel, borderwidth=0)
        st.configure("TNotebook.Tab", background="#2d3346", foreground="#9aa3b8", padding=(10, 4))
        st.map("TNotebook.Tab", background=[("selected", "#34405e")], foreground=[("selected", TEXT)])
        st.configure("Treeview.Heading", background="#34405e", foreground=TEXT, font=(FONT, 9, "bold"))

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        self.canvas = tk.Canvas(self, bg=BG, highlightthickness=0)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.canvas.bind("<Button-1>", self._on_canvas_click)

        side = ttk.Frame(self, padding=10, width=380)
        side.grid(row=0, column=1, sticky="ns")
        side.grid_propagate(False)
        side.columnconfigure(0, weight=1)

        # --- algorithm
        f_alg = ttk.LabelFrame(side, text="Dispatching algorithm", padding=8)
        f_alg.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        f_alg.columnconfigure(0, weight=1)
        cb = ttk.Combobox(f_alg, textvariable=self.var_algo, state="readonly",
                          values=[c.label for c in SCHEDULERS.values()])
        cb.grid(row=0, column=0, sticky="ew")
        cb.bind("<<ComboboxSelected>>", self._on_algo_change)
        self.lbl_desc = ttk.Label(f_alg, style="Muted.TLabel", wraplength=340, justify="left")
        self.lbl_desc.grid(row=1, column=0, sticky="ew", pady=(6, 0))

        # --- building settings
        f_cfg = ttk.LabelFrame(side, text="Building (press \"Apply and reset\")", padding=8)
        f_cfg.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        for i, (txt, var, lo, hi) in enumerate([("Floors", self.var_floors, 2, 40),
                                                 ("Elevators", self.var_elevs, 1, 8)]):
            ttk.Label(f_cfg, text=txt).grid(row=0, column=i * 2, sticky="w", padx=(0, 4))
            ttk.Spinbox(f_cfg, from_=lo, to=hi, textvariable=var, width=4).grid(
                row=0, column=i * 2 + 1, sticky="w", padx=(0, 10))

        # --- operating mode + speed
        f_mode = ttk.LabelFrame(side, text="Operating mode", padding=8)
        f_mode.grid(row=2, column=0, sticky="ew", pady=(0, 8))
        f_mode.columnconfigure(1, weight=1)
        mf = ttk.Frame(f_mode)
        mf.grid(row=0, column=0, columnspan=3, sticky="ew")
        for i, (val, txt) in enumerate((("auto", "Automatic"), ("manual", "Fully manual"))):
            tk.Radiobutton(mf, text=txt, value=val, variable=self.var_mode, indicatoron=0,
                           command=self._on_mode_change, font=(FONT, 10, "bold"), width=12,
                           bg="#2d3346", fg=TEXT, selectcolor="#3d6fd9", activebackground="#46557c",
                           activeforeground=TEXT, relief="flat", bd=0, pady=4).grid(
                row=0, column=i, padx=(0, 6))
        ttk.Label(f_mode, text="Simulation speed").grid(row=1, column=0, sticky="w", pady=(8, 0))
        self.lbl_speed = ttk.Label(f_mode, width=6)
        ttk.Scale(f_mode, from_=0.5, to=30, variable=self.var_speed,
                  command=lambda _=None: self._update_speed_label()).grid(
            row=1, column=1, sticky="ew", padx=8, pady=(8, 0))
        self.lbl_speed.grid(row=1, column=2, sticky="e", pady=(8, 0))
        self.lbl_hint = ttk.Label(f_mode, style="Muted.TLabel", wraplength=340, justify="left")
        self.lbl_hint.grid(row=2, column=0, columnspan=3, sticky="w", pady=(6, 0))

        # --- automatic mode: passenger traffic
        self.f_tr = f_tr = ttk.LabelFrame(side, text="Automatic passengers", padding=8)
        f_tr.grid(row=3, column=0, sticky="ew", pady=(0, 8))
        f_tr.columnconfigure(1, weight=1)
        ttk.Label(f_tr, text="Pattern").grid(row=0, column=0, sticky="w")
        cb2 = ttk.Combobox(f_tr, textvariable=self.var_pattern, state="readonly",
                           values=[p.value for p in TrafficPattern])
        cb2.grid(row=0, column=1, columnspan=2, sticky="ew", padx=(8, 0))
        cb2.bind("<<ComboboxSelected>>", self._on_traffic_change)
        self.lbl_rate = ttk.Label(f_tr, width=8)
        ttk.Label(f_tr, text="Call rate").grid(row=1, column=0, sticky="w", pady=(6, 0))
        ttk.Scale(f_tr, from_=0, to=80, variable=self.var_rate,
                  command=lambda _=None: self._on_traffic_change()).grid(
            row=1, column=1, sticky="ew", padx=8, pady=(6, 0))
        self.lbl_rate.grid(row=1, column=2, sticky="e", pady=(6, 0))

        # --- fully manual: car button panel
        self.f_car = f_car = ttk.LabelFrame(side, text="Car buttons", padding=8)
        f_car.grid(row=3, column=0, sticky="ew", pady=(0, 8))
        self.f_car_sel = ttk.Frame(f_car)
        self.f_car_sel.pack(fill="x")
        self.f_car_btns = ttk.Frame(f_car)
        self.f_car_btns.pack(fill="x", pady=(6, 0))
        self.car_buttons: list[tk.Button] = []

        # --- controls
        f_ctl = ttk.Frame(side)
        f_ctl.grid(row=4, column=0, sticky="ew", pady=(0, 8))
        for i in range(3):
            f_ctl.columnconfigure(i, weight=1)
        self.btn_run = ttk.Button(f_ctl, text="⏸ Pause", command=self._toggle_run)
        self.btn_run.grid(row=0, column=0, sticky="ew", padx=(0, 4))
        ttk.Button(f_ctl, text="↻ Apply and reset", command=self._new_building).grid(
            row=0, column=1, sticky="ew", padx=4)
        ttk.Button(f_ctl, text="📊 Compare", style="Accent.TButton",
                   command=self._open_benchmark).grid(row=0, column=2, sticky="ew", padx=(4, 0))

        # --- statistics
        f_st = ttk.LabelFrame(side, text="Live statistics", padding=8)
        f_st.grid(row=5, column=0, sticky="ew", pady=(0, 8))
        items = [("time", "Sim time"), ("spawned", "Passengers"), ("completed", "Delivered"),
                 ("calls", "Lit calls"), ("stops", "Stops"), ("throughput", "Per hour"),
                 ("avg_wait", "Avg wait"), ("max_wait", "Max wait"), ("long_wait_pct", "Wait > 60 s"),
                 ("avg_ride", "Avg ride"), ("avg_journey", "Avg journey"), ("distance", "Floors run")]
        for i, (k, txt) in enumerate(items):
            r, c = divmod(i, 2)
            ttk.Label(f_st, text=txt).grid(row=r, column=c * 2, sticky="w", padx=(0, 6))
            v = tk.StringVar(value="-")
            self.stat_vars[k] = v
            ttk.Label(f_st, textvariable=v, style="Stat.TLabel", width=9).grid(
                row=r, column=c * 2 + 1, sticky="w", padx=(0, 10))

        # --- dispatch log / elevator status (tabs, to save space)
        nb = ttk.Notebook(side)
        nb.grid(row=6, column=0, sticky="nsew")
        side.rowconfigure(6, weight=1)
        self.txt_log = tk.Text(nb, height=5, bg="#1f2433", fg="#b9c2d6", font=("Consolas", 9),
                               relief="flat", wrap="none", state="disabled")
        nb.add(self.txt_log, text=" Dispatch log ")
        cols = (("name", "Car", 44), ("floor", "Floor", 48), ("dir", "Dir", 40),
                ("state", "State", 80), ("stops", "Stops", 130))
        self.tree = ttk.Treeview(nb, columns=[c[0] for c in cols], show="headings", height=5)
        for key, txt, w in cols:
            self.tree.heading(key, text=txt)
            self.tree.column(key, width=w, anchor="center", stretch=(key == "stops"))
        nb.add(self.tree, text=" Elevator status ")

        self._update_speed_label()
        self._update_desc()

    # ================================================================ events
    def _current_key(self) -> str:
        return key_from_label(self.var_algo.get())

    def _update_desc(self) -> None:
        self.lbl_desc.configure(text=SCHEDULERS[self._current_key()].description)

    def _update_speed_label(self) -> None:
        self.lbl_speed.configure(text=f"{self.var_speed.get():.1f}x")

    def _on_algo_change(self, _evt=None) -> None:
        self._update_desc()
        self.building.set_scheduler(create_scheduler(self._current_key()))

    def _on_traffic_change(self, _evt=None) -> None:
        self.lbl_rate.configure(text=f"{self.var_rate.get():.0f} /min")
        if hasattr(self, "traffic"):
            self.traffic.pattern = TrafficPattern.from_label(self.var_pattern.get())
            self.traffic.rate_per_min = self.var_rate.get()

    def _toggle_run(self) -> None:
        self.running = not self.running
        self.btn_run.configure(text="⏸ Pause" if self.running else "▶ Resume")

    def _read_int(self, var: tk.IntVar, lo: int, hi: int, name: str) -> int:
        try:
            v = int(var.get())
        except (tk.TclError, ValueError):
            raise ValueError(f"{name} must be an integer")
        if not lo <= v <= hi:
            raise ValueError(f"{name} must be between {lo} and {hi}")
        return v

    def _new_building(self) -> None:
        try:
            floors = self._read_int(self.var_floors, 2, 40, "Floors")
            elevs = self._read_int(self.var_elevs, 1, 8, "Elevators")
        except ValueError as e:
            messagebox.showerror("Invalid setting", str(e))
            return
        self.traffic = TrafficGenerator(TrafficPattern.from_label(self.var_pattern.get()),
                                        self.var_rate.get())
        cfg = SimConfig(floors, elevs, ElevatorConfig())
        self.building = Building(cfg, create_scheduler(self._current_key()), self.traffic)
        self._geom = None
        self._log_seen = -1
        self._on_traffic_change()
        self._rebuild_car_panel()
        self._on_mode_change()

    # ---------------------------------------------------------------- mode
    @property
    def manual(self) -> bool:
        return self.var_mode.get() == "manual"

    def _on_mode_change(self) -> None:
        self.building.auto_traffic = not self.manual
        if self.manual:
            self.f_tr.grid_remove()
            self.f_car.grid()
            self.lbl_hint.configure(text="Fully manual: no automatic passengers. Click ▲ / ▼ on the left to call; "
                                         "click a floor in a shaft, or use the panel below, to press that car's floor button.")
        else:
            self.f_car.grid_remove()
            self.f_tr.grid()
            self.lbl_hint.configure(text="Automatic: passengers arrive at random by the pattern and rate, then press a random floor "
                                         "inside the car. Click ▲ / ▼ on the left to add a passenger.")

    # ---------------------------------------------------------------- car button panel
    def _rebuild_car_panel(self) -> None:
        for w in self.f_car_sel.winfo_children() + self.f_car_btns.winfo_children():
            w.destroy()
        b = self.building
        if self.var_car.get() >= len(b.elevators):
            self.var_car.set(0)
        ttk.Label(self.f_car_sel, text="Elevator").pack(side="left", padx=(0, 6))
        for i, e in enumerate(b.elevators):
            color = PALETTE[i % len(PALETTE)]
            tk.Radiobutton(self.f_car_sel, text=e.name, value=i, variable=self.var_car, indicatoron=0,
                           command=self._refresh_car_panel, font=(FONT, 9, "bold"), width=3,
                           bg="#2d3346", fg=color, selectcolor=_blend(color, BG, 0.45),
                           activebackground="#46557c", relief="flat", bd=0, pady=2).pack(side="left", padx=1)
        cols = 8
        n = b.num_floors
        self.car_buttons = [None] * n  # type: ignore[list-item]
        for idx, f in enumerate(range(n - 1, -1, -1)):   # highest floor first
            r, c = divmod(idx, cols)
            btn = tk.Button(self.f_car_btns, text=str(f + 1), width=3, font=("Consolas", 9, "bold"),
                            relief="flat", bd=0, bg="#2d3346", fg=TEXT, activebackground="#46557c",
                            activeforeground=TEXT, command=lambda f=f: self._press_car(self.var_car.get(), f))
            btn.grid(row=r, column=c, padx=1, pady=1)
            self.car_buttons[f] = btn
        self._refresh_car_panel()

    def _refresh_car_panel(self) -> None:
        b = self.building
        i = self.var_car.get()
        if not self.car_buttons or i >= len(b.elevators):
            return
        e = b.elevators[i]
        color = PALETTE[i % len(PALETTE)]
        self.f_car.configure(text=f"{e.name} car buttons (now {e.floor + 1}F {e.direction.symbol})")
        for f, btn in enumerate(self.car_buttons):
            lit = f in e.car_calls
            btn.configure(bg=color if lit else "#2d3346", fg="#ffffff" if lit else TEXT)

    def _press_car(self, idx: int, floor: int) -> None:
        self.building.press_car_button(idx, floor)
        self.var_car.set(idx)
        self._refresh_car_panel()

    # ---------------------------------------------------------------- canvas clicks
    def _on_canvas_click(self, evt) -> None:
        g = self._geom
        if not g:
            return
        n = self.building.num_floors
        f = int((g["bottom_y"] - evt.y) // g["fh"])
        if not 0 <= f < n:
            return
        if evt.x > g["left_w"]:
            # click in a shaft -> press that floor inside that elevator
            for i, (x0, x1) in enumerate(g["shafts"]):
                if x0 <= evt.x <= x1:
                    self._press_car(i, f)
                    return
            return
        valid = [d for d in (Direction.UP, Direction.DOWN)
                 if not ((d is Direction.UP and f == n - 1) or (d is Direction.DOWN and f == 0))]
        # a click on ▲ / ▼ presses it; elsewhere a random direction
        clicked = [d for d in valid if abs(evt.x - BTN_X[d]) <= 18]
        d = clicked[0] if clicked else random.choice(valid)
        if self.manual:
            self.building.press_hall_button(f, d)
        else:
            self.building.add_passenger(f, d)

    # ================================================================ main loop
    def _loop(self) -> None:
        now = time.perf_counter()
        real_dt = min(now - self._last, 0.1)
        self._last = now
        if self.running:
            sim_dt = real_dt * self.var_speed.get()
            while sim_dt > 1e-9:
                d = min(sim_dt, MAX_STEP)
                self.building.step(d)
                sim_dt -= d
        self._draw()
        self.frame += 1
        if self.frame % 6 == 0:
            self._update_panels()
        self.after(FRAME_MS, self._loop)

    # ================================================================ drawing
    def _draw(self) -> None:
        c = self.canvas
        W, H = c.winfo_width(), c.winfo_height()
        if W < 100 or H < 100:
            return
        c.delete("all")
        b = self.building
        n, m = b.num_floors, len(b.elevators)
        top, bottom, left_w = 40, 12, 150
        bottom_y = H - bottom
        fh = (bottom_y - top) / n
        gap = 14
        sw = min(120, (W - left_w - 30 - gap * (m - 1)) / m)
        x_start = left_w + 15 + max(0, (W - left_w - 30 - (sw * m + gap * (m - 1))) / 2)
        self._geom = {"left_w": left_w, "bottom_y": bottom_y, "fh": fh,
                      "shafts": [(x_start + i * (sw + gap), x_start + i * (sw + gap) + sw) for i in range(m)]}
        small = fh < 24
        fsz = 8 if small else 10

        def cy_of(pos: float) -> float:
            return bottom_y - (pos + 0.5) * fh

        # floor rows
        for f in range(n):
            y0, y1 = bottom_y - (f + 1) * fh, bottom_y - f * fh
            if f % 2 == 0:
                c.create_rectangle(0, y0, W, y1, fill="#1f2431", outline="")
            c.create_line(0, y1, W, y1, fill=LINE)
            cy = (y0 + y1) / 2
            c.create_text(12, cy, text=f"{f + 1}F", anchor="w", fill=TEXT, font=(FONT, fsz, "bold"))
            # hall buttons show only whether they are pressed (lit colour = assigned elevator), not how many wait
            for d, x in ((Direction.UP, BTN_X[Direction.UP]), (Direction.DOWN, BTN_X[Direction.DOWN])):
                if (d is Direction.UP and f == n - 1) or (d is Direction.DOWN and f == 0):
                    continue
                owner = b.hall_calls.get(HallCall(f, d))
                rr = max(6.0, min(11.0, fh * 0.32))
                if owner:
                    color = PALETTE[owner.id % len(PALETTE)]
                    c.create_oval(x - rr, cy - rr, x + rr, cy + rr, fill=_blend(color, BG, 0.55),
                                  outline=color, width=2)
                    c.create_text(x, cy, text=d.symbol, fill="#ffffff", font=(FONT, fsz, "bold"))
                else:
                    c.create_oval(x - rr, cy - rr, x + rr, cy + rr, fill="", outline="#3d4560")
                    c.create_text(x, cy, text=d.symbol, fill=MUTED, font=(FONT, fsz, "bold"))
        c.create_line(left_w, top, left_w, bottom_y, fill=LINE)
        c.create_text(12, top - 20, text="Floor   Call buttons", anchor="w", fill="#9aa3b8", font=(FONT, 9))

        # shafts
        for i, e in enumerate(b.elevators):
            color = PALETTE[i % len(PALETTE)]
            x0 = x_start + i * (sw + gap)
            x1 = x0 + sw
            c.create_rectangle(x0, top, x1, bottom_y, fill=SHAFT_BG, outline="")
            if e.zone:
                lo, hi = e.zone
                c.create_rectangle(x0, bottom_y - (hi + 1) * fh, x1, bottom_y - lo * fh,
                                   fill=ZONE_BG, outline="")
                c.create_rectangle(x0, bottom_y - fh, x1, bottom_y, fill=ZONE_BG, outline="")
            for f in range(1, n):
                y = bottom_y - f * fh
                c.create_line(x0, y, x1, y, fill="#30374a")
            c.create_text((x0 + x1) / 2, top - 22, text=e.name, fill=color, font=(FONT, 12, "bold"))
            c.create_rectangle(x0, top - 8, x1, top - 4, fill=color, outline="")

            # stop marks: dot on the right = car button; triangle on the left = assigned hall call
            r = max(2.5, min(5, fh * 0.15))
            for f in e.car_calls:
                cy = cy_of(f)
                c.create_oval(x1 - 6 - 2 * r, cy - r, x1 - 6, cy + r, fill=color, outline="")
            for f, dirs in e.hall_calls.items():
                cy = cy_of(f)
                for d in dirs:
                    dy = r if d is Direction.UP else -r   # base at the bottom -> tip points up
                    c.create_polygon(x0 + 5, cy + dy, x0 + 5 + r * 2, cy + dy,
                                     x0 + 5 + r, cy - dy, fill="", outline=color, width=1.5)

            # car
            ch = min(fh * 0.84, 70)
            cw = sw * 0.62
            cx, cy = (x0 + x1) / 2, cy_of(e.position)
            bx0, by0, bx1, by1 = cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2
            if e.state is ElevatorState.DOORS_OPEN:
                c.create_rectangle(bx0, by0, bx1, by1, fill=DOOR_LIGHT, outline=color, width=2)
                pw = cw * 0.14
                c.create_rectangle(bx0, by0, bx0 + pw, by1, fill=color, outline="")
                c.create_rectangle(bx1 - pw, by0, bx1, by1, fill=color, outline="")
                txt_color = "#2b2b2b"
            else:
                fill = color if e.state is ElevatorState.MOVING else _blend(color, SHAFT_BG, 0.45)
                c.create_rectangle(bx0, by0, bx1, by1, fill=fill, outline=_blend(color, "#ffffff", 0.3))
                c.create_line(cx, by0 + 2, cx, by1 - 2, fill=_blend(color, "#000000", 0.35))
                txt_color = "#ffffff"
            label = f"{e.direction.symbol} {e.floor + 1}F"
            c.create_text(cx, cy, text=label, fill=txt_color, font=(FONT, fsz, "bold"))

    def _update_panels(self) -> None:
        b = self.building
        if self.manual:
            self._refresh_car_panel()
        st = b.stats()
        m, s = divmod(int(st["time"]), 60)
        fmt = {
            "time": f"{m:02d}:{s:02d}", "spawned": f"{st['spawned']}", "completed": f"{st['completed']}",
            "calls": f"{len(b.hall_calls)}", "stops": f"{st['stops']}",
            "throughput": f"{st['throughput']:.0f}",
            "avg_wait": f"{st['avg_wait']:.1f}s", "max_wait": f"{st['max_wait']:.1f}s",
            "long_wait_pct": f"{st['long_wait_pct']:.1f}%", "avg_ride": f"{st['avg_ride']:.1f}s",
            "avg_journey": f"{st['avg_journey']:.1f}s", "distance": f"{st['distance']:.0f}",
        }
        for k, v in fmt.items():
            self.stat_vars[k].set(v)

        rows = self.tree.get_children()
        if len(rows) != len(b.elevators):
            self.tree.delete(*rows)
            rows = [self.tree.insert("", "end") for _ in b.elevators]
        for iid, e in zip(rows, b.elevators):
            stops = sorted(e.stop_floors())
            stop_txt = " ".join(f"{f + 1}" for f in stops[:10]) + (" …" if len(stops) > 10 else "")
            self.tree.item(iid, values=(e.name, f"{e.position + 1:.1f}", e.direction.symbol,
                                        e.state.value, stop_txt))

        if b.log_counter != self._log_seen:
            self._log_seen = b.log_counter
            self.txt_log.configure(state="normal")
            self.txt_log.delete("1.0", "end")
            self.txt_log.insert("end", "\n".join(list(b.log)[-40:][::-1]))
            self.txt_log.configure(state="disabled")

    # ================================================================ algorithm comparison
    def _open_benchmark(self) -> None:
        win = tk.Toplevel(self)
        win.title("Algorithm comparison (same passengers)")
        win.geometry("980x380")
        win.configure(bg="#232838")
        top = ttk.Frame(win, padding=10)
        top.pack(fill="x")
        ttk.Label(top, text="Simulated time (s)").pack(side="left")
        ttk.Spinbox(top, from_=300, to=14400, increment=300, textvariable=self.var_bench_dur,
                    width=7).pack(side="left", padx=6)
        lbl = ttk.Label(top, style="Muted.TLabel")
        btn = ttk.Button(top, text="Run comparison", style="Accent.TButton")
        btn.pack(side="left", padx=6)
        lbl.pack(side="left", padx=10)

        tree = ttk.Treeview(win, columns=[c[0] for c in COLUMNS], show="headings")
        for key, txt, _ in COLUMNS:
            tree.heading(key, text=txt)
            tree.column(key, width=180 if key == "algorithm" else 95, anchor="center")
        tree.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        def start() -> None:
            try:
                floors = self._read_int(self.var_floors, 2, 40, "Floors")
                elevs = self._read_int(self.var_elevs, 1, 8, "Elevators")
                dur = self._read_int(self.var_bench_dur, 60, 14400, "Simulated time")
            except ValueError as err:
                messagebox.showerror("Invalid setting", str(err), parent=win)
                return
            pattern = TrafficPattern.from_label(self.var_pattern.get())
            rate = self.var_rate.get()
            btn.state(["disabled"])
            tree.delete(*tree.get_children())
            desc = f"{floors} floors / {elevs} elevators / {pattern.value} / {rate:.0f} calls/min"

            def progress(name: str) -> None:
                self.after(0, lambda: lbl.configure(text=f"Running: {name} …  ({desc})"))

            def work() -> None:
                try:
                    res = run_benchmark(floors, elevs, pattern, rate, float(dur), progress=progress)
                except Exception as err:  # noqa: BLE001
                    self.after(0, lambda: (messagebox.showerror("Error", str(err), parent=win),
                                           btn.state(["!disabled"])))
                    return
                self.after(0, lambda: done(res))

            def done(res) -> None:
                if not win.winfo_exists():
                    return
                best = min(res, key=lambda r: r["avg_wait"])
                for r in sorted(res, key=lambda r: r["avg_wait"]):
                    tree.insert("", "end", values=format_row(r),
                                tags=("best",) if r is best else ())
                tree.tag_configure("best", background="#2e4a35")
                lbl.configure(text=f"Done ({desc}) - green = shortest average wait")
                btn.state(["!disabled"])

            threading.Thread(target=work, daemon=True).start()

        btn.configure(command=start)


def run() -> None:
    app = ElevatorApp()
    app.mainloop()
