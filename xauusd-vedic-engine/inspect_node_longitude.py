
from datetime import datetime, timedelta, timezone
import swisseph as swe

swe.set_ephe_path(None)
swe.set_sid_mode(swe.SIDM_LAHIRI)

FLAGS = swe.FLG_MOSEPH | swe.FLG_SIDEREAL

reference = datetime(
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

print("MOSHIER TRUE RAHU RAW LONGITUDE")
print("-" * 70)
print("Reference:", reference.isoformat())
print("Sampling interval: 5 minutes")
print()

previous_longitude = None

for offset in range(-120, 121, 5):
    dt = reference + timedelta(minutes=offset)
    longitude = longitude_at(dt)

    if previous_longitude is None:
        change = 0.0
    else:
        change = (
            (longitude - previous_longitude + 180) % 360
        ) - 180

    print(
        f"{offset:+4d} min | "
        f"{dt.strftime('%H:%M:%S')} UTC | "
        f"Longitude: {longitude:.10f}° | "
        f"Change: {change:+.10f}°"
    )

    previous_longitude = longitude
