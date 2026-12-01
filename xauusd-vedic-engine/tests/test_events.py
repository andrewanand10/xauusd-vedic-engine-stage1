
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from vedic_engine.ephemeris import SwissEphemeris
import vedic_engine.events as events


START = datetime(2024, 1, 1, tzinfo=timezone.utc)
EPHE_DIR = Path(__file__).resolve().parents[1] / "data" / "ephe"


@pytest.fixture(scope="module")
def swiss_engine():
    return SwissEphemeris(EPHE_DIR, require_swiss_files=True)


def install_synthetic_positions(monkeypatch, speed_function):
    def fake_positions_at(engine, dt, include_true_node=True):
        hours = (dt - START).total_seconds() / 3600.0
        speed = speed_function(hours)

        longitude = 100.0
        if hours != 0:
            steps = max(1, int(abs(hours) * 1000))
            step_size = hours / steps
            longitude_offset = 0.0
            previous_hour = 0.0
            previous_speed = speed_function(previous_hour)

            for index in range(1, steps + 1):
                current_hour = index * step_size
                current_speed = speed_function(current_hour)
                longitude_offset += (
                    (previous_speed + current_speed)
                    / 2.0
                    * step_size
                    * 0.01
                )
                previous_hour = current_hour
                previous_speed = current_speed

            longitude += longitude_offset

        return {
            "MERCURY": SimpleNamespace(
                planet="MERCURY",
                node_model="not_applicable",
                speed_longitude_deg_day=speed,
                longitude_sidereal=longitude,
            )
        }

    monkeypatch.setattr(
        events,
        "positions_at",
        fake_positions_at,
    )


def test_detects_station_retrograde(monkeypatch):
    # Positive speed becomes negative at 30 minutes.
    install_synthetic_positions(
        monkeypatch,
        lambda hours: 1.0 - 2.0 * hours,
    )

    result = events.scan_retrograde_stations(
        engine=None,
        start=START,
        end=START + timedelta(hours=1),
        step=timedelta(hours=1),
        planet_names=("MERCURY",),
    )

    assert len(result) == 1
    assert result[0]["event_type"] == "RETROGRADE_STATION"
    assert result[0]["event_key"] == "MERCURY:STATION_RETROGRADE"

    station_time = datetime.fromisoformat(
        result[0]["timestamp_utc"]
    )

    assert station_time == START + timedelta(minutes=30)


def test_detects_station_direct(monkeypatch):
    # Negative speed becomes positive at 30 minutes.
    install_synthetic_positions(
        monkeypatch,
        lambda hours: -1.0 + 2.0 * hours,
    )

    result = events.scan_retrograde_stations(
        engine=None,
        start=START,
        end=START + timedelta(hours=1),
        step=timedelta(hours=1),
        planet_names=("MERCURY",),
    )

    assert len(result) == 1
    assert result[0]["event_key"] == "MERCURY:STATION_DIRECT"


def test_no_station_when_speed_does_not_change_sign(monkeypatch):
    install_synthetic_positions(
        monkeypatch,
        lambda hours: 1.0 + 0.1 * hours,
    )

    result = events.scan_retrograde_stations(
        engine=None,
        start=START,
        end=START + timedelta(hours=1),
        step=timedelta(hours=1),
        planet_names=("MERCURY",),
    )

    assert result == []


def test_naive_datetime_rejected():
    with pytest.raises(ValueError):
        events.scan_retrograde_stations(
            engine=None,
            start=datetime(2024, 1, 1),
            end=START + timedelta(days=1),
        )


def test_nonpositive_step_rejected():
    with pytest.raises(ValueError):
        events.scan_retrograde_stations(
            engine=None,
            start=START,
            end=START + timedelta(days=1),
            step=timedelta(0),
        )


