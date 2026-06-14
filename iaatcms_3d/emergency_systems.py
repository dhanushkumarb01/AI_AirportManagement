"""
Emergency Vehicle Dispatch System for IAATCMS
Adds fire trucks, ambulances, and security vehicles with smart dispatch
"""

import math
import time
import random
from collections import deque

# Emergency vehicle types
EMERGENCY_VEHICLE_TYPES = {
    'fire_truck': {
        'color': (220, 20, 60),  # Crimson red
        'size': (14, 9),
        'speed': 65,  # pixels/second
        'icon': '🚒',
        'capacity': 1
    },
    'ambulance': {
        'color': (255, 255, 255),  # White with red cross
        'size': (12, 8),
        'speed': 70,
        'icon': '🚑',
        'capacity': 1
    },
    'security': {
        'color': (70, 130, 180),  # Steel blue
        'size': (11, 7),
        'speed': 75,
        'icon': '🚓',
        'capacity': 1
    }
}

# Emergency dispatch bases (positions near airport perimeter)
EMERGENCY_BASES = {
    'FIRE_STATION': (150, 650),
    'MEDICAL_CENTER': (200, 680),
    'SECURITY_HQ': (250, 670)
}

class EmergencyVehicle:
    """Smart emergency response vehicle with A* pathfinding"""
    
    def __init__(self, vehicle_id, vehicle_type, base_pos, service_roads):
        self.id = vehicle_id
        self.type = vehicle_type
        self.config = EMERGENCY_VEHICLE_TYPES[vehicle_type]
        self.base_pos = base_pos
        self.pos = list(base_pos)  # Current position
        self.service_roads = service_roads  # Graph for pathfinding
        
        # State management
        self.state = 'idle'  # idle, dispatched, on_scene, returning
        self.target_pos = None
        self.path = []
        self.path_index = 0
        self.mission = None  # Current emergency mission
        self.arrival_time = None
        self.lights_on = False  # Emergency lights
        self.siren_on = False
        
        # Performance tracking
        self.dispatch_time = None
        self.response_time = None
        self.missions_completed = 0
        
    def dispatch(self, emergency_location, emergency_type, mission_id):
        """Dispatch vehicle to emergency location"""
        if self.state != 'idle':
            return False
        
        self.state = 'dispatched'
        self.target_pos = emergency_location
        self.mission = {
            'id': mission_id,
            'type': emergency_type,
            'location': emergency_location,
            'start_time': time.time()
        }
        self.dispatch_time = time.time()
        self.lights_on = True
        self.siren_on = True
        
        # Calculate path using A*
        self._calculate_path(emergency_location)
        return True
    
    def _calculate_path(self, target):
        """A* pathfinding on service road network"""
        # Find nearest service road nodes
        start_node = self._find_nearest_node(self.pos)
        goal_node = self._find_nearest_node(target)
        
        if not start_node or not goal_node:
            # Direct path if no road network
            self.path = [target]
            return
        
        # A* implementation
        from heapq import heappush, heappop
        
        open_set = [(0, start_node)]
        came_from = {}
        g_score = {start_node: 0}
        f_score = {start_node: self._heuristic(start_node, goal_node)}
        
        while open_set:
            current_f, current = heappop(open_set)
            
            if current == goal_node:
                # Reconstruct path
                path = [goal_node]
                while current in came_from:
                    current = came_from[current]
                    path.append(current)
                path.reverse()
                self.path = [self.service_roads[n] for n in path]
                self.path.append(target)  # Add final destination
                self.path_index = 0
                return
            
            # Check neighbors
            for neighbor in self.service_roads.get(current + '_ADJ', []):
                tentative_g = g_score[current] + self._distance(
                    self.service_roads[current], 
                    self.service_roads.get(neighbor, target)
                )
                
                if neighbor not in g_score or tentative_g < g_score[neighbor]:
                    came_from[neighbor] = current
                    g_score[neighbor] = tentative_g
                    f_score[neighbor] = tentative_g + self._heuristic(neighbor, goal_node)
                    heappush(open_set, (f_score[neighbor], neighbor))
        
        # No path found - direct route
        self.path = [target]
        self.path_index = 0
    
    def _find_nearest_node(self, pos):
        """Find closest service road node to position"""
        if not self.service_roads:
            return None
        
        nodes = [k for k in self.service_roads.keys() if not k.endswith('_ADJ')]
        if not nodes:
            return None
        
        return min(nodes, key=lambda n: self._distance(pos, self.service_roads[n]))
    
    def _heuristic(self, node_a, node_b):
        """Heuristic for A* (Euclidean distance)"""
        pos_a = self.service_roads.get(node_a, (0, 0))
        pos_b = self.service_roads.get(node_b, (0, 0))
        return self._distance(pos_a, pos_b)
    
    def _distance(self, pos1, pos2):
        """Calculate distance between two positions"""
        return math.hypot(pos1[0] - pos2[0], pos1[1] - pos2[1])
    
    def update(self, dt, aircraft_positions):
        """Update vehicle state and movement"""
        if self.state == 'idle':
            return
        
        if self.state == 'dispatched':
            if not self.path:
                return
            
            # Get current waypoint
            if self.path_index >= len(self.path):
                # Reached emergency location
                self.state = 'on_scene'
                self.arrival_time = time.time()
                self.response_time = self.arrival_time - self.dispatch_time
                self.siren_on = False
                return
            
            waypoint = self.path[self.path_index]
            dx = waypoint[0] - self.pos[0]
            dy = waypoint[1] - self.pos[1]
            dist = math.hypot(dx, dy)
            
            if dist < 5:
                # Reached waypoint
                self.path_index += 1
                return
            
            # Check for aircraft proximity - slow down near active runways
            min_aircraft_dist = float('inf')
            for ac_pos in aircraft_positions:
                ac_dist = self._distance(self.pos, ac_pos)
                min_aircraft_dist = min(min_aircraft_dist, ac_dist)
            
            # Adjust speed based on proximity to aircraft
            speed_factor = 1.0
            if min_aircraft_dist < 100:
                speed_factor = 0.3  # Slow down significantly
            elif min_aircraft_dist < 200:
                speed_factor = 0.6  # Moderate speed
            
            # Move toward waypoint
            speed = self.config['speed'] * speed_factor
            vx = (dx / dist) * speed * dt
            vy = (dy / dist) * speed * dt
            self.pos[0] += vx
            self.pos[1] += vy
        
        elif self.state == 'on_scene':
            # Stay on scene for mission duration
            if self.arrival_time and time.time() - self.arrival_time > 10.0:
                # Mission complete - return to base
                self.state = 'returning'
                self.target_pos = self.base_pos
                self._calculate_path(self.base_pos)
                self.lights_on = False
                self.missions_completed += 1
        
        elif self.state == 'returning':
            if not self.path:
                return
            
            if self.path_index >= len(self.path):
                # Back at base
                self.state = 'idle'
                self.pos = list(self.base_pos)
                self.mission = None
                return
            
            waypoint = self.path[self.path_index]
            dx = waypoint[0] - self.pos[0]
            dy = waypoint[1] - self.pos[1]
            dist = math.hypot(dx, dy)
            
            if dist < 5:
                self.path_index += 1
                return
            
            # Return at normal speed
            speed = self.config['speed'] * 0.8
            vx = (dx / dist) * speed * dt
            vy = (dy / dist) * speed * dt
            self.pos[0] += vx
            self.pos[1] += vy


