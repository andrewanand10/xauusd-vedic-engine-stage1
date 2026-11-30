
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

import vedic_engine.events as events


START = datetime(2024, 1, 1, tzinfo=timezone.utc)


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
