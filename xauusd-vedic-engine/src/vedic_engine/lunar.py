
from __future__ import annotations

from datetime import datetime
from math import cos, radians

from .planets import positions_at
from .ephemeris import SwissEphemeris


def lunar_phase(engine: SwissEphemeris, dt: datetime) -> dict:

    if dt.tzinfo is None:
        raise ValueError("Datetime must be timezone-aware.")

    positions = positions_at(
        engine,
        dt,
        include_true_node=False,
    )

    elongation = (
        positions["MOON"].longitude_sidereal
        - positions["SUN"].longitude_sidereal
    ) % 360.0

    illumination = (
        1.0 - cos(radians(elongation))
    ) / 2.0

    if elongation < 22.5 or elongation >= 337.5:
        bucket = "new"
    elif elongation < 67.5:
        bucket = "waxing_crescent"
    elif elongation < 112.5:
        bucket = "first_quarter"
    elif elongation < 157.5:
        bucket = "waxing_gibbous"
    elif elongation < 202.5:
        bucket = "full"
    elif elongation < 247.5:
        bucket = "waning_gibbous"
    elif elongation < 292.5:
        bucket = "last_quarter"
    else:
        bucket = "waning_crescent"

    return {
        "timestamp_utc": dt.isoformat(),
        "elongation_degrees": elongation,
        "phase_angle_degrees": elongation,
        "illumination_fraction": illumination,
        "phase_bucket": bucket,
        "illumination_method": "geometric_elongation_approximation",
    }
