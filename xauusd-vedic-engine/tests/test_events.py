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
    assert result[0]["event_type"] == "DIRECT_STATION"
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
    install_synthetic_positions(
        monkeypatch,
        lambda hours: (hours - 1.5) * (hours - 4.5),
    )

    result = events.scan_retrograde_stations(
        engine=None,
        start=START,
        end=START + timedelta(hours=6),
        step=timedelta(hours=6),
        planet_names=("MERCURY",),
    )

    assert len(result) == 2

    keys = [r["event_key"] for r in result]
    assert "MERCURY:STATION_RETROGRADE" in keys
    assert "MERCURY:STATION_DIRECT" in keys

    times = {r["event_key"]: datetime.fromisoformat(r["timestamp_utc"]) for r in result}
    assert times["MERCURY:STATION_RETROGRADE"] < times["MERCURY:STATION_DIRECT"]
    assert START < times["MERCURY:STATION_RETROGRADE"] < START + timedelta(hours=6)
    assert START < times["MERCURY:STATION_DIRECT"] < START + timedelta(hours=6)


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

    expected_event_type = (
        "DIRECT_STATION"
        if expected_key.endswith(":STATION_DIRECT")
        else "RETROGRADE_STATION"
    )

    assert result[0]["event_type"] == expected_event_type
    assert result[0]["event_key"] == expected_key
    assert result[0]["planet_a"] == planet


def test_swiss_ephemeris_rahu_true_double_crossing_in_single_step(swiss_engine):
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
    result = events.scan_retrograde_stations(
        engine=swiss_engine,
        start=datetime(2020, 11, 13, 18, 30, tzinfo=timezone.utc),
        end=datetime(2020, 11, 13, 19, 0, tzinfo=timezone.utc),
        step=timedelta(minutes=5),
        planet_names=("RAHU_TRUE",),
    )

    assert result == []


def test_fine_step_below_15_minutes_still_detects_station(swiss_engine):
    result = events.scan_retrograde_stations(
        engine=swiss_engine,
        start=datetime(2024, 1, 4, 3, 35, tzinfo=timezone.utc),
        end=datetime(2024, 1, 4, 3, 50, tzinfo=timezone.utc),
        step=timedelta(minutes=5),
        planet_names=("RAHU_TRUE",),
    )

    assert [r["event_key"] for r in result] == [
        "RAHU_TRUE:STATION_DIRECT"
    ]


# ---------------------------------------------------------
# BOUNDARY & EDGE-CASE AUDIT TESTS
# ---------------------------------------------------------


def test_boundary_station_exact_at_interval_start(monkeypatch):
    # Speed crosses 0 from negative to positive exactly at t == start.
    install_synthetic_positions(
        monkeypatch,
        lambda hours: hours,
    )

    result = events.scan_retrograde_stations(
        engine=None,
        start=START,
        end=START + timedelta(hours=1),
        step=timedelta(hours=6),
        planet_names=("MERCURY",),
    )

    assert len(result) == 1
    assert result[0]["event_type"] == "DIRECT_STATION"
    assert result[0]["event_key"] == "MERCURY:STATION_DIRECT"
    assert datetime.fromisoformat(result[0]["timestamp_utc"]) == START


@pytest.mark.parametrize(
    "end_offset",
    [
        timedelta(hours=1),     # exact multiple of 15-min sample_interval
        timedelta(minutes=20),  # non-multiple of 15-min sample_interval
    ],
)
def test_boundary_station_exact_at_interval_end(monkeypatch, end_offset):
    # Speed crosses 0 from positive to negative exactly at t == end.
    end_hours = end_offset.total_seconds() / 3600.0
    install_synthetic_positions(
        monkeypatch,
        lambda hours: end_hours - hours,
    )

    end_dt = START + end_offset
    result = events.scan_retrograde_stations(
        engine=None,
        start=START,
        end=end_dt,
        step=timedelta(hours=6),
        planet_names=("MERCURY",),
    )

    assert len(result) == 1
    assert result[0]["event_type"] == "RETROGRADE_STATION"
    assert result[0]["event_key"] == "MERCURY:STATION_RETROGRADE"
    assert datetime.fromisoformat(result[0]["timestamp_utc"]) == end_dt


def test_boundary_station_exact_on_15_minute_sample(monkeypatch):
    # Station falls exactly on an internal 15-minute sample (00:30 UTC).
    install_synthetic_positions(
        monkeypatch,
        lambda hours: hours - 0.5,
    )

    result = events.scan_retrograde_stations(
        engine=None,
        start=START,
        end=START + timedelta(hours=1),
        step=timedelta(hours=6),
        planet_names=("MERCURY",),
    )

    assert len(result) == 1
    assert result[0]["event_key"] == "MERCURY:STATION_DIRECT"
    assert (
        datetime.fromisoformat(result[0]["timestamp_utc"])
        == START + timedelta(minutes=30)
    )


