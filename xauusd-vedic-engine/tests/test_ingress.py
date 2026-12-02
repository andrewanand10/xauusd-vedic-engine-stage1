from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from vedic_engine.ephemeris import SIGNS, SwissEphemeris
import vedic_engine.events as events
from vedic_engine.planets import positions_at


START = datetime(2024, 1, 1, tzinfo=timezone.utc)
EPHE_DIR = Path(__file__).resolve().parents[1] / "data" / "ephe"


@pytest.fixture(scope="module")
def swiss_engine():
    return SwissEphemeris(EPHE_DIR, require_swiss_files=True)


def _make_pos(planet: str, lon_deg: float, node_model: str = "not_applicable") -> SimpleNamespace:
    lon = lon_deg % 360.0
    sign_idx = int(lon // 30.0)
    return SimpleNamespace(
        planet=planet,
        node_model=node_model,
        longitude_sidereal=lon,
        sign_index=sign_idx,
        sign_name=SIGNS[sign_idx],
        ephemeris_source="SYNTHETIC",
    )


def install_synthetic_longitudes(monkeypatch, bodies: dict[str, tuple[str, object]]):
    """Install synthetic longitude functions: {planet: (node_model, fn(hours) -> deg)}."""

    def fake_positions_at(engine, dt, include_true_node=True):
        hours = (dt - START).total_seconds() / 3600.0
        out = {}
        for name, (model, fn) in bodies.items():
            if not include_true_node and model == "true":
                continue
            out[name] = _make_pos(name, fn(hours), node_model=model)
        return out

    monkeypatch.setattr(events, "positions_at", fake_positions_at)


# ---------------------------------------------------------
# PHASE 2 — SYNTHETIC TEST VALIDATION
# ---------------------------------------------------------


def test_forward_crossing_aries_to_taurus(monkeypatch):
    # Crosses 30 deg at h = 0.5 (00:30 UTC).
    install_synthetic_longitudes(
        monkeypatch,
        {"MERCURY": ("not_applicable", lambda h: 29.0 + 2.0 * h)},
    )

    result = events.scan_ingresses(
        engine=None,
        start=START,
        end=START + timedelta(hours=1),
        step=timedelta(hours=1),
        planet_names=("MERCURY",),
    )

    assert len(result) == 1
    ev = result[0]
    for col in events.EVENT_COLUMNS:
        assert col in ev
    assert ev["event_type"] == "SIGN_INGRESS"
    assert ev["planet_a"] == "MERCURY"
    assert ev["previous_sign"] == "Aries"
    assert ev["new_sign"] == "Taurus"
    assert ev["direction"] == "FORWARD"
    assert ev["target_degrees"] == pytest.approx(30.0)
    assert ev["observed_degrees"] == pytest.approx(30.0, abs=1e-6)
    assert ev["event_key"] == "MERCURY:Taurus:FORWARD"
    assert datetime.fromisoformat(ev["timestamp_utc"]) == START + timedelta(minutes=30)


def test_reverse_crossing_taurus_to_aries(monkeypatch):
    # Crosses 30 deg backward at h = 0.5 (00:30 UTC).
    install_synthetic_longitudes(
        monkeypatch,
        {"MERCURY": ("not_applicable", lambda h: 31.0 - 2.0 * h)},
    )

    result = events.scan_ingresses(
        engine=None,
        start=START,
        end=START + timedelta(hours=1),
        step=timedelta(hours=1),
        planet_names=("MERCURY",),
    )

    assert len(result) == 1
    ev = result[0]
    assert ev["event_type"] == "SIGN_INGRESS"
    assert ev["previous_sign"] == "Taurus"
    assert ev["new_sign"] == "Aries"
    assert ev["direction"] == "RETROGRADE"
    assert ev["target_degrees"] == pytest.approx(30.0)
    assert ev["observed_degrees"] == pytest.approx(30.0, abs=1e-6)
    assert ev["event_key"] == "MERCURY:Aries:RETROGRADE"
    assert datetime.fromisoformat(ev["timestamp_utc"]) == START + timedelta(minutes=30)


def test_staying_within_one_sign_produces_no_event(monkeypatch):
    install_synthetic_longitudes(
        monkeypatch,
        {"SUN": ("not_applicable", lambda h: 10.0 + 1.0 * h)},
    )

    result = events.scan_ingresses(
        engine=None,
        start=START,
        end=START + timedelta(hours=6),
        step=timedelta(hours=1),
        planet_names=("SUN",),
    )

    assert result == []


@pytest.mark.parametrize(
    "fn,expected_prev,expected_new,expected_dir",
    [
        (lambda h: 30.0 + 1.0 * h, "Aries", "Taurus", "FORWARD"),
        (lambda h: 30.0 - 1.0 * h, "Taurus", "Aries", "RETROGRADE"),
    ],
)
def test_crossing_exact_at_scan_start(
    monkeypatch, fn, expected_prev, expected_new, expected_dir
):
    install_synthetic_longitudes(monkeypatch, {"MERCURY": ("not_applicable", fn)})

    result = events.scan_ingresses(
        engine=None,
        start=START,
        end=START + timedelta(hours=1),
        step=timedelta(hours=6),
        planet_names=("MERCURY",),
    )

    assert len(result) == 1
    ev = result[0]
    assert ev["previous_sign"] == expected_prev
    assert ev["new_sign"] == expected_new
    assert ev["direction"] == expected_dir
    assert datetime.fromisoformat(ev["timestamp_utc"]) == START


@pytest.mark.parametrize("end_minutes", [60, 20])
@pytest.mark.parametrize(
    "direction,sign_mult,expected_prev,expected_new",
    [
        ("FORWARD", 1.0, "Aries", "Taurus"),
        ("RETROGRADE", -1.0, "Taurus", "Aries"),
    ],
)
def test_crossing_exact_at_scan_end(
    monkeypatch, end_minutes, direction, sign_mult, expected_prev, expected_new
):
    end_h = end_minutes / 60.0
    install_synthetic_longitudes(
        monkeypatch,
        {"MERCURY": ("not_applicable", lambda h: 30.0 + sign_mult * (h - end_h))},
    )

    end_dt = START + timedelta(minutes=end_minutes)
    result = events.scan_ingresses(
        engine=None,
        start=START,
        end=end_dt,
        step=timedelta(hours=6),
        planet_names=("MERCURY",),
    )

    assert len(result) == 1
    ev = result[0]
    assert ev["previous_sign"] == expected_prev
    assert ev["new_sign"] == expected_new
    assert ev["direction"] == direction
    assert datetime.fromisoformat(ev["timestamp_utc"]) == end_dt


def test_multiple_forward_crossings_inside_one_outer_step(monkeypatch):
    # Crosses 30 deg at h=1.0 and 60 deg at h=5.0 within one 6h outer step.
    install_synthetic_longitudes(
        monkeypatch,
        {"MOON": ("not_applicable", lambda h: 22.5 + 7.5 * h)},
    )

    result = events.scan_ingresses(
        engine=None,
        start=START,
        end=START + timedelta(hours=6),
        step=timedelta(hours=6),
        planet_names=("MOON",),
    )

    assert len(result) == 2
    assert [(r["previous_sign"], r["new_sign"], r["direction"]) for r in result] == [
        ("Aries", "Taurus", "FORWARD"),
        ("Taurus", "Gemini", "FORWARD"),
    ]
    assert datetime.fromisoformat(result[0]["timestamp_utc"]) == START + timedelta(hours=1)
    assert datetime.fromisoformat(result[1]["timestamp_utc"]) == START + timedelta(hours=5)


def test_oscillating_forward_and_back_inside_one_outer_step(monkeypatch):
    # Peaks at h=3 (31 deg): crosses 30 deg forward at h=1 and retrograde at h=5.
    install_synthetic_longitudes(
        monkeypatch,
        {"RAHU_TRUE": ("true", lambda h: 31.0 - 0.25 * (h - 3.0) ** 2)},
    )

    result = events.scan_ingresses(
        engine=None,
        start=START,
        end=START + timedelta(hours=6),
        step=timedelta(hours=6),
        planet_names=("RAHU_TRUE",),
    )

    assert [(r["previous_sign"], r["new_sign"], r["direction"]) for r in result] == [
        ("Aries", "Taurus", "FORWARD"),
        ("Taurus", "Aries", "RETROGRADE"),
    ]
    assert datetime.fromisoformat(result[0]["timestamp_utc"]) == START + timedelta(hours=1)
    assert datetime.fromisoformat(result[1]["timestamp_utc"]) == START + timedelta(hours=5)


# ---------------------------------------------------------
# PHASE 3 — BOUNDARY, PRECISION & WRAPAROUND TESTS
# ---------------------------------------------------------


@pytest.mark.parametrize(
    "fn,expected_prev,expected_new,expected_dir",
    [
        (lambda h: 30.0 + 2.0 * (h - 0.5), "Aries", "Taurus", "FORWARD"),
        (lambda h: 30.0 - 2.0 * (h - 0.5), "Taurus", "Aries", "RETROGRADE"),
    ],
)
def test_crossing_exact_on_15_minute_internal_boundary(
    monkeypatch, fn, expected_prev, expected_new, expected_dir
):
    # Exact zero offset at h=0.5 (00:30, an internal 15-minute sample).
    install_synthetic_longitudes(monkeypatch, {"MERCURY": ("not_applicable", fn)})

    result = events.scan_ingresses(
        engine=None,
        start=START,
        end=START + timedelta(hours=1),
        step=timedelta(hours=6),
        planet_names=("MERCURY",),
    )

    assert len(result) == 1
    ev = result[0]
    assert ev["previous_sign"] == expected_prev
    assert ev["new_sign"] == expected_new
    assert ev["direction"] == expected_dir
    assert datetime.fromisoformat(ev["timestamp_utc"]) == START + timedelta(minutes=30)


@pytest.mark.parametrize("offset_seconds", [-1, 1])
def test_crossings_immediately_before_and_after_sampling_boundary(
    monkeypatch, offset_seconds
):
    target_h = (15 * 60 + offset_seconds) / 3600.0
    install_synthetic_longitudes(
        monkeypatch,
        {"MOON": ("not_applicable", lambda h: 30.0 + 2.0 * (h - target_h))},
    )

    result = events.scan_ingresses(
        engine=None,
        start=START,
        end=START + timedelta(hours=1),
        step=timedelta(hours=6),
        planet_names=("MOON",),
    )

    assert len(result) == 1
    expected_dt = START + timedelta(minutes=15, seconds=offset_seconds)
    assert abs((datetime.fromisoformat(result[0]["timestamp_utc"]) - expected_dt).total_seconds()) < 1e-4


def test_two_crossings_less_than_15_minutes_apart_straddling_grid(monkeypatch):
    # Crosses 30 deg at 10m (FORWARD) and back at 20m (RETROGRADE), straddling 15m.
    t1 = 10.0 / 60.0
    t2 = 20.0 / 60.0
    install_synthetic_longitudes(
        monkeypatch,
        {"RAHU_TRUE": ("true", lambda h: 30.0 - 10.0 * (h - t1) * (h - t2))},
    )

    result = events.scan_ingresses(
        engine=None,
        start=START,
        end=START + timedelta(hours=1),
        step=timedelta(hours=6),
        planet_names=("RAHU_TRUE",),
    )

    assert [(r["direction"], r["new_sign"]) for r in result] == [
        ("FORWARD", "Taurus"),
        ("RETROGRADE", "Aries"),
    ]
    dt0 = datetime.fromisoformat(result[0]["timestamp_utc"])
    dt1 = datetime.fromisoformat(result[1]["timestamp_utc"])
    assert abs((dt1 - dt0).total_seconds() - 600.0) < 1e-3


def test_two_crossings_less_than_15_minutes_apart_with_fine_step(monkeypatch):
    # Crosses 30 deg at 18m and 27m (both inside [15m, 30m]) using 5m step.
    t1 = 18.0 / 60.0
    t2 = 27.0 / 60.0
    install_synthetic_longitudes(
        monkeypatch,
        {"RAHU_TRUE": ("true", lambda h: 30.0 - 10.0 * (h - t1) * (h - t2))},
    )

    result = events.scan_ingresses(
        engine=None,
        start=START,
        end=START + timedelta(hours=1),
        step=timedelta(minutes=5),
        planet_names=("RAHU_TRUE",),
    )

    assert [(r["direction"], r["new_sign"]) for r in result] == [
        ("FORWARD", "Taurus"),
        ("RETROGRADE", "Aries"),
    ]


def test_very_slow_movement_near_sign_boundary(monkeypatch):
    # 0.0001 deg/hour crossing 30 deg at h=0.5.
    install_synthetic_longitudes(
        monkeypatch,
        {"SATURN": ("not_applicable", lambda h: 30.0 + 0.0001 * (h - 0.5))},
    )

    result = events.scan_ingresses(
        engine=None,
        start=START,
        end=START + timedelta(hours=1),
        step=timedelta(hours=1),
        planet_names=("SATURN",),
    )

    assert len(result) == 1
    assert result[0]["previous_sign"] == "Aries"
    assert result[0]["new_sign"] == "Taurus"
    assert abs(
        (datetime.fromisoformat(result[0]["timestamp_utc"]) - (START + timedelta(minutes=30))).total_seconds()
    ) < 1e-3


def test_retrograde_entry_followed_by_direct_reentry(monkeypatch):
    # Minimum at h=3 (29.8 deg): exits Taurus into Aries at h=1, re-enters Taurus at h=5.
    install_synthetic_longitudes(
        monkeypatch,
        {"VENUS": ("not_applicable", lambda h: 29.8 + 0.05 * (h - 3.0) ** 2)},
    )

    result = events.scan_ingresses(
        engine=None,
        start=START,
        end=START + timedelta(hours=6),
        step=timedelta(hours=1),
        planet_names=("VENUS",),
    )

    assert [(r["previous_sign"], r["new_sign"], r["direction"]) for r in result] == [
        ("Taurus", "Aries", "RETROGRADE"),
        ("Aries", "Taurus", "FORWARD"),
    ]


def test_no_duplicate_on_outer_step_boundary(monkeypatch):
    # Crosses 30 deg exactly at h=6.0 (an outer step=6h boundary).
    install_synthetic_longitudes(
        monkeypatch,
        {"MARS": ("not_applicable", lambda h: 30.0 + 0.5 * (h - 6.0))},
    )

    result = events.scan_ingresses(
        engine=None,
        start=START,
        end=START + timedelta(hours=12),
        step=timedelta(hours=6),
        planet_names=("MARS",),
    )

    assert len(result) == 1
    assert datetime.fromisoformat(result[0]["timestamp_utc"]) == START + timedelta(hours=6)


def test_wraparound_forward_pisces_to_aries(monkeypatch):
    # 359 deg -> 1 deg across 0/360 at h=0.5.
    install_synthetic_longitudes(
        monkeypatch,
        {"SUN": ("not_applicable", lambda h: 359.0 + 2.0 * h)},
    )

    result = events.scan_ingresses(
        engine=None,
        start=START,
        end=START + timedelta(hours=1),
        step=timedelta(hours=1),
        planet_names=("SUN",),
    )

    assert len(result) == 1
    ev = result[0]
    assert ev["previous_sign"] == "Pisces"
    assert ev["new_sign"] == "Aries"
    assert ev["direction"] == "FORWARD"
    assert ev["target_degrees"] == pytest.approx(0.0)
    assert datetime.fromisoformat(ev["timestamp_utc"]) == START + timedelta(minutes=30)


def test_wraparound_reverse_aries_to_pisces(monkeypatch):
    # 1 deg -> 359 deg across 0/360 backward at h=0.5.
    install_synthetic_longitudes(
        monkeypatch,
        {"MERCURY": ("not_applicable", lambda h: 1.0 - 2.0 * h)},
    )

    result = events.scan_ingresses(
        engine=None,
        start=START,
        end=START + timedelta(hours=1),
        step=timedelta(hours=1),
        planet_names=("MERCURY",),
    )

    assert len(result) == 1
    ev = result[0]
    assert ev["previous_sign"] == "Aries"
    assert ev["new_sign"] == "Pisces"
    assert ev["direction"] == "RETROGRADE"
    assert ev["target_degrees"] == pytest.approx(0.0)
    assert datetime.fromisoformat(ev["timestamp_utc"]) == START + timedelta(minutes=30)


def test_chronological_sort_across_multiple_planets(monkeypatch):
    # SUN crosses at h=0.75, MOON crosses earlier at h=0.25 inside same 1h window.
    install_synthetic_longitudes(
        monkeypatch,
        {
            "SUN": ("not_applicable", lambda h: 30.0 + 1.0 * (h - 0.75)),
            "MOON": ("not_applicable", lambda h: 60.0 + 2.0 * (h - 0.25)),
        },
    )

    result = events.scan_ingresses(
        engine=None,
        start=START,
        end=START + timedelta(hours=1),
        step=timedelta(hours=1),
        planet_names=("SUN", "MOON"),
    )

    assert [r["planet_a"] for r in result] == ["MOON", "SUN"]


def test_ingress_input_validation():
    with pytest.raises(ValueError):
        events.scan_ingresses(None, datetime(2024, 1, 1), START + timedelta(hours=1))

    with pytest.raises(ValueError):
        events.scan_ingresses(None, START, START)

    with pytest.raises(ValueError):
        events.scan_ingresses(None, START, START + timedelta(hours=1), step=timedelta(0))


# ---------------------------------------------------------
# PHASE 4 — SWISS EPHEMERIS HISTORICAL VALIDATION
# ---------------------------------------------------------


@pytest.mark.parametrize(
    "planet,win_start,win_end,exp_prev,exp_new,exp_dir,exp_deg",
    [
        (
            "SUN",
            datetime(2024, 1, 14, 12, 0, tzinfo=timezone.utc),
            datetime(2024, 1, 15, 12, 0, tzinfo=timezone.utc),
            "Sagittarius",
            "Capricorn",
            "FORWARD",
            270.0,
        ),
        (
            "MOON",
            datetime(2024, 1, 2, 0, 0, tzinfo=timezone.utc),
            datetime(2024, 1, 3, 0, 0, tzinfo=timezone.utc),
            "Leo",
            "Virgo",
            "FORWARD",
            150.0,
        ),
        (
            "MERCURY",
            datetime(2024, 1, 7, 0, 0, tzinfo=timezone.utc),
            datetime(2024, 1, 8, 0, 0, tzinfo=timezone.utc),
            "Scorpio",
            "Sagittarius",
            "FORWARD",
            240.0,
        ),
        (
            "VENUS",
            datetime(2024, 1, 18, 0, 0, tzinfo=timezone.utc),
            datetime(2024, 1, 19, 0, 0, tzinfo=timezone.utc),
            "Scorpio",
            "Sagittarius",
            "FORWARD",
            240.0,
        ),
        (
            "MARS",
            datetime(2024, 2, 5, 0, 0, tzinfo=timezone.utc),
            datetime(2024, 2, 6, 0, 0, tzinfo=timezone.utc),
            "Sagittarius",
            "Capricorn",
            "FORWARD",
            270.0,
        ),
        (
            "JUPITER",
            datetime(2024, 5, 1, 0, 0, tzinfo=timezone.utc),
            datetime(2024, 5, 2, 0, 0, tzinfo=timezone.utc),
            "Aries",
            "Taurus",
            "FORWARD",
            30.0,
        ),
        (
            "SATURN",
            datetime(2025, 3, 29, 0, 0, tzinfo=timezone.utc),
            datetime(2025, 3, 30, 0, 0, tzinfo=timezone.utc),
            "Aquarius",
            "Pisces",
            "FORWARD",
            330.0,
        ),
        (
            "RAHU_MEAN",
            datetime(2023, 10, 30, 0, 0, tzinfo=timezone.utc),
            datetime(2023, 10, 31, 0, 0, tzinfo=timezone.utc),
            "Aries",
            "Pisces",
            "RETROGRADE",
            0.0,
        ),
        (
            "KETU_MEAN",
            datetime(2023, 10, 30, 0, 0, tzinfo=timezone.utc),
            datetime(2023, 10, 31, 0, 0, tzinfo=timezone.utc),
            "Libra",
            "Virgo",
            "RETROGRADE",
            180.0,
        ),
        (
            "RAHU_TRUE",
            datetime(2023, 11, 28, 12, 0, tzinfo=timezone.utc),
            datetime(2023, 11, 29, 12, 0, tzinfo=timezone.utc),
            "Aries",
            "Pisces",
            "RETROGRADE",
            0.0,
        ),
        (
            "KETU_TRUE",
            datetime(2023, 11, 28, 12, 0, tzinfo=timezone.utc),
            datetime(2023, 11, 29, 12, 0, tzinfo=timezone.utc),
            "Libra",
            "Virgo",
            "RETROGRADE",
            180.0,
        ),
    ],
)
def test_swiss_ephemeris_ingresses_all_supported_bodies(
    swiss_engine,
    planet,
    win_start,
    win_end,
    exp_prev,
    exp_new,
    exp_dir,
    exp_deg,
):
    result = events.scan_ingresses(
        engine=swiss_engine,
        start=win_start,
        end=win_end,
        step=timedelta(hours=6),
        planet_names=(planet,),
    )

    assert len(result) == 1
    ev = result[0]
    assert ev["event_type"] == "SIGN_INGRESS"
    assert ev["planet_a"] == planet
    assert ev["previous_sign"] == exp_prev
    assert ev["new_sign"] == exp_new
    assert ev["direction"] == exp_dir
    assert ev["target_degrees"] == pytest.approx(exp_deg)

    # Independent before/after (+/- 60s) Swiss Ephemeris verification.
    ts = datetime.fromisoformat(ev["timestamp_utc"])
    before = positions_at(swiss_engine, ts - timedelta(seconds=60), True)[planet]
    after = positions_at(swiss_engine, ts + timedelta(seconds=60), True)[planet]
    assert before.ephemeris_source == "SWIEPH"
    assert after.ephemeris_source == "SWIEPH"
    assert before.sign_name == exp_prev
    assert after.sign_name == exp_new


def test_swiss_ephemeris_sun_pisces_to_aries_wraparound(swiss_engine):
    result = events.scan_ingresses(
        engine=swiss_engine,
        start=datetime(2024, 4, 13, 0, 0, tzinfo=timezone.utc),
        end=datetime(2024, 4, 14, 0, 0, tzinfo=timezone.utc),
        step=timedelta(hours=6),
        planet_names=("SUN",),
    )

    assert len(result) == 1
    ev = result[0]
    assert ev["previous_sign"] == "Pisces"
    assert ev["new_sign"] == "Aries"
    assert ev["direction"] == "FORWARD"
    assert ev["target_degrees"] == pytest.approx(0.0)

