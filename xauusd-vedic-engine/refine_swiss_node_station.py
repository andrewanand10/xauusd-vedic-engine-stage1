
import swisseph as swe
from datetime import datetime, timedelta, timezone

swe.set_ephe_path("data/ephe")
swe.set_sid_mode(swe.SIDM_LAHIRI)

LOW = datetime(2024, 11, 23, 1, 39, 0, tzinfo=timezone.utc)
HIGH = datetime(2024, 11, 23, 1, 40, 0, tzinfo=timezone.utc)

def get_speed(dt):
    seconds = dt.second + dt.microsecond / 1_000_000

    jd_ut = swe.utc_to_jd(
        dt.year, dt.month, dt.day,
        dt.hour, dt.minute, seconds,
        swe.GREG_CAL
    )[1]

    result = swe.calc_ut(
        jd_ut,
        swe.TRUE_NODE,
        swe.FLG_SWIEPH | swe.FLG_SIDEREAL | swe.FLG_SPEED
    )

    if not (result[1] & swe.FLG_SWIEPH):
        raise RuntimeError("Swiss Ephemeris not used")

    return result[0][3]

low_speed = get_speed(LOW)
high_speed = get_speed(HIGH)

if not (low_speed < 0 < high_speed):
    raise RuntimeError("The interval does not bracket a station.")

for _ in range(40):
    midpoint = LOW + (HIGH - LOW) / 2
    mid_speed = get_speed(midpoint)

    if mid_speed < 0:
        LOW = midpoint
    else:
        HIGH = midpoint

station_time = LOW + (HIGH - LOW) / 2
station_speed = get_speed(station_time)

print("\nREFINED SWISS TRUE RAHU STATION")
print("-" * 60)
print("Station UTC:", station_time.isoformat())
print("Speed at estimate:", f"{station_speed:.15f}", "degrees/day")
print("Final bracket width:", (HIGH - LOW).total_seconds(), "seconds")
