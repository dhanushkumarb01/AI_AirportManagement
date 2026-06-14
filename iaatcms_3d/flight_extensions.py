"""
IAATCMS Flight Extensions - Ground Operations & Advanced Flight Motion
=======================================================================
Additive extensions for ground vehicles, pushback, takeoff, and smooth approach/departure.
Integrates seamlessly with existing state machine, A*, CSP, GA, and rendering.

New Features:
- GroundVehicle system with A* pathfinding on service roads
- Gate pushback controller for departing aircraft
- Smooth descending approach animation
- Full takeoff sequence (accelerate, rotate, climb)
- Complete departure cycle (gate → pushback → taxi → takeoff → climb → exit)
"""

import math
import random
import time
import heapq
from collections import deque

# ============================================================================
# SERVICE ROAD NETWORK FOR GROUND VEHICLES
# ============================================================================

# Service road nodes (separate from taxi network)
SERVICE_ROAD_NODES = {
    # Perimeter road loop
    'SRV_NORTH_1': (100, 100),
    'SRV_NORTH_2': (300, 100),
    'SRV_NORTH_3': (500, 100),
    'SRV_NORTH_4': (700, 100),
    'SRV_NORTH_5': (900, 100),
    'SRV_NORTH_6': (1000, 100),
    
    'SRV_EAST_1': (1000, 200),
    'SRV_EAST_2': (1000, 350),
    'SRV_EAST_3': (1000, 500),
    'SRV_EAST_4': (1000, 600),
    
    'SRV_SOUTH_1': (900, 600),
    'SRV_SOUTH_2': (700, 600),
    'SRV_SOUTH_3': (500, 600),
    'SRV_SOUTH_4': (300, 600),
    'SRV_SOUTH_5': (100, 600),
    
    'SRV_WEST_1': (100, 500),
    'SRV_WEST_2': (100, 350),
    'SRV_WEST_3': (100, 200),
    
    # Access roads to facilities
    'SRV_APRON_ACCESS_1': (200, 400),
    'SRV_APRON_ACCESS_2': (800, 400),
    'SRV_FUEL': (100, 480),
    'SRV_FIRE': (80, 350),
    'SRV_HANGAR': (920, 450),
}

SERVICE_ROAD_ADJ = {
    'SRV_NORTH_1': ['SRV_NORTH_2', 'SRV_WEST_3'],
    'SRV_NORTH_2': ['SRV_NORTH_1', 'SRV_NORTH_3'],
    'SRV_NORTH_3': ['SRV_NORTH_2', 'SRV_NORTH_4'],
    'SRV_NORTH_4': ['SRV_NORTH_3', 'SRV_NORTH_5'],
    'SRV_NORTH_5': ['SRV_NORTH_4', 'SRV_NORTH_6'],
    'SRV_NORTH_6': ['SRV_NORTH_5', 'SRV_EAST_1'],
    
    'SRV_EAST_1': ['SRV_NORTH_6', 'SRV_EAST_2'],
    'SRV_EAST_2': ['SRV_EAST_1', 'SRV_EAST_3', 'SRV_APRON_ACCESS_2'],
    'SRV_EAST_3': ['SRV_EAST_2', 'SRV_EAST_4', 'SRV_HANGAR'],
    'SRV_EAST_4': ['SRV_EAST_3', 'SRV_SOUTH_1'],
    
    'SRV_SOUTH_1': ['SRV_EAST_4', 'SRV_SOUTH_2'],
    'SRV_SOUTH_2': ['SRV_SOUTH_1', 'SRV_SOUTH_3'],
    'SRV_SOUTH_3': ['SRV_SOUTH_2', 'SRV_SOUTH_4'],
    'SRV_SOUTH_4': ['SRV_SOUTH_3', 'SRV_SOUTH_5'],
    'SRV_SOUTH_5': ['SRV_SOUTH_4', 'SRV_WEST_1'],
    
    'SRV_WEST_1': ['SRV_SOUTH_5', 'SRV_WEST_2', 'SRV_FUEL'],
    'SRV_WEST_2': ['SRV_WEST_1', 'SRV_WEST_3', 'SRV_FIRE'],
    'SRV_WEST_3': ['SRV_WEST_2', 'SRV_NORTH_1'],
    
    'SRV_APRON_ACCESS_1': ['SRV_WEST_1'],
    'SRV_APRON_ACCESS_2': ['SRV_EAST_2'],
    'SRV_FUEL': ['SRV_WEST_1'],
    'SRV_FIRE': ['SRV_WEST_2'],
    'SRV_HANGAR': ['SRV_EAST_3'],
}

