
from datetime import datetime, timedelta, timezone
import swisseph as swe

swe.set_ephe_path("")
swe.set_sid_mode(swe.SIDM_LAHIRI)

FLAGS = swe.FLG_MOSEPH | swe.FLG_SIDEREAL

station = datetime(
    2024, 11, 23, 0, 9, 50,
    tzinfo=timezone.utc
)

def julian_day(dt):
    hour = (
        dt.hour
        + dt.minute / 60
        + dt.second / 3600
        + dt.microsecond / 3600000000
    )
    return swe.julday(
        dt.year, dt.month, dt.day, hour
    )

def longitude_at(dt):
    result = swe.calc_ut(
        julian_day(dt),
        swe.TRUE_NODE,
        FLAGS
    )
    return result[0][0]

def angular_difference(a, b):
    return (a - b + 180) % 360 - 180

print("TRUE RAHU LONGITUDE-DERIVED SPEED")
print("-" * 70)

print("Reference:", station.isoformat())

for minutes in [1, 5, 10, 15, 30, 60, 120]:
    before = station - timedelta(minutes=minutes)
    after = station + timedelta(minutes=minutes)

    lon_before = longitude_at(before)
    lon_after = longitude_at(after)

    elapsed_days = (2 * minutes) / 1440

    difference = angular_difference(
        lon_after, lon_before
    )

    speed = difference / elapsed_days

    print(
        f"Interval: {minutes:3d} minutes | "
        f"Longitude speed: {speed:+.10f} deg/day"
    )
