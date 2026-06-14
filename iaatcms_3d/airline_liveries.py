"""
Airline Livery Manager for IAATCMS
Assigns real airline liveries and brand colors to aircraft
"""

import random

# Real airline livery database
AIRLINE_LIVERIES = {
    'IndiGo': {
        'primary_color': (0, 32, 96),  # Navy blue
        'secondary_color': (255, 255, 255),  # White
        'accent_color': (230, 0, 126),  # Magenta
        'code': '6E',
        'country': 'India',
        'icon_color': (0, 32, 96)
    },
    'Air India': {
        'primary_color': (229, 36, 25),  # Red
        'secondary_color': (255, 255, 255),
        'accent_color': (255, 153, 0),  # Orange (maharaja)
        'code': 'AI',
        'country': 'India',
        'icon_color': (229, 36, 25)
    },
    'Vistara': {
        'primary_color': (114, 45, 145),  # Purple
        'secondary_color': (255, 215, 0),  # Gold
        'accent_color': (255, 255, 255),
        'code': 'UK',
        'country': 'India',
        'icon_color': (114, 45, 145)
    },
    'SpiceJet': {
        'primary_color': (230, 0, 0),  # Bright red
        'secondary_color': (255, 255, 255),
        'accent_color': (255, 204, 0),  # Yellow
        'code': 'SG',
        'country': 'India',
        'icon_color': (230, 0, 0)
    },
    'Emirates': {
        'primary_color': (214, 0, 28),  # Red
        'secondary_color': (255, 255, 255),
        'accent_color': (184, 134, 11),  # Gold
        'code': 'EK',
        'country': 'UAE',
        'icon_color': (214, 0, 28)
    },
    'Qatar Airways': {
        'primary_color': (97, 15, 43),  # Maroon
        'secondary_color': (255, 255, 255),
        'accent_color': (128, 128, 128),  # Silver
        'code': 'QR',
        'country': 'Qatar',
        'icon_color': (97, 15, 43)
    },
    'Lufthansa': {
        'primary_color': (5, 32, 73),  # Dark blue
        'secondary_color': (255, 204, 0),  # Yellow
        'accent_color': (255, 255, 255),
        'code': 'LH',
        'country': 'Germany',
        'icon_color': (5, 32, 73)
    },
    'British Airways': {
        'primary_color': (26, 35, 126),  # Navy
        'secondary_color': (220, 36, 31),  # Red
        'accent_color': (255, 255, 255),
        'code': 'BA',
        'country': 'UK',
        'icon_color': (26, 35, 126)
    },
    'Singapore Airlines': {
        'primary_color': (1, 43, 94),  # Navy blue
        'secondary_color': (251, 176, 64),  # Gold
        'accent_color': (255, 255, 255),
        'code': 'SQ',
        'country': 'Singapore',
        'icon_color': (1, 43, 94)
    },
    'Etihad': {
        'primary_color': (153, 102, 51),  # Sand/gold
        'secondary_color': (255, 255, 255),
        'accent_color': (0, 0, 0),
        'code': 'EY',
        'country': 'UAE',
        'icon_color': (153, 102, 51)
    },
    'ANA': {
        'primary_color': (0, 45, 114),  # Blue
        'secondary_color': (255, 255, 255),
        'accent_color': (0, 120, 215),  # Light blue
        'code': 'NH',
        'country': 'Japan',
        'icon_color': (0, 45, 114)
    },
    'Turkish Airlines': {
        'primary_color': (198, 12, 48),  # Red
        'secondary_color': (255, 255, 255),
        'accent_color': (128, 128, 128),
        'code': 'TK',
        'country': 'Turkey',
        'icon_color': (198, 12, 48)
    },
    'Thai Airways': {
        'primary_color': (76, 40, 130),  # Purple
        'secondary_color': (255, 215, 0),  # Gold
        'accent_color': (255, 255, 255),
        'code': 'TG',
        'country': 'Thailand',
        'icon_color': (76, 40, 130)
    },
    'Cathay Pacific': {
        'primary_color': (0, 105, 92),  # Teal
        'secondary_color': (255, 255, 255),
        'accent_color': (184, 134, 11),  # Gold
        'code': 'CX',
        'country': 'Hong Kong',
        'icon_color': (0, 105, 92)
    },
    'KLM': {
        'primary_color': (0, 161, 222),  # Sky blue
        'secondary_color': (255, 255, 255),
        'accent_color': (0, 45, 114),  # Dark blue
        'code': 'KL',
        'country': 'Netherlands',
        'icon_color': (0, 161, 222)
    },
    'Air France': {
        'primary_color': (0, 38, 119),  # Navy
        'secondary_color': (237, 28, 36),  # Red
        'accent_color': (255, 255, 255),
        'code': 'AF',
        'country': 'France',
        'icon_color': (0, 38, 119)
    }
}


