
import swisseph as swe
from datetime import datetime, timedelta, timezone

swe.set_ephe_path("data/ephe")
swe.set_sid_mode(swe.SIDM_LAHIRI)

START = datetime(2024, 11, 23, 1, 32, 0, tzinfo=timezone.utc)
END = datetime(2024, 11, 23, 1, 52, 0, tzinfo=timezone.utc)

def get_node(dt):
    jd = swe.utc_to_jd(
        dt.year, dt.month, dt.day,
        dt.hour, dt.minute, dt.second,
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

print("SWISS TRUE RAHU STATION VERIFICATION")
print("-" * 100)
print(
    f"{'UTC TIME':<22}"
    f"{'LONGITUDE':>18}"
    f"{'SWISS SPEED':>18}"
    f"{'POSITION CHANGE':>22}"
)

previous_longitude = None

dt = START

while dt <= END:
    longitude, speed = get_node(dt)

    if previous_longitude is None:
        change = None
    else:
        change = (longitude - previous_longitude) * 3600

    change_text = "—" if change is None else f"{change:+.9f}"

    print(
        f"{dt.strftime('%Y-%m-%d %H:%M:%S'):<22}"
        f"{longitude:>18.10f}"
        f"{speed:>18.12f}"
        f"{change_text:>22}"
    )

    previous_longitude = longitude
    dt += timedelta(seconds=60)