# ============================================================================
# GROUND VEHICLE CLASS
# ============================================================================

class GroundVehicle:
    """
    Ground service vehicle that follows A* paths on service roads.
    Types: fuel truck, service bus, fire truck, maintenance vehicle.
    """
    counter = 1
    
    def __init__(self, vehicle_type="service_bus", route_loop=None):
        self.id = f"VEH{GroundVehicle.counter}"
        GroundVehicle.counter += 1
        self.type = vehicle_type
        self.pos = (100, 100)
        self.route_loop = route_loop or self._default_route()
        self.route_index = 0
        self.speed = 30  # pixels per second
        self.color = self._get_color()
        self.size = (16, 10) if vehicle_type == "service_bus" else (12, 8)
        self.heading = 0.0
        self.paused = False  # Stop near active taxiways
        self.pause_timer = 0.0
        
    def _default_route(self):
        """Default perimeter patrol route"""
        return [
            'SRV_NORTH_1', 'SRV_NORTH_2', 'SRV_NORTH_3', 'SRV_NORTH_4',
            'SRV_NORTH_5', 'SRV_NORTH_6', 'SRV_EAST_1', 'SRV_EAST_2',
            'SRV_EAST_3', 'SRV_EAST_4', 'SRV_SOUTH_1', 'SRV_SOUTH_2',
            'SRV_SOUTH_3', 'SRV_SOUTH_4', 'SRV_SOUTH_5', 'SRV_WEST_1',
            'SRV_WEST_2', 'SRV_WEST_3'
        ]
    
    def _get_color(self):
        colors = {
            'service_bus': (255, 200, 50),     # Yellow
            'fuel_truck': (255, 100, 100),     # Red
            'fire_truck': (200, 50, 50),       # Dark red
            'maintenance': (100, 150, 255),    # Blue
        }
        return colors.get(self.type, (180, 180, 180))
    
    def check_aircraft_proximity(self, flights):
        """Check if aircraft is nearby on taxiway - if so, pause"""
        for flight in flights:
            if flight.state in ["taxiing", "rollout"]:
                dist = math.hypot(flight.pos[0] - self.pos[0], flight.pos[1] - self.pos[1])
                if dist < 80:  # Safety distance
                    return True
        return False
    
    def update(self, dt, flights):
        """Update vehicle position along route"""
        # Check if should pause for aircraft
        if self.check_aircraft_proximity(flights):
            self.paused = True
            self.pause_timer = time.time()
            return
        
        # Resume after 1 second
        if self.paused and time.time() - self.pause_timer > 1.0:
            self.paused = False
        
        if self.paused:
            return
        
        # Move to next waypoint
        if self.route_index < len(self.route_loop):
            target_node = self.route_loop[self.route_index]
            target_pos = SERVICE_ROAD_NODES.get(target_node)
            
            if target_pos:
                dx = target_pos[0] - self.pos[0]
                dy = target_pos[1] - self.pos[1]
                dist = math.hypot(dx, dy)
                
                if dist < 5:  # Reached waypoint
                    self.route_index = (self.route_index + 1) % len(self.route_loop)
                else:
                    # Move toward waypoint
                    self.heading = math.degrees(math.atan2(dx, -dy))
                    vx = (dx / dist) * self.speed * dt
                    vy = (dy / dist) * self.speed * dt
                    self.pos = (self.pos[0] + vx, self.pos[1] + vy)
    
    def draw(self, screen):
        """Draw realistic ground vehicle with detailed shape and features"""
        import pygame
        x, y = int(self.pos[0]), int(self.pos[1])
        angle_rad = math.radians(self.heading)
        cos_a = math.cos(angle_rad)
        sin_a = math.sin(angle_rad)
        
        def rotate_point(px, py):
            """Helper to rotate and translate a point"""
            rx = px * cos_a - py * sin_a + x
            ry = px * sin_a + py * cos_a + y
            return (int(rx), int(ry))
        
        if self.type == "service_bus":
            # Service bus - large passenger transport
            # Main body (elongated)
            body = [
                (-10, -6), (-9, -7), (9, -7), (10, -6),  # top
                (10, 6), (9, 7), (-9, 7), (-10, 6)       # bottom
            ]
            body_rot = [rotate_point(px, py) for px, py in body]
            pygame.draw.polygon(screen, self.color, body_rot)
            pygame.draw.polygon(screen, (0, 0, 0), body_rot, 2)
            
            # Windshield (front)
            windshield = [(-10, -5), (-8, -6), (-8, -4), (-10, -3)]
            wind_rot = [rotate_point(px, py) for px, py in windshield]
            pygame.draw.polygon(screen, (150, 200, 230), wind_rot)
            pygame.draw.polygon(screen, (0, 0, 0), wind_rot, 1)
            
            # Side windows (multiple)
            for wx in [-6, -2, 2, 6]:
                window = [(wx-1.5, -5.5), (wx+1.5, -5.5), (wx+1.5, -3.5), (wx-1.5, -3.5)]
                win_rot = [rotate_point(px, py) for px, py in window]
                pygame.draw.polygon(screen, (120, 160, 200), win_rot)
                pygame.draw.lines(screen, (80, 120, 150), False, win_rot, 1)
            
            # Door outline
            door = [(8, -2), (10, -2), (10, 4), (8, 4)]
            door_rot = [rotate_point(px, py) for px, py in door]
            pygame.draw.lines(screen, (100, 100, 100), True, door_rot, 2)
            
            # Wheels
            for wheel_x in [-7, 5]:
                wheel_pos = rotate_point(wheel_x, 7)
                pygame.draw.circle(screen, (40, 40, 40), wheel_pos, 3)
                pygame.draw.circle(screen, (80, 80, 80), wheel_pos, 2)
            
            # Headlights
            for light_x in [-9, -7]:
                light_pos = rotate_point(light_x, -7)
                pygame.draw.circle(screen, (255, 255, 200), light_pos, 2)
                
        elif self.type == "fuel_truck":
            # Fuel truck with detailed tanker
            # Cab (driver section)
            cab = [(-10, -5), (-6, -5), (-6, 5), (-8, 6), (-10, 6), (-11, 5), (-11, -4)]
            cab_rot = [rotate_point(px, py) for px, py in cab]
            pygame.draw.polygon(screen, (220, 80, 80), cab_rot)
            pygame.draw.polygon(screen, (0, 0, 0), cab_rot, 2)
            
            # Cab windshield
            windshield = [(-10, -4), (-8, -5), (-6, -4), (-6, -2), (-10, -2)]
            wind_rot = [rotate_point(px, py) for px, py in windshield]
            pygame.draw.polygon(screen, (150, 200, 230), wind_rot)
            
            # Tanker body (cylindrical)
            tanker = [
                (-5, -6), (8, -6), (10, -5), (10, 5), (8, 6), (-5, 6), (-5, -6)
            ]
            tank_rot = [rotate_point(px, py) for px, py in tanker]
            pygame.draw.polygon(screen, self.color, tank_rot)
            pygame.draw.polygon(screen, (0, 0, 0), tank_rot, 2)
            
            # Tanker bands (structural ribs)
            for band_x in [-3, 0, 3, 6]:
                band_top = rotate_point(band_x, -6)
                band_bot = rotate_point(band_x, 6)
                pygame.draw.line(screen, (180, 60, 60), band_top, band_bot, 2)
            
            # Hazard stripes
            for stripe_x in [9, 7, 5]:
                stripe = [(stripe_x, -5), (stripe_x+1, -5), (stripe_x, 5), (stripe_x-1, 5)]
                stripe_rot = [rotate_point(px, py) for px, py in stripe]
                pygame.draw.polygon(screen, (255, 220, 0), stripe_rot)
            
            # Wheels
            for wheel_x in [-9, -2, 6]:
                wheel_pos = rotate_point(wheel_x, 7)
                pygame.draw.circle(screen, (40, 40, 40), wheel_pos, 3)
                pygame.draw.circle(screen, (80, 80, 80), wheel_pos, 2)
            
            # Warning beacon
            beacon_pos = rotate_point(0, -7)
            pygame.draw.circle(screen, (255, 150, 0), beacon_pos, 2)
                
        elif self.type == "fire_truck":
            # Fire truck with equipment
            # Main body (boxy fire truck shape)
            body = [
                (-11, -6), (-10, -7), (10, -7), (11, -6),
                (11, 6), (10, 7), (-10, 7), (-11, 6)
            ]
            body_rot = [rotate_point(px, py) for px, py in body]
            pygame.draw.polygon(screen, self.color, body_rot)
            pygame.draw.polygon(screen, (0, 0, 0), body_rot, 2)
            
            # Cab section (lighter color)
            cab = [(-11, -5), (-6, -5), (-6, 5), (-8, 6), (-11, 6)]
            cab_rot = [rotate_point(px, py) for px, py in cab]
            pygame.draw.polygon(screen, (180, 60, 60), cab_rot)
            pygame.draw.polygon(screen, (0, 0, 0), cab_rot, 2)
            
            # Equipment compartments
            for comp_x in [-3, 2, 7]:
                comp = [(comp_x-1, -6), (comp_x+1, -6), (comp_x+1, 6), (comp_x-1, 6)]
                comp_rot = [rotate_point(px, py) for px, py in comp]
                pygame.draw.lines(screen, (150, 40, 40), True, comp_rot, 1)
            
            # Ladder on roof
            ladder = [(-8, -2), (8, -2)]
            ladder_rot = [rotate_point(px, py) for px, py in ladder]
            pygame.draw.line(screen, (200, 180, 150), ladder_rot[0], ladder_rot[1], 3)
            # Ladder rungs
            for rung_x in range(-6, 8, 3):
                rung_top = rotate_point(rung_x, -3)
                rung_bot = rotate_point(rung_x, -1)
                pygame.draw.line(screen, (180, 160, 130), rung_top, rung_bot, 1)
            
            # Emergency lights on roof
            for light_x, light_col in [(-8, (255, 0, 0)), (-5, (0, 0, 255)), 
                                       (5, (255, 0, 0)), (8, (0, 0, 255))]:
                light_pos = rotate_point(light_x, -7)
                pygame.draw.circle(screen, light_col, light_pos, 2)
                # Light glow
                pygame.draw.circle(screen, light_col, light_pos, 3, 1)
            
            # Wheels (larger - 6 wheels)
            for wheel_x in [-9, -4, 1, 6]:
                wheel_pos = rotate_point(wheel_x, 7)
                pygame.draw.circle(screen, (40, 40, 40), wheel_pos, 3)
                pygame.draw.circle(screen, (80, 80, 80), wheel_pos, 2)
            
            # Front grill
            grill = [(-11, 4), (-10, 4), (-10, 6), (-11, 6)]
            grill_rot = [rotate_point(px, py) for px, py in grill]
            pygame.draw.polygon(screen, (100, 100, 100), grill_rot)
                
        else:  # maintenance vehicle
            # Utility truck with toolbox
            # Body
            body = [
                (-9, -5), (-8, -6), (8, -6), (9, -5),
                (9, 5), (8, 6), (-8, 6), (-9, 5)
            ]
            body_rot = [rotate_point(px, py) for px, py in body]
            pygame.draw.polygon(screen, self.color, body_rot)
            pygame.draw.polygon(screen, (0, 0, 0), body_rot, 2)
            
            # Cab
            cab = [(-9, -4), (-5, -4), (-5, 4), (-7, 5), (-9, 5)]
            cab_rot = [rotate_point(px, py) for px, py in cab]
            pygame.draw.polygon(screen, (80, 120, 200), cab_rot)
            pygame.draw.polygon(screen, (0, 0, 0), cab_rot, 1)
            
            # Toolbox/cargo area
            cargo = [(-3, -5), (8, -5), (8, 5), (-3, 5)]
            cargo_rot = [rotate_point(px, py) for px, py in cargo]
            pygame.draw.polygon(screen, (120, 120, 120), cargo_rot)
            pygame.draw.polygon(screen, (0, 0, 0), cargo_rot, 2)
            
            # Toolbox drawers
            for drawer_x in [0, 4]:
                drawer = [(drawer_x, -4), (drawer_x+3, -4), (drawer_x+3, -1), (drawer_x, -1)]
                drawer_rot = [rotate_point(px, py) for px, py in drawer]
                pygame.draw.lines(screen, (80, 80, 80), True, drawer_rot, 1)
                # Handle
                handle_pos = rotate_point(drawer_x+1.5, -2.5)
                pygame.draw.circle(screen, (200, 180, 50), handle_pos, 1)
            
            # Warning beacon
            beacon_pos = rotate_point(2, -6)
            pygame.draw.circle(screen, (255, 180, 0), beacon_pos, 2)
            
            # Wheels
            for wheel_x in [-7, 3]:
                wheel_pos = rotate_point(wheel_x, 6)
                pygame.draw.circle(screen, (40, 40, 40), wheel_pos, 3)
                pygame.draw.circle(screen, (80, 80, 80), wheel_pos, 2)