class AirlineLiveryManager:
    """Manages airline assignments and livery rendering"""
    
    def __init__(self):
        self.flight_airlines = {}  # flight_id -> airline_name
        self.airline_fleet_counts = {airline: 0 for airline in AIRLINE_LIVERIES}
        
    def assign_airline(self, flight_id, airline_name=None):
        """Assign airline to flight"""
        if airline_name and airline_name not in AIRLINE_LIVERIES:
            airline_name = None
        
        if not airline_name:
            # Random assignment with realistic distribution
            weights = {
                'IndiGo': 20,
                'Air India': 15,
                'Vistara': 10,
                'SpiceJet': 10,
                'Emirates': 8,
                'Qatar Airways': 7,
                'Lufthansa': 6,
                'British Airways': 5,
                'Singapore Airlines': 5,
                'Etihad': 4,
                'ANA': 3,
                'Turkish Airlines': 3,
                'Thai Airways': 2,
                'Cathay Pacific': 2,
                'KLM': 2,
                'Air France': 2
            }
            
            airlines = list(weights.keys())
            probabilities = [weights[a] for a in airlines]
            total = sum(probabilities)
            probabilities = [p / total for p in probabilities]
            
            airline_name = random.choices(airlines, weights=probabilities)[0]
        
        self.flight_airlines[flight_id] = airline_name
        self.airline_fleet_counts[airline_name] += 1
        
        return airline_name
    
    def get_airline(self, flight_id):
        """Get assigned airline for flight"""
        return self.flight_airlines.get(flight_id)
    
    def get_livery(self, flight_id):
        """Get livery configuration for flight"""
        airline = self.flight_airlines.get(flight_id)
        if airline and airline in AIRLINE_LIVERIES:
            return AIRLINE_LIVERIES[airline]
        
        # Default livery (white)
        return {
            'primary_color': (255, 255, 255),
            'secondary_color': (128, 128, 128),
            'accent_color': (0, 0, 0),
            'code': 'XX',
            'country': 'Unknown',
            'icon_color': (128, 128, 128)
        }
    
    def get_aircraft_color(self, flight_id):
        """Get primary color for aircraft rendering"""
        livery = self.get_livery(flight_id)
        return livery['primary_color']
    
    def get_icon_color(self, flight_id):
        """Get color for 2D icon"""
        livery = self.get_livery(flight_id)
        return livery['icon_color']
    
    def release_airline(self, flight_id):
        """Release airline assignment when flight completes"""
        airline = self.flight_airlines.pop(flight_id, None)
        if airline and airline in self.airline_fleet_counts:
            self.airline_fleet_counts[airline] = max(0, self.airline_fleet_counts[airline] - 1)
    
    def get_fleet_statistics(self):
        """Get airline fleet distribution"""
        active_airlines = {
            airline: count 
            for airline, count in self.airline_fleet_counts.items() 
            if count > 0
        }
        
        sorted_airlines = sorted(active_airlines.items(), key=lambda x: x[1], reverse=True)
        
        return {
            'active_airlines': len(active_airlines),
            'total_aircraft': sum(active_airlines.values()),
            'distribution': sorted_airlines
        }
    
    def get_all_airlines(self):
        """Get list of all available airlines"""
        return list(AIRLINE_LIVERIES.keys())
