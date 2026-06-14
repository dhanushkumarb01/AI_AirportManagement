"""
Runway Condition & Friction Index System for IAATCMS
Tracks runway surface conditions and their impact on operations
"""

import time
import random

# Runway condition states
RUNWAY_CONDITIONS = {
    'DRY': {
        'friction_index': 0.90,
        'braking_efficiency': 1.0,
        'rollout_multiplier': 1.0,
        'takeoff_multiplier': 1.0,
        'taxi_speed_factor': 1.0,
        'risk_level': 'LOW',
        'color': (100, 200, 100),
        'icon': '☀️'
    },
    'WET': {
        'friction_index': 0.65,
        'braking_efficiency': 0.75,
        'rollout_multiplier': 1.3,
        'takeoff_multiplier': 1.15,
        'taxi_speed_factor': 0.85,
        'risk_level': 'MODERATE',
        'color': (100, 150, 200),
        'icon': '🌧️'
    },
    'SLIPPERY': {
        'friction_index': 0.45,
        'braking_efficiency': 0.50,
        'rollout_multiplier': 1.6,
        'takeoff_multiplier': 1.25,
        'taxi_speed_factor': 0.65,
        'risk_level': 'HIGH',
        'color': (200, 150, 50),
        'icon': '⚠️'
    },
    'SNOWY': {
        'friction_index': 0.35,
        'braking_efficiency': 0.40,
        'rollout_multiplier': 1.8,
        'takeoff_multiplier': 1.35,
        'taxi_speed_factor': 0.50,
        'risk_level': 'HIGH',
        'color': (200, 200, 255),
        'icon': '❄️'
    },
    'LOW_VISIBILITY': {
        'friction_index': 0.70,
        'braking_efficiency': 0.85,
        'rollout_multiplier': 1.2,
        'takeoff_multiplier': 1.1,
        'taxi_speed_factor': 0.70,
        'risk_level': 'MODERATE',
        'color': (150, 150, 150),
        'icon': '🌫️'
    }
}


class RunwayCondition:
    """Tracks condition state for a specific runway"""
    
    def __init__(self, runway_id):
        self.runway_id = runway_id
        self.condition = 'DRY'
        self.friction_index = 0.90
        self.last_inspection = time.time()
        self.degradation_rate = 0.0
        self.warnings = []
        
        # Performance tracking
        self.hard_landing_count = 0
        self.excursion_count = 0
        self.operations_count = 0
    
    def set_condition(self, condition_state):
        """Set runway condition and update parameters"""
        if condition_state not in RUNWAY_CONDITIONS:
            return False
        
        self.condition = condition_state
        config = RUNWAY_CONDITIONS[condition_state]
        self.friction_index = config['friction_index']
        self.last_inspection = time.time()
        
        # Generate warnings for hazardous conditions
        self.warnings.clear()
        if config['risk_level'] in ['HIGH', 'CRITICAL']:
            self.warnings.append(
                f"⚠️ Runway {self.runway_id} {condition_state} — "
                f"Extended rollout distance ({config['rollout_multiplier']:.1f}x)"
            )
            self.warnings.append(
                f"⚠️ Reduced braking efficiency: {config['braking_efficiency']*100:.0f}%"
            )
        
        return True
    
    def get_config(self):
        """Get current condition configuration"""
        return RUNWAY_CONDITIONS.get(self.condition, RUNWAY_CONDITIONS['DRY'])
    
    def apply_landing_impact(self, landing_force):
        """Apply wear from landing impact"""
        self.operations_count += 1
        
        # Hard landings degrade runway faster
        if landing_force > 2.0:  # Heavy touchdown
            self.hard_landing_count += 1
            self.friction_index = max(0.2, self.friction_index - 0.02)
    
    def apply_weather_impact(self, weather_type):
        """Update condition based on weather"""
        weather_effects = {
            'Light Rain': 'WET',
            'Heavy Rain': 'SLIPPERY',
            'Fog': 'LOW_VISIBILITY',
            'Thunderstorm': 'WET',
            'Snow': 'SNOWY'
        }
        
        new_condition = weather_effects.get(weather_type, 'DRY')
        if new_condition != self.condition:
            self.set_condition(new_condition)
    
    def get_csp_penalty(self):
        """Get scheduling penalty for CSP based on condition"""
        penalties = {
            'DRY': 0,
            'WET': 2,
            'SLIPPERY': 5,
            'SNOWY': 8,
            'LOW_VISIBILITY': 3
        }
        return penalties.get(self.condition, 0)
    
    def get_ga_score_modifier(self):
        """Get GA optimization modifier"""
        config = self.get_config()
        # Worse conditions = higher penalty in genetic algorithm
        return (1.0 - config['friction_index']) * 10


