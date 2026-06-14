"""
Fuel Consumption & CO₂ Emission Tracking for IAATCMS
Tracks fuel burn and environmental impact across flight phases
"""

import time
from collections import defaultdict, deque

# Fuel consumption rates (kg/minute) by aircraft type
FUEL_BURN_RATES = {
    'B738': {  # Boeing 737-800
        'approach': 18.0,
        'taxi': 4.5,
        'takeoff': 45.0,
        'climb': 35.0,
        'idle': 2.0
    },
    'A320': {  # Airbus A320
        'approach': 16.5,
        'taxi': 4.0,
        'takeoff': 42.0,
        'climb': 33.0,
        'idle': 1.8
    },
    'B77W': {  # Boeing 777-300ER
        'approach': 32.0,
        'taxi': 8.5,
        'takeoff': 85.0,
        'climb': 65.0,
        'idle': 4.5
    },
    'A359': {  # Airbus A350-900
        'approach': 28.0,
        'taxi': 7.0,
        'takeoff': 75.0,
        'climb': 58.0,
        'idle': 3.8
    },
    'default': {
        'approach': 20.0,
        'taxi': 5.0,
        'takeoff': 50.0,
        'climb': 38.0,
        'idle': 2.5
    }
}

# CO₂ emission factor: 3.16 kg CO₂ per kg of jet fuel burned
CO2_EMISSION_FACTOR = 3.16


class FlightFuelTracker:
    """Tracks fuel consumption for individual flight"""
    
    def __init__(self, flight_id, aircraft_type):
        self.flight_id = flight_id
        self.aircraft_type = aircraft_type
        self.burn_rates = FUEL_BURN_RATES.get(aircraft_type, FUEL_BURN_RATES['default'])
        
        # Phase tracking
        self.phase_start_times = {}
        self.phase_durations = defaultdict(float)
        self.phase_fuel_burned = defaultdict(float)
        
        # Current phase
        self.current_phase = None
        self.phase_start_time = None
        
        # Total tracking
        self.total_fuel_burned = 0.0
        self.total_co2_emitted = 0.0
        self.efficiency_score = 100.0
        
    def start_phase(self, phase_name):
        """Start tracking a new flight phase"""
        # End previous phase
        if self.current_phase:
            self.end_phase()
        
        self.current_phase = phase_name
        self.phase_start_time = time.time()
    
    def end_phase(self):
        """End current phase and calculate fuel burn"""
        if not self.current_phase or not self.phase_start_time:
            return
        
        duration = time.time() - self.phase_start_time
        duration_minutes = duration / 60.0
        
        # Get burn rate for phase
        burn_rate = self.burn_rates.get(self.current_phase, self.burn_rates.get('idle', 2.5))
        
        # Calculate fuel burned
        fuel_burned = burn_rate * duration_minutes
        
        # Update tracking
        self.phase_durations[self.current_phase] += duration
        self.phase_fuel_burned[self.current_phase] += fuel_burned
        self.total_fuel_burned += fuel_burned
        self.total_co2_emitted = self.total_fuel_burned * CO2_EMISSION_FACTOR
        
        # Reset current phase
        self.current_phase = None
        self.phase_start_time = None
    
    def update(self, current_state):
        """Update based on aircraft state"""
        # Map aircraft states to fuel phases
        state_to_phase = {
            'approaching': 'approach',
            'on_final': 'approach',
            'landing': 'approach',
            'rollout': 'idle',
            'taxiing_in': 'taxi',
            'at_gate': 'idle',
            'pushback': 'idle',
            'taxiing_out': 'taxi',
            'holding_short': 'idle',
            'lineup': 'idle',
            'takeoff': 'takeoff',
            'climbing_out': 'climb'
        }
        
        phase = state_to_phase.get(current_state, 'idle')
        
        # Start new phase if changed
        if phase != self.current_phase:
            self.start_phase(phase)
    
    def calculate_efficiency_score(self, baseline_fuel=None):
        """Calculate efficiency score (100 = perfect, lower = less efficient)"""
        if not baseline_fuel or baseline_fuel == 0:
            # Use aircraft type baseline
            baseline = sum(self.burn_rates.values()) * 0.5  # 30 min baseline
        else:
            baseline = baseline_fuel
        
        if baseline == 0:
            return 100.0
        
        # Score: 100 * (baseline / actual)
        # If actual < baseline = score > 100 (better than expected)
        # If actual > baseline = score < 100 (worse than expected)
        self.efficiency_score = max(0, min(150, (baseline / self.total_fuel_burned) * 100))
        return self.efficiency_score
    
    def get_summary(self):
        """Get fuel consumption summary"""
        return {
            'flight_id': self.flight_id,
            'aircraft_type': self.aircraft_type,
            'total_fuel_kg': round(self.total_fuel_burned, 2),
            'total_co2_kg': round(self.total_co2_emitted, 2),
            'approach_fuel': round(self.phase_fuel_burned.get('approach', 0), 2),
            'taxi_fuel': round(self.phase_fuel_burned.get('taxi', 0), 2),
            'takeoff_fuel': round(self.phase_fuel_burned.get('takeoff', 0), 2),
            'climb_fuel': round(self.phase_fuel_burned.get('climb', 0), 2),
            'efficiency_score': round(self.efficiency_score, 1),
            'phase_durations': {k: round(v, 1) for k, v in self.phase_durations.items()}
        }


