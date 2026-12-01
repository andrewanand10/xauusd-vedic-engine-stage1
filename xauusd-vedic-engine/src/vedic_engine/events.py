
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Callable

from .ephemeris import SwissEphemeris
from .planets import positions_at
from .aspects import angular_separation, eligible_aspect_pairs


EVENT_COLUMNS = [
    "event_type",
    "event_key",
    "timestamp_utc",
    "planet_a",
    "planet_b",
    "target_degrees",
    "observed_degrees",
    "node_model",
    "details",
]


# ---------------------------------------------------------
# GENERAL ROOT-FINDING
# ---------------------------------------------------------

def _bisect_crossing(
    fn: Callable[[datetime], float],
    left: datetime,
    right: datetime,
    iterations: int = 50,
) -> datetime:

    fl = fn(left)
    fr = fn(right)

    if fl == 0:
        return left

    if fr == 0:
        return right

    if fl * fr > 0:
        raise ValueError("The supplied interval does not bracket a crossing.")

    for _ in range(iterations):
        if (right - left) <= timedelta(microseconds=1):
            break

        mid = left + (right - left) / 2
        fm = fn(mid)

        if fm == 0:
            return mid

        if fl * fm < 0:
            right = mid
            fr = fm
        else:
            left = mid
            fl = fm

    return left + (right - left) / 2


# ---------------------------------------------------------
# SIGN INGRESSES
# ---------------------------------------------------------