class EmergencyController:
    """Central emergency dispatch and coordination system"""
    
    def __init__(self, service_roads=None):
        self.service_roads = service_roads or {}
        self.vehicles = []
        self.active_emergencies = {}
        self.emergency_log = deque(maxlen=100)
        self.mission_counter = 0
        
        # Initialize emergency fleet
        self._create_emergency_fleet()
    
    def _create_emergency_fleet(self):
        """Create emergency response vehicles"""
        # 2 Fire trucks
        self.vehicles.append(EmergencyVehicle('FIRE_1', 'fire_truck', 
                                              EMERGENCY_BASES['FIRE_STATION'], 
                                              self.service_roads))
        self.vehicles.append(EmergencyVehicle('FIRE_2', 'fire_truck', 
                                              EMERGENCY_BASES['FIRE_STATION'], 
                                              self.service_roads))
        
        # 1 Ambulance
        self.vehicles.append(EmergencyVehicle('MEDIC_1', 'ambulance', 
                                              EMERGENCY_BASES['MEDICAL_CENTER'], 
                                              self.service_roads))
        
        # 1 Security vehicle
        self.vehicles.append(EmergencyVehicle('SEC_1', 'security', 
                                              EMERGENCY_BASES['SECURITY_HQ'], 
                                              self.service_roads))
    
    def declare_emergency(self, emergency_type, location, aircraft_id=None):
        """Declare emergency and dispatch appropriate vehicles"""
        self.mission_counter += 1
        mission_id = f"EM{self.mission_counter:03d}"
        
        # Determine which vehicles to dispatch
        vehicle_types_needed = self._get_required_vehicles(emergency_type)
        
        dispatched = []
        for vtype in vehicle_types_needed:
            vehicle = self._find_available_vehicle(vtype)
            if vehicle and vehicle.dispatch(location, emergency_type, mission_id):
                dispatched.append(vehicle.id)
        
        # Log emergency
        emergency = {
            'mission_id': mission_id,
            'type': emergency_type,
            'location': location,
            'aircraft_id': aircraft_id,
            'time': time.time(),
            'vehicles': dispatched,
            'status': 'active'
        }
        
        self.active_emergencies[mission_id] = emergency
        self.emergency_log.append(f"[EMERGENCY] {mission_id}: {emergency_type} at {location} - Dispatched: {', '.join(dispatched)}")
        
        return mission_id
    
    def _get_required_vehicles(self, emergency_type):
        """Determine which vehicle types are needed"""
        dispatch_map = {
            'emergency_declared': ['fire_truck', 'ambulance', 'security'],
            'hard_landing': ['fire_truck', 'ambulance'],
            'runway_excursion': ['fire_truck', 'security'],
            'storm_turbulence': ['ambulance'],
            'oil_spill': ['fire_truck', 'security'],
            'medical_emergency': ['ambulance'],
            'security_threat': ['security'],
            'aircraft_fire': ['fire_truck', 'ambulance']
        }
        return dispatch_map.get(emergency_type, ['fire_truck'])
    
    def _find_available_vehicle(self, vehicle_type):
        """Find idle vehicle of specified type"""
        for vehicle in self.vehicles:
            if vehicle.type == vehicle_type and vehicle.state == 'idle':
                return vehicle
        return None
    
    def update(self, dt, aircraft_positions):
        """Update all emergency vehicles"""
        for vehicle in self.vehicles:
            vehicle.update(dt, aircraft_positions)
        
        # Check for completed missions
        for mission_id in list(self.active_emergencies.keys()):
            emergency = self.active_emergencies[mission_id]
            if emergency['status'] == 'active':
                # Check if all vehicles returned
                all_idle = all(
                    v.state == 'idle' for v in self.vehicles 
                    if v.id in emergency['vehicles']
                )
                if all_idle:
                    emergency['status'] = 'resolved'
                    self.emergency_log.append(f"[RESOLVED] {mission_id}: All units returned to base")
    
    def get_active_count(self):
        """Get number of active emergency missions"""
        return sum(1 for e in self.active_emergencies.values() if e['status'] == 'active')
    
    def get_statistics(self):
        """Get emergency response statistics"""
        total_missions = len(self.active_emergencies)
        resolved = sum(1 for e in self.active_emergencies.values() if e['status'] == 'resolved')
        
        avg_response_time = 0
        if self.vehicles:
            response_times = [v.response_time for v in self.vehicles if v.response_time]
            avg_response_time = sum(response_times) / len(response_times) if response_times else 0
        
        return {
            'total_missions': total_missions,
            'active': total_missions - resolved,
            'resolved': resolved,
            'avg_response_time': avg_response_time,
            'total_vehicles': len(self.vehicles),
            'idle_vehicles': sum(1 for v in self.vehicles if v.state == 'idle')
        }
