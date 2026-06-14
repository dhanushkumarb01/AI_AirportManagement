# advanced_features.py — New modular extensions for IAATCMS
"""
Advanced airport features - fully modular, non-breaking additions:
- Weather system (rain, fog, storm)
- Runway lighting system
- Jetway controllers
- Ground collision detection
- ATC safety warnings
- Animated runway signs
- Takeoff animation controller
"""

import pygame
import math
import random
import time
from collections import deque

# ============================================================================
# WEATHER SYSTEM
# ============================================================================

class WeatherController:
    """Controls dynamic weather conditions"""
    
    WEATHER_TYPES = ["Clear", "Light Rain", "Heavy Rain", "Fog", "Thunderstorm"]
    
    def __init__(self):
        self.current_weather = "Clear"
        self.intensity = 0.0  # 0.0 to 1.0
        self.wind_direction = 0.0  # degrees
        self.wind_speed = 0.0  # knots
        self.visibility = 10000  # meters
        self.last_lightning = 0.0
        self.rain_drops = []
        self.fog_alpha = 0
        
    def set_weather(self, weather_type):
        """Change weather conditions"""
        if weather_type not in self.WEATHER_TYPES:
            return
        
        self.current_weather = weather_type
        
        if weather_type == "Clear":
            self.intensity = 0.0
            self.visibility = 10000
            self.fog_alpha = 0
        elif weather_type == "Light Rain":
            self.intensity = 0.3
            self.visibility = 5000
            self.fog_alpha = 20
        elif weather_type == "Heavy Rain":
            self.intensity = 0.7
            self.visibility = 2000
            self.fog_alpha = 40
        elif weather_type == "Fog":
            self.intensity = 0.5
            self.visibility = 500
            self.fog_alpha = 120
        elif weather_type == "Thunderstorm":
            self.intensity = 0.9
            self.visibility = 1000
            self.fog_alpha = 60
    
    def update(self, dt):
        """Update weather effects"""
        # Update rain drops
        if self.current_weather in ["Light Rain", "Heavy Rain", "Thunderstorm"]:
            drop_rate = 5 if self.current_weather == "Light Rain" else 15
            for _ in range(drop_rate):
                self.rain_drops.append({
                    'x': random.randint(0, 1920),
                    'y': random.randint(-100, 0),
                    'speed': random.uniform(400, 600)
                })
        
        # Move rain drops
        for drop in self.rain_drops[:]:
            drop['y'] += drop['speed'] * dt
            if drop['y'] > 1080:
                self.rain_drops.remove(drop)
        
        # Keep rain list manageable
        if len(self.rain_drops) > 300:
            self.rain_drops = self.rain_drops[-300:]
    
    def draw_weather(self, screen):
        """Draw weather effects"""
        # Draw rain
        if self.current_weather in ["Light Rain", "Heavy Rain", "Thunderstorm"]:
            for drop in self.rain_drops:
                pygame.draw.line(screen, (200, 200, 220, 150), 
                               (drop['x'], drop['y']), 
                               (drop['x'] - 2, drop['y'] + 8), 1)
        
        # Draw fog overlay
        if self.fog_alpha > 0:
            fog_surface = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
            fog_surface.fill((200, 200, 200, self.fog_alpha))
            screen.blit(fog_surface, (0, 0))
        
        # Lightning flash
        if self.current_weather == "Thunderstorm":
            if random.random() < 0.002:  # Occasional lightning
                flash = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
                flash.fill((255, 255, 255, 180))
                screen.blit(flash, (0, 0))
                self.last_lightning = time.time()
    
    def get_approach_drift(self):
        """Calculate wind drift for approach path"""
        if self.current_weather in ["Heavy Rain", "Thunderstorm"]:
            return (random.uniform(-3, 3), random.uniform(-2, 2))
        return (0, 0)
    
    def affects_landing_clearance(self):
        """Check if weather should delay landing clearance"""
        return self.current_weather in ["Heavy Rain", "Thunderstorm", "Fog"]


# ============================================================================
# RUNWAY LIGHTING SYSTEM
# ============================================================================