def test_detects_two_stations_inside_one_sampling_interval(monkeypatch):
    # Speed function: (hours - 1.5) * (hours - 4.5)
    #   h=0:   (+6.75) positive   — direct motion
    #   h=1.5:  0                 — STATION_RETROGRADE (speed crosses + → -)
    #   h=3:   (-2.25) negative   — retrograde motion
    #   h=4.5:  0                 — STATION_DIRECT    (speed crosses - → +)
    #   h=6:   (+6.75) positive   — direct motion
    #
    # With a coarse 6-hour step the scanner sees identical positive speed at
    # both endpoints and, without a midpoint probe, skips the interval and
    # misses BOTH stations.  The fixed scanner must find both.
    install_synthetic_positions(
        monkeypatch,
        lambda hours: (hours - 1.5) * (hours - 4.5),
    )

    result = events.scan_retrograde_stations(
        engine=None,
        start=START,
        end=START + timedelta(hours=6),
        step=timedelta(hours=6),   # one interval that hides both crossings
        planet_names=("MERCURY",),
    )

    assert len(result) == 2, (
        f"Expected 2 stations (retrograde + direct) inside the single "
        f"6-hour interval; got {len(result)}"
    )

    keys = [r["event_key"] for r in result]
    assert "MERCURY:STATION_RETROGRADE" in keys
    assert "MERCURY:STATION_DIRECT" in keys

    # Retrograde station must come before direct station chronologically.
    times = {r["event_key"]: datetime.fromisoformat(r["timestamp_utc"]) for r in result}
    assert times["MERCURY:STATION_RETROGRADE"] < times["MERCURY:STATION_DIRECT"]

    # Timestamps must fall inside the scan window.
    assert START < times["MERCURY:STATION_RETROGRADE"] < START + timedelta(hours=6)
    assert START < times["MERCURY:STATION_DIRECT"] < START + timedelta(hours=6)

@pytest.mark.xfail(
    strict=True,
    reason=(
        "The midpoint probe splits one interval into at most two halves. "
        "With four crossings at h=1,2,3,4 the midpoint lands on a zero (h=3) "
        "so speed_mid * speed_left < 0 is False and no recursion occurs. "
        "Fixing this requires denser sub-probing or iterative subdivision."
    ),
)
def test_detects_four_stations_inside_one_sampling_interval(monkeypatch):
    # Four zero crossings at hours 1, 2, 3 and 4.
    install_synthetic_positions(
        monkeypatch,
        lambda hours: (
            (hours - 1.0)
            * (hours - 2.0)
            * (hours - 3.0)
            * (hours - 4.0)
        ),
    )

    result = events.scan_retrograde_stations(
        engine=None,
        start=START,
        end=START + timedelta(hours=6),
        step=timedelta(hours=6),
        planet_names=("MERCURY",),
    )

    assert len(result) == 4


@pytest.mark.parametrize(
    "planet,window_start,window_end,expected_key",
    [
        (
            "MERCURY",
            datetime(2024, 4, 1, tzinfo=timezone.utc),
            datetime(2024, 4, 3, tzinfo=timezone.utc),
            "MERCURY:STATION_RETROGRADE",
        ),
        (
            "VENUS",
            datetime(2025, 3, 1, tzinfo=timezone.utc),
            datetime(2025, 3, 4, tzinfo=timezone.utc),
            "VENUS:STATION_RETROGRADE",
        ),
        (
            "MARS",
            datetime(2024, 12, 6, tzinfo=timezone.utc),
            datetime(2024, 12, 8, tzinfo=timezone.utc),
            "MARS:STATION_RETROGRADE",
        ),
        (
            "JUPITER",
            datetime(2024, 10, 8, tzinfo=timezone.utc),
            datetime(2024, 10, 10, tzinfo=timezone.utc),
            "JUPITER:STATION_RETROGRADE",
        ),
        (
            "SATURN",
            datetime(2024, 6, 29, tzinfo=timezone.utc),
            datetime(2024, 7, 1, tzinfo=timezone.utc),
            "SATURN:STATION_RETROGRADE",
        ),
        (
            "RAHU_TRUE",
            datetime(2024, 1, 3, 12, tzinfo=timezone.utc),
            datetime(2024, 1, 4, 12, tzinfo=timezone.utc),
            "RAHU_TRUE:STATION_DIRECT",
        ),
    ],
)
def test_swiss_ephemeris_detects_all_station_planets(
    swiss_engine,
    planet,
    window_start,
    window_end,
    expected_key,
):
    result = events.scan_retrograde_stations(
        engine=swiss_engine,
        start=window_start,
        end=window_end,
        step=timedelta(hours=6),
        planet_names=(planet,),
    )

    assert len(result) == 1
    assert result[0]["event_type"] == "RETROGRADE_STATION"
    assert result[0]["event_key"] == expected_key
    assert result[0]["planet_a"] == planet


