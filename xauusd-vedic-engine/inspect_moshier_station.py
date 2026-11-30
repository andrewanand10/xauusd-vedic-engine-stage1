
from datetime import datetime, timedelta, timezone
import swisseph as swe

swe.set_ephe_path("")
swe.set_sid_mode(swe.SIDM_LAHIRI)

FLAGS = swe.FLG_MOSEPH | swe.FLG_SPEED | swe.FLG_SIDEREAL

station = datetime(2024, 11, 23, 0, 9, 50, tzinfo=timezone.utc)

def speed_at(dt):
    jd = swe.julday(
        dt.year, dt.month, dt.day,
        dt.hour + dt.minute / 60
        + dt.second / 3600
        + dt.microsecond / 3600000000
    )
    result = swe.calc_ut(jd, swe.TRUE_NODE, FLAGS)
    return result[0][3]

print("MOSHIER STATION ROOT INSPECTION")
print("-" * 65)

for minutes in [-60, -30, -10, -5, -1, 0, 1, 5, 10, 30, 60]:
    dt = station + timedelta(minutes=minutes)
    print(
        dt.isoformat(),
        f"Speed: {speed_at(dt):.12f} deg/day"
    )
