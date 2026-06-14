"""
Weather Radar + Live Storm Movement System for IAATCMS
Dynamic weather overlays with physics effects on aircraft operations
"""

import math
import random
import time

class StormCell:
    """Dynamic moving storm cell"""
    
    def __init__(self, cell_id, start_pos, intensity):
        self.id = cell_id
        self.pos = list(start_pos)
        self.intensity = intensity  # 0.0 to 1.0
        self.radius = 100 + (intensity * 150)
        self.velocity = [random.uniform(-20, 20), random.uniform(-20, 20)]
        self.lifetime = 180 + random.uniform(-60, 60)  # 2-4 minutes
        self.creation_time = time.time()
        self.active = True
        
    def update(self, dt, bounds):
        """Move storm cell"""
        if not self.active:
            return
        
        # Move
        self.pos[0] += self.velocity[0] * dt
        self.pos[1] += self.velocity[1] * dt
        
        # Bounce off boundaries
        if self.pos[0] < 0 or self.pos[0] > bounds[0]:
            self.velocity[0] *= -1
        if self.pos[1] < 0 or self.pos[1] > bounds[1]:
            self.velocity[1] *= -1
        
        # Check lifetime
        age = time.time() - self.creation_time
        if age > self.lifetime:
            self.active = False
        
        # Intensity varies over time
        age_factor = min(1.0, age / 60.0)  # Ramp up in first minute
        decay_factor = max(0.3, 1.0 - (age / self.lifetime))
        self.intensity = self.intensity * age_factor * decay_factor
    
    def affects_position(self, pos):
        """Check if position is affected by storm"""
        dist = math.hypot(pos[0] - self.pos[0], pos[1] - self.pos[1])
        if dist < self.radius:
            # Return intensity at this position (higher near center)
            return self.intensity * (1.0 - dist / self.radius)
        return 0.0


class TurbulenceZone:
    """Localized turbulence area"""
    
    def __init__(self, pos, strength):
        self.pos = pos
        self.strength = strength  # 0.0 to 1.0
        self.radius = 80 + (strength * 100)
        self.rotation = 0
        
    def update(self, dt):
        self.rotation += dt * 2.0
    
    def get_effect(self, pos):
        """Get turbulence effect at position"""
        dist = math.hypot(pos[0] - self.pos[0], pos[1] - self.pos[1])
        if dist < self.radius:
            effect = self.strength * (1.0 - dist / self.radius)
            # Add oscillation
            effect *= (0.8 + 0.2 * math.sin(self.rotation + dist * 0.1))
            return effect
        return 0.0