def test_swiss_ephemeris_rahu_true_double_crossing_in_single_step(swiss_engine):
    # On 2024-06-28/29, RAHU_TRUE stations direct (~22:00 UTC) and then
    # retrograde (~04:25 UTC) just ~6.4 hours apart. A single 12-hour step
    # brackets both with negative speed at both endpoints, verifying the
    # midpoint probe finds both stations on real Swiss Ephemeris data.
    result = events.scan_retrograde_stations(
        engine=swiss_engine,
        start=datetime(2024, 6, 28, 19, 0, tzinfo=timezone.utc),
        end=datetime(2024, 6, 29, 7, 0, tzinfo=timezone.utc),
        step=timedelta(hours=12),
        planet_names=("RAHU_TRUE",),
    )

    assert [r["event_key"] for r in result] == [
        "RAHU_TRUE:STATION_DIRECT",
        "RAHU_TRUE:STATION_RETROGRADE",
    ]


@pytest.mark.parametrize(
    "window_start,window_end",
    [
        (
            datetime(2023, 1, 28, 12, 0, tzinfo=timezone.utc),
            datetime(2023, 1, 28, 18, 0, tzinfo=timezone.utc),
        ),
        (
            datetime(2024, 12, 22, 18, 0, tzinfo=timezone.utc),
            datetime(2024, 12, 23, 0, 0, tzinfo=timezone.utc),
        ),
    ],
)
def test_swiss_ephemeris_rahu_true_brief_excursion_detected_at_6h_step(
    swiss_engine,
    window_start,
    window_end,
):
    # Both 2023-01-28 (29m) and 2024-12-22 (49m) fall completely inside one
    # 6-hour interval on the same side of its midpoint, so a naive midpoint
    # probe misses them. Near-zero adaptive subdivision must find both.
    result = events.scan_retrograde_stations(
        engine=swiss_engine,
        start=window_start,
        end=window_end,
        step=timedelta(hours=6),
        planet_names=("RAHU_TRUE",),
    )

    assert [r["event_key"] for r in result] == [
        "RAHU_TRUE:STATION_DIRECT",
        "RAHU_TRUE:STATION_RETROGRADE",
    ]


def test_swiss_ephemeris_rejects_2020_11_13_step_glitch(swiss_engine):
    # On 2020-11-13 ~18:44:44..18:45:01 UTC, SWIEPH TRUE_NODE has a 17-second
    # numerical discontinuity while moving at -0.0664 deg/day. Fine-step
    # scanning (5m) must run without skipping <15m brackets, and validation
    # must reject the artefact.
    result = events.scan_retrograde_stations(
        engine=swiss_engine,
        start=datetime(2020, 11, 13, 18, 30, tzinfo=timezone.utc),
        end=datetime(2020, 11, 13, 19, 0, tzinfo=timezone.utc),
        step=timedelta(minutes=5),
        planet_names=("RAHU_TRUE",),
    )

    assert result == []


def test_fine_step_below_15_minutes_still_detects_station(swiss_engine):
    # Ensure _MIN_RECURSIVE_INTERVAL does not skip already-bracketed crossings
    # when a caller explicitly requests a step < 15 minutes.
    result = events.scan_retrograde_stations(
        engine=swiss_engine,
        start=datetime(2024, 1, 4, 3, 35, tzinfo=timezone.utc),
        end=datetime(2024, 1, 4, 3, 50, tzinfo=timezone.utc),
        step=timedelta(minutes=5),
        planet_names=("RAHU_TRUE",),
    )

    assert [r["event_key"] for r in result] == ["RAHU_TRUE:STATION_DIRECT"]