class RunwayConditionSystem:
    """Central system managing all runway conditions"""
    
    def __init__(self, runways):
        self.runways = {}
        self.global_weather_override = None
        
        # Initialize condition tracking for each runway
        for runway in runways:
            self.runways[runway] = RunwayCondition(runway)
    
    def set_runway_condition(self, runway_id, condition):
        """Set condition for specific runway"""
        if runway_id in self.runways:
            return self.runways[runway_id].set_condition(condition)
        return False
    
    def set_weather_conditions(self, weather_type):
        """Apply weather to all runways"""
        self.global_weather_override = weather_type
        for runway in self.runways.values():
            runway.apply_weather_impact(weather_type)
    
    def get_condition(self, runway_id):
        """Get condition state for runway"""
        return self.runways.get(runway_id)
    
    def get_friction_index(self, runway_id):
        """Get friction coefficient for runway"""
        runway = self.runways.get(runway_id)
        return runway.friction_index if runway else 0.90
    
    def get_braking_efficiency(self, runway_id):
        """Get braking efficiency factor"""
        runway = self.runways.get(runway_id)
        if runway:
            return runway.get_config()['braking_efficiency']
        return 1.0
    
    def get_rollout_distance_multiplier(self, runway_id):
        """Get landing rollout distance multiplier"""
        runway = self.runways.get(runway_id)
        if runway:
            return runway.get_config()['rollout_multiplier']
        return 1.0
    
    def get_takeoff_performance_multiplier(self, runway_id):
        """Get takeoff acceleration multiplier"""
        runway = self.runways.get(runway_id)
        if runway:
            return runway.get_config()['takeoff_multiplier']
        return 1.0
    
    def get_taxi_speed_factor(self, runway_id):
        """Get taxi speed reduction factor"""
        runway = self.runways.get(runway_id)
        if runway:
            return runway.get_config()['taxi_speed_factor']
        return 1.0
    
    def apply_landing(self, runway_id, landing_force):
        """Record landing impact on runway"""
        runway = self.runways.get(runway_id)
        if runway:
            runway.apply_landing_impact(landing_force)
    
    def get_all_warnings(self):
        """Get all active runway warnings"""
        warnings = []
        for runway in self.runways.values():
            warnings.extend(runway.warnings)
        return warnings
    
    def get_csp_penalties(self):
        """Get scheduling penalties for all runways"""
        return {rid: r.get_csp_penalty() for rid, r in self.runways.items()}
    
    def get_ga_modifiers(self):
        """Get GA optimization modifiers"""
        return {rid: r.get_ga_score_modifier() for rid, r in self.runways.items()}
    
    def get_statistics(self):
        """Get system-wide statistics"""
        total_ops = sum(r.operations_count for r in self.runways.values())
        total_hard_landings = sum(r.hard_landing_count for r in self.runways.values())
        
        condition_distribution = {}
        for runway in self.runways.values():
            cond = runway.condition
            condition_distribution[cond] = condition_distribution.get(cond, 0) + 1
        
        return {
            'total_operations': total_ops,
            'hard_landings': total_hard_landings,
            'condition_distribution': condition_distribution,
            'avg_friction': sum(r.friction_index for r in self.runways.values()) / len(self.runways) if self.runways else 0
        }
    
    def update(self, dt):
        """Update runway conditions over time"""
        # Natural degradation/improvement based on time and weather
        for runway in self.runways.values():
            if runway.condition == 'WET' and time.time() - runway.last_inspection > 300:
                # Wet runways dry after 5 minutes (300s)
                runway.set_condition('DRY')