class RunwayLights:
    """Manages runway and taxiway lighting"""
    
    def __init__(self, runway_config):
        self.runway = runway_config
        self.lights = self._generate_lights()
        self.blink_state = 0.0
        
    def _generate_lights(self):
        """Generate light positions along runway"""
        lights = {
            'centerline': [],
            'edge_left': [],
            'edge_right': [],
            'threshold': [],
            'end': [],
            'approach': []
        }
        
        x = self.runway['x']
        y = self.runway['y']
        length = self.runway['length']
        width = self.runway['width']
        
        # Centerline lights (white, every 50ft)
        for i in range(0, length, 30):
            lights['centerline'].append((x + i, y + width//2))
        
        # Edge lights (white)
        for i in range(0, length, 50):
            lights['edge_left'].append((x + i, y + 5))
            lights['edge_right'].append((x + i, y + width - 5))
        
        # Threshold lights (green)
        for i in range(0, width, 10):
            lights['threshold'].append((x + 10, y + i))
        
        # End lights (red)
        for i in range(0, width, 10):
            lights['end'].append((x + length - 10, y + i))
        
        # Approach lights
        for i in range(5):
            lights['approach'].append((x - 30 - i*40, y + width//2))
        
        return lights
    
    def update(self, dt):
        """Update blinking state"""
        self.blink_state = (self.blink_state + dt * 2) % 1.0
    
    def draw(self, screen, night_mode=False):
        """Draw runway lights"""
        if not night_mode:
            return
        
        # Centerline (white)
        for pos in self.lights['centerline']:
            pygame.draw.circle(screen, (255, 255, 255), pos, 2)
            # Glow effect
            glow_surf = pygame.Surface((10, 10), pygame.SRCALPHA)
            pygame.draw.circle(glow_surf, (255, 255, 255, 80), (5, 5), 5)
            screen.blit(glow_surf, (pos[0]-5, pos[1]-5))
        
        # Edge lights (white)
        for pos in self.lights['edge_left'] + self.lights['edge_right']:
            pygame.draw.circle(screen, (240, 240, 255), pos, 2)
        
        # Threshold lights (green)
        for pos in self.lights['threshold']:
            pygame.draw.circle(screen, (0, 255, 0), pos, 3)
            glow_surf = pygame.Surface((12, 12), pygame.SRCALPHA)
            pygame.draw.circle(glow_surf, (0, 255, 0, 100), (6, 6), 6)
            screen.blit(glow_surf, (pos[0]-6, pos[1]-6))
        
        # End lights (red)
        for pos in self.lights['end']:
            pygame.draw.circle(screen, (255, 0, 0), pos, 3)
            glow_surf = pygame.Surface((12, 12), pygame.SRCALPHA)
            pygame.draw.circle(glow_surf, (255, 0, 0, 100), (6, 6), 6)
            screen.blit(glow_surf, (pos[0]-6, pos[1]-6))
        
        # Approach lights (white, blinking)
        if self.blink_state > 0.5:
            for pos in self.lights['approach']:
                pygame.draw.circle(screen, (255, 255, 255), pos, 3)


# ============================================================================
# JETWAY CONTROLLER
# ============================================================================

class JetwayController:
    """Controls jetway extension/retraction at gates"""
    
    def __init__(self, gate_id, gate_pos, terminal_pos):
        self.gate_id = gate_id
        self.gate_pos = gate_pos
        self.terminal_pos = terminal_pos
        self.extension = 0.0  # 0.0 = retracted, 1.0 = extended
        self.target_extension = 0.0
        self.speed = 0.3  # extension speed
        
    def extend(self):
        """Start extending jetway"""
        self.target_extension = 1.0
    
    def retract(self):
        """Start retracting jetway"""
        self.target_extension = 0.0
    
    def update(self, dt):
        """Animate jetway movement"""
        if self.extension < self.target_extension:
            self.extension = min(self.target_extension, self.extension + self.speed * dt)
        elif self.extension > self.target_extension:
            self.extension = max(self.target_extension, self.extension - self.speed * dt)
    
    def draw(self, screen):
        """Draw jetway"""
        if self.extension <= 0.01:
            return
        
        # Calculate jetway end position
        gx, gy = self.gate_pos
        tx, ty = self.terminal_pos
        
        # Interpolate based on extension
        current_x = tx + (gx - tx) * self.extension
        current_y = ty + (gy - ty) * self.extension
        
        # Draw jetway bridge
        pygame.draw.line(screen, (180, 180, 180), (tx, ty), (current_x, current_y), 6)
        pygame.draw.line(screen, (140, 140, 140), (tx, ty), (current_x, current_y), 4)
        
        # Draw jetway cabin (small rectangle)
        cabin_size = 12
        cabin_rect = pygame.Rect(current_x - cabin_size//2, current_y - cabin_size//2, 
                                 cabin_size, cabin_size)
        pygame.draw.rect(screen, (200, 200, 200), cabin_rect, border_radius=2)
        pygame.draw.rect(screen, (100, 100, 100), cabin_rect, width=1, border_radius=2)


# ============================================================================
# GROUND COLLISION DETECTION
# ============================================================================

class CollisionMonitor:
    """Monitors and alerts on potential ground collisions"""
    
    def __init__(self):
        self.warnings = deque(maxlen=50)
        self.active_warnings = []
        self.last_check = 0.0
        
        # Safety thresholds
        self.AIRCRAFT_SEPARATION = 80  # meters
        self.VEHICLE_SEPARATION = 40
        self.MIXED_SEPARATION = 60
    
    def check_collisions(self, flights, vehicles):
        """Check all moving objects for potential collisions"""
        now = time.time()
        if now - self.last_check < 0.5:  # Check every 0.5 seconds
            return
        
        self.last_check = now
        self.active_warnings.clear()
        
        # Only check if there are actual moving objects
        if not flights and not vehicles:
            return
        
        # Aircraft vs Aircraft
        for i, fl1 in enumerate(flights):
            if fl1.state in ["at_gate", "departed", "diverted"]:
                continue
            for fl2 in flights[i+1:]:
                if fl2.state in ["at_gate", "departed", "diverted"]:
                    continue
                
                dist = math.hypot(fl1.pos[0] - fl2.pos[0], fl1.pos[1] - fl2.pos[1])
                if dist < self.AIRCRAFT_SEPARATION:
                    warning = f"COLLISION RISK: {fl1.id} & {fl2.id} - {dist:.0f}m"
                    self.active_warnings.append(warning)
                    if warning not in [w[0] for w in self.warnings]:
                        self.warnings.append((warning, now))
        
        # Aircraft vs Vehicles - only if both exist
        if flights and vehicles:
            for fl in flights:
                if fl.state in ["at_gate", "departed", "diverted"]:
                    continue
                for vehicle in vehicles:
                    dist = math.hypot(fl.pos[0] - vehicle.pos[0], fl.pos[1] - vehicle.pos[1])
                    if dist < self.MIXED_SEPARATION:
                        warning = f"COLLISION RISK: {fl.id} & Vehicle - {dist:.0f}m"
                        self.active_warnings.append(warning)
                        if warning not in [w[0] for w in self.warnings]:
                            self.warnings.append((warning, now))
        
        # Vehicle vs Vehicle - only check if vehicles are actually moving
        # Skip check for stationary/idle vehicles at spawn points
        for i, v1 in enumerate(vehicles):
            if not hasattr(v1, 'state') or v1.state == 'idle':
                continue
            for v2 in vehicles[i+1:]:
                if not hasattr(v2, 'state') or v2.state == 'idle':
                    continue
                dist = math.hypot(v1.pos[0] - v2.pos[0], v1.pos[1] - v2.pos[1])
                # Only warn if distance is critically small (not just parked nearby)
                if dist < self.VEHICLE_SEPARATION and dist > 0:
                    warning = f"COLLISION RISK: Vehicle-Vehicle - {dist:.0f}m"
                    self.active_warnings.append(warning)
                    if warning not in [w[0] for w in self.warnings]:
                        self.warnings.append((warning, now))
    
    def get_recent_warnings(self, max_age=10.0):
        """Get warnings from last N seconds"""
        now = time.time()
        return [w[0] for w in self.warnings if now - w[1] < max_age]
    
    def has_active_warnings(self):
        """Check if there are current collision risks"""
        return len(self.active_warnings) > 0


# ============================================================================
# ATC SAFETY WARNINGS
# ============================================================================

class ATCSafetyWarnings:
    """Generates ATC safety alert messages"""
    
    def __init__(self):
        self.warnings = deque(maxlen=100)
        
    def add_warning(self, warning_type, details=""):
        """Add a safety warning"""
        timestamp = time.strftime("%H:%M:%S")
        message = f"[{timestamp}] ⚠️ {warning_type}"
        if details:
            message += f" - {details}"
        self.warnings.append(message)
    
    def check_runway_incursion(self, runway_id, flights):
        """Check for runway incursion"""
        aircraft_on_runway = []
        for fl in flights:
            if fl.state in ["lineup_for_takeoff", "taking_off"] and fl.departure_runway == runway_id:
                aircraft_on_runway.append(fl.id)
            elif fl.state in ["landing", "rollout"] and fl.landed_runway == runway_id:
                aircraft_on_runway.append(fl.id)
        
        if len(aircraft_on_runway) > 1:
            self.add_warning("RUNWAY INCURSION", 
                           f"Multiple aircraft on RWY {runway_id}: {', '.join(aircraft_on_runway)}")
    
    def check_separation_violation(self, fl1, fl2, min_sep=150):
        """Check separation standards"""
        dist = math.hypot(fl1.pos[0] - fl2.pos[0], fl1.pos[1] - fl2.pos[1])
        if dist < min_sep and fl1.state not in ["at_gate"] and fl2.state not in ["at_gate"]:
            self.add_warning("SEPARATION VIOLATION", 
                           f"{fl1.id} & {fl2.id} - {dist:.0f}m (minimum {min_sep}m)")
    
    def check_weather_risk(self, weather_controller):
        """Check weather-related risks"""
        if weather_controller.current_weather in ["Thunderstorm", "Heavy Rain"]:
            self.add_warning("SEVERE WEATHER", 
                           f"{weather_controller.current_weather} in approach zone")
    
    def get_recent_warnings(self, count=10):
        """Get most recent warnings"""
        return list(self.warnings)[-count:]


# ============================================================================
# ANIMATED RUNWAY SIGNS
# ============================================================================

class RunwaySign:
    """Animated taxiway/runway direction signs"""
    
    def __init__(self, pos, text, direction="→"):
        self.pos = pos
        self.text = text
        self.direction = direction
        self.glow_intensity = 0.0
        self.glow_direction = 1
        
    def update(self, dt):
        """Animate glow effect"""
        self.glow_intensity += self.glow_direction * dt * 2
        if self.glow_intensity > 1.0:
            self.glow_intensity = 1.0
            self.glow_direction = -1
        elif self.glow_intensity < 0.3:
            self.glow_intensity = 0.3
            self.glow_direction = 1
    
    def draw(self, screen, night_mode=False):
        """Draw sign with optional glow"""
        x, y = self.pos
        
        # Background panel
        bg_color = (40, 40, 40) if night_mode else (60, 60, 60)
        panel = pygame.Rect(x - 50, y - 15, 100, 30)
        pygame.draw.rect(screen, bg_color, panel, border_radius=5)
        pygame.draw.rect(screen, (200, 200, 0), panel, width=2, border_radius=5)
        
        # Glow effect at night
        if night_mode:
            glow_alpha = int(self.glow_intensity * 100)
            glow_surf = pygame.Surface((120, 50), pygame.SRCALPHA)
            pygame.draw.rect(glow_surf, (200, 200, 0, glow_alpha), 
                           glow_surf.get_rect(), border_radius=8)
            screen.blit(glow_surf, (x - 60, y - 25))
        
        # Text
        font = pygame.font.SysFont("Arial", 10, bold=True)
        text_surface = font.render(f"{self.direction} {self.text}", True, (255, 255, 0))
        text_rect = text_surface.get_rect(center=(x, y))
        screen.blit(text_surface, text_rect)


# ============================================================================
# TAKEOFF ANIMATION CONTROLLER
# ============================================================================

class TakeoffAnimationController:
    """Manages realistic takeoff animation sequence"""
    
    def __init__(self, flight, runway):
        self.flight = flight
        self.runway = runway
        self.phase = "ground_roll"  # ground_roll, rotating, airborne, climbing
        self.speed = 0  # knots
        self.rotation_angle = 0  # degrees
        self.altitude = 0  # feet
        self.distance_traveled = 0
        
    def update(self, dt):
        """Update takeoff animation"""
        if self.phase == "ground_roll":
            # Accelerate on runway
            self.speed += 3.0 * dt  # knots per second
            self.distance_traveled += self.speed * 0.5 * dt
            
            # Move aircraft
            if self.flight.departure_runway in ["09", "09R"]:
                self.flight.pos = (self.flight.pos[0] + self.speed * 0.4 * dt, self.flight.pos[1])
            else:
                self.flight.pos = (self.flight.pos[0] - self.speed * 0.4 * dt, self.flight.pos[1])
            
            # Rotation speed reached
            if self.speed >= 140:
                self.phase = "rotating"
        
        elif self.phase == "rotating":
            # Continue acceleration and rotate nose up
            self.speed += 2.0 * dt
            self.rotation_angle = min(15, self.rotation_angle + 12 * dt)
            
            # Move forward and slightly up
            if self.flight.departure_runway in ["09", "09R"]:
                self.flight.pos = (self.flight.pos[0] + self.speed * 0.45 * dt, 
                                 self.flight.pos[1] - 1.5)
            else:
                self.flight.pos = (self.flight.pos[0] - self.speed * 0.45 * dt, 
                                 self.flight.pos[1] - 1.5)
            
            # Lift off
            if self.rotation_angle >= 12:
                self.phase = "airborne"
        
        elif self.phase == "airborne":
            # Climb out
            self.speed = min(200, self.speed + 1.5 * dt)
            self.altitude += 500 * dt
            self.rotation_angle = min(18, self.rotation_angle + 3 * dt)
            
            # Move and climb
            if self.flight.departure_runway in ["09", "09R"]:
                self.flight.pos = (self.flight.pos[0] + self.speed * 0.5 * dt, 
                                 self.flight.pos[1] - 3)
            else:
                self.flight.pos = (self.flight.pos[0] - self.speed * 0.5 * dt, 
                                 self.flight.pos[1] - 3)
            
            # Transition to climbing state
            if self.altitude > 500:
                self.phase = "climbing"
                return True  # Signal completion
        
        return False  # Not complete yet
    
    def is_complete(self):
        """Check if takeoff sequence is complete"""
        return self.phase == "climbing"