def test_boundary_two_stations_less_than_15_minutes_apart_straddling_grid(monkeypatch):
    # Stations at 10m (0.1667h) and 20m (0.3333h): separated by 10 minutes
    # (< 15m), straddling the 15-minute sample boundary at 00:15.
    t1_h = 10.0 / 60.0
    t2_h = 20.0 / 60.0
    install_synthetic_positions(
        monkeypatch,
        lambda hours: (hours - t1_h) * (hours - t2_h),
    )

    result = events.scan_retrograde_stations(
        engine=None,
        start=START,
        end=START + timedelta(hours=1),
        step=timedelta(hours=6),
        planet_names=("MERCURY",),
    )

    assert [r["event_key"] for r in result] == [
        "MERCURY:STATION_RETROGRADE",
        "MERCURY:STATION_DIRECT",
    ]
    ts0 = datetime.fromisoformat(result[0]["timestamp_utc"])
    ts1 = datetime.fromisoformat(result[1]["timestamp_utc"])
    assert abs((ts1 - ts0).total_seconds() - 600.0) < 1e-3


def test_boundary_two_stations_less_than_15_minutes_apart_with_fine_step(monkeypatch):
    # Stations at 18m and 27m (separated by 9 minutes, both inside [15m, 30m]):
    # caught cleanly when step <= 5m.
    t1_h = 18.0 / 60.0
    t2_h = 27.0 / 60.0
    install_synthetic_positions(
        monkeypatch,
        lambda hours: (hours - t1_h) * (hours - t2_h),
    )

    result = events.scan_retrograde_stations(
        engine=None,
        start=START,
        end=START + timedelta(hours=1),
        step=timedelta(minutes=5),
        planet_names=("MERCURY",),
    )

    assert [r["event_key"] for r in result] == [
        "MERCURY:STATION_RETROGRADE",
        "MERCURY:STATION_DIRECT",
    ]


def test_boundary_near_six_year_dataset_edges(swiss_engine):
    # Start edge (2020-01-01): 2019-12-30 retrograde must be excluded;
    # 2020-01-03 direct must be included.
    start_edge = events.scan_retrograde_stations(
        engine=swiss_engine,
        start=datetime(2020, 1, 1, 0, 0, tzinfo=timezone.utc),
        end=datetime(2020, 1, 5, 0, 0, tzinfo=timezone.utc),
        step=timedelta(hours=6),
        planet_names=("RAHU_TRUE",),
    )
    assert len(start_edge) == 1
    assert start_edge[0]["event_key"] == "RAHU_TRUE:STATION_DIRECT"
    assert start_edge[0]["timestamp_utc"].startswith("2020-01-03T04:37:")

    # End edge (2026-01-01): 2025-12-27 retrograde must be included;
    # 2026-01-07 direct must be excluded.
    end_edge = events.scan_retrograde_stations(
        engine=swiss_engine,
        start=datetime(2025, 12, 27, 0, 0, tzinfo=timezone.utc),
        end=datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc),
        step=timedelta(hours=6),
        planet_names=("RAHU_TRUE",),
    )
    assert len(end_edge) == 1
    assert end_edge[0]["event_key"] == "RAHU_TRUE:STATION_RETROGRADE"
    assert end_edge[0]["timestamp_utc"].startswith("2025-12-27T19:01:")

    # Station 1 second inside start boundary still validates cleanly.
    exact_station = datetime.fromisoformat(start_edge[0]["timestamp_utc"])
    near_start = events.scan_retrograde_stations(
        engine=swiss_engine,
        start=exact_station - timedelta(seconds=1),
        end=exact_station + timedelta(hours=1),
        step=timedelta(hours=6),
        planet_names=("RAHU_TRUE",),
    )
    assert len(near_start) == 1
    assert near_start[0]["event_key"] == start_edge[0]["event_key"]
    assert abs(
        (datetime.fromisoformat(near_start[0]["timestamp_utc"]) - exact_station).total_seconds()
    ) < 0.1


def test_boundary_no_duplicate_on_outer_sampling_boundary(monkeypatch):
    # Station at START + 6h coincides with an outer step=6h boundary.
    install_synthetic_positions(
        monkeypatch,
        lambda hours: hours - 6.0,
    )

    result = events.scan_retrograde_stations(
        engine=None,
        start=START,
        end=START + timedelta(hours=12),
        step=timedelta(hours=6),
        planet_names=("MERCURY",),
    )

    assert len(result) == 1
    assert result[0]["event_key"] == "MERCURY:STATION_DIRECT"
    assert (
        datetime.fromisoformat(result[0]["timestamp_utc"])
        == START + timedelta(hours=6)
    )