# ============================================================================
# PUSHBACK CONTROLLER
# ============================================================================

class PushbackController:
    """
    Manages pushback sequence for departing aircraft.
    Phases: 1) Push backward, 2) Pivot to taxiway heading, 3) Release to taxi
    """
    
    def __init__(self, flight, gate_pos, taxiway_entry):
        self.flight = flight
        self.gate_pos = gate_pos
        self.taxiway_entry = taxiway_entry
        self.phase = "pushing"  # pushing, pivoting, complete
        self.start_pos = gate_pos
        self.start_time = time.time()
        self.pushback_distance = 60  # pixels to push back
        self.pushback_speed = 20  # pixels per second
        self.pivot_speed = 90  # degrees per second
        self.target_heading = self._calculate_target_heading()
        self.current_heading = 90  # Initially facing terminal (north)
        
    def _calculate_target_heading(self):
        """Calculate heading from pushback position to taxiway entry"""
        # Target position after pushback
        pushback_pos = (self.gate_pos[0], self.gate_pos[1] - self.pushback_distance)
        dx = self.taxiway_entry[0] - pushback_pos[0]
        dy = self.taxiway_entry[1] - pushback_pos[1]
        return math.degrees(math.atan2(dx, -dy))
    
    def update(self, dt):
        """Update pushback sequence"""
        if self.phase == "pushing":
            # Phase 1: Push backward from gate
            elapsed = time.time() - self.start_time
            distance_pushed = self.pushback_speed * elapsed
            
            if distance_pushed >= self.pushback_distance:
                # Pushback complete, start pivot
                self.phase = "pivoting"
                self.start_time = time.time()
                self.flight.pos = (self.gate_pos[0], self.gate_pos[1] - self.pushback_distance)
            else:
                # Still pushing
                self.flight.pos = (self.gate_pos[0], self.gate_pos[1] - distance_pushed)
        
        elif self.phase == "pivoting":
            # Phase 2: Rotate to taxiway heading
            angle_diff = self.target_heading - self.current_heading
            # Normalize to [-180, 180]
            while angle_diff > 180:
                angle_diff -= 360
            while angle_diff < -180:
                angle_diff += 360
            
            if abs(angle_diff) < 5:
                # Pivot complete
                self.phase = "complete"
                self.current_heading = self.target_heading
            else:
                # Continue pivoting
                rotation = self.pivot_speed * dt
                if angle_diff > 0:
                    self.current_heading += min(rotation, angle_diff)
                else:
                    self.current_heading -= min(rotation, abs(angle_diff))
    
    def is_complete(self):
        return self.phase == "complete"
    
    def get_heading(self):
        return self.current_heading

