# main.py — IAATCMS (Updated: taxi labels, inline matplotlib dashboard, radar-click highlight, emergency landings)
"""
Updated Intelligent Airport & ATC Management Simulation
Features added in this update:
 - Taxi node labels explicitly shown (T_A, T_B, etc.)
 - Click-to-highlight aircraft: click radar blip or select flight to highlight in sim
 - Inline live graphs (matplotlib) in Dashboard tab
 - Improved UI layout + small polish
 - Periodic emergency landings (configurable)
 - 'Intelligent System Design' text added to UI for report
 - Safety spacing and taxi smoothing improvements
"""

# ---------------------------
# PART 1/3: imports, config, utilities, fuzzy, A*, CSP, smoothing helpers
# ---------------------------

import os
import sys
import math
import random
import time
import threading
import heapq
import tempfile
import webbrowser
from collections import deque, Counter

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog

# matplotlib for inline dashboard
try:
    import matplotlib
    matplotlib.use("TkAgg")
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    import chart_theme  # Import premium dark theme
    from chart_theme import (
        COLORS, GRADIENT_COLORS, style_axis, plot_line_premium,
        plot_scatter_premium, plot_bar_premium, create_empty_plot
    )
    MATPLOTLIB_AVAILABLE = True
except Exception as e:
    print(f"Matplotlib/chart_theme import error: {e}")
    MATPLOTLIB_AVAILABLE = False

# pygame
try:
    import pygame
    from pygame.locals import *
except Exception:
    print("pygame required. Install with: pip install pygame")
    raise

import numpy as np

# Import professional airport layout system
from airport_layout_config import (
    SIM_W, SIM_H, TAXI_NODES, TAXI_ADJ, GATES, GATE_POS, KB,
    RUNWAY_MAIN, RUNWAY_SECONDARY
)
from airport_drawing import draw_complete_airport_layout, get_runway_threshold_position

# Import flight extensions (ground vehicles, pushback, takeoff)
from flight_extensions import (
    GroundVehicle, PushbackController, FlightMotionController,
    SERVICE_ROAD_NODES, SERVICE_ROAD_ADJ,
    add_departure_states_to_flight, create_smooth_approach_for_flight,
    init_ground_vehicles, draw_service_roads, should_aircraft_depart_from_gate,
    get_next_departure_state
)

# NEW: Import advanced features (weather, lighting, jetways, collision detection, etc.)
try:
    from advanced_features import (
        WeatherController, RunwayLights, JetwayController,
        CollisionMonitor, ATCSafetyWarnings, RunwaySign,
        TakeoffAnimationController
    )
    from intelligent_vehicles import IntelligentVehicle, create_intelligent_vehicle_fleet
    ADVANCED_FEATURES_AVAILABLE = True
except ImportError as e:
    print(f"Advanced features not available: {e}")
    ADVANCED_FEATURES_AVAILABLE = False

# NEW: Import extended systems (emergency, runway conditions, fuel tracking, weather radar, liveries, lighting)
try:
    from emergency_systems import EmergencyController, EMERGENCY_BASES
    from runway_conditions import RunwayConditionSystem, RUNWAY_CONDITIONS
    from fuel_emissions import FuelEmissionTracker
    from weather_radar import WeatherRadarController
    from airline_liveries import AirlineLiveryManager
    from aircraft_lighting import AircraftLightingController
    EXTENDED_SYSTEMS_AVAILABLE = True
    print("✅ All extended systems loaded successfully")
except ImportError as e:
    print(f"⚠️ Extended systems not available: {e}")
    EXTENDED_SYSTEMS_AVAILABLE = False

# ---------------------------
# Configuration & geometry
# ---------------------------
FPS = 60

# All airport layout configuration now loaded from airport_layout_config.py
# TAXI_NODES, TAXI_ADJ, GATES, GATE_POS, KB, runways are imported above

# simulation params
MIN_SEPARATION_PX = 80
HOLD_RADIUS = 42
APPROACH_STEPS = 160
TAXI_SPEED = 70
APPROACH_SPEED = 160
RUNWAY_SEP_SEC = 6.0

# Flight management limits
MAX_FLIGHTS = 8  # Maximum simultaneous flights to prevent clustering
MAX_ACTIVE_FLIGHTS = 6  # Max flights in air/approaching (not at gates)

# Spawn interval control - prevents too-fast spawning
MIN_SPAWN_INTERVAL = 15.0  # Minimum seconds between spawns
MAX_SPAWN_INTERVAL = 25.0  # Maximum seconds between spawns

# Emergency spawn probability per spawn (0.0-1.0)
EMERGENCY_PROB = 0.08

# ---------------------------
# Utilities
# ---------------------------
def dist(a,b): return math.hypot(a[0]-b[0], a[1]-b[1])
def clamp(x,a,b): return max(a, min(b,x))
def lerp(a,b,t): return (a[0] + (b[0]-a[0])*t, a[1] + (b[1]-a[1])*t)

def quad_bezier(p0,p1,p2,steps=100):
    pts=[]
    for i in range(steps+1):
        t = i/steps
        x = (1-t)**2 * p0[0] + 2*(1-t)*t * p1[0] + t**2 * p2[0]
        y = (1-t)**2 * p0[1] + 2*(1-t)*t * p1[1] + t**2 * p2[1]
        pts.append((x,y))
    return pts

def smooth_path(pts, iterations=2):
    p = pts[:]
    for _ in range(iterations):
        q=[]
        for i in range(len(p)-1):
            a = p[i]; b = p[i+1]
            q.append((0.75*a[0]+0.25*b[0], 0.75*a[1]+0.25*b[1]))
            q.append((0.25*a[0]+0.75*b[0], 0.25*a[1]+0.75*b[1]))
        p = q
    return p

def draw_airplane(surface, x, y, heading=0, scale=1.0, color=(255,255,255), emergency=False):
    """Draw a realistic airplane shape (top-down view)"""
    # Define airplane shape (fuselage + wings + tail)
    if emergency:
        color = (255, 80, 80)  # Red for emergency
    
    # Scale points
    s = scale
    
    # Airplane body points (relative to center)
    fuselage = [
        (0, -12*s), (2*s, -10*s), (3*s, -6*s),  # nose
        (3*s, 6*s), (2*s, 10*s), (0, 12*s),     # tail
        (-2*s, 10*s), (-3*s, 6*s), (-3*s, -6*s), # left side
        (-2*s, -10*s)
    ]
    
    # Rotate and translate points
    angle = math.radians(heading)
    cos_a = math.cos(angle)
    sin_a = math.sin(angle)
    
    rotated = []
    for px, py in fuselage:
        rx = px * cos_a - py * sin_a + x
        ry = px * sin_a + py * cos_a + y
        rotated.append((rx, ry))
    
    # Draw airplane body
    pygame.draw.polygon(surface, color, rotated)
    pygame.draw.polygon(surface, (0,0,0), rotated, 2)  # outline
    
    # Draw wings
    wing_left = [
        (-3*s, -2*s), (-12*s, 0), (-12*s, 2*s), (-3*s, 2*s)
    ]
    wing_right = [
        (3*s, -2*s), (12*s, 0), (12*s, 2*s), (3*s, 2*s)
    ]
    
    for wing in [wing_left, wing_right]:
        wing_rot = []
        for px, py in wing:
            rx = px * cos_a - py * sin_a + x
            ry = px * sin_a + py * cos_a + y
            wing_rot.append((rx, ry))
        pygame.draw.polygon(surface, color, wing_rot)
        pygame.draw.polygon(surface, (0,0,0), wing_rot, 1)
    
    # Draw tail fins
    tail = [
        (-2*s, 8*s), (-6*s, 11*s), (-2*s, 11*s),
        (2*s, 8*s), (6*s, 11*s), (2*s, 11*s)
    ]
    
    for i in range(0, len(tail), 3):
        fin = [tail[i], tail[i+1], tail[i+2]]
        fin_rot = []
        for px, py in fin:
            rx = px * cos_a - py * sin_a + x
            ry = px * sin_a + py * cos_a + y
            fin_rot.append((rx, ry))
        pygame.draw.polygon(surface, color, fin_rot)
        pygame.draw.polygon(surface, (0,0,0), fin_rot, 1)

# ---------------------------
# Fuzzy priority (same as before)
# ---------------------------
def tri(x,a,b,c):
    if x <= a or x >= c: return 0.0
    if x == b: return 1.0
    if x < b: return (x-a)/(b-a)
    return (c-x)/(c-b)

def fuzzy_priority(fuel_pct, weather, emergency=False):
    if emergency: return 1.0
    f = clamp(fuel_pct/100.0,0.0,1.0)
    inv_f = 1.0 - f
    fuel_low = tri(inv_f, 0.6, 0.9, 1.0)
    fuel_med = tri(inv_f, 0.3, 0.5, 0.7)
    fuel_high = tri(inv_f, 0.0, 0.0, 0.4)
    w_poor = tri(weather, 0.6, 0.8, 1.0)
    w_med = tri(weather, 0.3, 0.5, 0.7)
    w_good = tri(weather, 0.0, 0.1, 0.4)
    r_high = max(fuel_low, w_poor)
    r_med = max(min(fuel_med, w_med), min(fuel_low, w_med))
    r_low = max(fuel_high, w_good)
    numerator = r_low*0.1 + r_med*0.5 + r_high*0.9
    denom = max(1e-6, r_low + r_med + r_high)
    return clamp(numerator/denom, 0.0, 1.0)

# ---------------------------
# A* taxi planner
# ---------------------------
def a_star_taxi(start, goal, blocked=set()):
    nodes = TAXI_NODES
    if start not in nodes or goal not in nodes: return None
    def h(n): return dist(nodes[n], nodes[goal])
    openq = [(h(start), 0.0, start, [start])]
    best = {start:0.0}
    visited = set()
    while openq:
        f,g,cur,path = heapq.heappop(openq)
        if cur == goal: return path
        if cur in visited: continue
        visited.add(cur)
        for nb in TAXI_ADJ.get(cur, []):
            if nb in blocked: continue
            ng = g + dist(nodes[cur], nodes[nb])
            if nb not in best or ng < best[nb]:
                best[nb] = ng
                heapq.heappush(openq, (ng + h(nb), ng, nb, path + [nb]))
    return None

# ---------------------------
# CSP Scheduler
# ---------------------------
class CSP_Scheduler:
    def __init__(self, flights, runways, gates, separation_slots=1):
        self.flights = flights
        self.runways = runways
        self.gates = gates
        self.sep = separation_slots
        self.domains = {}

    def setup(self):










































































        
        for f in self.flights:
            dom=[]
            for r in self.runways:
                for g in self.gates:
                    for s in range(f['slot'], f['slot']+6):
                        dom.append((r,g,s))
            self.domains[f['id']] = dom

    def consistent(self, var, val, assignment):
        r,g,s = val
        # Check runway separation
        for ov, ovv in assignment.items():
            orun, ogate, oslot = ovv
            if orun == r and abs(oslot - s) < self.sep: return False
            # Gates should not be double-assigned at same time
            if ogate == g and abs(oslot - s) < 2: return False
        return True

    def select(self, assignment):
        un = [f for f in self.flights if f['id'] not in assignment]
        un.sort(key=lambda x: len(self.domains.get(x['id'], [])))
        return un[0]['id'] if un else None

    def backtrack(self, assignment):
        if len(assignment) == len(self.flights): return assignment
        var = self.select(assignment)
        for val in list(self.domains.get(var, [])):
            if self.consistent(var, val, assignment):
                assignment[var] = val
                res = self.backtrack(assignment)
                if res: return res
                del assignment[var]
        return None

    def solve(self):
        self.setup()
        self.flights.sort(key=lambda x: -x['priority'])
        return self.backtrack({})

