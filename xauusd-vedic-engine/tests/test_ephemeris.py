
from datetime import datetime, timezone
from pathlib import Path

import pytest
import swisseph as swe

from vedic_engine.ephemeris import SwissEphemeris, EphemerisError


EPHE_DIR = Path(__file__).resolve().parents[1] / "data" / "ephe"


@pytest.fixture(scope="module")
def engine():
    return SwissEphemeris(EPHE_DIR, require_swiss_files=True)


def test_ephemeris_files_exist():
    assert (EPHE_DIR / "sepl_18.se1").is_file()
    assert (EPHE_DIR / "semo_18.se1").is_file()


def test_ephemeris_files_are_not_empty():
    assert (EPHE_DIR / "sepl_18.se1").stat().st_size > 0
    assert (EPHE_DIR / "semo_18.se1").stat().st_size > 0


def test_sun_calculation_uses_swiss_files(engine):
    dt = datetime(2024, 1, 1, tzinfo=timezone.utc)

    values, source, ayanamsa = engine.calculate(
        dt, swe.SUN, sidereal=True
    )

    assert source == "SWIEPH"
    assert len(values) >= 6
    assert 0 <= values[0] < 360
    assert 20 < ayanamsa < 30


def test_sidereal_and_tropical_longitudes_differ(engine):
    dt = datetime(2024, 1, 1, tzinfo=timezone.utc)

    sidereal, _, _ = engine.calculate(dt, swe.SUN, True)
    tropical, _, _ = engine.calculate(dt, swe.SUN, False)

    difference = (tropical[0] - sidereal[0]) % 360

    assert 20 < difference < 30


def test_missing_ephemeris_directory_rejected(tmp_path):
    missing = tmp_path / "missing_ephe"

    with pytest.raises(FileNotFoundError):
        SwissEphemeris(missing, require_swiss_files=True)