class WeatherRadarController:
    """Advanced weather system with storm movement and physics effects"""
    
    def __init__(self, bounds=(1200, 800)):
        self.bounds = bounds
        self.storm_cells = []
        self.turbulence_zones = []
        self.wind_field = {'direction': 0, 'speed': 0}  # degrees, knots
        
        # Weather patterns
        self.fog_density = 0.0
        self.lightning_flashes = []
        self.last_lightning = 0
        
        # Storm generation
        self.storm_spawn_timer = 0
        self.storm_spawn_interval = 120  # 2 minutes
        self.max_storms = 3
        
    def update(self, dt, weather_type='Clear'):
        """Update weather system"""
        # Update existing storms
        for storm in self.storm_cells[:]:
            storm.update(dt, self.bounds)
            if not storm.active:
                self.storm_cells.remove(storm)
        
        # Update turbulence
        for turb in self.turbulence_zones:
            turb.update(dt)
        
        # Spawn new storms based on weather
        if weather_type in ['Heavy Rain', 'Thunderstorm']:
            self.storm_spawn_timer += dt
            if self.storm_spawn_timer > self.storm_spawn_interval and len(self.storm_cells) < self.max_storms:
                self._spawn_storm()
                self.storm_spawn_timer = 0
        
        # Lightning in thunderstorms
        if weather_type == 'Thunderstorm':
            if time.time() - self.last_lightning > random.uniform(3, 8):
                self._create_lightning()
        
        # Update fog
        fog_targets = {
            'Clear': 0.0,
            'Light Rain': 0.1,
            'Heavy Rain': 0.2,
            'Fog': 0.8,
            'Thunderstorm': 0.3
        }
        target_fog = fog_targets.get(weather_type, 0.0)
        self.fog_density += (target_fog - self.fog_density) * dt * 0.5
        
        # Update wind
        self._update_wind(weather_type, dt)
    
    def _spawn_storm(self):
        """Create new storm cell"""
        pos = [
            random.uniform(100, self.bounds[0] - 100),
            random.uniform(100, self.bounds[1] - 100)
        ]
        intensity = random.uniform(0.5, 1.0)
        storm = StormCell(f"STORM{len(self.storm_cells)+1}", pos, intensity)
        self.storm_cells.append(storm)
        
        # Add turbulence zone
        turb = TurbulenceZone(pos, intensity * 0.7)
        self.turbulence_zones.append(turb)
    
    def _create_lightning(self):
        """Create lightning flash"""
        if self.storm_cells:
            storm = random.choice(self.storm_cells)
            self.lightning_flashes.append({
                'pos': list(storm.pos),
                'time': time.time(),
                'duration': 0.15
            })
            self.last_lightning = time.time()
    
    def _update_wind(self, weather_type, dt):
        """Update wind field"""
        wind_profiles = {
            'Clear': {'speed': 5, 'variability': 2},
            'Light Rain': {'speed': 10, 'variability': 5},
            'Heavy Rain': {'speed': 20, 'variability': 10},
            'Fog': {'speed': 3, 'variability': 1},
            'Thunderstorm': {'speed': 35, 'variability': 15}
        }
        
        profile = wind_profiles.get(weather_type, {'speed': 5, 'variability': 2})
        target_speed = profile['speed'] + random.uniform(-profile['variability'], profile['variability'])
        
        # Smooth wind changes
        self.wind_field['speed'] += (target_speed - self.wind_field['speed']) * dt * 0.3
        self.wind_field['direction'] += random.uniform(-10, 10) * dt
        self.wind_field['direction'] %= 360
    
    def get_storm_effect_at(self, pos):
        """Get combined storm effect at position"""
        total_effect = 0.0
        for storm in self.storm_cells:
            total_effect += storm.affects_position(pos)
        return min(1.0, total_effect)
    
    def get_turbulence_at(self, pos):
        """Get turbulence intensity at position"""
        total_turb = 0.0
        for turb in self.turbulence_zones:
            total_turb += turb.get_effect(pos)
        return min(1.0, total_turb)
    
    def get_wind_effect(self, pos):
        """Get wind effect (drift vector)"""
        # Wind affects all positions similarly but with local variations
        storm_effect = self.get_storm_effect_at(pos)
        
        speed_factor = self.wind_field['speed'] * (1.0 + storm_effect * 0.5)
        direction_rad = math.radians(self.wind_field['direction'])
        
        # Add local turbulence variation
        turb = self.get_turbulence_at(pos)
        direction_rad += random.uniform(-turb * 0.5, turb * 0.5)
        
        wind_x = math.cos(direction_rad) * speed_factor
        wind_y = math.sin(direction_rad) * speed_factor
        
        return (wind_x, wind_y)
    
    def apply_weather_to_flight(self, flight, dt):
        """Apply weather effects to aircraft"""
        if not hasattr(flight, 'pos') or not flight.pos:
            return
        
        storm_intensity = self.get_storm_effect_at(flight.pos)
        turb_intensity = self.get_turbulence_at(flight.pos)
        wind_drift = self.get_wind_effect(flight.pos)
        
        # Turbulence causes altitude variations and speed changes
        if turb_intensity > 0.3:
            # Buffeting effect
            flight.turbulence_factor = turb_intensity
            
            # Chance of go-around on approach
            if flight.state in ['on_final', 'landing'] and turb_intensity > 0.7:
                go_around_chance = (turb_intensity - 0.7) * 0.3  # Max 30% chance
                if random.random() < go_around_chance * dt:
                    return 'GO_AROUND'
        
        # Storm effects
        if storm_intensity > 0.5:
            # Reduce approach speed
            if hasattr(flight, 'approach_speed'):
                flight.approach_speed *= (1.0 - storm_intensity * 0.15)
            
            # Increase fuel consumption
            if hasattr(flight, 'fuel_burn_multiplier'):
                flight.fuel_burn_multiplier = 1.0 + storm_intensity * 0.3
        
        # Wind drift
        if wind_drift and dt > 0:
            flight.wind_drift = wind_drift
            # Apply drift to position if in flight
            if flight.state in ['approaching', 'on_final', 'climbing_out']:
                flight.pos = (
                    flight.pos[0] + wind_drift[0] * dt * 0.1,
                    flight.pos[1] + wind_drift[1] * dt * 0.1
                )
        
        return None
    
    def get_visibility_reduction(self):
        """Get visibility reduction factor"""
        return self.fog_density
    
    def get_active_lightning(self):
        """Get currently visible lightning flashes"""
        now = time.time()
        active = []
        for flash in self.lightning_flashes[:]:
            if now - flash['time'] < flash['duration']:
                active.append(flash)
            else:
                self.lightning_flashes.remove(flash)
        return active
    
    def get_statistics(self):
        """Get weather system statistics"""
        return {
            'active_storms': len(self.storm_cells),
            'turbulence_zones': len(self.turbulence_zones),
            'fog_density': round(self.fog_density, 2),
            'wind_speed_kts': round(self.wind_field['speed'], 1),
            'wind_direction': round(self.wind_field['direction'], 0)
        }
