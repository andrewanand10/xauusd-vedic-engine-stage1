
import swisseph as swe
from datetime import datetime, timedelta, timezone

swe.set_ephe_path("data/ephe")
swe.set_sid_mode(swe.SIDM_LAHIRI)

STATION = datetime(
    2024, 11, 23, 1, 39, 33, 392524,
    tzinfo=timezone.utc
)

def get_position(dt):
    seconds = dt.second + dt.microsecond / 1_000_000

    jd = swe.utc_to_jd(
        dt.year, dt.month, dt.day,
        dt.hour, dt.minute, seconds,
        swe.GREG_CAL
    )[1]

    result = swe.calc_ut(
        jd,
        swe.TRUE_NODE,
        swe.FLG_SWIEPH | swe.FLG_SIDEREAL | swe.FLG_SPEED
    )

    if not (result[1] & swe.FLG_SWIEPH):
        raise RuntimeError("Swiss Ephemeris not used")

    return result[0][0], result[0][3]

print("STATION ROOT POSITION VALIDATION")
print("-" * 85)

for seconds in [-60, -30, -10, 0, 10, 30, 60]:
    dt = STATION + timedelta(seconds=seconds)
    longitude, speed = get_position(dt)

    print(
        f"{dt.isoformat()} | "
        f"Longitude: {longitude:.12f} | "
        f"Speed: {speed:+.15f}"
    )