# ============================================================================
# FLIGHT MOTION CONTROLLER
# ============================================================================

class FlightMotionController:
    """
    Handles smooth approach descents, takeoff rotations, and climb sequences.
    """
    
    @staticmethod
    def create_smooth_approach(entry_pos, runway_threshold, altitude_start=4000):
        """
        Create smooth descending approach path with gradual altitude loss.
        Returns list of (x, y, altitude) tuples.
        """
        steps = 180
        path_3d = []
        
        # Calculate intermediate waypoint for smooth curve
        mid_x = (entry_pos[0] + runway_threshold[0]) / 2
        mid_y = (entry_pos[1] + runway_threshold[1]) / 2 - 150  # Offset for curve
        
        for i in range(steps + 1):
            t = i / steps
            # Quadratic bezier for smooth path
            x = (1-t)**2 * entry_pos[0] + 2*(1-t)*t * mid_x + t**2 * runway_threshold[0]
            y = (1-t)**2 * entry_pos[1] + 2*(1-t)*t * mid_y + t**2 * runway_threshold[1]
            
            # Smooth altitude descent (exponential for realistic glide slope)
            altitude = altitude_start * (1 - t)**2
            
            path_3d.append((x, y, altitude))
        
        return path_3d
    
    @staticmethod
    def create_takeoff_sequence(runway_start, runway_end, departure_exit):
        """
        Create takeoff sequence: accelerate, rotate, climb, exit.
        Returns dict with phases and waypoints.
        """
        sequence = {
            'ground_roll': [],      # Accelerating on runway
            'rotation': None,       # Point where aircraft rotates
            'climb_out': [],        # Climbing after liftoff
            'departure': departure_exit
        }
        
        # Ground roll: accelerate down runway (first 70% of runway)
        roll_distance = 0.7
        roll_steps = 60
        for i in range(roll_steps + 1):
            t = i / roll_steps * roll_distance
            x = runway_start[0] + (runway_end[0] - runway_start[0]) * t
            y = runway_start[1] + (runway_end[1] - runway_start[1]) * t
            sequence['ground_roll'].append((x, y, 0))
        
        # Rotation point (70% down runway)
        rotation_x = runway_start[0] + (runway_end[0] - runway_start[0]) * 0.7
        rotation_y = runway_start[1] + (runway_end[1] - runway_start[1]) * 0.7
        sequence['rotation'] = (rotation_x, rotation_y, 0)
        
        # Climb out: from rotation point to departure exit with altitude gain
        climb_steps = 100
        for i in range(climb_steps + 1):
            t = i / climb_steps
            x = rotation_x + (departure_exit[0] - rotation_x) * t
            y = rotation_y + (departure_exit[1] - rotation_y) * t
            # Climb to 4000 feet
            altitude = 4000 * t
            sequence['climb_out'].append((x, y, altitude))
        
        return sequence
    
    @staticmethod
    def calculate_rotation_pitch(speed_knots):
        """Calculate pitch angle for takeoff rotation based on speed"""
        # V_R (rotation speed) typically 140-160 knots
        if speed_knots < 120:
            return 0  # Not rotating yet
        elif speed_knots < 160:
            # Gradual pitch up
            return (speed_knots - 120) / 40 * 15  # 0-15 degrees
        else:
            return 15  # Climb pitch

