
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Callable

from .ephemeris import SIGNS, SwissEphemeris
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

_INGRESS_SAMPLE_CAP = timedelta(minutes=15)


def _emit_sign_ingress(
    engine: SwissEphemeris,
    name: str,
    left: datetime,
    right: datetime,
    lon_left: float,
    lon_right: float,
    events_out: list[dict],
) -> None:
    """Detect, bisect, and emit a single sign-boundary ingress in [left, right]."""
    sign_left = int((lon_left % 360.0) // 30.0)
    sign_right = int((lon_right % 360.0) // 30.0)
    if sign_left == sign_right:
        return

    delta = ((lon_right - lon_left + 180.0) % 360.0) - 180.0
    if abs(delta) < 1e-12:
        return

    if delta > 0:
        direction = "FORWARD"
        boundary = ((sign_left + 1) * 30.0) % 360.0
    else:
        direction = "RETROGRADE"
        boundary = (sign_left * 30.0) % 360.0

    def boundary_error(x: datetime) -> float:
        longitude = positions_at(
            engine,
            x,
            include_true_node=True,
        )[name].longitude_sidereal
        return ((longitude - boundary + 180.0) % 360.0) - 180.0

    when = _bisect_crossing(boundary_error, left, right)
    pos_when = positions_at(engine, when, include_true_node=True)[name]

    previous_sign = SIGNS[sign_left]
    new_sign = SIGNS[sign_right]

    events_out.append({
        "event_type": "SIGN_INGRESS",
        "event_key": f"{name}:{new_sign}:{direction}",
        "timestamp_utc": when.isoformat(),
        "planet_a": name,
        "planet_b": None,
        "target_degrees": boundary,
        "observed_degrees": float(pos_when.longitude_sidereal),
        "node_model": pos_when.node_model,
        "previous_sign": previous_sign,
        "new_sign": new_sign,
        "direction": direction,
        "details": (
            f"{direction}; {previous_sign} -> {new_sign}; "
            f"boundary={boundary:.0f}; "
            f"observed={pos_when.longitude_sidereal:.9f}"
        ),
    })


def scan_ingresses(
    engine: SwissEphemeris,
    start: datetime,
    end: datetime,
    step: timedelta = timedelta(hours=1),
    planet_names: tuple[str, ...] | None = None,
) -> list[dict]:
    """
    Detect sidereal zodiac-sign ingresses across [start, end].

    Internal sampling is capped at 15 minutes (_INGRESS_SAMPLE_CAP) and padded
    by one sample interval before start and after end so crossings exactly on
    interval boundaries are bracketed without duplicates. Exact-boundary
    samples (longitude % 30 == 0) are skipped while retaining the preceding
    non-boundary point so tangent touches are ignored and crossings emit once.
    """

    if start.tzinfo is None or end.tzinfo is None or end <= start:
        raise ValueError(
            "start/end must be timezone-aware and end must follow start."
        )

    if step.total_seconds() <= 0:
        raise ValueError("Step must be positive.")

    if planet_names is not None and len(planet_names) == 0:
        return []

    start = start.astimezone(timezone.utc)
    end = end.astimezone(timezone.utc)

    sample_interval = min(step, _INGRESS_SAMPLE_CAP)

    t = start - sample_interval
    scan_end = end + sample_interval

    initial = positions_at(engine, t, include_true_node=True)

    target_names = tuple(initial.keys()) if planet_names is None else planet_names
    for name in target_names:
        if name not in initial:
            raise ValueError(f"Planet not available: {name}")

    last_nonboundary: dict[str, tuple[datetime, float] | None] = {}
    for name in target_names:
        lon0 = float(initial[name].longitude_sidereal) % 360.0
        last_nonboundary[name] = None if (lon0 % 30.0) == 0.0 else (t, lon0)

    events: list[dict] = []

    while t < scan_end:
        next_t = min(t + sample_interval, scan_end)
        current = positions_at(engine, next_t, include_true_node=True)

        for name in target_names:
            lon_cur = float(current[name].longitude_sidereal) % 360.0
            if (lon_cur % 30.0) == 0.0:
                continue

            prev_sample = last_nonboundary[name]
            if prev_sample is not None:
                prev_t, prev_lon = prev_sample
                _emit_sign_ingress(
                    engine, name, prev_t, next_t, prev_lon, lon_cur, events,
                )

            last_nonboundary[name] = (next_t, lon_cur)

        t = next_t

    events = [
        ev
        for ev in events
        if start <= datetime.fromisoformat(ev["timestamp_utc"]) <= end
    ]
    events.sort(key=lambda item: (item["timestamp_utc"], item["planet_a"]))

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
        "event_type": (
    "DIRECT_STATION"
    if direction == "STATION_DIRECT"
    else "RETROGRADE_STATION"
),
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




def scan_retrograde_stations(
    engine: SwissEphemeris,
    start: datetime,
    end: datetime,
    step: timedelta = timedelta(hours=6),
    planet_names: tuple[str, ...] = STATION_PLANETS,
    verification_probe: timedelta | None = None,
) -> list[dict]:
    """
    Detect direct/retrograde direction changes using internal sampling.

    Positive-to-negative speed:
        STATION_RETROGRADE

    Negative-to-positive speed:
        STATION_DIRECT

    Sampling interval is capped at _MIN_RECURSIVE_INTERVAL.
    Exact-zero samples are handled by comparing the nearest
    nonzero speeds on either side.

    Candidate timestamps are refined by bisection and validated
    independently using longitude movement.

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

    if (
        verification_probe is not None
        and verification_probe.total_seconds() <= 0
    ):
        raise ValueError("Verification probe must be positive.")

    if not planet_names:
        return []

    start = start.astimezone(timezone.utc)
    end = end.astimezone(timezone.utc)

    sample_interval = min(step, _MIN_RECURSIVE_INTERVAL)

    probe = verification_probe or min(
        step / 10,
        timedelta(minutes=30),
    )

    events = []

    # Extend the scan by one sample on each side so that a station
    # exactly at the requested start or end can be bracketed.
    t = start - sample_interval
    scan_end = end + sample_interval

    previous = positions_at(
        engine,
        t,
        include_true_node=True,
    )

    for name in planet_names:
        if name not in previous:
            raise ValueError(f"Planet not available: {name}")

    # Store the most recent nonzero speed for each planet.
    last_nonzero = {
        name: (
            t,
            float(previous[name].speed_longitude_deg_day),
        )
        for name in planet_names
    }

    while t < scan_end:
        next_t = min(t + sample_interval, scan_end)

        current = positions_at(
            engine,
            next_t,
            include_true_node=True,
        )

        for name in planet_names:
            current_speed = float(
                current[name].speed_longitude_deg_day
            )

            # Retain the previous nonzero sample when speed is exactly
            # zero. The next nonzero sample will establish direction.
            if current_speed == 0.0:
                continue

            previous_t, previous_speed = last_nonzero[name]

            # A sign change between nonzero samples brackets a station.
            if previous_speed * current_speed < 0:
                _emit_bracketed_station(
                    engine,
                    name,
                    previous_t,
                    next_t,
                    previous_speed,
                    probe,
                    events,
                )

            last_nonzero[name] = (next_t, current_speed)

        t = next_t

    # Keep only events inside the requested time range.
    events = [
        event
        for event in events
        if start <= datetime.fromisoformat(
            event["timestamp_utc"]
        ) <= end
    ]

    events.sort(key=lambda item: item["timestamp_utc"])

    return events
