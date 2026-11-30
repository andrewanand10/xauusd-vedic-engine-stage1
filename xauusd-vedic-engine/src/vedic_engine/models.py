
from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class PlanetPosition:
    timestamp_utc: datetime
    planet: str
    node_model: str
    longitude_sidereal: float
    longitude_tropical: float
    latitude: float
    distance_au: float
    speed_longitude_deg_day: float
    retrograde: bool
    sign_index: int
    sign_name: str
    sign_degree: float
    nakshatra_index: int
    nakshatra_name: str
    nakshatra_pada: int
    ayanamsa_degrees: float
    ephemeris_source: str

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["timestamp_utc"] = self.timestamp_utc.isoformat()
        return d


@dataclass(frozen=True)
class AspectObservation:
    timestamp_utc: datetime
    planet_a: str
    planet_b: str
    aspect_angle: float
    separation_degrees: float
    orb_degrees: float
    applying: bool
    relative_speed_deg_day: float
    node_model: str
    motion_status: str = "unknown"

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["timestamp_utc"] = self.timestamp_utc.isoformat()
        return d
