
from __future__ import annotations

from itertools import combinations

from .models import AspectObservation, PlanetPosition


DEFAULT_ASPECTS = (0.0, 60.0, 90.0, 120.0, 180.0)

STATIONARY_TOLERANCE_DEGREES = 1e-8


def angular_separation(a: float, b: float) -> float:
    d = abs((a - b) % 360.0)
    return min(d, 360.0 - d)


def is_node(position: PlanetPosition) -> bool:
    return position.node_model in ("mean", "true")


def eligible_aspect_pairs(positions: list[PlanetPosition]):
    """
    Yield eligible pairs.

    Rules:
    - Classical planet versus classical planet: allowed.
    - Mean node versus classical planet: allowed.
    - True node versus classical planet: allowed.
    - Node versus node: excluded.
    - Mean node versus True node: excluded.
    """
    for a, b in combinations(sorted(positions, key=lambda p: p.planet), 2):
        a_node = is_node(a)
        b_node = is_node(b)

        if a_node and b_node:
            continue

        if a_node:
            model = a.node_model
        elif b_node:
            model = b.node_model
        else:
            model = "not_applicable"

        yield a, b, model


def calculate_aspects(
    positions: list[PlanetPosition],
    lookahead_positions: list[PlanetPosition],
    orb: float = 3.0,
    angles: tuple[float, ...] = DEFAULT_ASPECTS,
) -> list[AspectObservation]:

    if orb < 0:
        raise ValueError("Aspect orb cannot be negative.")

    now = {p.planet: p for p in positions}
    later = {p.planet: p for p in lookahead_positions}

    if now.keys() != later.keys():
        raise ValueError(
            "Current and lookahead position sets must contain identical planets."
        )

    result = []

    for a, b, model in eligible_aspect_pairs(positions):

        an = later[a.planet]
        bn = later[b.planet]

        separation = angular_separation(
            a.longitude_sidereal,
            b.longitude_sidereal,
        )

        relative_speed = (
            a.speed_longitude_deg_day
            - b.speed_longitude_deg_day
        )

        for angle in angles:

            current_error = abs(separation - angle)

            if current_error > orb:
                continue

            future_separation = angular_separation(
                an.longitude_sidereal,
                bn.longitude_sidereal,
            )

            future_error = abs(future_separation - angle)

            error_change = future_error - current_error

            if abs(error_change) <= STATIONARY_TOLERANCE_DEGREES:
                status = "stationary"
            elif error_change < 0:
                status = "applying"
            else:
                status = "separating"

            result.append(
                AspectObservation(
                    timestamp_utc=a.timestamp_utc,
                    planet_a=a.planet,
                    planet_b=b.planet,
                    aspect_angle=angle,
                    separation_degrees=separation,
                    orb_degrees=current_error,
                    applying=(status == "applying"),
                    relative_speed_deg_day=relative_speed,
                    node_model=model,
                    motion_status=status,
                )
            )

    return result
