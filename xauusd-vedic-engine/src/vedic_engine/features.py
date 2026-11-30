from __future__ import annotations
from datetime import datetime, timedelta
from .ephemeris import SwissEphemeris
from .planets import calculate_positions
from .aspects import calculate_aspects
from .lunar import lunar_phase

def feature_snapshot(engine: SwissEphemeris, dt: datetime, aspect_orb: float = 3.0,
                     applying_lookahead_minutes: int = 5) -> tuple[list[dict], list[dict], dict]:
    if dt.tzinfo is None:
        raise ValueError("Datetime must be timezone-aware")
    positions=calculate_positions(engine,dt,True)
    later=calculate_positions(engine,dt+timedelta(minutes=applying_lookahead_minutes),True)
    aspects=calculate_aspects(positions,later,orb=aspect_orb)
    return ([p.to_dict() for p in positions], [a.to_dict() for a in aspects], lunar_phase(engine,dt))