class FuelEmissionTracker:
    """Central system tracking all aircraft fuel and emissions"""
    
    def __init__(self):
        self.active_trackers = {}  # flight_id -> FlightFuelTracker
        self.completed_flights = deque(maxlen=200)  # Historical data
        
        # Aggregate statistics
        self.total_fuel_burned = 0.0
        self.total_co2_emitted = 0.0
        self.flights_tracked = 0
        
        # Airline/type comparisons
        self.airline_stats = defaultdict(lambda: {'fuel': 0, 'co2': 0, 'flights': 0})
        self.aircraft_type_stats = defaultdict(lambda: {'fuel': 0, 'co2': 0, 'flights': 0})
    
    def start_tracking(self, flight_id, aircraft_type, airline=None):
        """Start tracking a new flight"""
        if flight_id in self.active_trackers:
            return  # Already tracking
        
        tracker = FlightFuelTracker(flight_id, aircraft_type)
        self.active_trackers[flight_id] = tracker
        return tracker
    
    def update_flight(self, flight_id, current_state):
        """Update flight phase"""
        tracker = self.active_trackers.get(flight_id)
        if tracker:
            tracker.update(current_state)
    
    def complete_flight(self, flight_id, airline=None):
        """Mark flight as complete and archive data"""
        tracker = self.active_trackers.pop(flight_id, None)
        if not tracker:
            return None
        
        # Finalize tracking
        if tracker.current_phase:
            tracker.end_phase()
        
        tracker.calculate_efficiency_score()
        summary = tracker.get_summary()
        
        # Update aggregates
        self.total_fuel_burned += tracker.total_fuel_burned
        self.total_co2_emitted += tracker.total_co2_emitted
        self.flights_tracked += 1
        
        # Update airline stats
        if airline:
            self.airline_stats[airline]['fuel'] += tracker.total_fuel_burned
            self.airline_stats[airline]['co2'] += tracker.total_co2_emitted
            self.airline_stats[airline]['flights'] += 1
        
        # Update aircraft type stats
        self.aircraft_type_stats[tracker.aircraft_type]['fuel'] += tracker.total_fuel_burned
        self.aircraft_type_stats[tracker.aircraft_type]['co2'] += tracker.total_co2_emitted
        self.aircraft_type_stats[tracker.aircraft_type]['flights'] += 1
        
        # Archive
        self.completed_flights.append(summary)
        
        return summary
    
    def get_active_flight_data(self, flight_id):
        """Get current data for active flight"""
        tracker = self.active_trackers.get(flight_id)
        return tracker.get_summary() if tracker else None
    
    def get_dashboard_data(self):
        """Get data for emission dashboard"""
        # Top polluting airlines
        airline_rankings = sorted(
            [(airline, stats['co2'], stats['flights']) 
             for airline, stats in self.airline_stats.items()],
            key=lambda x: x[1],
            reverse=True
        )[:10]
        
        # Most efficient aircraft types
        type_efficiency = []
        for ac_type, stats in self.aircraft_type_stats.items():
            if stats['flights'] > 0:
                avg_fuel = stats['fuel'] / stats['flights']
                avg_co2 = stats['co2'] / stats['flights']
                type_efficiency.append((ac_type, avg_fuel, avg_co2, stats['flights']))
        type_efficiency.sort(key=lambda x: x[1])  # Sort by avg fuel
        
        # Recent flight efficiency
        recent_efficiency = []
        for flight in list(self.completed_flights)[-20:]:
            recent_efficiency.append({
                'id': flight['flight_id'],
                'fuel': flight['total_fuel_kg'],
                'co2': flight['total_co2_kg'],
                'score': flight['efficiency_score']
            })
        
        return {
            'total_fuel_kg': round(self.total_fuel_burned, 2),
            'total_co2_kg': round(self.total_co2_emitted, 2),
            'total_co2_tons': round(self.total_co2_emitted / 1000, 2),
            'flights_tracked': self.flights_tracked,
            'avg_fuel_per_flight': round(self.total_fuel_burned / max(1, self.flights_tracked), 2),
            'avg_co2_per_flight': round(self.total_co2_emitted / max(1, self.flights_tracked), 2),
            'airline_rankings': airline_rankings,
            'type_efficiency': type_efficiency[:10],
            'recent_flights': recent_efficiency
        }
    
    def get_statistics(self):
        """Get summary statistics"""
        return {
            'active_flights': len(self.active_trackers),
            'completed_flights': len(self.completed_flights),
            'total_fuel_burned_kg': round(self.total_fuel_burned, 2),
            'total_co2_emitted_kg': round(self.total_co2_emitted, 2),
            'total_co2_emitted_tons': round(self.total_co2_emitted / 1000, 3),
            'airlines_tracked': len(self.airline_stats),
            'aircraft_types': len(self.aircraft_type_stats)
        }