def scan_ingresses(
    engine: SwissEphemeris,
    start: datetime,
    end: datetime,
    step: timedelta = timedelta(hours=1),
) -> list[dict]:

    if start.tzinfo is None or end.tzinfo is None or end <= start:
        raise ValueError(
            "start/end must be timezone-aware and end must follow start."
        )

    if step.total_seconds() <= 0:
        raise ValueError("Step must be positive.")

    events = []
    t = start.astimezone(timezone.utc)
    end = end.astimezone(timezone.utc)

    prev = positions_at(engine, t, include_true_node=True)

    while t < end:
        next_t = min(t + step, end)

        current = positions_at(
            engine,
            next_t,
            include_true_node=True,
        )

        for name, p0 in prev.items():
            p1 = current[name]

            delta = (
                (p1.longitude_sidereal - p0.longitude_sidereal + 180.0)
                % 360.0
            ) - 180.0

            if abs(delta) < 1e-12:
                continue

            boundary_index = int(p0.longitude_sidereal // 30.0)

            if delta > 0:
                boundary = (boundary_index + 1) * 30.0

                crossed = (
                    p0.longitude_sidereal < boundary
                    <= p0.longitude_sidereal + delta
                )
            else:
                boundary = boundary_index * 30.0

                crossed = (
                    p0.longitude_sidereal > boundary
                    >= p0.longitude_sidereal + delta
                )

            if not crossed:
                continue

            def boundary_error(x: datetime) -> float:
                longitude = positions_at(
                    engine,
                    x,
                    include_true_node=True,
                )[name].longitude_sidereal

                return (
                    (longitude - boundary + 180.0) % 360.0
                ) - 180.0

            when = _bisect_crossing(
                boundary_error,
                t,
                next_t,
            )

            events.append({
                "event_type": "SIGN_INGRESS",
                "event_key": f"{name}:{boundary % 360.0:.0f}",
                "timestamp_utc": when.isoformat(),
                "planet_a": name,
                "planet_b": None,
                "target_degrees": boundary % 360.0,
                "observed_degrees": boundary % 360.0,
                "node_model": p0.node_model,
                "details": (
                    f"Ingress at sidereal longitude "
                    f"{boundary % 360.0:.0f} degrees"
                ),
            })

        t = next_t
        prev = current

    return events


# ---------------------------------------------------------
# ASPECT PROXIMITY SCANNER
# ---------------------------------------------------------

def scan_aspect_proximities(
    engine: SwissEphemeris,
    start: datetime,
    end: datetime,
    step: timedelta = timedelta(minutes=5),
    orb: float = 3.0,
    angles: tuple[float, ...] = (0, 60, 90, 120, 180),
) -> list[dict]:

    if start.tzinfo is None or end.tzinfo is None or end <= start:
        raise ValueError(
            "start/end must be timezone-aware and end must follow start."
        )

    if step.total_seconds() <= 0:
        raise ValueError("Step must be positive.")

    if orb < 0:
        raise ValueError("Aspect orb cannot be negative.")

    output = []
    t = start.astimezone(timezone.utc)
    end = end.astimezone(timezone.utc)

    while t <= end:
        positions = list(
            positions_at(engine, t, include_true_node=True).values()
        )

        for a, b, model in eligible_aspect_pairs(positions):
            separation = angular_separation(
                a.longitude_sidereal,
                b.longitude_sidereal,
            )

            relative_speed = (
                a.speed_longitude_deg_day
                - b.speed_longitude_deg_day
            )

            for angle in angles:
                error = abs(separation - angle)

                if error > orb:
                    continue

                output.append({
                    "event_type": "ASPECT_PROXIMITY",
                    "event_key": f"{a.planet}:{b.planet}:{angle}",
                    "timestamp_utc": t.isoformat(),
                    "planet_a": a.planet,
                    "planet_b": b.planet,
                    "target_degrees": angle,
                    "observed_degrees": separation,
                    "node_model": model,
                    "details": (
                        f"orb={error:.6f}; "
                        f"relative_speed={relative_speed:.6f}"
                    ),
                })

        t += step

    return output


# ---------------------------------------------------------
# RETROGRADE STATION DETECTION
# ---------------------------------------------------------

STATION_PLANETS = (
    "MERCURY",
    "VENUS",
    "MARS",
    "JUPITER",
    "SATURN",
    "RAHU_TRUE",
)

# Recursion stops when the remaining interval is shorter than this.
# Intervals this small cannot hide two distinct planetary stations.
_MIN_RECURSIVE_INTERVAL = timedelta(minutes=15)

# For RAHU_TRUE, sidereal speed oscillates around ~0.05 deg/day and can briefly
# graze zero for <1 hour inside a 6-hour step.  Intervals with step > 6h are
# first subdivided, and near-zero intervals (<= 0.01 deg/day at either end) are
# recursively probed down to _MIN_RECURSIVE_INTERVAL.
_RAHU_MAX_TOP_INTERVAL = timedelta(hours=6)
_RAHU_NEAR_ZERO_SPEED = 0.01


def _speed_at(
    engine: SwissEphemeris,
    planet: str,
    dt: datetime,
) -> float:

    positions = positions_at(
        engine,
        dt,
        include_true_node=True,
    )

    if planet not in positions:
        raise ValueError(f"Planet not available: {planet}")

    return float(positions[planet].speed_longitude_deg_day)


def _longitude_at(
    engine: SwissEphemeris,
    planet: str,
    dt: datetime,
) -> float:

    positions = positions_at(
        engine,
        dt,
        include_true_node=True,
    )

    if planet not in positions:
        raise ValueError(f"Planet not available: {planet}")

    return float(positions[planet].longitude_sidereal)


def _bisect_speed_zero(
    engine: SwissEphemeris,
    planet: str,
    left: datetime,
    right: datetime,
    iterations: int = 60,
) -> datetime:
    """
    Refine a speed-zero crossing.

    Refinement stops when the time bracket reaches
    datetime's practical microsecond resolution.
    """

    f_left = _speed_at(engine, planet, left)
    f_right = _speed_at(engine, planet, right)

    if f_left == 0:
        return left

    if f_right == 0:
        return right

    if f_left * f_right > 0:
        raise ValueError("Interval does not bracket a station.")

    for _ in range(iterations):
        if (right - left) <= timedelta(microseconds=1):
            break

        middle = left + (right - left) / 2
        f_middle = _speed_at(engine, planet, middle)

        if f_middle == 0:
            return middle

        if f_left * f_middle < 0:
            right = middle
            f_right = f_middle
        else:
            left = middle
            f_left = f_middle

    return left + (right - left) / 2


def _angular_difference(a: float, b: float) -> float:
    """Return signed shortest angular difference from a to b."""

    return ((b - a + 180.0) % 360.0) - 180.0


def _validate_station(
    engine: SwissEphemeris,
    planet: str,
    station_time: datetime,
    direction: str,
    probe: timedelta,
) -> tuple[bool, float, float, float]:
    """
    Validate a station using speed signs and longitude movement.

    Direct station:
        speed negative -> positive
        longitude decreases -> increases
        local minimum

    Retrograde station:
        speed positive -> negative
        longitude increases -> decreases
        local maximum
    """

    before_time = station_time - probe
    after_time = station_time + probe

    before_speed = _speed_at(engine, planet, before_time)
    station_speed = _speed_at(engine, planet, station_time)
    after_speed = _speed_at(engine, planet, after_time)

    before_lon = _longitude_at(engine, planet, before_time)
    station_lon = _longitude_at(engine, planet, station_time)
    after_lon = _longitude_at(engine, planet, after_time)

    movement_before = _angular_difference(before_lon, station_lon)
    movement_after = _angular_difference(station_lon, after_lon)

    if direction == "STATION_DIRECT":
        valid = (
            before_speed < 0
            and after_speed > 0
            and movement_before < 0
            and movement_after > 0
        )

    elif direction == "STATION_RETROGRADE":
        valid = (
            before_speed > 0
            and after_speed < 0
            and movement_before > 0
            and movement_after < 0
        )

    else:
        raise ValueError(f"Unknown station direction: {direction}")

    return (
        valid,
        before_speed,
        after_speed,
        station_speed,
    )


def _emit_bracketed_station(
    engine: SwissEphemeris,
    planet: str,
    left: datetime,
    right: datetime,
    speed_left: float,
    verification_probe: timedelta,
    events_out: list[dict],
) -> None:
    """Bisect, validate, and append one bracketed station crossing."""
    direction = "STATION_DIRECT" if speed_left < 0 else "STATION_RETROGRADE"
    station_time = _bisect_speed_zero(engine, planet, left, right)

    # Keep the probe strictly inside the bracket and <= 30 min so adjacent
    # close stations are not straddled, while still rejecting sub-minute glitches.
    probe = min(
        verification_probe,
        (right - left) / 4,
        timedelta(minutes=30),
    )

    valid, before_speed, after_speed, station_speed = _validate_station(
        engine, planet, station_time, direction, probe,
    )
    if not valid:
        return

    station_position = positions_at(
        engine, station_time, include_true_node=True,
    )[planet]

    events_out.append({
        "event_type": "RETROGRADE_STATION",
        "event_key": f"{planet}:{direction}",
        "timestamp_utc": station_time.isoformat(),
        "planet_a": planet,
        "planet_b": None,
        "target_degrees": None,
        "observed_degrees": station_position.longitude_sidereal,
        "node_model": station_position.node_model,
        "details": (
            f"{direction}; "
            f"speed_before={before_speed:.12f}; "
            f"speed_after={after_speed:.12f}; "
            f"station_speed={station_speed:.12f}; "
            f"longitude_validation=passed; "
            f"probe_seconds={probe.total_seconds():.1f}"
        ),
    })


def _scan_interval_for_stations(
    engine: SwissEphemeris,
    planet: str,
    left: datetime,
    right: datetime,
    speed_left: float,
    speed_right: float,
    verification_probe: timedelta,
    events_out: list[dict],
) -> None:
    """
    Recursively scan [left, right] for speed-zero crossings.

    If the endpoints bracket a sign change, bisect and validate directly
    (regardless of interval width, so fine step sizes such as 5 minutes work).

    When both endpoints share the same sign, the midpoint is probed:
    - If the midpoint has the opposite sign, both halves are scanned.
    - For RAHU_TRUE, intervals wider than _RAHU_MAX_TOP_INTERVAL (6h) or
      near zero speed (<= _RAHU_NEAR_ZERO_SPEED) are recursively subdivided
      down to _MIN_RECURSIVE_INTERVAL (15 min) so brief <1h grazing
      excursions are still detected.
    """
    if speed_left * speed_right < 0:
        _emit_bracketed_station(
            engine, planet, left, right, speed_left,
            verification_probe, events_out,
        )
        return

    span = right - left
    if span < _MIN_RECURSIVE_INTERVAL:
        return

    mid = left + span / 2
    speed_mid = _speed_at(engine, planet, mid)

    opposite_midpoint = speed_mid * speed_left < 0
    rahu_needs_subdivision = (
        planet == "RAHU_TRUE"
        and (
            span > _RAHU_MAX_TOP_INTERVAL
            or min(abs(speed_left), abs(speed_mid), abs(speed_right)) <= _RAHU_NEAR_ZERO_SPEED
        )
    )

    if opposite_midpoint or rahu_needs_subdivision:
        _scan_interval_for_stations(
            engine, planet, left, mid,
            speed_left, speed_mid, verification_probe, events_out,
        )
        _scan_interval_for_stations(
            engine, planet, mid, right,
            speed_mid, speed_right, verification_probe, events_out,
        )


def scan_retrograde_stations(
    engine: SwissEphemeris,
    start: datetime,
    end: datetime,
    step: timedelta = timedelta(hours=6),
    planet_names: tuple[str, ...] = STATION_PLANETS,
    verification_probe: timedelta | None = None,
) -> list[dict]:
    """
    Detect direct/retrograde direction changes.

    Positive-to-negative speed:
        STATION_RETROGRADE

    Negative-to-positive speed:
        STATION_DIRECT

    Candidate timestamps are refined by bisection and
    independently checked using longitude movement.

    Mean Rahu is intentionally excluded.
    True Ketu is omitted because it duplicates True Rahu's
    opposite-point station timing.
    """

    if start.tzinfo is None or end.tzinfo is None or end <= start:
        raise ValueError(
            "start/end must be timezone-aware and end must follow start."
        )

    if step.total_seconds() <= 0:
        raise ValueError("Step must be positive.")

    if verification_probe is not None and verification_probe.total_seconds() <= 0:
        raise ValueError("Verification probe must be positive.")

    if not planet_names:
        return []

    start = start.astimezone(timezone.utc)
    end = end.astimezone(timezone.utc)

    events = []

    t = start
    previous = positions_at(
        engine,
        t,
        include_true_node=True,
    )

    for name in planet_names:
        if name not in previous:
            raise ValueError(f"Planet not available: {name}")

    while t < end:
        next_t = min(t + step, end)

        current = positions_at(
            engine,
            next_t,
            include_true_node=True,
        )

        for name in planet_names:
            speed_left = float(previous[name].speed_longitude_deg_day)
            speed_right = float(current[name].speed_longitude_deg_day)

            probe = verification_probe or min(
                step / 10,
                timedelta(minutes=30),
            )

            _scan_interval_for_stations(
                engine, name, t, next_t,
                speed_left, speed_right, probe, events,
            )

        t = next_t
        previous = current

    events.sort(key=lambda item: item["timestamp_utc"])

    return events
