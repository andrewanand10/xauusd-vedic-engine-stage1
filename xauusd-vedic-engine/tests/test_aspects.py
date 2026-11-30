
from dataclasses import replace
from datetime import datetime, timezone

import pytest

from vedic_engine.models import PlanetPosition
from vedic_engine.aspects import (
    angular_separation,
    calculate_aspects,
    eligible_aspect_pairs,
)


DT = datetime(2024, 1, 1, tzinfo=timezone.utc)


def make_position(
    planet,
    longitude,
    node_model="not_applicable",
    speed=1.0,
):
    sign_index = int(longitude // 30)

    return PlanetPosition(
        timestamp_utc=DT,
        planet=planet,
        node_model=node_model,
        longitude_sidereal=longitude,
        longitude_tropical=longitude,
        latitude=0.0,
        distance_au=1.0,
        speed_longitude_deg_day=speed,
        retrograde=speed < 0,
        sign_index=sign_index,
        sign_name="Aries",
        sign_degree=longitude % 30,
        nakshatra_index=0,
        nakshatra_name="Ashwini",
        nakshatra_pada=1,
        ayanamsa_degrees=24.0,
        ephemeris_source="SWIEPH",
    )


def test_angular_separation_wraparound():
    assert angular_separation(359, 1) == pytest.approx(2)
    assert angular_separation(1, 359) == pytest.approx(2)
    assert angular_separation(10, 190) == pytest.approx(180)


def test_node_to_node_pairs_are_excluded():
    positions = [
        make_position("SUN", 10),
        make_position("RAHU_MEAN", 100, "mean"),
        make_position("KETU_MEAN", 280, "mean"),
        make_position("RAHU_TRUE", 101, "true"),
    ]

    pairs = list(eligible_aspect_pairs(positions))

    assert len(pairs) == 3
    assert all(
        not (
            a.node_model in ("mean", "true")
            and b.node_model in ("mean", "true")
        )
        for a, b, _ in pairs
    )


def test_mean_and_true_node_models_are_separate():
    positions = [
        make_position("SUN", 10),
        make_position("RAHU_MEAN", 70, "mean"),
        make_position("RAHU_TRUE", 71, "true"),
    ]

    pairs = list(eligible_aspect_pairs(positions))

    models = {model for _, _, model in pairs}

    assert models == {"mean", "true"}


def test_applying_aspect():
    a = make_position("SUN", 10)
    b = make_position("MARS", 71)

    later_a = replace(a, longitude_sidereal=10.1)
    later_b = replace(b, longitude_sidereal=71.0)

    result = calculate_aspects(
        [a, b],
        [later_a, later_b],
        orb=3,
        angles=(60,),
    )

    assert len(result) == 1
    assert result[0].motion_status == "applying"
    assert result[0].applying is True


def test_separating_aspect():
    a = make_position("SUN", 10)
    b = make_position("MARS", 71)

    later_a = replace(a, longitude_sidereal=10.0)
    later_b = replace(b, longitude_sidereal=71.2)

    result = calculate_aspects(
        [a, b],
        [later_a, later_b],
        orb=3,
        angles=(60,),
    )

    assert len(result) == 1
    assert result[0].motion_status == "separating"
    assert result[0].applying is False


def test_stationary_aspect():
    a = make_position("SUN", 10)
    b = make_position("MARS", 71)

    result = calculate_aspects(
        [a, b],
        [a, b],
        orb=3,
        angles=(60,),
    )

    assert len(result) == 1
    assert result[0].motion_status == "stationary"
    assert result[0].applying is False


def test_invalid_orb_rejected():
    a = make_position("SUN", 10)
    b = make_position("MARS", 71)

    with pytest.raises(ValueError):
        calculate_aspects([a, b], [a, b], orb=-1)