# ---------------------------
# GA optimizer (same as earlier)
# ---------------------------
def ga_optimize_order(ids, fitness_fn, pop_size=32, gens=40, mut_rate=0.12):
    pop = [random.sample(ids, len(ids)) for _ in range(pop_size)]
    for _ in range(gens):
        scored = [(fitness_fn(ind), ind) for ind in pop]
        scored.sort(key=lambda x: x[0])
        pop = [ind for (_,ind) in scored[:pop_size//2]]
        children=[]
        while len(pop) + len(children) < pop_size:
            a = random.choice(pop); b = random.choice(pop)
            cut = random.randint(1, len(a)-1)
            child = a[:cut] + [x for x in b if x not in a[:cut]]
            if random.random() < mut_rate:
                i,j = random.sample(range(len(child)),2); child[i],child[j] = child[j],child[i]
            children.append(child)
        pop += children
    return min(pop, key=fitness_fn)


class Flight:
    counter = 3000
    def __init__(self, ftype="A320", fuel=None, weather=None, emergency=False, edge=None, req_slot=1):
        self.id = f"F{Flight.counter}"; Flight.counter += 1
        self.type = ftype
        self.fuel = fuel if fuel is not None else random.randint(8,95)
        self.weather = weather if weather is not None else round(random.random(),2)
        self.emergency = emergency
        self.priority = fuzzy_priority(self.fuel, self.weather, self.emergency)
        self.state = "spawning"
        self.entry_edge = edge
        self.pos = (0,0)
        self.approach_path = []
        self.approach_index = 0
        self.assigned = None
        self.taxi_path = None
        self.taxi_index = 0.0
        self.landed_runway = None
        self.request_slot = req_slot
        self.hold_center = None
        self.hold_angle = 0.0
        self.altitude = 4000
        self.gate_timer = None
        self.target_runway = None
        self.highlight_until = 0.0  # highlight flashing end time
        self.request_pending = False  # NEW: prevent duplicate ATC requests
        self.rollout_complete = False  # NEW: track rollout completion for runway clearing
        
        # Taxi stuck detection
        self.taxi_stuck_timer = 0.0
        self.taxi_last_pos = None
        self.taxi_wait_time = 0.0
        
        # Holding pattern timeout
        self.hold_start_time = None
        self.hold_timeout = 15.0  # Max 15 seconds in holding
        
        # Departure extensions - complete pipeline
        self.departure_mode = False  # True when departing from gate
        self.pushback_controller = None  # PushbackController instance
        self.takeoff_sequence = None  # Takeoff waypoints
        self.takeoff_phase = None  # ground_roll, rotating, climbing
        self.takeoff_speed = 0  # knots
        self.pitch_angle = 0  # degrees
        self.departure_state = None  # ready_pushback, pushing_back, taxi_to_runway, lineup, taking_off, climbing, departed
        self.approach_path_3d = None  # 3D approach path with altitude
        self.turnaround_duration = None  # Actual turnaround time assigned
        self.assigned_gate = None  # Store assigned gate for departure
        self.departure_taxi_path = None  # A* path from gate to runway
        self.departure_runway = None  # Target runway for takeoff
        self.climb_path = None  # Climb-out waypoints after takeoff
        
        # Takeoff permission system
        self.takeoff_request_pending = False  # Has requested takeoff clearance
        self.takeoff_approved = False  # ATC has granted takeoff
        self.takeoff_request_time = None  # When takeoff was requested
        self.takeoff_priority = 0.5  # Priority for departure (lower than arrivals)

    def to_dict(self):
        return {"id":self.id, "slot":self.request_slot, "priority":self.priority, "type":self.type}

# ATC Dialog (non-blocking)
class ATCDialog:
    def __init__(self, master, flight, callback):
        self.top = tk.Toplevel(master)
        self.top.title(f"ATC — {flight.id}")
        self.top.grab_set()
        txt = f"Flight {flight.id} ({flight.type}) requesting landing\nFuel:{flight.fuel}% Weather:{flight.weather} Priority:{flight.priority:.2f}"
        if flight.emergency: txt = "!!! EMERGENCY !!!\n" + txt
        tk.Label(self.top, text=txt, wraplength=420, justify="left").pack(padx=10, pady=8)
        frm = tk.Frame(self.top); frm.pack(pady=6)
        tk.Button(frm, text="Grant", width=10, command=lambda: self.ret("grant", callback)).pack(side="left", padx=6)
        tk.Button(frm, text="Hold", width=10, command=lambda: self.ret("hold", callback)).pack(side="left", padx=6)
        tk.Button(frm, text="Divert", width=10, command=lambda: self.ret("divert", callback)).pack(side="left", padx=6)
        tk.Button(frm, text="Cancel", width=10, command=lambda: self.ret(None, callback)).pack(side="left", padx=6)

    def ret(self, choice, callback):
        try: callback(choice)
        finally: self.top.destroy()

# Rollout Completion Dialog - choose gate or takeoff
class RolloutCompletionDialog:
    def __init__(self, master, flight, callback):
        self.top = tk.Toplevel(master)
        self.top.title(f"ATC Ground — {flight.id}")
        self.top.grab_set()
        txt = f"Flight {flight.id} ({flight.type}) has exited runway\n"
        txt += f"Fuel: {flight.fuel}%\n\n"
        txt += f"What should this aircraft do next?"
        tk.Label(self.top, text=txt, wraplength=420, justify="left", font=("Segoe UI", 10)).pack(padx=15, pady=12)
        frm = tk.Frame(self.top); frm.pack(pady=8)
        tk.Button(frm, text="🚪 Taxi to Gate", width=16, bg='#3498db', fg='white',
                  command=lambda: self.ret("gate", callback)).pack(side="left", padx=8)
        tk.Button(frm, text="✈️ Prepare Takeoff", width=16, bg='#e67e22', fg='white',
                  command=lambda: self.ret("takeoff", callback)).pack(side="left", padx=8)
        tk.Button(frm, text="Cancel", width=10, command=lambda: self.ret("gate", callback)).pack(side="left", padx=8)

    def ret(self, choice, callback):
        try: callback(choice)
        finally: self.top.destroy()

# Rollout Completion Dialog - choose gate or takeoff
class RolloutCompletionDialog:
    def __init__(self, master, flight, callback):
        self.top = tk.Toplevel(master)
        self.top.title(f"ATC Ground — {flight.id}")
        self.top.grab_set()
        txt = f"Flight {flight.id} ({flight.type}) has exited runway\n"
        txt += f"Fuel: {flight.fuel}%\n\n"
        txt += f"What should this aircraft do next?"
        tk.Label(self.top, text=txt, wraplength=420, justify="left", font=("Segoe UI", 10)).pack(padx=15, pady=12)
        frm = tk.Frame(self.top); frm.pack(pady=8)
        tk.Button(frm, text="🚪 Taxi to Gate", width=16, bg='#3498db', fg='white',
                  command=lambda: self.ret("gate", callback)).pack(side="left", padx=8)
        tk.Button(frm, text="✈️ Prepare Takeoff", width=16, bg='#e67e22', fg='white',
                  command=lambda: self.ret("takeoff", callback)).pack(side="left", padx=8)
        tk.Button(frm, text="Cancel", width=10, command=lambda: self.ret("gate", callback)).pack(side="left", padx=8)

    def ret(self, choice, callback):
        try: callback(choice)
        finally: self.top.destroy()

# Takeoff ATC Dialog for departure clearance
class TakeoffATCDialog:
    def __init__(self, master, flight, callback):
        self.top = tk.Toplevel(master)
        self.top.title(f"ATC Departure — {flight.id}")
        self.top.grab_set()
        txt = f"Flight {flight.id} ({flight.type}) requesting takeoff clearance\n"
        txt += f"Gate: {flight.assigned_gate or 'Unknown'}\n"
        txt += f"Destination Runway: {flight.departure_runway or 'TBD'}\n"
        txt += f"Fuel: {flight.fuel}% | Priority: {flight.takeoff_priority:.2f}"
        tk.Label(self.top, text=txt, wraplength=420, justify="left").pack(padx=10, pady=8)
        frm = tk.Frame(self.top); frm.pack(pady=6)
        tk.Button(frm, text="✓ Approve Takeoff", width=16, bg='#2ecc71', fg='white',
                  command=lambda: self.ret("approve", callback)).pack(side="left", padx=6)
        tk.Button(frm, text="⏸ Hold at Gate", width=16, bg='#f39c12', fg='white',
                  command=lambda: self.ret("hold", callback)).pack(side="left", padx=6)
        tk.Button(frm, text="✗ Cancel", width=10,
                  command=lambda: self.ret(None, callback)).pack(side="left", padx=6)

    def ret(self, choice, callback):
        try: callback(choice)
        finally: self.top.destroy()

# NEW: Manual Takeoff Request Dialog (UI-triggered)
class ManualTakeoffRequestDialog:
    """Dialog shown when user clicks 'Request Takeoff' button on aircraft at gate"""
    def __init__(self, master, flight, callback):
        self.top = tk.Toplevel(master)
        self.top.title(f"Takeoff Request — {flight.id}")
        self.top.geometry("550x320")  # Increased height to fit all content
        self.top.resizable(False, False)
        self.top.grab_set()
        self.top.configure(bg='#1a1f2e')
        
        # Center the window
        self.top.update_idletasks()
        x = (self.top.winfo_screenwidth() // 2) - (550 // 2)
        y = (self.top.winfo_screenheight() // 2) - (320 // 2)
        self.top.geometry(f"550x320+{x}+{y}")
        
        # Header with icon
        header_frame = tk.Frame(self.top, bg='#1a1f2e')
        header_frame.pack(pady=(20, 10))
        
        header = tk.Label(header_frame, 
                         text="✈️ Request Takeoff Clearance",
                         font=("Segoe UI", 16, "bold"),
                         bg='#1a1f2e', fg='#3498db')
        header.pack()
        
        # Flight info card with better spacing
        info_frame = tk.Frame(self.top, bg='#252d3d', relief="flat")
        info_frame.pack(padx=25, pady=(0, 20), fill="x")
        
        info_text = f"Flight: {flight.id} ({flight.type})\n"
        info_text += f"Current Location: {flight.assigned_gate or 'Gate'}\n"
        info_text += f"Fuel: {flight.fuel}%\n"
        info_text += f"Status: Parked and ready for departure"
        
        info_label = tk.Label(info_frame, text=info_text, 
                            font=("Segoe UI", 11),
                            bg='#252d3d', fg='#ffffff',
                            justify="left", padx=25, pady=18)
        info_label.pack(fill="x")
        
        # Question with better visibility
        question_frame = tk.Frame(self.top, bg='#1a1f2e')
        question_frame.pack(pady=(0, 25))
        
        question = tk.Label(question_frame,
                          text=f"Do you want to request takeoff clearance for {flight.id}?",
                          font=("Segoe UI", 12, "bold"),
                          bg='#1a1f2e', fg='#ffffff',
                          wraplength=480)
        question.pack()
        
        # Buttons with proper spacing
        btn_frame = tk.Frame(self.top, bg='#1a1f2e')
        btn_frame.pack(pady=(0, 25))
        
        yes_btn = tk.Button(btn_frame, 
                           text="✓ YES - Request Takeoff", 
                           width=24, height=2,
                           bg='#2ecc71', fg='white',
                           font=("Segoe UI", 11, "bold"),
                           cursor='hand2',
                           relief='flat',
                           activebackground='#27ae60',
                           command=lambda: self.ret(True, callback))
        yes_btn.pack(side="left", padx=10)
        
        no_btn = tk.Button(btn_frame, 
                          text="✗ NO - Stay at Gate",
                          width=20, height=2,
                          bg='#e74c3c', fg='white',
                          font=("Segoe UI", 11, "bold"),
                          cursor='hand2',
                          relief='flat',
                          activebackground='#c0392b',
                          command=lambda: self.ret(False, callback))
        no_btn.pack(side="left", padx=10)
    
    def ret(self, choice, callback):
        try:
            callback(choice)
        finally:
            self.top.destroy()

# PygameSim core
class PygameSim:
    def __init__(self, parent_frame, width=SIM_W, height=SIM_H):
        self.parent = parent_frame
        self.width = width; self.height = height
        os.environ['SDL_WINDOWID'] = str(self.parent.winfo_id())
        pygame.display.init(); pygame.font.init()
        self.screen = pygame.display.set_mode((self.width, self.height))
        pygame.display.set_caption("IAATCMS Simulation")
        self.clock = pygame.time.Clock()

        # Load grass texture
        self.grass_texture = None
        grass_path = os.path.join(os.path.dirname(__file__), "assets", "grass_texture.jpg")
        if os.path.exists(grass_path):
            try:
                self.grass_texture = pygame.image.load(grass_path)
                # Scale to tile nicely
                self.grass_texture = pygame.transform.scale(self.grass_texture, (200, 200))
            except Exception as e:
                print(f"Could not load grass texture: {e}")
                self.grass_texture = None

        self.flights = []
        self.logs = deque(maxlen=1000)
        self.auto_spawn = False
        self.auto_schedule = False
        self.auto_decision_flag = False
        self.auto_decision_threshold = 0.55
        self.last_spawn = time.time()
        self.last_schedule = time.time()
        self.next_spawn_time = time.time() + random.uniform(MIN_SPAWN_INTERVAL, MAX_SPAWN_INTERVAL)
        
        # Gate availability tracking - tracks which gates are occupied
        # Use ALL gates from configuration (GATE_1 through GATE_6)
        self.gate_occupied = {gate: None for gate in GATES}  # gate -> flight_id or None
        self.gate_turnaround_time = {gate: (10, 30) for gate in GATES}  # Reduced for faster flow (was 20-60)
        self.log(f"Initialized {len(GATES)} gates: {', '.join(GATES)}")
        
        self.runway_sep = RUNWAY_SEP_SEC
        self.tk_root = None
        self.tk_callback = None
        self.running = True
        self.radar_angle = 0.0

        # Both runways configuration
        rwy_main = RUNWAY_MAIN
        rwy_secondary = RUNWAY_SECONDARY
        
        # Approach funnels for BOTH runways
        self.funnels = {
            "09": {"start": (-140, rwy_main['y']+25), "mid": (rwy_main['x'] + rwy_main['length']/2, rwy_main['y'] + 200), "threshold": (rwy_main['x'] + 50, rwy_main['y'] + rwy_main['width']//2), "runway": "main"},
            "27": {"start": (self.width+140, rwy_main['y']+25), "mid": (rwy_main['x'] + rwy_main['length']/2, rwy_main['y'] - 50), "threshold": (rwy_main['x'] + rwy_main['length'] - 50, rwy_main['y'] + rwy_main['width']//2), "runway": "main"},
            "09R": {"start": (-140, rwy_secondary['y']+20), "mid": (rwy_secondary['x'] + rwy_secondary['length']/2, rwy_secondary['y'] + 150), "threshold": (rwy_secondary['x'] + 50, rwy_secondary['y'] + rwy_secondary['width']//2), "runway": "secondary"},
            "27L": {"start": (self.width+140, rwy_secondary['y']+20), "mid": (rwy_secondary['x'] + rwy_secondary['length']/2, rwy_secondary['y'] - 40), "threshold": (rwy_secondary['x'] + rwy_secondary['length'] - 50, rwy_secondary['y'] + rwy_secondary['width']//2), "runway": "secondary"}
        }
        
        # Runway busy tracking for BOTH runways
        self.runway_busy_until = {"09": 0.0, "27": 0.0, "09R": 0.0, "27L": 0.0}
        
        # Track last runway used for alternating
        self.last_runway_assigned = None
        
        # Ground vehicles extension
        self.ground_vehicles = init_ground_vehicles(num_vehicles=2)
        self.log(f"Initialized {len(self.ground_vehicles)} ground vehicles")
        
        # NEW: Track clicked aircraft for takeoff button
        self.selected_aircraft_for_takeoff = None
        self.takeoff_button_visible = False
        
        # NEW: Advanced features (weather, lighting, collision detection, etc.)
        if ADVANCED_FEATURES_AVAILABLE:
            self.weather_controller = WeatherController()
            self.runway_lights_main = RunwayLights(RUNWAY_MAIN)
            self.runway_lights_secondary = RunwayLights(RUNWAY_SECONDARY)
            self.collision_monitor = CollisionMonitor()
            self.atc_safety_warnings = ATCSafetyWarnings()
            self.night_mode = False  # Toggle for day/night
            
            # Jetway controllers for each gate
            self.jetways = {}
            for gate_id in GATES:
                gate_pos = GATE_POS[gate_id]
                terminal_pos = (gate_pos[0], gate_pos[1] + 50)  # Terminal is 50px above gate
                self.jetways[gate_id] = JetwayController(gate_id, gate_pos, terminal_pos)
            
            # Runway signs
            self.runway_signs = [
                RunwaySign((300, 350), "RWY 09", "→"),
                RunwaySign((1200, 350), "← RWY 27", "←"),
                RunwaySign((250, 450), "TWY A", "↓"),
                RunwaySign((500, 550), "HOLD SHORT", "■"),
            ]
            
            # Replace basic ground vehicles with intelligent ones if available
            try:
                self.intelligent_vehicles = create_intelligent_vehicle_fleet(SERVICE_ROAD_NODES, SERVICE_ROAD_ADJ)
                self.log(f"Initialized {len(self.intelligent_vehicles)} intelligent vehicles")
            except:
                self.intelligent_vehicles = []
            
            self.log("✓ Advanced features loaded: Weather, Lighting, Jetways, Collision Detection")
        else:
            self.weather_controller = None
            self.runway_lights_main = None
            self.runway_lights_secondary = None
            self.collision_monitor = None
            self.atc_safety_warnings = None
            self.jetways = {}
            self.runway_signs = []
            self.intelligent_vehicles = []
            self.night_mode = False
        
        # NEW: Extended systems initialization
        if EXTENDED_SYSTEMS_AVAILABLE:
            # Emergency dispatch system
            self.emergency_controller = EmergencyController(SERVICE_ROAD_ADJ)
            
            # Runway condition tracking
            self.runway_conditions = RunwayConditionSystem(["09", "27", "09R", "27L"])
            
            # Fuel and emissions tracking
            self.fuel_tracker = FuelEmissionTracker()
            
            # Advanced weather radar with storm movement
            self.weather_radar = WeatherRadarController(bounds=(self.width, self.height))
            
            # Airline livery manager
            self.livery_manager = AirlineLiveryManager()
            
            # Aircraft navigation lighting
            self.aircraft_lighting = AircraftLightingController()
            
            self.log("✓ Extended systems loaded: Emergency, Runway Conditions, Fuel Tracking, Weather Radar, Liveries, Lighting")
        else:
            self.emergency_controller = None
            self.runway_conditions = None
            self.fuel_tracker = None
            self.weather_radar = None
            self.livery_manager = None
            self.aircraft_lighting = None

        self._start_thread()

    def log(self, s):
        self.logs.appendleft(f"[{time.strftime('%H:%M:%S')}] {s}")
    
    # NEW: Check runway departure clearance
    def check_runway_departure_clearance(self, flight, target_runway):
        """
        Check if runway is available for departure.
        Returns (is_available: bool, reason: str)
        """
        # Check if any aircraft is landing on this runway
        for other in self.flights:
            if other is flight:
                continue
            
            # Block if aircraft is landing
            if other.state in ["approaching", "landing", "rollout"]:
                if hasattr(other, 'target_runway') and other.target_runway == target_runway:
                    return False, f"Runway {target_runway} occupied by landing traffic ({other.id})"
            
            # Block if aircraft is on the runway
            if other.state in ["lineup", "taking_off"]:
                if hasattr(other, 'departure_runway') and other.departure_runway == target_runway:
                    return False, f"Runway {target_runway} occupied by departing aircraft ({other.id})"
        
        # Check separation from runway threshold
        threshold_pos = get_runway_threshold_position(target_runway)
        if threshold_pos:
            for other in self.flights:
                if other is flight:
                    continue
                dist = math.hypot(other.pos[0] - threshold_pos[0], other.pos[1] - threshold_pos[1])
                if dist < 150 and other.state not in ["at_gate", "requesting_takeoff", "ready_for_pushback"]:
                    return False, f"Insufficient separation near runway {target_runway}"
        
        return True, "Runway clear for departure"
    
    # NEW: Handle manual takeoff request from UI button
    def handle_manual_takeoff_request(self, flight):
        """
        Process manual takeoff request triggered by user clicking button.
        This checks runway availability and initiates departure sequence.
        """
        if not flight or flight.state != "at_gate":
            self.log(f"ERROR: Cannot request takeoff - aircraft not at gate")
            return
        
        # Determine target runway (prefer runway 09 or 27 based on gate location)
        if not flight.departure_runway:
            # Auto-assign departure runway based on gate position
            if flight.assigned_gate in ["GATE_1", "GATE_2", "GATE_3"]:
                flight.departure_runway = "09"  # East runway
            else:
                flight.departure_runway = "27"  # West runway
        
        target_runway = flight.departure_runway
        
        # Check runway availability
        is_available, reason = self.check_runway_departure_clearance(flight, target_runway)
        
        if not is_available:
            # Show denial popup
            if self.tk_root:
                messagebox.showwarning(
                    "Takeoff Denied",
                    f"Takeoff clearance DENIED for {flight.id}\n\n"
                    f"Reason: {reason}\n\n"
                    f"Aircraft will remain at gate.\n"
                    f"Please try again when runway is clear."
                )
            self.log(f"{flight.id} takeoff DENIED - {reason}")
            return
        
        # Runway is available - grant clearance
        flight.takeoff_approved = True
        flight.takeoff_request_pending = False
        flight.state = "ready_for_pushback"
        
        if self.tk_root:
            messagebox.showinfo(
                "Takeoff Approved",
                f"Takeoff clearance GRANTED for {flight.id}\n\n"
                f"Runway: {target_runway}\n"
                f"Status: {reason}\n\n"
                f"Aircraft cleared for pushback and departure."
            )
        
        self.log(f"{flight.id} MANUAL TAKEOFF APPROVED - runway {target_runway} clear")
        self.log(f"{flight.id} → ready_for_pushback (manual request)")

    def choose_runway_by_wind(self):
        """Select runway based on availability, wind, and alternating pattern"""
        now = time.time()
        available_runways = []
        
        # Check which runways are free
        for rwy_id in ["09", "27", "09R", "27L"]:
            if now >= self.runway_busy_until.get(rwy_id, 0.0):
                available_runways.append(rwy_id)
        
        # If no runways free, use least busy
        if not available_runways:
            available_runways = ["09", "27", "09R", "27L"]
        
        # Prefer alternating between main and secondary
        if self.last_runway_assigned:
            # If last was main runway, try secondary
            if self.last_runway_assigned in ["09", "27"]:
                secondary_options = [r for r in available_runways if r in ["09R", "27L"]]
                if secondary_options:
                    chosen = random.choice(secondary_options)
                    self.last_runway_assigned = chosen
                    return chosen
            # If last was secondary, try main
            else:
                main_options = [r for r in available_runways if r in ["09", "27"]]
                if main_options:
                    chosen = random.choice(main_options)
                    self.last_runway_assigned = chosen
                    return chosen
        
        # Default: pick any available
        chosen = random.choice(available_runways)
        self.last_runway_assigned = chosen
        return chosen
    
    def count_active_flights(self):
        """Count flights that are not at gates (to prevent clustering)"""
        active_states = ["approaching", "holding", "requesting", "landing", "rollout", "taxiing"]
        return sum(1 for f in self.flights if f.state in active_states)
    
    def get_nearest_runway_entry(self, current_pos, runway_id):
        """
        Find the nearest runway entry point based on current position and target runway.
        Returns the closest TWY_A node that provides access to the runway.
        """
        # Define runway entry points (holding short positions on TWY_A)
        if runway_id in ["09", "09R"]:
            # Runway 09 entries (eastern direction takeoff)
            entry_points = ['TWY_A1', 'TWY_A2', 'TWY_A3', 'TWY_A4', 'TWY_A5']
        else:  # 27, 27L
            # Runway 27 entries (western direction takeoff)
            entry_points = ['TWY_A5', 'TWY_A4', 'TWY_A3', 'TWY_A2', 'TWY_A1']
        
        # Find nearest entry point to current position
        min_dist = float('inf')
        best_entry = entry_points[0]
        
        for entry in entry_points:
            if entry in TAXI_NODES:
                entry_pos = TAXI_NODES[entry]
                distance = math.hypot(current_pos[0] - entry_pos[0], current_pos[1] - entry_pos[1])
                if distance < min_dist:
                    min_dist = distance
                    best_entry = entry
        
        return best_entry

    def spawn_flight(self, ftype=None, emergency=None, prefer_runway=None):
        # Check flight limits to prevent clustering
        if len(self.flights) >= MAX_FLIGHTS:
            self.log("Max flights reached. Wait for clearance.")
            return None
        
        active_count = self.count_active_flights()
        if active_count >= MAX_ACTIVE_FLIGHTS:
            self.log("Too many active flights. Wait for landings.")
            return None
        
        typ = ftype if ftype else random.choice(["A320","B737","A330","Turboprop"])
        if emergency is None: emergency = (random.random() < EMERGENCY_PROB)
        edge = random.choice(["left","right","top","bottom"])
        r = prefer_runway if prefer_runway else self.choose_runway_by_wind()
        # Constrain spawn positions to stay within reasonable bounds
        if edge == "left":
            start = (-100, random.randint(200, self.height-200))
        elif edge == "right":
            start = (self.width+100, random.randint(200, self.height-200))
        elif edge == "top":
            start = (random.randint(200, self.width-200), -100)
        else:
            start = (random.randint(200, self.width-200), self.height+100)

        funnel = self.funnels[r]
        # Constrain mid point to stay within bounds
        mid_x = clamp(funnel["mid"][0] + random.uniform(-60,60), 150, self.width-150)
        mid_y = clamp(funnel["mid"][1] + random.uniform(-20,20), 150, self.height-150)
        mid = (mid_x, mid_y)
        thresh = funnel["threshold"]
        path = quad_bezier(start, mid, thresh, steps=APPROACH_STEPS)
        path = smooth_path(path, iterations=2)
        f = Flight(typ, fuel=random.randint(8,95), weather=round(random.random(),2), emergency=emergency, edge=edge, req_slot=1+random.randint(0,4))
        f.approach_path = path; f.approach_index = 0; f.pos = path[0]; f.state = "approaching"; f.target_runway = r
        
        # Add smooth 3D approach with altitude (extension)
        create_smooth_approach_for_flight(f, start, thresh)
        
        if emergency: f.priority = fuzzy_priority(f.fuel, f.weather, True)
        
        # NEW: Assign airline livery
        if EXTENDED_SYSTEMS_AVAILABLE and self.livery_manager:
            airline = self.livery_manager.assign_airline(f.id)
            f.airline = airline
        
        # NEW: Start fuel/emissions tracking
        if EXTENDED_SYSTEMS_AVAILABLE and self.fuel_tracker:
            self.fuel_tracker.start_tracking(f.id, typ, getattr(f, 'airline', None))
        
        # NEW: Create aircraft navigation lights
        if EXTENDED_SYSTEMS_AVAILABLE and self.aircraft_lighting:
            self.aircraft_lighting.create_lights_for_aircraft(f.id, typ)
        
        self.flights.append(f); self.log(f"Spawned {f.id} -> {r} (EMG={f.emergency})")
        return f

    def get_available_gates(self):
        """Returns list of gates that are currently free"""
        available = []
        # Check both gate_occupied dict and actual aircraft at gates
        occupied_gates = set()
        for fl in self.flights:
            if fl.assigned_gate and fl.state in ["at_gate", "requesting_takeoff", "pushback"]:
                occupied_gates.add(fl.assigned_gate)
        
        for gate in GATES:
            if self.gate_occupied[gate] is None and gate not in occupied_gates:
                available.append(gate)
        return available if available else None  # Return None if no gates available
    
    def assign_gate_to_flight(self, flight, gate):
        """Mark gate as occupied by flight and setup turnaround"""
        self.gate_occupied[gate] = flight.id
        flight.assigned_gate = gate
        # Assign random turnaround time within range
        min_time, max_time = self.gate_turnaround_time[gate]
        flight.turnaround_duration = random.uniform(min_time, max_time)
        self.log(f"{flight.id} assigned to {gate}, turnaround: {flight.turnaround_duration:.1f}s")
    
    def release_gate(self, flight):
        """Release gate when flight departs"""
        if flight.assigned_gate and self.gate_occupied.get(flight.assigned_gate) == flight.id:
            self.gate_occupied[flight.assigned_gate] = None
            self.log(f"{flight.id} released {flight.assigned_gate}")
    
    def is_runway_safe_for_takeoff(self, runway, requesting_flight):
        """Check if runway is safe for takeoff approval - considers landing traffic"""
        # Check runway busy timer
        if time.time() < self.runway_busy_until.get(runway, 0.0):
            return False
        
        # Check for aircraft on final approach or landing
        for fl in self.flights:
            if fl is requesting_flight:
                continue
            # Deny takeoff if aircraft is landing or on final approach to same runway
            if fl.state in ["landing", "rollout"] and fl.landed_runway == runway:
                return False
            if fl.state == "approaching" and hasattr(fl, 'target_runway') and fl.target_runway == runway:
                # Check if close to threshold
                runway_thresh = self.funnels.get(runway, {}).get("threshold")
                if runway_thresh and dist(fl.pos, runway_thresh) < 300:
                    return False
        
        # Check for departing aircraft on same runway
        for fl in self.flights:
            if fl is requesting_flight:
                continue
            if fl.departure_runway == runway and fl.state in ["lineup_for_takeoff", "taking_off", "climbing_out"]:
                return False
        
        return True
    
    # --- NEW: Nearest gate selection ---
    def get_nearest_available_gate(self, aircraft_pos, available_gates):
        """
        Find the nearest available gate to the aircraft's current position.
        Returns the gate_id of the closest gate, or None if no gates available.
        """
        if not available_gates:
            return None
        
        nearest_gate = None
        min_distance = float('inf')
        
        for gate_id in available_gates:
            gate_pos = GATE_POS.get(gate_id)
            if gate_pos:
                distance = dist(aircraft_pos, gate_pos)
                if distance < min_distance:
                    min_distance = distance
                    nearest_gate = gate_id
        
        return nearest_gate
    
    def assign_aircraft_to_gate_after_landing(self, flight):
        """Helper method to assign aircraft to gate after landing rollout completes"""
        # Determine correct exit node based on runway
        if flight.landed_runway in ["09", "09R"]:
            exit_node = "RWY_09_EXIT"
        else:
            exit_node = "RWY_27_EXIT"
        
        # Try CSP assignment first
        if not flight.assigned:
            self.run_csp()
        
        # If CSP assigned a gate, check if it's reasonable or override with nearest
        if flight.assigned:
            gate_node = flight.assigned[1]
            if gate_node in GATES and self.gate_occupied.get(gate_node) is None:
                # --- NEW: Check if CSP gate is much farther than nearest ---
                available_gates = self.get_available_gates()
                nearest_gate = self.get_nearest_available_gate(flight.pos, available_gates) if available_gates else None
                
                if nearest_gate and nearest_gate != gate_node:
                    csp_distance = dist(flight.pos, GATE_POS.get(gate_node, flight.pos))
                    nearest_distance = dist(flight.pos, GATE_POS.get(nearest_gate, flight.pos))
                    
                    # Override CSP if nearest gate is 30% closer or more
                    if nearest_distance < csp_distance * 0.7:
                        gate_node = nearest_gate
                        self.log(f"{flight.id} CSP override: {nearest_gate} is significantly closer")
                
                p = a_star_taxi(exit_node, gate_node, blocked=set())
                if p and len(p) > 0:
                    self.gate_occupied[gate_node] = flight.id
                    flight.assigned_gate = gate_node
                    flight.taxi_path = p
                    flight.taxi_index = 0.0
                    flight.state = "taxiing"
                    self.log(f"{flight.id} taxi {exit_node}→{gate_node} ({len(p)} nodes)")
                    if hasattr(flight, 'rollout_decision'):
                        delattr(flight, 'rollout_decision')
                    return
        
        # --- NEW: Nearest gate assignment using proximity ---
        # Fallback: find nearest available gate based on aircraft position
        available_gates = self.get_available_gates()
        if available_gates:
            # Get nearest gate to current aircraft position
            nearest_gate = self.get_nearest_available_gate(flight.pos, available_gates)
            
            if nearest_gate:
                p = a_star_taxi(exit_node, nearest_gate, blocked=set())
                if p and len(p) > 0:
                    self.gate_occupied[nearest_gate] = flight.id
                    flight.assigned_gate = nearest_gate
                    flight.assigned = (flight.landed_runway, nearest_gate)
                    flight.taxi_path = p
                    flight.taxi_index = 0.0
                    flight.state = "taxiing"
                    self.log(f"{flight.id} taxi {exit_node}→{nearest_gate} (nearest)")
                    if hasattr(flight, 'rollout_decision'):
                        delattr(flight, 'rollout_decision')
                    return
        
        # No gates available - put in holding pattern
        self.log(f"{flight.id} all gates occupied - entering hold")
        flight.state = "holding"
        flight.hold_center = (flight.pos[0], flight.pos[1]-80)
        flight.hold_angle = random.uniform(0,360)
        flight.hold_start_time = time.time()
        if hasattr(flight, 'rollout_decision'):
            delattr(flight, 'rollout_decision')
    
    def get_departure_priority(self, flight):
        """Calculate departure priority - lower than arrivals, but considers fuel"""
        # Base priority lower than arrivals (0.3-0.5 range)
        base = 0.35
        # Slight boost for low fuel (but still below landing priority)
        fuel_factor = 0.15 * (1.0 - flight.fuel / 100.0)
        return min(0.5, base + fuel_factor)
    
    # --- NEW: Nearest runway entry for takeoff ---
    def get_nearest_runway_entry(self, aircraft_pos, target_runway):
        """
        Find the nearest runway entry/holding point for the given runway.
        Returns the taxi node ID that is closest to the aircraft's current position.
        """
        # Define runway entry points (holding points before lineup)
        runway_entries = {
            "09": ["TWY_A1", "TWY_A2", "TWY_B1"],
            "27": ["TWY_A5", "TWY_A4", "TWY_B2"],
            "09R": ["TWY_C1", "TWY_A2"],
            "27L": ["TWY_C2", "TWY_A4"]
        }
        
        # Get possible entry points for this runway
        possible_entries = runway_entries.get(target_runway, ["TWY_A1"])
        
        # Find nearest entry point
        nearest_entry = None
        min_distance = float('inf')
        
        for entry_node in possible_entries:
            if entry_node in TAXI_NODES:
                entry_pos = TAXI_NODES[entry_node]
                distance = dist(aircraft_pos, entry_pos)
                if distance < min_distance:
                    min_distance = distance
                    nearest_entry = entry_node
        
        # Fallback to default if nothing found
        if nearest_entry is None:
            if target_runway in ["27", "27L"]:
                nearest_entry = "TWY_A5"
            else:
                nearest_entry = "TWY_A1"
        
        return nearest_entry
    
    def run_csp(self):
        to_sched = [fl.to_dict() for fl in self.flights if fl.state in ("approaching","holding","requesting","spawning","rollout")]
        if not to_sched:
            self.log("CSP: none")
            return {}
        
        # Use only available gates for CSP
        available_gates = self.get_available_gates()
        cs = CSP_Scheduler(to_sched, ["09", "27", "09R", "27L"], available_gates, separation_slots=1)
        sol = cs.solve()
        if not sol:
            self.log("CSP: no solution")
            return {}
        for fid,val in sol.items():
            fo = next((x for x in self.flights if x.id == fid), None)
            if fo: fo.assigned = val
        self.log(f"CSP: assignments applied ({len(sol)} flights)")
        return sol

    def violates_separation(self, f):
        for o in self.flights:
            if o is f: continue
            if o.state in ("landing","approaching","requesting","holding") and dist(f.pos, o.pos) < MIN_SEPARATION_PX:
                return True
        return False

    def step(self, dt):
        now = time.time()
        
        # NEW: Handle pygame mouse events for takeoff button
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:  # Left click
                mouse_x, mouse_y = event.pos
                # Check if clicking on takeoff button for aircraft at gate
                clicked_flight = None
                for fl in self.flights:
                    if fl.state == "at_gate":
                        # Button is positioned at (x-60, y+38) with size 120x26 (updated dimensions)
                        button_rect = pygame.Rect(int(fl.pos[0]) - 60, int(fl.pos[1]) + 38, 120, 26)
                        if button_rect.collidepoint(mouse_x, mouse_y):
                            clicked_flight = fl
                            self.log(f"✈ Takeoff button clicked for {fl.id}")
                            break
                
                if clicked_flight:
                    # Show takeoff request dialog
                    self.selected_aircraft_for_takeoff = clicked_flight
                    self.log(f"🎯 Opening takeoff request dialog for {clicked_flight.id}")
                    if self.tk_root and self.tk_callback:
                        def on_request_decision(choice):
                            if choice:  # User selected YES
                                self.log(f"✓ User approved takeoff request for {clicked_flight.id}")
                                self.handle_manual_takeoff_request(clicked_flight)
                            else:
                                self.log(f"✗ {clicked_flight.id} takeoff request cancelled by user")
                            self.selected_aircraft_for_takeoff = None
                        
                        # Call dialog from Tk thread
                        self.tk_callback(lambda: ManualTakeoffRequestDialog(self.tk_root, clicked_flight, on_request_decision))
                    else:
                        # Fallback if no Tk available
                        self.log(f"⚠ {clicked_flight.id} takeoff requested (no UI available, auto-approving)")
                        self.handle_manual_takeoff_request(clicked_flight)
        
        # Controlled spawn with variable interval
        if self.auto_spawn and now >= self.next_spawn_time:
            # Only spawn if under limits and runways have capacity
            if len(self.flights) < MAX_FLIGHTS and self.count_active_flights() < MAX_ACTIVE_FLIGHTS:
                self.spawn_flight()
                self.last_spawn = now
                # Set next spawn time with random interval
                self.next_spawn_time = now + random.uniform(MIN_SPAWN_INTERVAL, MAX_SPAWN_INTERVAL)
                self.log(f"Next spawn in {int(self.next_spawn_time - now)}s | Flights: {len(self.flights)}")
        
        if self.auto_schedule and now - self.last_schedule > 6.0:
            self.run_csp(); self.last_schedule = now

        remove=[]
        for fl in list(self.flights):
            if fl.state == "approaching":
                if self.violates_separation(fl):
                    fl.state = "holding"; fl.hold_center = (fl.pos[0], fl.pos[1]-80); fl.hold_angle = random.uniform(0,360)
                    fl.hold_start_time = time.time()  # Start hold timer
                    self.log(f"{fl.id} forced hold (spacing)")
                    continue
                
                # Smooth approach progression
                fl.approach_index = min(len(fl.approach_path)-1, fl.approach_index + 1.2)
                if int(fl.approach_index) < len(fl.approach_path):
                    fl.pos = fl.approach_path[int(fl.approach_index)]
                
                # Update altitude from 3D approach path if available (extension)
                if fl.approach_path_3d and int(fl.approach_index) < len(fl.approach_path_3d):
                    fl.altitude = fl.approach_path_3d[int(fl.approach_index)][2]
                else:
                    fl.altitude = max(0, fl.altitude - 600*dt)
                
                if fl.approach_index >= len(fl.approach_path)-8:
                    runway = fl.target_runway
                    if time.time() < self.runway_busy_until.get(runway,0.0):
                        fl.state = "holding"; fl.hold_center = (fl.pos[0], fl.pos[1]-68); fl.hold_angle = 0.0
                        self.log(f"{fl.id} holding (runway busy)")
                        fl.request_pending = False  # Reset flag when forced to hold
                        continue
                    else:
                        # Only transition to requesting if not already pending
                        if not fl.request_pending:
                            fl.state = "requesting"
                            fl.request_pending = True
                            self.log(f"{fl.id} requesting landing on {runway}")
                            def decision_cb(dec, f=fl, runway=runway):
                                f.request_pending = False  # Clear flag after decision
                                if dec == "grant":
                                    f.state = "landing"; f.landed_runway = runway
                                    self.runway_busy_until[runway] = time.time() + self.runway_sep
                                    f.highlight_until = time.time() + 6.0
                                    f.rollout_complete = False
                                    self.log(f"{f.id} granted on {runway}")
                                elif dec == "hold":
                                    f.state = "holding"; f.hold_center = (f.pos[0], f.pos[1]-80); f.hold_angle = 0.0
                                    self.log(f"{f.id} told to hold")
                                elif dec == "divert":
                                    f.state = "diverted"; self.log(f"{f.id} diverted")
                                else:
                                    f.state = "holding"; f.hold_center = (f.pos[0], f.pos[1]-80)
                            if self.auto_decision_flag:
                                # More lenient auto-decision to prevent excessive holding
                                if fl.priority >= 0.4 or fl.emergency: 
                                    decision_cb("grant")
                                else:
                                    if fl.priority < 0.15: 
                                        decision_cb("divert")
                                    else: 
                                        decision_cb("hold")
                            else:
                                # Show manual ATC dialog - wait for user decision
                                if self.tk_callback and self.tk_root:
                                    self.tk_callback(lambda f=fl, cb=decision_cb: ATCDialog(self.tk_root, f, cb))
                                # If no UI available, aircraft stays in requesting state until manual intervention

            elif fl.state == "holding":
                # Track holding time
                if fl.hold_start_time is None:
                    fl.hold_start_time = time.time()
                
                holding_duration = time.time() - fl.hold_start_time
                
                # Circle in holding pattern
                fl.hold_angle = (fl.hold_angle + 80*dt) % 360
                ang = math.radians(fl.hold_angle)
                cx,cy = fl.hold_center if fl.hold_center else (fl.pos[0], fl.pos[1]-60)
                fl.pos = (cx + HOLD_RADIUS*math.cos(ang), cy + HOLD_RADIUS*math.sin(ang))
                
                runway = fl.target_runway if fl.target_runway else "09"
                runway_free = time.time() >= self.runway_busy_until.get(runway, 0.0)
                
                # Force landing after timeout OR if runway free with good probability
                if holding_duration > fl.hold_timeout:
                    # Timeout - force landing regardless of runway status
                    fl.request_pending = False
                    fl.state = "approaching"
                    fl.hold_start_time = None
                    funnel = self.funnels[runway]
                    path = [fl.pos, funnel["mid"], funnel["threshold"]]
                    fl.approach_path = path
                    fl.approach_index = 0
                    self.log(f"{fl.id} hold timeout - forcing approach")
                elif runway_free and random.random() < 0.25:
                    # Runway free - resume approach with 25% probability per frame
                    fl.request_pending = False
                    fl.state = "approaching"
                    fl.hold_start_time = None
                    funnel = self.funnels[runway]
                    path = [fl.pos, funnel["mid"], funnel["threshold"]]
                    fl.approach_path = path
                    fl.approach_index = 0
                    self.log(f"{fl.id} resuming approach from hold")

            elif fl.state == "requesting":
                runway = getattr(fl, "target_runway", "09")
                
                # Continue slow movement toward threshold while waiting for clearance
                if fl.approach_index < len(fl.approach_path) - 1:
                    fl.approach_index = min(len(fl.approach_path) - 1, fl.approach_index + 0.3)
                    fl.pos = fl.approach_path[int(fl.approach_index)]
                    # Update altitude
                    if fl.approach_path_3d and int(fl.approach_index) < len(fl.approach_path_3d):
                        fl.altitude = fl.approach_path_3d[int(fl.approach_index)][2]
                    else:
                        fl.altitude = max(0, fl.altitude - 200*dt)
                
                # Aircraft waits in requesting state for manual ATC decision
                # No auto-grant unless auto-decision is enabled

            elif fl.state == "landing":
                # Select correct runway based on landed_runway
                if fl.landed_runway in ["09", "27"]:
                    rwy = RUNWAY_MAIN
                else:
                    rwy = RUNWAY_SECONDARY
                
                # Aircraft touchdown and initial rollout - fast speed
                if fl.landed_runway in ["09", "09R"]:
                    fl.pos = (fl.pos[0] + 180*dt, fl.pos[1])
                    # Transition to rollout at 60% of runway length
                    if fl.pos[0] > rwy['x'] + rwy['length']*0.6:
                        fl.state = "rollout"
                        fl.rollout_complete = False
                        self.log(f"{fl.id} rollout on {fl.landed_runway}")
                else:  # 27, 27L - land from opposite direction
                    fl.pos = (fl.pos[0] - 180*dt, fl.pos[1])
                    if fl.pos[0] < rwy['x'] + rwy['length']*0.4:
                        fl.state = "rollout"
                        fl.rollout_complete = False
                        self.log(f"{fl.id} rollout on {fl.landed_runway}")

            elif fl.state == "rollout":
                # Select correct runway
                if fl.landed_runway in ["09", "27"]:
                    rwy = RUNWAY_MAIN
                else:
                    rwy = RUNWAY_SECONDARY
                
                # Decelerate and roll toward appropriate exit
                if not fl.rollout_complete:
                    # Slower rollout speed as aircraft decelerates
                    if fl.landed_runway in ["09", "09R"]:
                        fl.pos = (fl.pos[0] + 50*dt, fl.pos[1])
                        # Exit at 90% of runway - near the exit taxiway
                        exit_point = rwy['x'] + rwy['length'] * 0.90
                        if fl.pos[0] >= exit_point:
                            fl.rollout_complete = True
                            # Position at exit taxiway
                            exit_node_x = TAXI_NODES.get("RWY_09_EXIT", (exit_point, fl.pos[1]))[0]
                            fl.pos = (exit_node_x, fl.pos[1])
                            # Clear runway immediately
                            if fl.landed_runway in self.runway_busy_until:
                                self.runway_busy_until[fl.landed_runway] = 0.0
                            self.log(f"{fl.id} exited runway {fl.landed_runway} - RUNWAY CLEAR")
                            
                            # Show dialog to user - choose gate or takeoff
                            fl.state = "awaiting_ground_decision"
                            fl.ground_decision_time = time.time()
                            if self.tk_root and self.tk_callback:
                                def rollout_cb(choice):
                                    if choice == "gate":
                                        fl.rollout_decision = "gate"
                                    elif choice == "takeoff":
                                        fl.rollout_decision = "takeoff"
                                    else:
                                        fl.rollout_decision = "gate"
                                self.tk_callback(lambda: RolloutCompletionDialog(self.tk_root, fl, rollout_cb))
                    else:  # 27, 27L
                        fl.pos = (fl.pos[0] - 50*dt, fl.pos[1])
                        exit_point = rwy['x'] + rwy['length'] * 0.10
                        if fl.pos[0] <= exit_point:
                            fl.rollout_complete = True
                            exit_node_x = TAXI_NODES.get("RWY_27_EXIT", (exit_point, fl.pos[1]))[0]
                            fl.pos = (exit_node_x, fl.pos[1])
                            if fl.landed_runway in self.runway_busy_until:
                                self.runway_busy_until[fl.landed_runway] = 0.0
                            self.log(f"{fl.id} exited runway {fl.landed_runway} - RUNWAY CLEAR")
                            
                            # Show dialog to user - choose gate or takeoff
                            fl.state = "awaiting_ground_decision"
                            fl.ground_decision_time = time.time()
                            if self.tk_root and self.tk_callback:
                                def rollout_cb(choice):
                                    if choice == "gate":
                                        fl.rollout_decision = "gate"
                                    elif choice == "takeoff":
                                        fl.rollout_decision = "takeoff"
                                    else:
                                        fl.rollout_decision = "gate"
                                self.tk_callback(lambda: RolloutCompletionDialog(self.tk_root, fl, rollout_cb))
            
            elif fl.state == "awaiting_ground_decision":
                # Aircraft is waiting for user to decide: gate or takeoff
                # Auto-decide after 8 seconds timeout (default to gate)
                if not hasattr(fl, 'rollout_decision'):
                    if time.time() - fl.ground_decision_time > 8.0:
                        self.log(f"{fl.id} auto-assigned to gate (timeout)")
                        fl.rollout_decision = "gate"
                
                if hasattr(fl, 'rollout_decision'):
                    if fl.rollout_decision == "gate":
                        # Taxi to gate - use simplified gate assignment
                        self.assign_aircraft_to_gate_after_landing(fl)
                    elif fl.rollout_decision == "takeoff":
                        # Prepare for immediate departure - skip gate, go straight to takeoff
                        fl.state = "requesting_takeoff"
                        fl.departure_mode = True
                        fl.takeoff_request_pending = False
                        fl.takeoff_approved = False
                        # Determine departure runway - use SAME runway for immediate turnaround
                        if not hasattr(fl, 'departure_runway') or fl.departure_runway is None:
                            fl.departure_runway = fl.landed_runway
                        fl.takeoff_priority = 0.5  # Medium priority
                        # Create a fake gate assignment to track position
                        fl.assigned_gate = "RUNWAY_EXIT"
                        self.log(f"{fl.id} requesting immediate takeoff clearance on {fl.departure_runway}")
                # Aircraft stays at current position (off runway) until decision made
                
            elif fl.state == "prepare_for_departure":
                # Aircraft is preparing for takeoff after landing
                # Move to departure holding area and wait for takeoff clearance
                if not fl.taxi_path:
                    # First check if we need to schedule/assign gate
                    if not fl.assigned:
                        # Try to run CSP to get gate assignment
                        self.run_csp()
                    
                    # Run CSP if no assignment yet
                    if not fl.assigned:
                        self.run_csp()
                    
                    # Determine correct exit node based on runway
                    if fl.landed_runway in ["09", "09R"]:
                        exit_node = "RWY_09_EXIT"
                    else:
                        exit_node = "RWY_27_EXIT"
                    
                    if fl.assigned:
                        gate_node = fl.assigned[1]
                        # Check if gate is actually available
                        if gate_node in GATES and self.gate_occupied.get(gate_node) is not None:
                            # Gate assigned by CSP but now occupied - reassign
                            self.log(f"{fl.id} {gate_node} occupied, reassigning")
                            fl.assigned = None
                        else:
                            p = a_star_taxi(exit_node, gate_node, blocked=set())
                            if p and len(p) > 0:
                                # Reserve gate immediately
                                if gate_node in GATES:
                                    self.gate_occupied[gate_node] = fl.id
                                    fl.assigned_gate = gate_node
                                fl.taxi_path = p
                                fl.taxi_index = 0.0
                                fl.state = "taxiing"
                                self.log(f"{fl.id} taxi {exit_node}→{gate_node} (reserved) ({len(p)} nodes)")
                            else:
                                # No valid path - try fallback available gate
                                available_gates = self.get_available_gates()
                                fallback_gate = None
                                if available_gates:
                                    fallback_gate = available_gates[0]
                                else:
                                    fallback_gate = "GATE_1" if "GATE_1" != gate_node else "GATE_2"
                                
                                p = a_star_taxi(exit_node, fallback_gate, blocked=set())
                                if p and len(p) > 0:
                                    # Reserve fallback gate
                                    if fallback_gate in GATES:
                                        self.gate_occupied[fallback_gate] = fl.id
                                        fl.assigned_gate = fallback_gate
                                    fl.assigned = (fl.landed_runway, fallback_gate)
                                    fl.taxi_path = p
                                    fl.taxi_index = 0.0
                                    fl.state = "taxiing"
                                    self.log(f"{fl.id} taxi {exit_node}→{fallback_gate} (fallback reserved)")
                                else:
                                    # Direct to gate as last resort
                                    fl.state = "at_gate"
                                    fl.gate_timer = time.time()
                                    self.log(f"{fl.id} direct to gate (no route)")
                    
                    # Handle case where gate assignment was cleared or never existed
                    if not fl.assigned or fl.state != "taxiing":
                        # No gate from CSP - auto-assign closest available gate
                        available_gates = self.get_available_gates()
                        if not available_gates:
                            # All gates full - must hold
                            self.log(f"{fl.id} all gates occupied - entering hold")
                            fl.state = "holding"
                            fl.hold_center = (fl.pos[0], fl.pos[1]-80)
                            fl.hold_angle = random.uniform(0,360)
                            fl.hold_start_time = time.time()
                        else:
                            # Try available gates
                            for gate_id in available_gates:
                                p = a_star_taxi(exit_node, gate_id, blocked=set())
                                if p and len(p) > 0:
                                    # Reserve gate immediately
                                    self.gate_occupied[gate_id] = fl.id
                                    fl.assigned_gate = gate_id
                                    fl.assigned = (fl.landed_runway, gate_id)
                                    fl.taxi_path = p
                                    fl.taxi_index = 0.0
                                    fl.state = "taxiing"
                                    self.log(f"{fl.id} taxi {exit_node}→{gate_id} (auto reserved)")
                                    break
                            else:
                                # No taxi path found - teleport to first available
                                gate_id = available_gates[0]
                                self.gate_occupied[gate_id] = fl.id
                                fl.assigned_gate = gate_id
                                fl.state = "at_gate"
                                fl.gate_timer = time.time()
                                fl.assigned = (fl.landed_runway, gate_id)
                                self.log(f"{fl.id} teleport to {gate_id} (reserved, no route)")

            elif fl.state == "taxiing":
                if fl.taxi_path and int(fl.taxi_index) < len(fl.taxi_path):
                    node = fl.taxi_path[int(fl.taxi_index)]
                    tgt = TAXI_NODES.get(node)
                    if tgt:
                        dx = tgt[0]-fl.pos[0]; dy = tgt[1]-fl.pos[1]; d = math.hypot(dx,dy)
                        
                        # Check for collision with other taxiing aircraft
                        collision = False
                        collision_priority_higher = False
                        for other in self.flights:
                            if other is fl or other.state not in ["taxiing", "taxi_from_rwy"]:
                                continue
                            other_dist = math.hypot(other.pos[0] - fl.pos[0], other.pos[1] - fl.pos[1])
                            if other_dist < 40:  # Minimum taxi spacing
                                collision = True
                                # Priority: aircraft further along path has priority
                                if hasattr(other, 'taxi_index') and hasattr(fl, 'taxi_index'):
                                    if other.taxi_index > fl.taxi_index:
                                        collision_priority_higher = True
                                break
                        
                        # Detect if stuck (not moving for too long)
                        if fl.taxi_last_pos:
                            move_dist = math.hypot(fl.pos[0] - fl.taxi_last_pos[0], fl.pos[1] - fl.taxi_last_pos[1])
                            if move_dist < 2.0:  # Barely moving
                                fl.taxi_wait_time += dt
                                # Progressive unstuck logic
                                if fl.taxi_wait_time > 8.0:
                                    # Stuck for 8+ seconds - teleport to gate immediately
                                    fl.state = "at_gate"
                                    fl.gate_timer = time.time()
                                    self.log(f"{fl.id} STUCK CRITICAL - teleport to gate")
                                elif fl.taxi_wait_time > 4.0:
                                    # Stuck for 4+ seconds - skip ahead in path
                                    skip_amount = min(3, len(fl.taxi_path) - int(fl.taxi_index) - 1)
                                    fl.taxi_index += skip_amount
                                    fl.taxi_wait_time = 0.0
                                    self.log(f"{fl.id} stuck - skipping {skip_amount} waypoints")
                            else:
                                fl.taxi_wait_time = 0.0
                        else:
                            fl.taxi_last_pos = fl.pos
                        
                        if d < 8:  # Reached waypoint
                            fl.taxi_index += 1
                            fl.taxi_wait_time = 0.0  # Reset wait timer
                            fl.taxi_last_pos = fl.pos
                            if int(fl.taxi_index) >= len(fl.taxi_path):
                                # Completed path - arrive at gate
                                fl.state = "at_gate"
                                fl.gate_timer = time.time()
                                self.log(f"{fl.id} arrived at gate {fl.assigned[1] if fl.assigned else 'unknown'}")
                        elif not collision or (collision and not collision_priority_higher):
                            # Move toward waypoint (even with collision if we have priority)
                            speed_factor = 0.5 if collision else 1.0  # Slow down if near other aircraft
                            vx = dx/(d+1e-6)*TAXI_SPEED*dt*speed_factor
                            vy = dy/(d+1e-6)*TAXI_SPEED*dt*speed_factor
                            fl.pos = (fl.pos[0]+vx, fl.pos[1]+vy)
                            fl.taxi_last_pos = fl.pos
                        else:
                            # Wait for higher priority aircraft - update last pos to track stuck state
                            fl.taxi_last_pos = fl.pos
                    else:
                        # Invalid node - skip to next
                        fl.taxi_index += 1
                        fl.taxi_wait_time = 0.0
                else:
                    # Path completed or invalid - go to gate
                    fl.state = "at_gate"
                    fl.gate_timer = time.time()
                    self.log(f"{fl.id} reached gate")

            elif fl.state == "diverted":
                if fl.entry_edge == "left": fl.pos = (fl.pos[0]-160*dt, fl.pos[1])
                elif fl.entry_edge == "right": fl.pos = (fl.pos[0]+160*dt, fl.pos[1])
                elif fl.entry_edge == "top": fl.pos = (fl.pos[0], fl.pos[1]-160*dt)
                else: fl.pos = (fl.pos[0], fl.pos[1]+160*dt)
                if (fl.pos[0] < -200 or fl.pos[0] > self.width+200 or fl.pos[1] < -200 or fl.pos[1] > self.height+200):
                    remove.append(fl)

            elif fl.state == "at_gate":
                if fl.gate_timer is None:
                    fl.gate_timer = time.time()
                    # Setup turnaround if not already done (gate should already be reserved)
                    if fl.assigned_gate and self.gate_occupied.get(fl.assigned_gate) == fl.id:
                        # Gate already reserved - just set turnaround
                        if fl.turnaround_duration is None:
                            min_time, max_time = self.gate_turnaround_time.get(fl.assigned_gate, (20, 60))
                            fl.turnaround_duration = random.uniform(min_time, max_time)
                            self.log(f"{fl.id} at {fl.assigned_gate} - turnaround {fl.turnaround_duration:.1f}s")
                    elif fl.assigned_gate is None and fl.assigned and len(fl.assigned) > 1:
                        gate_from_csp = fl.assigned[1]
                        if gate_from_csp in GATES and self.gate_occupied.get(gate_from_csp) is None:
                            self.assign_gate_to_flight(fl, gate_from_csp)
                        else:
                            # Gate occupied - find alternate
                            available = self.get_available_gates()
                            if available:
                                closest_gate = min(available, key=lambda g: dist(fl.pos, GATE_POS[g]))
                                self.assign_gate_to_flight(fl, closest_gate)
                    elif fl.assigned_gate is None:
                        # Fallback - find nearest free gate
                        available = self.get_available_gates()
                        if available:
                            closest_gate = min(available, key=lambda g: dist(fl.pos, GATE_POS[g]))
                            self.assign_gate_to_flight(fl, closest_gate)
                    
                    # Ensure turnaround duration is set
                    if fl.turnaround_duration is None:
                        fl.turnaround_duration = 15.0  # faster fallback for better flow
                    
                    # CRITICAL: Move aircraft to exact gate position to prevent overlapping
                    if fl.assigned_gate and fl.assigned_gate in GATE_POS:
                        fl.pos = GATE_POS[fl.assigned_gate]
                        self.log(f"{fl.id} positioned at {fl.assigned_gate}: {fl.pos}")
                
                # Check if turnaround complete
                if fl.turnaround_duration and time.time() - fl.gate_timer > fl.turnaround_duration:
                    # Transition to REQUESTING TAKEOFF CLEARANCE
                    fl.state = "requesting_takeoff"
                    fl.departure_mode = True
                    fl.takeoff_request_pending = False  # Will be set when request made
                    fl.takeoff_approved = False
                    self.log(f"{fl.id} turnaround complete - requesting takeoff clearance")
            
            # ========== DEPARTURE PIPELINE ==========
            elif fl.state == "requesting_takeoff":
                # Aircraft at gate requesting takeoff clearance - MUST NOT MOVE until approved
                if not fl.takeoff_request_pending:
                    fl.takeoff_request_pending = True
                    fl.takeoff_request_time = time.time()
                    fl.takeoff_priority = self.get_departure_priority(fl)
                    
                    # Determine departure runway (only if not already set)
                    if not hasattr(fl, 'departure_runway') or fl.departure_runway is None:
                        if hasattr(fl, 'landed_runway') and fl.landed_runway in ["09", "09R"]:
                            fl.departure_runway = "27"  # Depart opposite end
                        else:
                            fl.departure_runway = "09"
                    
                    self.log(f"{fl.id} requesting takeoff on runway {fl.departure_runway}")
                    
                    # ATC Decision callback
                    def takeoff_decision_cb(decision):
                        if decision == "approve":
                            fl.takeoff_approved = True
                            fl.state = "ready_for_pushback"
                            self.log(f"{fl.id} TAKEOFF APPROVED - cleared for pushback")
                        elif decision == "hold":
                            fl.takeoff_approved = False
                            fl.takeoff_request_pending = False  # Allow retry
                            self.log(f"{fl.id} takeoff HOLD - remain at gate")
                        else:
                            fl.takeoff_request_pending = False
                    
                    # Auto-decision or manual dialog
                    if self.auto_decision_flag:
                        # AUTO DECISION FOR TAKEOFF - More lenient to allow departures
                        runway_safe = self.is_runway_safe_for_takeoff(fl.departure_runway, fl)
                        
                        # Count active arrivals
                        inbound_count = sum(1 for f in self.flights 
                                          if f.state in ["approaching", "requesting", "holding"] 
                                          and hasattr(f, 'target_runway') 
                                          and f.target_runway == fl.departure_runway)
                        
                        self.log(f"{fl.id} takeoff eval: runway_safe={runway_safe}, fuel={fl.fuel}%, inbound={inbound_count}")
                        
                        # More lenient approval: approve if runway safe OR inbound count low
                        if runway_safe and fl.fuel > 10:
                            takeoff_decision_cb("approve")
                        elif not runway_safe and inbound_count >= 3:
                            # Only deny if runway busy AND many inbound
                            takeoff_decision_cb("hold")
                            self.log(f"{fl.id} takeoff denied: runway busy + {inbound_count} inbound")
                        else:
                            # Give benefit of doubt - approve
                            takeoff_decision_cb("approve")
                            self.log(f"{fl.id} takeoff approved (lenient - low traffic)")
                    else:
                        # Manual ATC dialog
                        if self.tk_callback and self.tk_root:
                            self.tk_callback(lambda: TakeoffATCDialog(self.tk_root, fl, takeoff_decision_cb))
                        else:
                            # Auto-approve if no UI
                            takeoff_decision_cb("approve")
                            self.log(f"{fl.id} takeoff auto-approved (no UI)")
                else:
                    # Waiting for clearance - check for timeout and retry
                    if fl.takeoff_request_time and time.time() - fl.takeoff_request_time > 8.0:
                        # Retry request after 8 seconds
                        self.log(f"{fl.id} takeoff request timeout - retrying")
                        fl.takeoff_request_pending = False
            
            elif fl.state == "ready_for_pushback":
                # SAFETY CHECK: Only pushback if takeoff approved
                if not fl.takeoff_approved:
                    self.log(f"{fl.id} ERROR: ready_for_pushback without approval, returning to gate")
                    fl.state = "requesting_takeoff"
                    fl.takeoff_request_pending = False
                elif fl.pushback_controller is None:
                    # Initialize pushback controller
                    gate_pos = GATE_POS.get(fl.assigned_gate, fl.pos)
                    # Create pushback controller to move aircraft backwards
                    try:
                        from flight_extensions import PushbackController
                        fl.pushback_controller = PushbackController(gate_pos, distance=40)
                        fl.state = "pushing_back"
                        self.log(f"{fl.id} starting pushback from {fl.assigned_gate}")
                    except Exception as e:
                        # Fallback if extension unavailable
                        self.log(f"{fl.id} pushback init failed: {e}, skipping to taxi")
                        fl.state = "taxi_to_runway"
                        self.release_gate(fl)
            
            elif fl.state == "pushing_back":
                # Execute pushback sequence
                if fl.pushback_controller:
                    new_pos, complete = fl.pushback_controller.update(fl.pos, dt)
                    fl.pos = new_pos
                    if complete:
                        self.log(f"{fl.id} pushback complete")
                        fl.state = "taxi_to_runway"
                        fl.pushback_controller = None
                        self.release_gate(fl)
                else:
                    # Skip if controller missing
                    fl.state = "taxi_to_runway"
                    self.release_gate(fl)
            
            elif fl.state == "taxi_to_runway":
                # Plan taxi route from current position to runway holding point
                if fl.departure_taxi_path is None:
                    # Find nearest taxi node from current position
                    current_node = min(TAXI_NODES.keys(), key=lambda n: dist(fl.pos, TAXI_NODES[n]))
                    
                    # Choose departure runway (prefer opposite of arrival runway if known)
                    if fl.landed_runway in ["09", "09R"]:
                        departure_rwy = "27"  # Takeoff from opposite end
                    else:
                        departure_rwy = "09"
                    
                    fl.departure_runway = departure_rwy
                    
                    # --- NEW: Use nearest runway entry point ---
                    holding_point = self.get_nearest_runway_entry(fl.pos, departure_rwy)
                    self.log(f"{fl.id} selected nearest runway entry: {holding_point}")
                    
                    # A* from current position to holding point
                    path = a_star_taxi(current_node, holding_point, blocked=set())
                    if path:
                        fl.departure_taxi_path = path
                        fl.taxi_index = 0
                        self.log(f"{fl.id} taxiing to runway {departure_rwy} via {len(path)} nodes")
                    else:
                        self.log(f"{fl.id} no taxi path to runway, teleporting")
                        fl.state = "lineup_for_takeoff"
                        fl.pos = TAXI_NODES.get(holding_point, fl.pos)
                
                # Follow taxi path
                if fl.departure_taxi_path and fl.taxi_index < len(fl.departure_taxi_path):
                    target_node = fl.departure_taxi_path[fl.taxi_index]
                    target_pos = TAXI_NODES.get(target_node)
                    
                    if target_pos:
                        dx = target_pos[0] - fl.pos[0]
                        dy = target_pos[1] - fl.pos[1]
                        d = math.hypot(dx, dy)
                        
                        if d < 8:
                            fl.taxi_index += 1
                            if fl.taxi_index >= len(fl.departure_taxi_path):
                                fl.state = "lineup_for_takeoff"
                                self.log(f"{fl.id} reached runway holding point")
                        else:
                            vx = dx/(d+1e-6)*TAXI_SPEED*dt
                            vy = dy/(d+1e-6)*TAXI_SPEED*dt
                            fl.pos = (fl.pos[0]+vx, fl.pos[1]+vy)
                    else:
                        fl.taxi_index += 1
                else:
                    fl.state = "lineup_for_takeoff"
            
            elif fl.state == "lineup_for_takeoff":
                # Move to runway threshold and align with centerline
                if fl.departure_runway == "09":
                    threshold_pos = (RUNWAY_MAIN['x'] + 20, RUNWAY_MAIN['y'] + RUNWAY_MAIN['width']//2)
                    runway_heading = 90  # East
                elif fl.departure_runway == "27":
                    threshold_pos = (RUNWAY_MAIN['x'] + RUNWAY_MAIN['length'] - 20, RUNWAY_MAIN['y'] + RUNWAY_MAIN['width']//2)
                    runway_heading = 270  # West
                elif fl.departure_runway == "09R":
                    threshold_pos = (RUNWAY_SECONDARY['x'] + 20, RUNWAY_SECONDARY['y'] + RUNWAY_SECONDARY['width']//2)
                    runway_heading = 90
                else:  # 27L
                    threshold_pos = (RUNWAY_SECONDARY['x'] + RUNWAY_SECONDARY['length'] - 20, RUNWAY_SECONDARY['y'] + RUNWAY_SECONDARY['width']//2)
                    runway_heading = 270
                
                # Move to threshold
                dx = threshold_pos[0] - fl.pos[0]
                dy = threshold_pos[1] - fl.pos[1]
                d = math.hypot(dx, dy)
                
                if d < 5:
                    # Lined up - ready for takeoff
                    fl.state = "taking_off"
                    fl.takeoff_speed = 0
                    fl.takeoff_phase = "ground_roll"
                    # NEW: Mark runway as busy during takeoff to block landings
                    self.runway_busy_until[fl.departure_runway] = time.time() + 30.0  # 30 second takeoff window
                    self.log(f"{fl.id} lined up on runway {fl.departure_runway}, cleared for takeoff")
                else:
                    vx = dx/(d+1e-6)*TAXI_SPEED*0.5*dt
                    vy = dy/(d+1e-6)*TAXI_SPEED*0.5*dt
                    fl.pos = (fl.pos[0]+vx, fl.pos[1]+vy)
            
            elif fl.state == "taking_off":
                # Takeoff sequence: ground_roll -> rotating -> climbing -> departed
                if fl.takeoff_phase == "ground_roll":
                    # Accelerate on runway
                    fl.takeoff_speed += 2.5 * dt  # knots per second
                    
                    # Move along runway
                    if fl.departure_runway in ["09", "09R"]:
                        fl.pos = (fl.pos[0] + fl.takeoff_speed * 0.3 * dt, fl.pos[1])
                    else:  # 27, 27L
                        fl.pos = (fl.pos[0] - fl.takeoff_speed * 0.3 * dt, fl.pos[1])
                    
                    # Rotation speed (typically 140-160 knots)
                    if fl.takeoff_speed >= 150:
                        fl.takeoff_phase = "rotating"
                        self.log(f"{fl.id} rotating at {fl.takeoff_speed:.0f} knots")
                
                elif fl.takeoff_phase == "rotating":
                    # Continue acceleration and begin climb
                    fl.takeoff_speed += 1.5 * dt
                    fl.pitch_angle = min(15, fl.pitch_angle + 8 * dt)  # Nose up
                    
                    # Move forward and slightly upward
                    if fl.departure_runway in ["09", "09R"]:
                        fl.pos = (fl.pos[0] + fl.takeoff_speed * 0.35 * dt, fl.pos[1] - 0.5)
                    else:
                        fl.pos = (fl.pos[0] - fl.takeoff_speed * 0.35 * dt, fl.pos[1] - 0.5)
                    
                    # Transition to climb at positive rate
                    if fl.pitch_angle >= 12:
                        fl.takeoff_phase = "climbing"
                        fl.state = "climbing_out"
                        self.log(f"{fl.id} airborne, climbing out")
                
            elif fl.state == "climbing_out":
                # Climb to exit altitude and leave airspace
                fl.takeoff_speed = min(250, fl.takeoff_speed + 1.0 * dt)
                
                # Create climb path if not exists
                if fl.climb_path is None:
                    # Generate departure path based on runway
                    if fl.departure_runway in ["09", "09R"]:
                        # Climb east
                        fl.climb_path = [(fl.pos[0] + 150*i, fl.pos[1] - 20*i) for i in range(1, 12)]
                    else:
                        # Climb west
                        fl.climb_path = [(fl.pos[0] - 150*i, fl.pos[1] - 20*i) for i in range(1, 12)]
                    fl.climb_index = 0
                
                # Follow climb path
                if fl.climb_index < len(fl.climb_path):
                    target = fl.climb_path[fl.climb_index]
                    dx = target[0] - fl.pos[0]
                    dy = target[1] - fl.pos[1]
                    d = math.hypot(dx, dy)
                    
                    if d < 20:
                        fl.climb_index += 1
                    else:
                        speed = 180 * dt
                        fl.pos = (fl.pos[0] + dx/(d+1e-6)*speed, fl.pos[1] + dy/(d+1e-6)*speed)
                else:
                    # Departed airspace
                    fl.state = "departed"
                    self.log(f"{fl.id} departed airspace")
            
            elif fl.state == "departed":
                # Continue moving away until off-screen, then remove
                if fl.departure_runway in ["09", "09R"]:
                    fl.pos = (fl.pos[0] + 200*dt, fl.pos[1])
                else:
                    fl.pos = (fl.pos[0] - 200*dt, fl.pos[1])
                
                if fl.pos[0] < -300 or fl.pos[0] > self.width + 300 or fl.pos[1] < -300:
                    remove.append(fl)
                    self.log(f"{fl.id} exited controlled airspace")
        
        # Update ground vehicles (extension)
        for vehicle in self.ground_vehicles:
            vehicle.update(dt, self.flights)
        
        # NEW: Update advanced features
        if ADVANCED_FEATURES_AVAILABLE and self.weather_controller:
            # Update weather system
            self.weather_controller.update(dt)
            
            # Update runway lights
            if self.runway_lights_main:
                self.runway_lights_main.update(dt)
            if self.runway_lights_secondary:
                self.runway_lights_secondary.update(dt)
            
            # Update jetways
            for gate_id, jetway in self.jetways.items():
                jetway.update(dt)
                # Auto-extend/retract based on aircraft at gate
                aircraft_at_gate = next((fl for fl in self.flights 
                                       if fl.state == "at_gate" and fl.assigned_gate == gate_id), None)
                if aircraft_at_gate:
                    jetway.extend()
                elif jetway.extension > 0:
                    jetway.retract()
            
            # Update runway signs
            for sign in self.runway_signs:
                sign.update(dt)
            
            # Update collision monitoring
            if self.collision_monitor:
                self.collision_monitor.check_collisions(self.flights, 
                                                       self.ground_vehicles + self.intelligent_vehicles)
            
            # Update intelligent vehicles
            aircraft_positions = [fl.pos for fl in self.flights if fl.state != "departed"]
            for vehicle in self.intelligent_vehicles:
                vehicle.update(dt, aircraft_positions)
        
        # NEW: Update extended systems
        if EXTENDED_SYSTEMS_AVAILABLE:
            # Get aircraft positions for collision avoidance
            aircraft_positions = [fl.pos for fl in self.flights if hasattr(fl, 'pos') and fl.pos and fl.state != "departed"]
            
            # Update emergency dispatch system
            if self.emergency_controller:
                self.emergency_controller.update(dt, aircraft_positions)
            
            # Update runway conditions
            if self.runway_conditions:
                # --- NEW: Track condition changes for logging ---
                if not hasattr(self, '_last_runway_states'):
                    self._last_runway_states = {}
                
                self.runway_conditions.update(dt)
                # Apply weather to runway conditions
                if ADVANCED_FEATURES_AVAILABLE and self.weather_controller:
                    current_weather = self.weather_controller.current_weather
                    self.runway_conditions.set_weather_conditions(current_weather)
                
                # --- NEW: Log runway condition changes ---
                for runway_id in ["09", "27", "09R", "27L"]:
                    if hasattr(self.runway_conditions, 'conditions'):
                        current_state = self.runway_conditions.conditions.get(runway_id, {}).get('state', 'NORMAL')
                        old_state = self._last_runway_states.get(runway_id, 'NORMAL')
                        if current_state != old_state:
                            self.log(f"[RWY] RWY {runway_id} changed condition: {old_state} → {current_state}")
                            self._last_runway_states[runway_id] = current_state
            
            # Update fuel tracking for all active flights
            if self.fuel_tracker:
                for fl in self.flights:
                    self.fuel_tracker.update_flight(fl.id, fl.state)
                    
                    # --- NEW: Log CO2 emissions periodically ---
                    if fl.state in ["approaching", "landing", "taxiing", "taking_off", "climbing"]:
                        if not hasattr(fl, '_last_co2_log_time'):
                            fl._last_co2_log_time = 0
                            fl._cumulative_fuel = 0
                        
                        # Estimate fuel burn
                        burn_rate = 0.5 if fl.state == "taxiing" else 2.0
                        fuel_burned = burn_rate * dt
                        fl._cumulative_fuel += fuel_burned
                        
                        # Log every 10kg of fuel
                        if fl._cumulative_fuel >= 10.0:
                            co2_emitted = fl._cumulative_fuel * 3.15  # CO2 conversion
                            self.log(f"[CO2] {fl.id} burned {fl._cumulative_fuel:.1f} kg fuel — {co2_emitted:.1f} kg CO₂ since last update")
                            fl._cumulative_fuel = 0
            
            # Update weather radar with storm movement
            if self.weather_radar and self.weather_controller:
                self.weather_radar.update(dt, self.weather_controller.current_weather)
                # Apply weather effects to aircraft
                for fl in self.flights:
                    result = self.weather_radar.apply_weather_to_flight(fl, dt)
                    if result == 'GO_AROUND' and fl.state in ['on_final', 'landing']:
                        # Force go-around due to turbulence
                        fl.state = 'approaching'
                        fl.approach_index = max(0, fl.approach_index - 50)
                        self.log(f"{fl.id} GO-AROUND due to severe turbulence")
            
            # Update aircraft navigation lights
            if self.aircraft_lighting:
                self.aircraft_lighting.set_enabled(self.night_mode)
                self.aircraft_lighting.update(dt)
            
            # Check for emergency situations
            if self.emergency_controller:
                # --- NEW: Log emergency vehicle dispatches and status ---
                for vehicle in self.emergency_controller.vehicles:
                    if not hasattr(vehicle, '_last_logged_state'):
                        vehicle._last_logged_state = 'idle'
                    
                    # Log state changes
                    if vehicle.state != vehicle._last_logged_state:
                        if vehicle.state == 'dispatched':
                            self.log(f"[EMG] {vehicle.config['icon']}_{vehicle.id} dispatched to {vehicle.target_flight} at position {vehicle.target}")
                        elif vehicle.state == 'on_scene':
                            self.log(f"[EMG] {vehicle.config['icon']}_{vehicle.id} arrived on scene")
                        elif vehicle.state == 'returning':
                            self.log(f"[EMG] {vehicle.config['icon']}_{vehicle.id} returning to base")
                        vehicle._last_logged_state = vehicle.state
                
                for fl in self.flights:
                    # Emergency declared
                    if fl.emergency and not hasattr(fl, 'emergency_dispatched'):
                        self.emergency_controller.declare_emergency('emergency_declared', fl.pos, fl.id)
                        fl.emergency_dispatched = True
                    
                    # Hard landing detection (check landing state with high descent rate)
                    if fl.state == 'rollout' and not hasattr(fl, 'landing_checked'):
                        fl.landing_checked = True
                        if hasattr(fl, 'landing_force') and fl.landing_force > 2.0:
                            self.emergency_controller.declare_emergency('hard_landing', fl.pos, fl.id)
                            if self.runway_conditions:
                                runway = fl.target_runway or '09'
                                self.runway_conditions.apply_landing(runway, fl.landing_force)

        for r in remove:
            if r in self.flights: self.flights.remove(r)

    def draw(self):
        # Draw grass texture background (or darker for night mode)
        if self.grass_texture:
            # Tile grass texture across entire screen
            tex_w, tex_h = self.grass_texture.get_size()
            for x in range(0, self.width, tex_w):
                for y in range(0, self.height, tex_h):
                    self.screen.blit(self.grass_texture, (x, y))
            # Darken for night mode
            if ADVANCED_FEATURES_AVAILABLE and self.night_mode:
                night_overlay = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
                night_overlay.fill((0, 0, 30, 150))
                self.screen.blit(night_overlay, (0, 0))
        else:
            # Fallback: nice grass green (or dark for night)
            bg_color = (20, 30, 20) if (ADVANCED_FEATURES_AVAILABLE and self.night_mode) else (34, 139, 34)
            self.screen.fill(bg_color)
        
        # ★★★ NEW PROFESSIONAL AIRPORT LAYOUT ★★★
        # Draw complete international airport with realistic markings
        draw_complete_airport_layout(self.screen)
        
        # NEW: Draw runway lights (night mode only)
        if ADVANCED_FEATURES_AVAILABLE and self.night_mode:
            if self.runway_lights_main:
                self.runway_lights_main.draw(self.screen, self.night_mode)
            if self.runway_lights_secondary:
                self.runway_lights_secondary.draw(self.screen, self.night_mode)
            
            # Draw runway signs
            for sign in self.runway_signs:
                sign.draw(self.screen, self.night_mode)
        
        # Draw service roads (extension)
        draw_service_roads(self.screen)
        
        # NEW: Draw jetways
        if ADVANCED_FEATURES_AVAILABLE:
            for jetway in self.jetways.values():
                jetway.draw(self.screen)
        
        # Draw ground vehicles (extension)
        for vehicle in self.ground_vehicles:
            vehicle.draw(self.screen)
        
        # NEW: Draw intelligent vehicles
        if ADVANCED_FEATURES_AVAILABLE:
            for vehicle in self.intelligent_vehicles:
                vehicle.draw(self.screen)
        
        # flights - draw realistic airplane shapes
        now = time.time()
        font_sm = pygame.font.SysFont("Arial", 11, bold=True)
        font_state = pygame.font.SysFont("Arial", 9)
        
        for fl in self.flights:
            x, y = int(fl.pos[0]), int(fl.pos[1])
            
            # Skip if off-screen by a large margin (but still process logic)
            if x < -500 or x > self.width + 500 or y < -500 or y > self.height + 500:
                continue
            
            # Calculate heading based on movement direction
            heading = 0
            if fl.state in ["approaching", "landing", "rollout"]:
                # Heading based on approach path or runway direction
                if hasattr(fl, 'approach_path') and fl.approach_path and fl.approach_index > 0:
                    idx = int(fl.approach_index)
                    if idx < len(fl.approach_path):
                        curr = fl.approach_path[idx]
                        prev = fl.approach_path[max(0, idx - 5)]
                        dx = curr[0] - prev[0]
                        dy = curr[1] - prev[1]
                        if abs(dx) > 1 or abs(dy) > 1:
                            heading = math.degrees(math.atan2(dx, -dy))
            elif fl.state == "taxiing":
                # Heading based on taxi direction
                if fl.taxi_path and int(fl.taxi_index) < len(fl.taxi_path):
                    node = fl.taxi_path[int(fl.taxi_index)]
                    tgt = TAXI_NODES.get(node)
                    if tgt:
                        dx = tgt[0] - fl.pos[0]
                        dy = tgt[1] - fl.pos[1]
                        if abs(dx) > 1 or abs(dy) > 1:
                            heading = math.degrees(math.atan2(dx, -dy))
            elif fl.state == "holding":
                # Rotate in holding pattern
                heading = (now * 50) % 360
            
            # Scale based on priority (larger = higher priority)
            scale = 0.8 + (fl.priority * 0.4)
            
            # Highlight if selected or recently cleared
            is_highlight = (fl.highlight_until > now)
            if is_highlight:
                # Draw pulsing halo
                pulse = int(128 + 127 * math.sin(now * 8))
                halo_col = (255, 200, 50) if fl.emergency else (50, 200, 255)
                halo_radius = 25 + int(5 * math.sin(now * 6))
                pygame.draw.circle(self.screen, halo_col, (x, y), halo_radius, 3)
            
            # Draw airplane shape
            # All aircraft white, only emergency red
            airplane_color = (255, 255, 255)
            if fl.emergency:
                airplane_color = (255, 50, 50)  # Red for emergency
            
            draw_airplane(self.screen, x, y, heading, scale, airplane_color, fl.emergency)
            
            # --- NEW: Fuel percentage overlay above aircraft ---
            if EXTENDED_SYSTEMS_AVAILABLE and hasattr(fl, 'fuel'):
                fuel_pct = int(fl.fuel)
                fuel_color = (0, 255, 0) if fuel_pct > 50 else (255, 165, 0) if fuel_pct > 20 else (255, 0, 0)
                fuel_text = font_sm.render(f"{fuel_pct}%", True, fuel_color)
                fuel_bg = pygame.Surface((fuel_text.get_width() + 6, fuel_text.get_height() + 2))
                fuel_bg.set_alpha(180)
                fuel_bg.fill((0, 0, 0))
                self.screen.blit(fuel_bg, (x - fuel_text.get_width()//2 - 3, y - 40))
                self.screen.blit(fuel_text, (x - fuel_text.get_width()//2, y - 39))
            
            # NEW: Draw aircraft navigation lights (night mode only, NOT at gate)
            if EXTENDED_SYSTEMS_AVAILABLE and self.aircraft_lighting and self.night_mode:
                # Only show lights if NOT at gate (lights off when parked)
                if fl.state != "at_gate":
                    self.aircraft_lighting.render_lights_2d(self.screen, fl, self.night_mode)
            
            # NEW: Draw airline name above aircraft (with better contrast)
            if EXTENDED_SYSTEMS_AVAILABLE and self.livery_manager and hasattr(fl, 'airline'):
                airline_font = pygame.font.SysFont("Arial", 8, bold=True)
                airline_text = f"Airline: {fl.airline}"
                
                # High contrast text for both modes
                if self.night_mode:
                    text_color = (255, 255, 255)
                    bg_color = (0, 0, 0, 220)
                else:
                    text_color = (0, 0, 0)
                    bg_color = (255, 255, 255, 220)
                
                airline_label = airline_font.render(airline_text, True, text_color)
                airline_bg = pygame.Rect(x + 25, y - 30, airline_label.get_width() + 4, 12)
                pygame.draw.rect(self.screen, bg_color, airline_bg, border_radius=2)
                pygame.draw.rect(self.screen, text_color, airline_bg, width=1, border_radius=2)
                self.screen.blit(airline_label, (x + 27, y - 29))
            
            # Flight ID label (with background for readability - high contrast)
            if self.night_mode:
                id_text_color = (255, 255, 255)
                id_bg_color = (0, 0, 0, 200)
            else:
                id_text_color = (0, 0, 0)
                id_bg_color = (255, 255, 255, 220)
            
            id_label = font_sm.render(fl.id, True, id_text_color)
            id_bg_rect = id_label.get_rect(center=(x + 30, y - 15))
            id_bg_rect.inflate_ip(6, 2)
            pygame.draw.rect(self.screen, id_bg_color, id_bg_rect, border_radius=3)
            if fl.emergency:
                pygame.draw.rect(self.screen, (255, 0, 0), id_bg_rect, width=2, border_radius=3)
            else:
                pygame.draw.rect(self.screen, id_text_color, id_bg_rect, width=1, border_radius=3)
            self.screen.blit(id_label, (x + 30 - id_label.get_width()//2, y - 15 - id_label.get_height()//2))
            
            # State label (smaller, below ID - high contrast)
            state_text_color = (255, 255, 255) if self.night_mode else (50, 50, 50)
            state_label = font_state.render(fl.state, True, state_text_color)
            self.screen.blit(state_label, (x + 30 - state_label.get_width()//2, y + 2))
            
            # NEW: Draw takeoff button for aircraft at gate
            if fl.state == "at_gate":
                # Draw clickable button indicator with improved visibility
                button_font = pygame.font.SysFont("Arial", 10, bold=True)
                button_text = "Request Takeoff"
                button_label = button_font.render(button_text, True, (255, 255, 255))
                
                # Button positioned below aircraft
                button_bg = pygame.Rect(x - 60, y + 38, 120, 26)
                
                # Check if mouse is hovering
                mouse_pos = pygame.mouse.get_pos()
                is_hovering = button_bg.collidepoint(mouse_pos)
                
                # Draw button shadow for depth
                shadow_rect = button_bg.copy()
                shadow_rect.y += 2
                pygame.draw.rect(self.screen, (0, 0, 0, 100), shadow_rect, border_radius=6)
                
                # Draw button with hover effect and glow
                if is_hovering:
                    # Pulsing glow effect when hovering
                    glow_size = 4
                    glow_rect = button_bg.inflate(glow_size, glow_size)
                    pygame.draw.rect(self.screen, (100, 255, 150, 150), glow_rect, border_radius=7)
                    button_color = (52, 231, 123)  # Bright green on hover
                    pygame.mouse.set_cursor(pygame.SYSTEM_CURSOR_HAND)
                else:
                    button_color = (39, 174, 96)  # Normal green
                    pygame.mouse.set_cursor(pygame.SYSTEM_CURSOR_ARROW)
                
                # Draw main button background
                pygame.draw.rect(self.screen, button_color, button_bg, border_radius=6)
                
                # Draw button border
                border_color = (255, 255, 255) if is_hovering else (200, 200, 200)
                pygame.draw.rect(self.screen, border_color, button_bg, width=2, border_radius=6)
                
                # Draw icon
                icon_font = pygame.font.SysFont("Arial", 14, bold=True)
                icon = icon_font.render("✈", True, (255, 255, 255))
                self.screen.blit(icon, (button_bg.left + 8, button_bg.centery - 8))
                
                # Draw button text
                text_rect = button_label.get_rect(center=(button_bg.centerx + 8, button_bg.centery))
                self.screen.blit(button_label, text_rect)
                
                # Draw tooltip when hovering
                if is_hovering:
                    tooltip_font = pygame.font.SysFont("Arial", 9)
                    tooltip_text = f"Click to request takeoff for {fl.id}"
                    tooltip_label = tooltip_font.render(tooltip_text, True, (255, 255, 255))
                    tooltip_bg = pygame.Rect(x - 70, y + 68, tooltip_label.get_width() + 10, 18)
                    pygame.draw.rect(self.screen, (50, 50, 50, 230), tooltip_bg, border_radius=4)
                    pygame.draw.rect(self.screen, (255, 255, 255), tooltip_bg, width=1, border_radius=4)
                    self.screen.blit(tooltip_label, (tooltip_bg.x + 5, tooltip_bg.y + 3))
        
        # NEW: Draw weather effects (rain, fog, etc.)
        if ADVANCED_FEATURES_AVAILABLE and self.weather_controller:
            self.weather_controller.draw_weather(self.screen)
        
        # logs overlay
        font_mono = pygame.font.SysFont("Consolas", 12)
        ly = 6
        for line in list(self.logs)[:6]:
            self.screen.blit(font_mono.render(line, True, (220,220,220)), (6, ly)); ly += 16
        
        # NEW: Draw collision warnings
        if ADVANCED_FEATURES_AVAILABLE and self.collision_monitor:
            if self.collision_monitor.has_active_warnings():
                warning_font = pygame.font.SysFont("Arial", 14, bold=True)
                warning_text = "⚠️ COLLISION RISK DETECTED ⚠️"
                # Blinking effect
                if int(time.time() * 3) % 2 == 0:
                    warning_surf = warning_font.render(warning_text, True, (255, 50, 50))
                    warning_bg = pygame.Rect(self.width//2 - 150, 10, 300, 30)
                    pygame.draw.rect(self.screen, (50, 0, 0, 200), warning_bg, border_radius=5)
                    pygame.draw.rect(self.screen, (255, 0, 0), warning_bg, width=2, border_radius=5)
                    self.screen.blit(warning_surf, (self.width//2 - 145, 15))
        
        # NEW: Weather indicator (always visible with background)
        if ADVANCED_FEATURES_AVAILABLE and self.weather_controller:
            weather_font = pygame.font.SysFont("Arial", 12, bold=True)
            weather_text = f"Weather: {self.weather_controller.current_weather}"
            
            # High contrast colors for both modes
            if self.night_mode:
                weather_color = (255, 255, 255)
                bg_color = (30, 30, 30, 200)
            else:
                weather_color = (0, 0, 0)
                bg_color = (255, 255, 255, 200)
            
            weather_surf = weather_font.render(weather_text, True, weather_color)
            
            # Draw background box for visibility
            weather_bg = pygame.Rect(self.width - 160, 5, weather_surf.get_width() + 10, 20)
            pygame.draw.rect(self.screen, bg_color, weather_bg, border_radius=4)
            pygame.draw.rect(self.screen, weather_color, weather_bg, width=1, border_radius=4)
            self.screen.blit(weather_surf, (self.width - 155, 8))
            
            # Night mode indicator
            if self.night_mode:
                mode_surf = weather_font.render("🌙 Night Mode", True, (255, 255, 100))
                mode_bg = pygame.Rect(self.width - 160, 30, mode_surf.get_width() + 10, 20)
                pygame.draw.rect(self.screen, (30, 30, 60, 200), mode_bg, border_radius=4)
                pygame.draw.rect(self.screen, (255, 255, 100), mode_bg, width=1, border_radius=4)
                self.screen.blit(mode_surf, (self.width - 155, 33))
        
        # NEW: Extended systems overlays
        if EXTENDED_SYSTEMS_AVAILABLE:
            overlay_font = pygame.font.SysFont("Arial", 10)
            y_offset = 50
            
            # --- NEW: Enhanced emergency vehicle rendering with labels and blinking ---
            if self.emergency_controller:
                blink_on = (int(now * 3) % 2 == 0)  # Blink every ~0.33s
                for vehicle in self.emergency_controller.vehicles:
                    # Only draw if vehicle has valid position
                    if vehicle.state != 'idle' and vehicle.pos is not None and hasattr(vehicle, 'pos'):
                        # Draw vehicle
                        vx, vy = int(vehicle.pos[0]), int(vehicle.pos[1])
                        
                        # Enhanced colors for better visibility
                        if 'FIRE' in vehicle.config['icon']:
                            v_color = (255, 50, 50)
                            label_text = f"FIRE-{vehicle.id}"
                        elif 'AMB' in vehicle.config['icon']:
                            v_color = (255, 255, 255)
                            label_text = f"AMB-{vehicle.id}"
                        elif 'SEC' in vehicle.config['icon']:
                            v_color = (50, 50, 255)
                            label_text = f"SEC-{vehicle.id}"
                        else:
                            v_color = vehicle.config['color']
                            label_text = f"EMG-{vehicle.id}"
                        
                        size = vehicle.config['size']
                        
                        # Vehicle rectangle
                        pygame.draw.rect(self.screen, v_color, (vx - size[0]//2, vy - size[1]//2, size[0], size[1]), border_radius=2)
                        
                        # Blinking outline when active
                        if vehicle.state == 'dispatched' and blink_on:
                            pygame.draw.rect(self.screen, (255, 255, 0), (vx - size[0]//2 - 2, vy - size[1]//2 - 2, size[0] + 4, size[1] + 4), 2, border_radius=2)
                        
                        # Label above vehicle with background
                        label = overlay_font.render(label_text, True, v_color)
                        label_bg = pygame.Surface((label.get_width() + 4, label.get_height() + 2))
                        label_bg.set_alpha(200)
                        label_bg.fill((0, 0, 0))
                        self.screen.blit(label_bg, (vx - label.get_width()//2 - 2, vy - 20))
                        self.screen.blit(label, (vx - label.get_width()//2, vy - 19))
            
            # Draw weather radar overlays (storm cells, turbulence)
            if self.weather_radar:
                # Draw storm cells
                for storm in self.weather_radar.storm_cells:
                    if storm.active and hasattr(storm, 'pos') and storm.pos is not None:
                        storm_surf = pygame.Surface((int(storm.radius * 2), int(storm.radius * 2)), pygame.SRCALPHA)
                        storm_color = (*[int(200 * storm.intensity)]*3, int(80 * storm.intensity))
                        pygame.draw.circle(storm_surf, storm_color, 
                                         (int(storm.radius), int(storm.radius)), int(storm.radius))
                        self.screen.blit(storm_surf, 
                                       (int(storm.pos[0] - storm.radius), int(storm.pos[1] - storm.radius)))
                
                # Draw lightning flashes
                if hasattr(self.weather_radar, 'get_active_lightning'):
                    for flash in self.weather_radar.get_active_lightning():
                        flash_surf = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
                        flash_surf.fill((255, 255, 255, 180))
                        self.screen.blit(flash_surf, (0, 0))
            
            # --- NEW: Always-on runway condition warnings box (bottom-right) ---
            if self.runway_conditions:
                box_width = 220
                box_height = 130
                box_x = self.width - box_width - 15
                box_y = self.height - box_height - 15
                
                # Semi-transparent background box
                box_bg = pygame.Surface((box_width, box_height))
                box_bg.set_alpha(200)
                box_bg.fill((20, 25, 30))
                self.screen.blit(box_bg, (box_x, box_y))
                
                # Box border
                pygame.draw.rect(self.screen, (60, 70, 80), (box_x, box_y, box_width, box_height), 2)
                
                # Title
                title_surf = font_sm.render("RUNWAY CONDITIONS", True, (200, 220, 255))
                self.screen.blit(title_surf, (box_x + 10, box_y + 8))
                
                # Draw line separator
                pygame.draw.line(self.screen, (60, 70, 80), 
                               (box_x + 10, box_y + 28), 
                               (box_x + box_width - 10, box_y + 28), 2)
                
                # List all runways with conditions
                line_y = box_y + 35
                for runway_id in ["09", "27", "09R", "27L"]:
                    if hasattr(self.runway_conditions, 'conditions'):
                        cond = self.runway_conditions.conditions.get(runway_id, {})
                        state = cond.get('state', 'NORMAL')
                        
                        # Color based on condition
                        if state in ['HAZARDOUS', 'CRITICAL']:
                            color = (255, 80, 80)  # Red
                            icon = "⚠"
                        elif state in ['SLIPPERY', 'WET']:
                            color = (255, 200, 0)  # Yellow
                            icon = "⚠"
                        else:
                            color = (80, 255, 120)  # Green
                            icon = "✓"
                        
                        # Draw runway status line
                        status_text = f"{icon} RWY {runway_id}: {state}"
                        status_surf = overlay_font.render(status_text, True, color)
                        self.screen.blit(status_surf, (box_x + 15, line_y))
                        line_y += 22
            
            # Emergency mission counter
            if self.emergency_controller:
                active_missions = self.emergency_controller.get_active_count()
                if active_missions > 0:
                    mission_text = f"🚨 Active Emergencies: {active_missions}"
                    mission_surf = overlay_font.render(mission_text, True, (255, 100, 100))
                    self.screen.blit(mission_surf, (10, self.height - 30))
        
        pygame.display.flip()

    def integrate_tk(self, tk_root, tk_callback):
        self.tk_root = tk_root; self.tk_callback = tk_callback

    # select flight by id (for highlighting)
    def highlight_flight(self, flight_id, seconds=6.0):
        f = next((x for x in self.flights if x.id == flight_id), None)
        if f:
            f.highlight_until = time.time() + seconds
            self.log(f"{f.id} highlighted")

    def _start_thread(self):
        def loop():
            prev = time.time()
            while self.running:
                now = time.time(); dt = now - prev; prev = now
                try:
                    self.step(dt)
                    self.draw()
                except Exception as e:
                    self.logs.appendleft(f"ERR {e}")
                self.clock.tick(FPS)
            pygame.quit()
        t = threading.Thread(target=loop, daemon=True); t.start()

    def stop(self):
        self.running = False

# ---------------------------
# END PART 2/3
# ---------------------------
# ---------------------------
# PART 3/3: Tabbed UI, radar click-to-highlight, embedded matplotlib dashboard, exports, Intelligent System Design text
# ---------------------------

class MainApp:
    def __init__(self, root):
        self.root = root
        root.title("IAATCMS — Intelligent Airport (Updated)")
        root.geometry("1500x900")
        
        # Modern dark theme styling
        self.setup_modern_theme()
        root.configure(bg='#0f1419')

        # Top toolbar with flight selector
        toolbar = tk.Frame(root, bg='#1a1f2e', height=50)
        toolbar.pack(fill="x", padx=0, pady=0)
        
        # Flight selector section
        flight_frame = tk.Frame(toolbar, bg='#1a1f2e')
        flight_frame.pack(side="right", padx=20, pady=8)
        
        tk.Label(flight_frame, text="✈ Active Flights:", 
                font=("Segoe UI", 10, "bold"), bg='#1a1f2e', fg='#3498db').pack(side="left", padx=(0, 8))
        
        self.flight_selector_var = tk.StringVar(value="No flights")
        self.flight_selector = ttk.Combobox(flight_frame, textvariable=self.flight_selector_var,
                                            width=40, state="readonly",
                                            font=("Consolas", 9))
        self.flight_selector.pack(side="left", padx=5)
        self.flight_selector.bind("<<ComboboxSelected>>", self.on_select_flight)
        
        self.create_modern_button(flight_frame, "🎯 Highlight", self.highlight_selected).pack(side="left", padx=5)
        
        # Flight count badge
        self.flight_count_label = tk.Label(flight_frame, text="0 Flights",
                                          font=("Segoe UI", 9, "bold"),
                                          bg='#2d3548', fg='#2ecc71',
                                          padx=8, pady=3)
        self.flight_count_label.pack(side="left", padx=5)
        
        # Notebook tabs with modern styling
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill="both", expand=True)
        self.tab_sim = tk.Frame(self.notebook, bg='#0f1419')
        self.notebook.add(self.tab_sim, text="Simulation")
        self.tab_radar = tk.Frame(self.notebook, bg='#0f1419')
        self.notebook.add(self.tab_radar, text="Radar")
        self.tab_dash = tk.Frame(self.notebook, bg='#0f1419')
        self.notebook.add(self.tab_dash, text="Dashboard")
        self.tab_logs = tk.Frame(self.notebook, bg='#0f1419')
        self.notebook.add(self.tab_logs, text="Logs")

        # Simulation tab layout: left controls, center sim, right info
        # LEFT PANEL WITH SCROLLBAR
        left_container = tk.Frame(self.tab_sim, width=320, bg='#1a1f2e')
        left_container.pack(side="left", fill="y", padx=8, pady=8)
        left_container.pack_propagate(False)
        
        # Create canvas and scrollbar for left panel
        left_canvas = tk.Canvas(left_container, bg='#1a1f2e', highlightthickness=0, width=300)
        left_scrollbar = tk.Scrollbar(left_container, orient="vertical", command=left_canvas.yview)
        left_scrollable_frame = tk.Frame(left_canvas, bg='#1a1f2e')
        
        left_scrollable_frame.bind(
            "<Configure>",
            lambda e: left_canvas.configure(scrollregion=left_canvas.bbox("all"))
        )
        
        left_canvas.create_window((0, 0), window=left_scrollable_frame, anchor="nw")
        left_canvas.configure(yscrollcommand=left_scrollbar.set)
        
        left_canvas.pack(side="left", fill="both", expand=True)
        left_scrollbar.pack(side="right", fill="y")
        
        # Enable mouse wheel scrolling (bind to container only, not globally)
        def _on_mousewheel(event):
            left_canvas.yview_scroll(int(-1*(event.delta/120)), "units")
        left_container.bind("<MouseWheel>", _on_mousewheel)
        
        # Now use left_scrollable_frame as "left"
        left = left_scrollable_frame
        
        # Center simulation - now takes full width (no right panel)
        center = tk.Frame(self.tab_sim, bg='#0f1419')
        center.pack(side="left", fill="both", expand=True, padx=8, pady=8)

        # left controls with modern styling
        # Header with gradient effect
        header_frame = tk.Frame(left, bg='#1a1f2e', height=60)
        header_frame.pack(fill="x", pady=(0, 12))
        header_frame.pack_propagate(False)
        
        title_label = tk.Label(header_frame, text="✈ ATC Controls", 
                              font=("Segoe UI", 18, "bold"), 
                              bg='#1a1f2e', fg='#ffffff')
        title_label.pack(pady=15)
        
        # Status indicator
        status_frame = tk.Frame(left, bg='#2d3548', height=35)
        status_frame.pack(fill="x", padx=12, pady=(0, 10))
        status_frame.pack_propagate(False)
        
        self.status_indicator = tk.Label(status_frame, text="● SYSTEM READY",
                                        font=("Segoe UI", 9, "bold"),
                                        bg='#2d3548', fg='#2ecc71')
        self.status_indicator.pack(pady=7)
        
        # Control section header
        controls_header = tk.Label(left, text="Flight Management",
                                  font=("Segoe UI", 11, "bold"),
                                  bg='#1a1f2e', fg='#95a5a6')
        controls_header.pack(anchor="w", padx=12, pady=(8, 6))
        
        # Create styled buttons with icons
        self.create_modern_button(left, "🛫 Spawn Flight", self.spawn_click).pack(fill="x", padx=12, pady=4)
        self.create_modern_button(left, "🚨 Spawn Emergency", 
                                 lambda: self.spawn_click(emergency=True), 
                                 bg='#e74c3c').pack(fill="x", padx=12, pady=4)
        self.create_modern_button(left, "📋 Run CSP Scheduler", self.run_csp_click).pack(fill="x", padx=12, pady=4)
        
        # Card-style auto controls
        auto_card = tk.Frame(left, bg='#252d3d', highlightbackground='#3d4a5f', highlightthickness=1)
        auto_card.pack(fill="x", padx=12, pady=10)
        
        auto_card_label = tk.Label(auto_card, text="Automation",
                                  font=("Segoe UI", 10, "bold"),
                                  bg='#252d3d', fg='#3498db')
        auto_card_label.pack(anchor="w", padx=10, pady=(8, 4))
        
        # Auto controls with modern checkboxes
        self.auto_spawn_var = tk.BooleanVar(value=False)
        auto_spawn_check = tk.Checkbutton(auto_card, text="⚡ Auto Spawn", variable=self.auto_spawn_var, 
                                         command=self.toggle_auto_spawn,
                                         bg='#252d3d', fg='#ffffff', selectcolor='#2d3548',
                                         activebackground='#252d3d', activeforeground='#3498db',
                                         font=("Segoe UI", 10))
        auto_spawn_check.pack(anchor="w", padx=10, pady=3)
        
        self.auto_schedule_var = tk.BooleanVar(value=False)
        auto_sched_check = tk.Checkbutton(auto_card, text="🔄 Auto Schedule", variable=self.auto_schedule_var,
                                         command=self.toggle_auto_schedule,
                                         bg='#252d3d', fg='#ffffff', selectcolor='#2d3548',
                                         activebackground='#252d3d', activeforeground='#3498db',
                                         font=("Segoe UI", 10))
        auto_sched_check.pack(anchor="w", padx=10, pady=(3, 8))
        
        # AI Decision card
        ai_card = tk.Frame(left, bg='#252d3d', highlightbackground='#3d4a5f', highlightthickness=1)
        ai_card.pack(fill="x", padx=12, pady=10)
        
        ai_label = tk.Label(ai_card, text="🤖 Auto Decision (AI)", font=("Segoe UI", 11, "bold"),
                           bg='#252d3d', fg='#3498db')
        ai_label.pack(anchor="w", padx=10, pady=(8, 4))
        
        self.auto_decision_var = tk.BooleanVar(value=False)
        auto_dec_check = tk.Checkbutton(ai_card, text="Enable Auto Decision", variable=self.auto_decision_var,
                                       command=self.toggle_auto_decision,
                                       bg='#252d3d', fg='#ffffff', selectcolor='#2d3548',
                                       activebackground='#252d3d', activeforeground='#3498db',
                                       font=("Segoe UI", 10))
        auto_dec_check.pack(anchor="w", padx=10, pady=3)
        
        # Threshold with value display
        thresh_container = tk.Frame(ai_card, bg='#252d3d')
        thresh_container.pack(fill="x", padx=10, pady=(6, 8))
        
        thresh_label = tk.Label(thresh_container, text="Decision Threshold", 
                               bg='#252d3d', fg='#95a5a6', font=("Segoe UI", 9))
        thresh_label.pack(anchor="w")
        
        self.threshold_var = tk.DoubleVar(value=0.55)
        self.threshold_display = tk.Label(thresh_container, text="0.55",
                                         bg='#252d3d', fg='#3498db', font=("Segoe UI", 11, "bold"))
        self.threshold_display.pack(anchor="e")
        
        threshold_scale = tk.Scale(thresh_container, from_=0.0, to=1.0, variable=self.threshold_var,
                                  orient="horizontal", resolution=0.01,
                                  bg='#252d3d', fg='#ffffff', troughcolor='#1a1f2e',
                                  highlightthickness=0, sliderrelief='flat',
                                  activebackground='#3498db',
                                  command=self.update_threshold_display)
        threshold_scale.pack(fill="x", pady=(2, 0))
        
        # NEW: Advanced Features Section (Weather, Night Mode, etc.)
        if ADVANCED_FEATURES_AVAILABLE:
            adv_header = tk.Label(left, text="🌟 Advanced Features",
                                 font=("Segoe UI", 11, "bold"),
                                 bg='#1a1f2e', fg='#95a5a6')
            adv_header.pack(anchor="w", padx=12, pady=(16, 6))
            
            adv_card = tk.Frame(left, bg='#252d3d')
            adv_card.pack(fill="x", padx=12, pady=(0, 8))
            
            # Night Mode Toggle
            self.night_mode_var = tk.BooleanVar(value=False)
            night_check = tk.Checkbutton(adv_card, text="🌙 Night Mode (Runway Lights)", 
                                        variable=self.night_mode_var,
                                        command=self.toggle_night_mode,
                                        bg='#252d3d', fg='#ffffff', selectcolor='#2d3548',
                                        activebackground='#252d3d', activeforeground='#3498db',
                                        font=("Segoe UI", 10))
            night_check.pack(anchor="w", padx=10, pady=3)
            
            # Weather Controls
            weather_label = tk.Label(adv_card, text="Weather Conditions:", 
                                    bg='#252d3d', fg='#95a5a6', font=("Segoe UI", 9))
            weather_label.pack(anchor="w", padx=10, pady=(8, 2))
            
            self.weather_var = tk.StringVar(value="Clear")
            weather_options = ["Clear", "Light Rain", "Heavy Rain", "Fog", "Thunderstorm"]
            weather_menu = ttk.Combobox(adv_card, textvariable=self.weather_var,
                                        values=weather_options, state="readonly", width=18)
            weather_menu.pack(padx=10, pady=(0, 8))
            weather_menu.bind("<<ComboboxSelected>>", self.change_weather)
            
            # Collision Warning Display
            collision_label = tk.Label(adv_card, text="✓ Collision Detection Active", 
                                      bg='#252d3d', fg='#2ecc71', font=("Segoe UI", 9))
            collision_label.pack(anchor="w", padx=10, pady=3)
            
            # Jetway Status - will be updated after sim initialization
            self.jetway_label = tk.Label(adv_card, text="✓ Jetways: Initializing...", 
                                        bg='#252d3d', fg='#2ecc71', font=("Segoe UI", 9))
            self.jetway_label.pack(anchor="w", padx=10, pady=3)
        
        # Optimization section header
        opt_header = tk.Label(left, text="Optimization & Export",
                             font=("Segoe UI", 11, "bold"),
                             bg='#1a1f2e', fg='#95a5a6')
        opt_header.pack(anchor="w", padx=12, pady=(16, 6))
        
        # Additional controls
        self.create_modern_button(left, "⚙ Optimize Order (GA)", self.run_ga).pack(fill="x", padx=12, pady=4)
        self.create_modern_button(left, "💾 Export Schedule CSV", self.export_csv).pack(fill="x", padx=12, pady=4)
        self.create_modern_button(left, "📊 System Design Report", self.show_intel_design,
                                 bg='#9b59b6').pack(fill="x", padx=12, pady=4)
        
        # Info footer with icon
        info_footer = tk.Frame(left, bg='#252d3d')
        info_footer.pack(fill="x", padx=12, pady=(16, 8))
        
        info_label = tk.Label(info_footer, text="ℹ Taxi Path: T_A → T_B → T_C → T_D",
                             bg='#252d3d', fg='#7f8c8d', font=("Consolas", 8))
        info_label.pack(pady=6)

        # center sim container + embedded pygame
        sim_container = tk.Frame(center, width=SIM_W, height=SIM_H, bg="black")
        sim_container.pack(); sim_container.pack_propagate(False)
        self.sim = PygameSim(sim_container, width=SIM_W, height=SIM_H)
        self.sim.integrate_tk(self.root, lambda fn: self.root.after(1, fn))
        
        # Update jetway count now that sim is initialized
        if ADVANCED_FEATURES_AVAILABLE and hasattr(self, 'jetway_label'):
            try:
                jetway_count = len(self.sim.jetways) if hasattr(self.sim, 'jetways') else 6
                self.jetway_label.config(text=f"✓ Jetways: {jetway_count} Active")
            except:
                pass

        # No right panel - simulation uses full width now

        # Radar tab: canvas + info panel with modern styling
        radar_container = tk.Frame(self.tab_radar, bg='#0f1419')
        radar_container.pack(fill="both", expand=True)
        
        # Left side: Radar canvas
        radar_left = tk.Frame(radar_container, bg='#0f1419')
        radar_left.pack(side="left", padx=20, pady=20)
        
        self.radar_canvas = tk.Canvas(radar_left, width=760, height=760, 
                                     bg="#0a0e14", highlightthickness=0)
        self.radar_canvas.pack()
        self.radar_canvas.bind("<Button-1>", self.on_radar_click)
        
        # Right side: Info panel
        radar_right = tk.Frame(radar_container, bg='#1a1f2e', width=300)
        radar_right.pack(side="right", fill="y", padx=(0, 20), pady=20)
        radar_right.pack_propagate(False)
        
        # Radar info title
        radar_info_title = tk.Label(radar_right, text="📡 RADAR INFO", 
                                   font=("Segoe UI", 12, "bold"),
                                   bg='#1a1f2e', fg='#32ff4f')
        radar_info_title.pack(pady=(10, 15))
        
        # Aircraft count
        self.radar_aircraft_count = tk.Label(radar_right, text="Aircraft: 0",
                                            font=("Consolas", 10),
                                            bg='#1a1f2e', fg='#00ffff')
        self.radar_aircraft_count.pack(pady=5)
        
        # Emergency count
        self.radar_emergency_count = tk.Label(radar_right, text="Emergencies: 0",
                                             font=("Consolas", 10),
                                             bg='#1a1f2e', fg='#ff4040')
        self.radar_emergency_count.pack(pady=5)
        
        # Separator
        tk.Frame(radar_right, height=2, bg='#2d3548').pack(fill="x", padx=20, pady=15)
        
        # Flight states breakdown
        states_title = tk.Label(radar_right, text="Flight States:",
                               font=("Segoe UI", 10, "bold"),
                               bg='#1a1f2e', fg='#ffffff')
        states_title.pack(pady=(5, 10))
        
        self.radar_states_text = tk.Text(radar_right, width=30, height=15,
                                        bg='#2d3548', fg='#95a5a6',
                                        font=("Consolas", 9),
                                        highlightthickness=0, borderwidth=0)
        self.radar_states_text.pack(padx=10, pady=5)
        
        # Separator
        tk.Frame(radar_right, height=2, bg='#2d3548').pack(fill="x", padx=20, pady=15)
        
        # Runway status
        runway_title = tk.Label(radar_right, text="Runway Status:",
                               font=("Segoe UI", 10, "bold"),
                               bg='#1a1f2e', fg='#ffffff')
        runway_title.pack(pady=(5, 10))
        
        self.radar_runway_text = tk.Text(radar_right, width=30, height=8,
                                        bg='#2d3548', fg='#95a5a6',
                                        font=("Consolas", 9),
                                        highlightthickness=0, borderwidth=0)
        self.radar_runway_text.pack(padx=10, pady=5)

        # Dashboard tab: inline matplotlib charts (if available)
        if MATPLOTLIB_AVAILABLE:
            # Create figure with premium dark theme
            self.fig = Figure(figsize=(12, 7), dpi=110, facecolor=COLORS['bg_primary'])
            self.fig.subplots_adjust(left=0.08, right=0.96, top=0.93, bottom=0.10, 
                                    wspace=0.25, hspace=0.35)
            
            self.ax1 = self.fig.add_subplot(221, facecolor=COLORS['bg_secondary'])
            self.ax2 = self.fig.add_subplot(222, facecolor=COLORS['bg_secondary'])
            self.ax3 = self.fig.add_subplot(223, facecolor=COLORS['bg_secondary'])
            self.ax4 = self.fig.add_subplot(224, facecolor=COLORS['bg_secondary'])
            
            # Apply initial styling to all axes
            for ax in [self.ax1, self.ax2, self.ax3, self.ax4]:
                style_axis(ax, grid=True)
            
            self.canvas_fig = FigureCanvasTkAgg(self.fig, master=self.tab_dash)
            self.canvas_fig.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=10)
        else:
            no_mpl_label = tk.Label(self.tab_dash, 
                                   text="matplotlib not installed. Install to see inline dashboard.",
                                   bg='#0f1419', fg='#95a5a6', font=("Segoe UI", 12))
            no_mpl_label.pack(pady=20)
            self.canvas_fig = None

        # Logs tab: full logs with modern styling
        logs_title = tk.Label(self.tab_logs, text="System Logs", font=("Segoe UI", 14, "bold"),
                             bg='#0f1419', fg='#ffffff')
        logs_title.pack(pady=12)
        
        logs_container = tk.Frame(self.tab_logs, bg='#2d3548')
        logs_container.pack(padx=20, pady=(0, 20), fill="both", expand=True)
        
        self.full_logs = tk.Text(logs_container, width=200, height=40,
                                bg='#2d3548', fg='#95a5a6',
                                font=("Consolas", 9),
                                highlightthickness=0, borderwidth=0)
        self.full_logs.pack(padx=2, pady=2, fill="both", expand=True)

        # schedule UI updates
        self.root.after(600, self.ui_update)
        self.root.after(120, self.radar_update)

    def setup_modern_theme(self):
        """Configure modern dark theme styling"""
        style = ttk.Style()
        style.theme_use('clam')
        
        # Configure notebook tabs
        style.configure('TNotebook', background='#0f1419', borderwidth=0)
        style.configure('TNotebook.Tab', background='#1a1f2e', foreground='#95a5a6',
                       padding=[20, 10], font=('Segoe UI', 10, 'bold'))
        style.map('TNotebook.Tab',
                 background=[('selected', '#2d3548')],
                 foreground=[('selected', '#ffffff')])
    
    def create_modern_button(self, parent, text, command, bg='#3498db'):
        """Create a modern styled button with hover effects"""
        btn = tk.Button(parent, text=text, command=command,
                       bg=bg, fg='#ffffff',
                       font=('Segoe UI', 10, 'bold'),
                       relief='flat', borderwidth=0,
                       padx=20, pady=10,
                       cursor='hand2',
                       activebackground=self.lighten_color(bg),
                       activeforeground='#ffffff')
        
        # Hover effects
        def on_enter(e):
            btn['background'] = self.lighten_color(bg)
        
        def on_leave(e):
            btn['background'] = bg
        
        btn.bind('<Enter>', on_enter)
        btn.bind('<Leave>', on_leave)
        
        return btn
    
    def lighten_color(self, hex_color, factor=0.2):
        """Lighten a hex color by a factor"""
        hex_color = hex_color.lstrip('#')
        r, g, b = tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
        r = min(255, int(r + (255 - r) * factor))
        g = min(255, int(g + (255 - g) * factor))
        b = min(255, int(b + (255 - b) * factor))
        return f'#{r:02x}{g:02x}{b:02x}'
    
    def update_threshold_display(self, value):
        """Update the threshold value display"""
        self.threshold_display.config(text=f"{float(value):.2f}")
    
    def update_status(self, message, color='#2ecc71'):
        """Update the status indicator"""
        self.status_indicator.config(text=f"● {message}", fg=color)
    
    def update_flight_count(self):
        """Update the flight count badge"""
        count = len(self.sim.flights)
        active = self.sim.count_active_flights()
        self.flight_count_label.config(text=f"{count} Total | {active} Active")

    # UI callbacks
    def spawn_click(self, emergency=False):
        f = self.sim.spawn_flight(emergency=emergency)
        if f:
            self.append_log(f"Spawn {f.id} EMG={f.emergency}")
            self.refresh_flight_list()
            status_msg = "EMERGENCY SPAWNED" if emergency else "FLIGHT SPAWNED"
            self.update_status(status_msg, '#e74c3c' if emergency else '#2ecc71')
        else:
            self.append_log("Cannot spawn: Flight limit reached or too many active flights")
            self.update_status("SPAWN FAILED - LIMIT REACHED", '#e74c3c')
            messagebox.showwarning("Flight Limit", 
                f"Cannot spawn new flight.\n\nCurrent: {len(self.sim.flights)}/{MAX_FLIGHTS} flights\nActive: {self.sim.count_active_flights()}/{MAX_ACTIVE_FLIGHTS}\n\nWait for flights to land and reach gates.")

    def run_csp_click(self):
        sol = self.sim.run_csp()
        if sol:
            self.append_log("CSP assigned")
            self.refresh_flight_list()
            self.update_status("CSP SCHEDULE COMPLETE", '#3498db')
        else:
            self.append_log("CSP had no solution")
            self.update_status("CSP FAILED - NO SOLUTION", '#e67e22')

    def toggle_auto_spawn(self):
        self.sim.auto_spawn = self.auto_spawn_var.get()
        self.append_log(f"Auto spawn {self.sim.auto_spawn}")
        status = "AUTO SPAWN ENABLED" if self.sim.auto_spawn else "AUTO SPAWN DISABLED"
        self.update_status(status, '#3498db' if self.sim.auto_spawn else '#95a5a6')

    def toggle_auto_schedule(self):
        self.sim.auto_schedule = self.auto_schedule_var.get()
        self.append_log(f"Auto schedule {self.sim.auto_schedule}")
        status = "AUTO SCHEDULE ENABLED" if self.sim.auto_schedule else "AUTO SCHEDULE DISABLED"
        self.update_status(status, '#3498db' if self.sim.auto_schedule else '#95a5a6')

    def toggle_auto_decision(self):
        self.sim.auto_decision_flag = self.auto_decision_var.get()
        self.sim.auto_decision_threshold = float(self.threshold_var.get())
        self.append_log(f"Auto decision {self.sim.auto_decision_flag} thr={self.sim.auto_decision_threshold}")
        status = "AI DECISION ENABLED" if self.sim.auto_decision_flag else "AI DECISION DISABLED"
        self.update_status(status, '#9b59b6' if self.sim.auto_decision_flag else '#95a5a6')
    
    # NEW: Advanced feature toggles
    def toggle_night_mode(self):
        if ADVANCED_FEATURES_AVAILABLE and self.sim:
            self.sim.night_mode = self.night_mode_var.get()
            status = "NIGHT MODE ON 🌙" if self.sim.night_mode else "DAY MODE ☀️"
            self.append_log(status)
            self.update_status(status, '#2c3e50' if self.sim.night_mode else '#3498db')
    
    def change_weather(self, event=None):
        if ADVANCED_FEATURES_AVAILABLE and self.sim and self.sim.weather_controller:
            weather = self.weather_var.get()
            self.sim.weather_controller.set_weather(weather)
            self.append_log(f"Weather changed to: {weather}")
            self.update_status(f"Weather: {weather}", '#7f8c8d')

    def run_ga(self):
        ids = [f.id for f in self.sim.flights]
        if not ids: self.append_log("GA: no flights"); return
        def fitness(order):
            pos = {fid:i for i,fid in enumerate(order)}
            cost=0.0
            for f in self.sim.flights:
                # CORRECTED: High-priority flights late = HIGH cost (bad)
                # Low-priority flights late = LOW cost (acceptable)
                cost += pos.get(f.id, len(order)) * f.priority
            return cost
        best = ga_optimize_order(ids, fitness_fn=fitness, pop_size=36, gens=50)
        self.append_log(f"GA best (first 10): {best[:10]}")
        messagebox.showinfo("GA result", f"Best order (first 10):\n{best[:10]}")

    def export_csv(self):
        rows=[]
        for f in self.sim.flights:
            if f.assigned:
                rows.append({"flight":f.id, "runway":f.assigned[0], "gate":f.assigned[1], "slot":f.assigned[2]})
        if not rows:
            messagebox.showinfo("Export", "No assignments to export"); return
        fname = tempfile.gettempdir() + os.sep + "iaatcms_schedule.csv"
        import csv
        with open(fname, "w", newline="") as csvf:
            writer = csv.DictWriter(csvf, fieldnames=["flight","runway","gate","slot"])
            writer.writeheader()
            for r in rows: writer.writerow(r)
        messagebox.showinfo("Export", f"Saved to {fname}")

    def show_intel_design(self):
        txt = (
            "Intelligent System Design\n\n"
            "Architecture:\n"
            "- Input layer: live flights (fuel, weather, emergency), wind, runway status\n"
            "- Reasoning: Fuzzy logic for priority scoring (fuel, weather, emergency)\n"
            "- Search & planning:\n"
            "    * A* for taxi routing (taxi-node graph)\n"
            "    * CSP (backtracking) for runway/gate/slot assignment\n"
            "    * GA for landing order optimization\n"
            "- Execution: Pygame simulation + ATC decision dialogs\n"
            "- Dashboard & radar: monitoring and human-in-the-loop control\n\n"
            "Innovative aspects:\n"
            "- Multi-technique integration: fuzzy + CSP + A* + GA\n"
            "- Interactive radar ↔ simulation highlighting\n"
            "- Inline live analytics inside GUI\n"
            "- Safety-first automated heuristics (separation, runway lookahead)\n"
        )
        messagebox.showinfo("Intelligent System Design", txt)

    # flight list & highlight
    def refresh_flight_list(self):
        # Update dropdown with flight list
        flight_options = []
        for f in self.sim.flights:
            tag = " 🚨" if f.emergency else ""
            ass = f.assigned[0] if f.assigned else "None"
            line = f"{f.id} | {f.type} | pr:{f.priority:.2f} | {f.state} | {ass}{tag}"
            flight_options.append(line)
        
        if flight_options:
            self.flight_selector['values'] = flight_options
            # Keep current selection if still valid, otherwise set to first
            current = self.flight_selector_var.get()
            if current not in flight_options or current == "No flights":
                self.flight_selector_var.set(flight_options[0])
        else:
            self.flight_selector['values'] = []
            self.flight_selector_var.set("No flights")
        
        # Update flight count badge
        self.update_flight_count()

    def on_select_flight(self, evt):
        selected = self.flight_selector_var.get()
        if not selected or selected == "No flights":
            return
        
        # Extract flight ID from selection
        flight_id = selected.split("|")[0].strip()
        
        # Find flight object
        flight = None
        for f in self.sim.flights:
            if f.id == flight_id:
                flight = f
                break
        
        if flight:
            info = f"ID:{flight.id}\nType:{flight.type}\nFuel:{flight.fuel}\nWeather:{flight.weather}\nPriority:{flight.priority:.2f}\nState:{flight.state}\nAssigned:{flight.assigned}\nTaxi:{flight.taxi_path}\n"
            messagebox.showinfo("Flight Info", info)

    def highlight_selected(self):
        selected = self.flight_selector_var.get()
        if not selected or selected == "No flights":
            messagebox.showwarning("No Selection", "Please select a flight from the dropdown first!")
            return
        
        # Extract flight ID
        flight_id = selected.split("|")[0].strip()
        
        # Check if flight still exists
        flight_exists = any(f.id == flight_id for f in self.sim.flights)
        if not flight_exists:
            messagebox.showerror("Error", f"Flight {flight_id} no longer exists!")
            return
        
        self.sim.highlight_flight(flight_id, seconds=6.0)
        self.append_log(f"✨ Highlighting {flight_id} for 6 seconds")
        self.update_status(f"Highlighting {flight_id}", '#f39c12')

    def append_log(self, s):
        ts = time.strftime("%H:%M:%S")
        # Only append to full logs tab (no right panel anymore)
        if hasattr(self, 'full_logs'):
            self.full_logs.insert("1.0", f"[{ts}] {s}\n")
            self.full_logs.see("1.0")

    def ui_update(self):
        # pull logs from sim
        while self.sim.logs:
            ln = self.sim.logs.pop(); self.append_log(ln)
        self.refresh_flight_list()
        # update inline dashboard
        if MATPLOTLIB_AVAILABLE and self.canvas_fig:
            try:
                flights = self.sim.flights
                ids = [f.id for f in flights]; pr = [f.priority for f in flights]
                fuels = [f.fuel for f in flights]; we = [f.weather for f in flights]
                assigned = [f.assigned[0] if f.assigned else "None" for f in flights]
                cnt = Counter(assigned)
                
                # Clear all axes
                for ax in [self.ax1, self.ax2, self.ax3, self.ax4]:
                    ax.clear()
                    ax.set_facecolor(COLORS['bg_secondary'])
                
                if ids:
                    # 1. Priority Scatter with gradient colors
                    plot_scatter_premium(self.ax1, ids, pr, 
                                       color=COLORS['cyan'], 
                                       size=120, alpha=0.85)
                    style_axis(self.ax1, title="Flight Priority Scores", 
                              xlabel="Flight ID", ylabel="Priority", grid=True)
                    
                    # --- NEW: Add CO2 statistics text annotation ---
                    if EXTENDED_SYSTEMS_AVAILABLE and self.sim.fuel_tracker:
                        total_co2 = sum(self.sim.fuel_tracker.get_emissions(f.id)['co2_kg'] 
                                       for f in flights if hasattr(self.sim.fuel_tracker, 'get_emissions'))
                        total_fuel = sum(self.sim.fuel_tracker.get_emissions(f.id)['fuel_kg'] 
                                        for f in flights if hasattr(self.sim.fuel_tracker, 'get_emissions'))
                        efficiency = (total_fuel / len(flights)) if flights else 0
                        
                        stats_text = f"Total CO₂: {total_co2:.1f} kg\nFuel Used: {total_fuel:.1f} kg\nAvg Efficiency: {efficiency:.1f} kg/flight"
                        self.ax1.text(0.98, 0.97, stats_text, 
                                     transform=self.ax1.transAxes,
                                     fontsize=8, verticalalignment='top', 
                                     horizontalalignment='right',
                                     bbox=dict(boxstyle='round', facecolor='black', alpha=0.7),
                                     color=COLORS['cyan'])
                    
                    # 2. Fuel Level Line Chart
                    plot_line_premium(self.ax2, ids, fuels, 
                                    color=COLORS['lime'], 
                                    marker='o', glow=True)
                    style_axis(self.ax2, title="Fuel Levels (%)", 
                             xlabel="Flight ID", ylabel="Fuel (%)", grid=True)
                    
                    # Add warning threshold line
                    self.ax2.axhline(y=20, color=COLORS['error'], 
                                    linestyle='--', linewidth=1.5, alpha=0.6, label='Critical')
                    self.ax2.legend(loc='best', framealpha=0.9)
                    
                    # 3. Weather Severity Line Chart
                    plot_line_premium(self.ax3, ids, we, 
                                    color=COLORS['purple'], 
                                    marker='s', glow=True)
                    style_axis(self.ax3, title="Weather Severity", 
                             xlabel="Flight ID", ylabel="Severity", grid=True)
                    
                    # 4. Runway Usage Bar Chart with gradient colors
                    runway_names = list(cnt.keys())
                    runway_counts = list(cnt.values())
                    colors_bar = [COLORS['orange'] if 'None' in str(k) else COLORS['blue'] 
                                 for k in runway_names]
                    
                    plot_bar_premium(self.ax4, runway_names, runway_counts, 
                                   color=COLORS['orange'], alpha=0.9)
                    style_axis(self.ax4, title="Runway Assignment", 
                             xlabel="Runway/Gate", ylabel="Count", grid=True)
                    
                    # Rotate x labels for better readability
                    self.ax4.tick_params(axis='x', rotation=45)
                    
                else:
                    # Show styled empty state
                    for ax, title in zip([self.ax1, self.ax2, self.ax3, self.ax4],
                                        ["Priority Scores", "Fuel Levels", 
                                         "Weather Severity", "Runway Usage"]):
                        create_empty_plot(ax, "No active flights")
                        style_axis(ax, title=title, grid=False)
                
                # --- NEW: CO2 batch statistics display (below charts) ---
                if EXTENDED_SYSTEMS_AVAILABLE and self.sim.fuel_tracker:
                    try:
                        total_co2_all = 0
                        total_fuel_all = 0
                        type_usage = {}
                        
                        for f in flights:
                            emissions = self.sim.fuel_tracker.get_emissions(f.id)
                            total_co2_all += emissions.get('co2_kg', 0)
                            total_fuel_all += emissions.get('fuel_kg', 0)
                            
                            # Track by aircraft type
                            if f.type not in type_usage:
                                type_usage[f.type] = {'fuel': 0, 'co2': 0, 'count': 0}
                            type_usage[f.type]['fuel'] += emissions.get('fuel_kg', 0)
                            type_usage[f.type]['co2'] += emissions.get('co2_kg', 0)
                            type_usage[f.type]['count'] += 1
                        
                        # Efficiency score (lower is better)
                        efficiency_score = (total_fuel_all / len(flights)) if flights else 0
                        
                        # Add text annotation at bottom of figure
                        stats_summary = f"🌍 EMISSIONS SUMMARY\n"
                        stats_summary += f"Total CO₂: {total_co2_all:.1f} kg | "
                        stats_summary += f"Total Fuel: {total_fuel_all:.1f} kg | "
                        stats_summary += f"Efficiency: {efficiency_score:.1f} kg/flight\n"
                        
                        # Per-type breakdown
                        if type_usage:
                            stats_summary += "Per Type: "
                            for atype, data in sorted(type_usage.items()):
                                avg_fuel = data['fuel'] / data['count'] if data['count'] > 0 else 0
                                stats_summary += f"{atype}={avg_fuel:.0f}kg/flight  "
                        
                        self.fig.text(0.5, 0.02, stats_summary,
                                    ha='center', fontsize=9, weight='bold',
                                    color=COLORS['lime'],
                                    bbox=dict(boxstyle='round', facecolor=COLORS['bg_primary'], 
                                            edgecolor=COLORS['cyan'], linewidth=2, alpha=0.9))
                    except Exception:
                        pass
                
                # Final adjustments
                self.fig.tight_layout(pad=2.0)
                self.fig.subplots_adjust(bottom=0.12)  # Make room for stats
                self.canvas_fig.draw()
            except Exception as e:
                # do not crash UI
                print("Dashboard update error:", e)
        # schedule next update
        self.root.after(800, self.ui_update)

    # Radar click → find nearest blip and highlight
    def radar_update(self):
        c = self.radar_canvas; c.delete("all")
        w = int(c['width']); h = int(c['height']); cx,cy = w//2, h//2
        
        # Draw radar circles with glow effect
        for r in (60,120,180,240,300): 
            # Outer glow
            c.create_oval(cx-r-1, cy-r-1, cx+r+1, cy+r+1, outline="#1a5f3f", width=2)
            # Main circle
            c.create_oval(cx-r, cy-r, cx+r, cy+r, outline="#32ff4f", width=1)
        
        # Rotating sweep line with glow
        if not hasattr(self.sim, "radar_angle"): self.sim.radar_angle = 0.0
        self.sim.radar_angle = (self.sim.radar_angle + 4) % 360
        ang = math.radians(self.sim.radar_angle)
        ex = cx + 300*math.cos(ang); ey = cy + 300*math.sin(ang)
        
        # Draw sweep with gradient effect (multiple lines with decreasing opacity)
        for i in range(5):
            offset_ang = ang - math.radians(i * 8)
            offset_x = cx + 300*math.cos(offset_ang)
            offset_y = cy + 300*math.sin(offset_ang)
            opacity_color = f"#{int(50-i*8):02x}{int(255-i*30):02x}{int(79-i*10):02x}"
            c.create_line(cx, cy, offset_x, offset_y, fill=opacity_color, width=2)
        
        # Center dot
        c.create_oval(cx-3, cy-3, cx+3, cy+3, fill="#32ff4f", outline="")
        
        map_cx, map_cy = SIM_W/2, SIM_H/2; scale = 0.35
        self._radar_blips = []  # store (mx,my,flight_id)
        
        # Track states and emergencies
        emergency_count = 0
        state_counts = {}
        
        for f in self.sim.flights:
            mx = (f.pos[0] - map_cx)*scale + cx; my = (f.pos[1] - map_cy)*scale + cy
            color = "#ff4040" if f.emergency else "#00ffff"
            
            # Draw glow effect for aircraft
            for glow_r in range(8, 4, -1):
                glow_opacity = int(40 - (8-glow_r)*8)
                if f.emergency:
                    glow_color = f"#ff{glow_opacity:02x}{glow_opacity:02x}"
                else:
                    glow_color = f"#{glow_opacity:02x}ff{glow_opacity:02x}"
                c.create_oval(mx-glow_r, my-glow_r, mx+glow_r, my+glow_r, 
                            fill=glow_color, outline="")
            
            # Main aircraft dot
            c.create_oval(mx-5, my-5, mx+5, my+5, fill=color, outline="white", width=1)
            c.create_text(mx+8, my-6, text=f.id, fill="white", font=("Arial", 8, "bold"))
            self._radar_blips.append((mx, my, f.id))
            
            # Count statistics
            if f.emergency:
                emergency_count += 1
            state_counts[f.state] = state_counts.get(f.state, 0) + 1
        
        # Update info panel
        self.radar_aircraft_count.config(text=f"Aircraft: {len(self.sim.flights)}")
        self.radar_emergency_count.config(text=f"Emergencies: {emergency_count}")
        
        # Update states breakdown
        self.radar_states_text.delete(1.0, tk.END)
        for state, count in sorted(state_counts.items()):
            self.radar_states_text.insert(tk.END, f"{state}: {count}\n")
        
        # Update runway status
        self.radar_runway_text.delete(1.0, tk.END)
        current_time = time.time()
        for rwy_id in ["09", "27", "09R", "27L"]:
            busy_until = self.sim.runway_busy_until.get(rwy_id, 0.0)
            if current_time >= busy_until:
                status = "🟢 Free"
            else:
                remaining = int(busy_until - current_time)
                status = f"🔴 Busy ({remaining}s)"
            self.radar_runway_text.insert(tk.END, f"RWY {rwy_id}: {status}\n")
        
        self.root.after(80, self.radar_update)

    def on_radar_click(self, event):
        if not hasattr(self, "_radar_blips"): return
        x,y = event.x, event.y
        # find nearest blip within threshold
        closest=None; dmin=9999
        for bx,by,fid in self._radar_blips:
            d = math.hypot(bx-x, by-y)
            if d < dmin:
                dmin=d; closest=(fid, bx, by)
        if closest and dmin < 28:
            fid = closest[0]
            self.sim.highlight_flight(fid, seconds=6.0)
            
            # Update dropdown selector to this flight
            for f in self.sim.flights:
                if f.id == fid:
                    # Build the dropdown line format
                    tag = " 🚨" if f.emergency else ""
                    ass = f.assigned[0] if f.assigned else "None"
                    line = f"{f.id} | {f.type} | pr:{f.priority:.2f} | {f.state} | {ass}{tag}"
                    self.flight_selector_var.set(line)
                    break
            
            self.append_log(f"Radar clicked: {fid} (highlighted)")

# run app
def main():
    root = tk.Tk()
    app = MainApp(root)
    root.protocol("WM_DELETE_WINDOW", lambda: (app.sim.stop(), root.destroy()))
    root.mainloop()

if __name__ == "__main__":
    main()

# ---------------------------
# END PART 3/3
# ---------------------------
