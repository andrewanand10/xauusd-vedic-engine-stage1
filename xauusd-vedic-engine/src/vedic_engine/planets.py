from __future__ import annotations
from datetime import datetime, timedelta
import swisseph as swe
from .ephemeris import SwissEphemeris, SIGNS, NAKSHATRAS
from .models import PlanetPosition

BODY_IDS = {
    "SUN": swe.SUN, "MOON": swe.MOON, "MERCURY": swe.MERCURY,
    "VENUS": swe.VENUS, "MARS": swe.MARS, "JUPITER": swe.JUPITER,
    "SATURN": swe.SATURN,
}

def _nakshatra(longitude: float) -> tuple[int, str, int]:
    span = 360.0 / 27.0
    idx = int(longitude // span)
    within = longitude - idx * span
    pada = min(4, int(within / (span / 4.0)) + 1)
    return idx, NAKSHATRAS[idx], pada

def _position(engine: SwissEphemeris, dt: datetime, name: str, body: int, node_model: str) -> PlanetPosition:
    sid, source, ayanamsa = engine.calculate(dt, body, True)
    trop, _, _ = engine.calculate(dt, body, False)
    lon = float(sid[0] % 360.0)
    sign_idx = int(lon // 30.0)
    nak_idx, nak_name, pada = _nakshatra(lon)
    speed = float(sid[3])
    return PlanetPosition(
        timestamp_utc=dt.astimezone(__import__('datetime').timezone.utc), planet=name,
        node_model=node_model, longitude_sidereal=lon,
        longitude_tropical=float(trop[0] % 360.0), latitude=float(sid[1]),
        distance_au=float(sid[2]), speed_longitude_deg_day=speed,
        retrograde=speed < 0, sign_index=sign_idx, sign_name=SIGNS[sign_idx],
        sign_degree=lon % 30.0, nakshatra_index=nak_idx,
        nakshatra_name=nak_name, nakshatra_pada=pada,
        ayanamsa_degrees=ayanamsa, ephemeris_source=source)

def calculate_positions(engine: SwissEphemeris, dt: datetime, include_true_node: bool = True) -> list[PlanetPosition]:
    if dt.tzinfo is None:
        raise ValueError("Datetime must be timezone-aware")
    rows = [_position(engine, dt, name, body, "not_applicable") for name, body in BODY_IDS.items()]
    node_sets = [("mean", swe.MEAN_NODE)]
    if include_true_node:
        node_sets.append(("true", swe.TRUE_NODE))
    for model, body in node_sets:
        rahu = _position(engine, dt, f"RAHU_{model.upper()}", body, model)
        # Ketu is the exactly opposite point; angular speed is identical.
        from dataclasses import replace
        ketu_lon = (rahu.longitude_sidereal + 180.0) % 360.0
        ketu_trop = (rahu.longitude_tropical + 180.0) % 360.0
        sign_idx = int(ketu_lon // 30.0)
        ni, nn, np = _nakshatra(ketu_lon)
        ketu = replace(rahu, planet=f"KETU_{model.upper()}", longitude_sidereal=ketu_lon,
                       longitude_tropical=ketu_trop, sign_index=sign_idx,
                       sign_name=SIGNS[sign_idx], sign_degree=ketu_lon % 30.0,
                       nakshatra_index=ni, nakshatra_name=nn, nakshatra_pada=np)
        rows.extend([rahu, ketu])
    return rows

def positions_at(engine: SwissEphemeris, dt: datetime, include_true_node: bool = True) -> dict[str, PlanetPosition]:
    return {p.planet: p for p in calculate_positions(engine, dt, include_true_node)}
