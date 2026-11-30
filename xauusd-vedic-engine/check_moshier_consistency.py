
from datetime import datetime, timezone
import swisseph as swe

swe.set_ephe_path("")
swe.set_sid_mode(swe.SIDM_LAHIRI)

FLAGS = swe.FLG_MOSEPH | swe.FLG_SPEED | swe.FLG_SIDEREAL

def speed_from_jd(jd):
    result = swe.calc_ut(jd, swe.TRUE_NODE, FLAGS)
    return result[0][3]

def jd_from_datetime(dt):
    hour = (
        dt.hour
        + dt.minute / 60
        + dt.second / 3600
        + dt.microsecond / 3600000000
    )
    return swe.julday(dt.year, dt.month, dt.day, hour)

# Test the exact timestamp reported by the scanner.
dt = datetime(
    2024, 11, 23, 0, 9, 50, 559903,
    tzinfo=timezone.utc
)

jd = jd_from_datetime(dt)

print("DIRECT CONSISTENCY TEST")
print("-" * 65)

print("Datetime:", dt.isoformat())
print("Julian Day:", f"{jd:.12f}")

print("\nSpeed at the same Julian Day, repeated:")

for i in range(5):
    print(i + 1, f"{speed_from_jd(jd):.12e}")

print("\nSpeed around the timestamp:")

for seconds in [-60, -10, -1, 0, 1, 10, 60]:
    test_jd = jd + seconds / 86400
    print(
        f"{seconds:+d} seconds:",
        f"{speed_from_jd(test_jd):.12e}"
    )

print("\nJulian Day conversion round trip:")
year, month, day, hour = swe.revjul(jd, swe.GREG_CAL)
print(year, month, day, hour)
