
from datetime import datetime, timezone
from pathlib import Path

import pytest

from vedic_engine.ephemeris import SwissEphemeris
from vedic_engine.lunar import lunar_phase


EPHE_DIR = Path(__file__).resolve().parents[1] / "data" / "ephe"


@pytest.fixture(scope="module")
def engine():
    return SwissEphemeris(EPHE_DIR, require_swiss_files=True)


def test_lunar_phase_fields(engine):
    result = lunar_phase(
        engine,
        datetime(2024, 1, 1, tzinfo=timezone.utc),
    )

    assert "elongation_degrees" in result
    assert "phase_angle_degrees" in result
    assert "illumination_fraction" in result
    assert "phase_bucket" in result


def test_lunar_elongation_in_range(engine):
    result = lunar_phase(
        engine,
        datetime(2024, 1, 1, tzinfo=timezone.utc),
    )

    assert 0 <= result["elongation_degrees"] < 360


def test_lunar_illumination_in_range(engine):
    result = lunar_phase(
        engine,
        datetime(2024, 1, 1, tzinfo=timezone.utc),
    )

    assert 0 <= result["illumination_fraction"] <= 1


def test_legacy_phase_angle_matches_elongation(engine):
    result = lunar_phase(
        engine,
        datetime(2024, 1, 1, tzinfo=timezone.utc),
    )

    assert result["phase_angle_degrees"] == pytest.approx(
        result["elongation_degrees"]
    )


def test_phase_bucket_is_valid(engine):
    result = lunar_phase(
        engine,
        datetime(2024, 1, 1, tzinfo=timezone.utc),
    )

    valid_buckets = {
        "new",
        "waxing_crescent",
        "first_quarter",
        "waxing_gibbous",
        "full",
        "waning_gibbous",
        "last_quarter",
        "waning_crescent",
    }

    assert result["phase_bucket"] in valid_buckets
    assert result["illumination_method"] == (
        "geometric_elongation_approximation"
    )
