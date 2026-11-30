
from datetime import datetime, timezone
from pathlib import Path

import pytest

from vedic_engine.ephemeris import SwissEphemeris, ensure_utc
from vedic_engine.planets import positions_at
from vedic_engine.aspects import angular_separation


EPHE_DIR = Path(__file__).resolve().parents[1] / "data" / "ephe"


@pytest.fixture(scope="module")
def engine():
    return SwissEphemeris(EPHE_DIR, require_swiss_files=True)


def test_naive_datetime_rejected():
    with pytest.raises(ValueError):
        ensure_utc(datetime(2024, 1, 1))


def test_swiss_ephemeris_is_used(engine):
    dt = datetime(2024, 1, 1, tzinfo=timezone.utc)
    _, source, _ = engine.calculate(dt, 0, True)
    assert source == "SWIEPH"


def test_positions_in_range_and_nodes_opposite(engine):
    p = positions_at(
        engine,
        datetime(2024, 1, 1, tzinfo=timezone.utc),
        True,
    )

    assert len(p) == 11

    for x in p.values():
        assert 0 <= x.longitude_sidereal < 360

    assert angular_separation(
        p["RAHU_MEAN"].longitude_sidereal,
        p["KETU_MEAN"].longitude_sidereal,
    ) == pytest.approx(180)

    assert angular_separation(
        p["RAHU_TRUE"].longitude_sidereal,
        p["KETU_TRUE"].longitude_sidereal,
    ) == pytest.approx(180)


def test_sidereal_tropical_offset(engine):
    p = positions_at(
        engine,
        datetime(2024, 1, 1, tzinfo=timezone.utc),
        False,
    )["SUN"]

    diff = (
        p.longitude_tropical - p.longitude_sidereal
    ) % 360

    assert 20 < diff < 30


def test_mean_and_true_nodes_not_mixed(engine):
    p = positions_at(
        engine,
        datetime(2024, 1, 1, tzinfo=timezone.utc),
        True,
    )

    assert p["RAHU_MEAN"].node_model == "mean"
    assert p["KETU_MEAN"].node_model == "mean"
    assert p["RAHU_TRUE"].node_model == "true"
    assert p["KETU_TRUE"].node_model == "true"


def test_all_positions_use_swiss_ephemeris(engine):
    p = positions_at(
        engine,
        datetime(2024, 1, 1, tzinfo=timezone.utc),
        True,
    )

    assert all(
        position.ephemeris_source == "SWIEPH"
        for position in p.values()
    )