# ============================================================================
# EXTENSION INTEGRATION HELPERS
# ============================================================================

def add_departure_states_to_flight(flight):
    """
    Add departure-related state attributes to existing Flight object.
    Call this when flight is ready to depart from gate.
    """
    flight.departure_mode = True
    flight.pushback_controller = None
    flight.takeoff_sequence = None
    flight.takeoff_phase = None  # ground_roll, rotating, climbing
    flight.takeoff_speed = 0  # knots
    flight.pitch_angle = 0  # degrees
    flight.departure_state = "ready_pushback"  # ready_pushback, pushing_back, taxi_to_runway, lineup, taking_off, climbing, departed

def create_smooth_approach_for_flight(flight, entry_pos, runway_threshold):
    """
    Replace flight's approach path with smooth 3D descent.
    """
    path_3d = FlightMotionController.create_smooth_approach(
        entry_pos, runway_threshold, altitude_start=flight.altitude
    )
    
    # Extract 2D positions for existing approach logic
    flight.approach_path = [(x, y) for x, y, alt in path_3d]
    flight.approach_path_3d = path_3d  # Store 3D for altitude tracking
    flight.approach_index = 0

def init_ground_vehicles(num_vehicles=2):
    """
    Initialize ground vehicle fleet.
    Returns list of GroundVehicle instances.
    """
    vehicles = []
    
    # Service bus on perimeter patrol
    bus = GroundVehicle(vehicle_type="service_bus")
    vehicles.append(bus)
    
    if num_vehicles >= 2:
        # Fuel truck on custom route
        fuel_route = [
            'SRV_FUEL', 'SRV_WEST_1', 'SRV_WEST_2', 'SRV_WEST_3',
            'SRV_NORTH_1', 'SRV_NORTH_2', 'SRV_NORTH_3',
            'SRV_NORTH_4', 'SRV_NORTH_5', 'SRV_NORTH_6',
            'SRV_EAST_1', 'SRV_EAST_2', 'SRV_APRON_ACCESS_2',
            'SRV_EAST_2', 'SRV_EAST_3', 'SRV_EAST_4',
            'SRV_SOUTH_1', 'SRV_SOUTH_2', 'SRV_SOUTH_3',
            'SRV_SOUTH_4', 'SRV_SOUTH_5', 'SRV_WEST_1'
        ]
        fuel_truck = GroundVehicle(vehicle_type="fuel_truck", route_loop=fuel_route)
        fuel_truck.pos = SERVICE_ROAD_NODES['SRV_FUEL']
        vehicles.append(fuel_truck)
    
    return vehicles

# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def draw_service_roads(screen):
    """Draw service road network for visual reference"""
    import pygame
    
    # Draw road segments
    for node_name, neighbors in SERVICE_ROAD_ADJ.items():
        start_pos = SERVICE_ROAD_NODES.get(node_name)
        if not start_pos:
            continue
        
        for neighbor in neighbors:
            end_pos = SERVICE_ROAD_NODES.get(neighbor)
            if end_pos:
                # Draw road as dashed line
                pygame.draw.line(screen, (100, 100, 100), start_pos, end_pos, 4)

def a_star_service_roads(start_node, goal_node):
    """
    A* pathfinding on service road network.
    Returns list of node names forming path from start to goal.
    """
    if start_node not in SERVICE_ROAD_NODES or goal_node not in SERVICE_ROAD_NODES:
        return []
    
    def heuristic(a, b):
        pos_a = SERVICE_ROAD_NODES[a]
        pos_b = SERVICE_ROAD_NODES[b]
        return math.hypot(pos_a[0] - pos_b[0], pos_a[1] - pos_b[1])
    
    open_set = [(0, start_node)]
    came_from = {}
    g_score = {start_node: 0}
    f_score = {start_node: heuristic(start_node, goal_node)}
    
    while open_set:
        current = heapq.heappop(open_set)[1]
        
        if current == goal_node:
            # Reconstruct path
            path = [current]
            while current in came_from:
                current = came_from[current]
                path.append(current)
            return path[::-1]
        
        for neighbor in SERVICE_ROAD_ADJ.get(current, []):
            tentative_g = g_score[current] + heuristic(current, neighbor)
            
            if neighbor not in g_score or tentative_g < g_score[neighbor]:
                came_from[neighbor] = current
                g_score[neighbor] = tentative_g
                f_score[neighbor] = tentative_g + heuristic(neighbor, goal_node)
                heapq.heappush(open_set, (f_score[neighbor], neighbor))
    
    return []  # No path found

# ============================================================================
# STATE MACHINE EXTENSIONS
# ============================================================================

def get_next_departure_state(current_state):
    """
    State machine for departure sequence.
    """
    transitions = {
        "ready_pushback": "pushing_back",
        "pushing_back": "taxi_to_runway",
        "taxi_to_runway": "lineup",
        "lineup": "taking_off",
        "taking_off": "climbing",
        "climbing": "departed"
    }
    return transitions.get(current_state, current_state)

def should_aircraft_depart_from_gate(flight, gate_dwell_time=12.0):
    """
    Determine if aircraft should begin departure sequence.
    """
    if flight.state == "at_gate" and flight.gate_timer:
        time_at_gate = time.time() - flight.gate_timer
        # 50% chance to depart after dwell time
        if time_at_gate > gate_dwell_time and random.random() < 0.5:
            return True
    return False
