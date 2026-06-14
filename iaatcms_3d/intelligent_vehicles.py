# intelligent_vehicles.py — Smart ground vehicle system with A* pathfinding
"""
Intelligent ground vehicles that perform real tasks:
- Fuel trucks: depot ↔ gates
- Baggage carts: gates ↔ baggage area
- Inspection vehicles: patrol taxiways
All use A* pathfinding and task-based behavior
"""

import pygame
import math
import random
import time
from collections import deque

# ============================================================================
# INTELLIGENT VEHICLE TASK SYSTEM
# ============================================================================

class VehicleTask:
    """Represents a task for a ground vehicle"""
    def __init__(self, task_type, start_node, end_node, wait_time=0):
        self.task_type = task_type  # 'fuel', 'baggage', 'patrol', 'inspection'
        self.start_node = start_node
        self.end_node = end_node
        self.wait_time = wait_time  # seconds to wait at destination
        self.status = "pending"  # pending, in_progress, waiting, complete

class IntelligentVehicle:
    """Smart ground vehicle with task-based behavior and A* pathfinding"""
    
    VEHICLE_TYPES = {
        'fuel_truck': {'color': (255, 200, 0), 'size': (12, 8), 'speed': 40},
        'baggage_cart': {'color': (100, 150, 255), 'size': (10, 6), 'speed': 50},
        'inspection_car': {'color': (255, 100, 100), 'size': (9, 6), 'speed': 55}
    }
    
    def __init__(self, vehicle_id, vehicle_type, service_nodes, service_adj):
        self.id = vehicle_id
        self.type = vehicle_type
        self.config = self.VEHICLE_TYPES[vehicle_type]
        self.service_nodes = service_nodes
        self.service_adj = service_adj
        
        # Position and movement
        self.pos = list(service_nodes[list(service_nodes.keys())[0]])  # Start at first node
        self.current_node = list(service_nodes.keys())[0]
        self.path = []
        self.path_index = 0.0
        self.heading = 0
        
        # Task management
        self.current_task = None
        self.task_queue = deque()
        self.task_start_time = 0
        self.wait_timer = 0
        
        # State
        self.state = "idle"  # idle, traveling, waiting, servicing
        
        # Initialize first task
        self._generate_next_task()
    
    def _generate_next_task(self):
        """Generate appropriate task based on vehicle type"""
        if self.type == 'fuel_truck':
            # Go to depot, then to random gate
            gates = [n for n in self.service_nodes.keys() if 'GATE' in n or 'FUEL' in n]
            if random.random() < 0.5 and 'FUEL_DEPOT' in self.service_nodes:
                end = random.choice([n for n in gates if 'GATE' in n])
                task = VehicleTask('fuel', 'FUEL_DEPOT', end, wait_time=8)
            else:
                task = VehicleTask('return', self.current_node, 'FUEL_DEPOT', wait_time=5)
            self.task_queue.append(task)
        
        elif self.type == 'baggage_cart':
            # Shuttle between baggage area and gates
            gates = [n for n in self.service_nodes.keys() if 'GATE' in n]
            if gates:
                if random.random() < 0.5:
                    end = random.choice(gates)
                    task = VehicleTask('baggage_delivery', 'BAGGAGE_AREA', end, wait_time=6)
                else:
                    task = VehicleTask('baggage_pickup', self.current_node, 'BAGGAGE_AREA', wait_time=4)
                self.task_queue.append(task)
        
        elif self.type == 'inspection_car':
            # Patrol taxiway nodes
            patrol_nodes = [n for n in self.service_nodes.keys() if 'TWY' in n or 'PATROL' in n]
            if patrol_nodes:
                end = random.choice(patrol_nodes)
                task = VehicleTask('patrol', self.current_node, end, wait_time=3)
                self.task_queue.append(task)
    
    def _find_path_astar(self, start, goal):
        """A* pathfinding for service road network"""
        if start == goal:
            return [start]
        
        if start not in self.service_adj or goal not in self.service_nodes:
            return []
        
        def heuristic(a, b):
            pos_a = self.service_nodes[a]
            pos_b = self.service_nodes[b]
            return math.hypot(pos_a[0] - pos_b[0], pos_a[1] - pos_b[1])
        
        open_set = [(0, start)]
        came_from = {}
        g_score = {node: float('inf') for node in self.service_nodes}
        g_score[start] = 0
        f_score = {node: float('inf') for node in self.service_nodes}
        f_score[start] = heuristic(start, goal)
        
        visited = set()
        
        while open_set:
            open_set.sort(key=lambda x: x[0])
            current_f, current = open_set.pop(0)
            
            if current == goal:
                # Reconstruct path
                path = [current]
                while current in came_from:
                    current = came_from[current]
                    path.append(current)
                return path[::-1]
            
            visited.add(current)
            
            for neighbor in self.service_adj.get(current, []):
                if neighbor in visited:
                    continue
                
                tentative_g = g_score[current] + heuristic(current, neighbor)
                
                if tentative_g < g_score[neighbor]:
                    came_from[neighbor] = current
                    g_score[neighbor] = tentative_g
                    f_score[neighbor] = tentative_g + heuristic(neighbor, goal)
                    
                    if neighbor not in [item[1] for item in open_set]:
                        open_set.append((f_score[neighbor], neighbor))
        
        return []  # No path found
    
    def update(self, dt, aircraft_positions=[]):
        """Update vehicle behavior"""
        # Get next task if idle
        if self.state == "idle":
            if not self.task_queue and not self.current_task:
                self._generate_next_task()
            
            if self.task_queue:
                self.current_task = self.task_queue.popleft()
                self.current_task.status = "in_progress"
                
                # Calculate path to destination
                self.path = self._find_path_astar(self.current_node, self.current_task.end_node)
                if self.path:
                    self.path_index = 0.0
                    self.state = "traveling"
                    self.task_start_time = time.time()
                else:
                    # No path, abort task
                    self.current_task = None
                    self._generate_next_task()
        
        elif self.state == "traveling":
            if not self.path or int(self.path_index) >= len(self.path):
                # Reached destination
                self.state = "waiting"
                self.wait_timer = self.current_task.wait_time if self.current_task else 0
                self.current_node = self.path[-1] if self.path else self.current_node
                return
            
            # Follow path
            target_node = self.path[int(self.path_index)]
            target_pos = self.service_nodes[target_node]
            
            dx = target_pos[0] - self.pos[0]
            dy = target_pos[1] - self.pos[1]
            dist = math.hypot(dx, dy)
            
            if dist < 5:
                # Reached waypoint
                self.path_index += 1
                self.current_node = target_node
            else:
                # Check for aircraft nearby (collision avoidance)
                stop_for_aircraft = False
                for ac_pos in aircraft_positions:
                    ac_dist = math.hypot(ac_pos[0] - self.pos[0], ac_pos[1] - self.pos[1])
                    if ac_dist < 50:  # Safety distance
                        stop_for_aircraft = True
                        break
                
                if not stop_for_aircraft:
                    # Move toward target
                    speed = self.config['speed'] * dt
                    self.pos[0] += (dx / dist) * speed
                    self.pos[1] += (dy / dist) * speed
                    self.heading = math.degrees(math.atan2(dx, -dy))
        
        elif self.state == "waiting":
            # Wait at destination
            self.wait_timer -= dt
            if self.wait_timer <= 0:
                # Task complete
                if self.current_task:
                    self.current_task.status = "complete"
                self.current_task = None
                self.state = "idle"
                # Generate next task after a brief pause
                if random.random() < 0.7:  # 70% chance to continue working
                    self._generate_next_task()
    
    def draw(self, screen):
        """Draw vehicle"""
        x, y = int(self.pos[0]), int(self.pos[1])
        
        # Vehicle body
        color = self.config['color']
        width, height = self.config['size']
        
        # Create rotated rectangle
        rect_surf = pygame.Surface((width, height), pygame.SRCALPHA)
        pygame.draw.rect(rect_surf, color, rect_surf.get_rect(), border_radius=2)
        pygame.draw.rect(rect_surf, (0, 0, 0), rect_surf.get_rect(), width=1, border_radius=2)
        
        # Rotate
        rotated = pygame.transform.rotate(rect_surf, -self.heading)
        rotated_rect = rotated.get_rect(center=(x, y))
        screen.blit(rotated, rotated_rect)
        
        # Status indicator
        if self.state == "waiting":
            pygame.draw.circle(screen, (255, 255, 0), (x, y - 10), 3)
        elif self.state == "traveling":
            pygame.draw.circle(screen, (0, 255, 0), (x, y - 10), 2)
        
        # Label (optional, for debugging)
        if self.state != "idle":
            font = pygame.font.SysFont("Arial", 8)
            label = font.render(self.type.split('_')[0].capitalize(), True, (255, 255, 255))
            screen.blit(label, (x - 15, y + 8))


def create_intelligent_vehicle_fleet(service_nodes, service_adj):
    """Create a fleet of intelligent ground vehicles"""
    vehicles = []
    
    # Create fuel trucks
    for i in range(2):
        vehicles.append(IntelligentVehicle(f"FUEL_{i+1}", 'fuel_truck', 
                                          service_nodes, service_adj))
    
    # Create baggage carts
    for i in range(2):
        vehicles.append(IntelligentVehicle(f"BAG_{i+1}", 'baggage_cart', 
                                          service_nodes, service_adj))
    
    # Create inspection vehicles
    vehicles.append(IntelligentVehicle("INSP_1", 'inspection_car', 
                                       service_nodes, service_adj))
    
    return vehicles
