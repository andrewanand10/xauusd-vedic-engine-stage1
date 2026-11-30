
from datetime import datetime, timezone
import swisseph as swe

# Force Moshier: do not use Swiss Ephemeris data files.
swe.set_ephe_path("")

# Use Lahiri ayanamsa.
swe.set_sid_mode(swe.SIDM_LAHIRI)

dates = [
    datetime(2024, 1, 4, 3, 41, tzinfo=timezone.utc),
    datetime(2024, 1, 4, 18, 52, tzinfo=timezone.utc),
    datetime(2024, 1, 17, 14, 4, tzinfo=timezone.utc),
    datetime(2024, 1, 18, 3, 43, tzinfo=timezone.utc),
]

print("MOSHIER TRUE RAHU VALIDATION")
print("-" * 65)

for dt in dates:
    jd = swe.julday(
        dt.year, dt.month, dt.day,
        dt.hour + dt.minute / 60
    )

    result = swe.calc_ut(
        jd,
        swe.TRUE_NODE,
        swe.FLG_MOSEPH | swe.FLG_SPEED | swe.FLG_SIDEREAL
    )

    values = result[0]

    longitude = values[0]
    speed = values[3]

    print(
        dt.isoformat(),
        f"Longitude: {longitude:.8f}",
        f"Speed: {speed:.8f} deg/day"
    )
