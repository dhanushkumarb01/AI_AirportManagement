"""
Aircraft Navigation Lighting Controller for IAATCMS
Realistic red/green wingtip lights, tail light, and beacon strobes for night mode
"""

import math
import time

class AircraftLight:
    """Individual aircraft light (position, color, behavior)"""
    
    def __init__(self, light_type, offset, color, behavior='steady'):
        self.type = light_type  # 'nav_left', 'nav_right', 'tail', 'beacon'
        self.offset = offset  # (dx, dy) relative to aircraft center
        self.color = color  # RGB tuple
        self.behavior = behavior  # 'steady', 'slow_blink', 'fast_strobe'
        self.intensity = 1.0
        self.blink_phase = 0.0
        
    def update(self, dt):
        """Update light animation"""
        if self.behavior == 'steady':
            self.intensity = 1.0
        
        elif self.behavior == 'slow_blink':
            # Slow blink: 1 second on, 1 second off
            self.blink_phase += dt
            self.intensity = 1.0 if (self.blink_phase % 2.0) < 1.0 else 0.0
        
        elif self.behavior == 'fast_strobe':
            # Fast strobe: quick double flash every 1.5 seconds
            self.blink_phase += dt
            phase = self.blink_phase % 1.5
            if phase < 0.1:
                self.intensity = 1.0
            elif phase < 0.2:
                self.intensity = 0.0
            elif phase < 0.3:
                self.intensity = 1.0
            else:
                self.intensity = 0.0
        
        elif self.behavior == 'rotating_beacon':
            # Rotating beacon simulation
            self.blink_phase += dt * 4.0
            self.intensity = max(0.0, math.sin(self.blink_phase) ** 4)
    
    def get_world_pos(self, aircraft_pos, aircraft_heading):
        """Get light position in world coordinates"""
        # Rotate offset by aircraft heading
        heading_rad = math.radians(aircraft_heading)
        cos_h = math.cos(heading_rad)
        sin_h = math.sin(heading_rad)
        
        rotated_x = self.offset[0] * cos_h - self.offset[1] * sin_h
        rotated_y = self.offset[0] * sin_h + self.offset[1] * cos_h
        
        return (
            aircraft_pos[0] + rotated_x,
            aircraft_pos[1] + rotated_y
        )
    
    def get_current_color(self):
        """Get color adjusted for intensity"""
        if self.intensity == 0:
            return (0, 0, 0)
        
        return tuple(int(c * self.intensity) for c in self.color)


class AircraftLightingController:
    """Manages navigation lights for all aircraft"""
    
    def __init__(self):
        self.aircraft_lights = {}  # flight_id -> list of AircraftLight
        self.enabled = False  # Only active in night mode
        
    def create_lights_for_aircraft(self, flight_id, aircraft_type='default'):
        """Create standard aviation lighting configuration"""
        lights = []
        
        # Standard configuration based on aircraft size
        scale = 1.0
        if aircraft_type in ['B77W', 'A359', 'B789']:
            scale = 1.5  # Larger aircraft = wider wing span
        
        # Port (left) navigation light - RED
        lights.append(AircraftLight(
            'nav_left',
            (-15 * scale, -8 * scale),  # Left wing tip
            (255, 0, 0),  # Bright red
            'steady'
        ))
        
        # Starboard (right) navigation light - GREEN
        lights.append(AircraftLight(
            'nav_right',
            (-15 * scale, 8 * scale),  # Right wing tip
            (0, 255, 0),  # Bright green
            'steady'
        ))
        
        # Tail (aft) navigation light - WHITE
        lights.append(AircraftLight(
            'tail',
            (12 * scale, 0),  # Rear of aircraft
            (255, 255, 255),  # White
            'steady'
        ))
        
        # Anti-collision beacon (top/bottom) - RED STROBE
        lights.append(AircraftLight(
            'beacon',
            (0, 0),  # Center of aircraft
            (255, 50, 50),  # Pulsing red
            'rotating_beacon'
        ))
        
        # Strobe lights (wing tips) - WHITE FLASH
        lights.append(AircraftLight(
            'strobe_left',
            (-15 * scale, -8 * scale),
            (255, 255, 255),
            'fast_strobe'
        ))
        
        lights.append(AircraftLight(
            'strobe_right',
            (-15 * scale, 8 * scale),
            (255, 255, 255),
            'fast_strobe'
        ))
        
        self.aircraft_lights[flight_id] = lights
        return lights
    
    def update(self, dt):
        """Update all aircraft lights"""
        if not self.enabled:
            return
        
        for lights in self.aircraft_lights.values():
            for light in lights:
                light.update(dt)
    
    def get_lights(self, flight_id):
        """Get lights for specific aircraft"""
        if flight_id not in self.aircraft_lights:
            self.create_lights_for_aircraft(flight_id)
        return self.aircraft_lights.get(flight_id, [])
    
    def remove_aircraft(self, flight_id):
        """Remove lights when aircraft departs"""
        if flight_id in self.aircraft_lights:
            del self.aircraft_lights[flight_id]
    
    def set_enabled(self, enabled):
        """Enable/disable lighting system (night mode toggle)"""
        self.enabled = enabled
    
    def render_lights_2d(self, screen, flight, night_mode):
        """Render lights for 2D pygame view"""
        if not night_mode or not self.enabled:
            return
        
        import pygame
        
        lights = self.get_lights(flight.id)
        aircraft_pos = flight.pos
        aircraft_heading = getattr(flight, 'heading', 0)
        
        for light in lights:
            if light.intensity < 0.1:
                continue  # Don't draw invisible lights
            
            world_pos = light.get_world_pos(aircraft_pos, aircraft_heading)
            color = light.get_current_color()
            
            # Draw light glow
            if light.intensity > 0.5:
                # Main light
                pygame.draw.circle(screen, color, 
                                 (int(world_pos[0]), int(world_pos[1])), 3)
                
                # Glow halo
                glow_surface = pygame.Surface((20, 20), pygame.SRCALPHA)
                glow_alpha = int(light.intensity * 100)
                for radius in range(10, 3, -1):
                    alpha = int(glow_alpha * (radius / 10.0))
                    glow_color = (*color, alpha)
                    pygame.draw.circle(glow_surface, glow_color, (10, 10), radius)
                
                screen.blit(glow_surface, 
                          (int(world_pos[0]) - 10, int(world_pos[1]) - 10),
                          special_flags=pygame.BLEND_ALPHA_SDL2)
            else:
                # Dim light
                dim_color = tuple(int(c * 0.3) for c in color)
                pygame.draw.circle(screen, dim_color,
                                 (int(world_pos[0]), int(world_pos[1])), 2)
    
    def get_statistics(self):
        """Get lighting system statistics"""
        return {
            'enabled': self.enabled,
            'aircraft_count': len(self.aircraft_lights),
            'total_lights': sum(len(lights) for lights in self.aircraft_lights.values())
        }
