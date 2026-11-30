
from datetime import datetime, timedelta, timezone
import swisseph as swe

swe.set_ephe_path("")
swe.set_sid_mode(swe.SIDM_LAHIRI)

FLAGS = swe.FLG_MOSEPH | swe.FLG_SPEED | swe.FLG_SIDEREAL

def jd_from_datetime(dt):
    hour = (
        dt.hour
        + dt.minute / 60
        + dt.second / 3600
        + dt.microsecond / 3600000000
    )
    return swe.julday(dt.year, dt.month, dt.day, hour)

def speed_at(jd):
    return swe.calc_ut(jd, swe.TRUE_NODE, FLAGS)[0][3]

def datetime_from_jd(jd):
    year, month, day, hour = swe.revjul(jd, swe.GREG_CAL)
    return datetime(year, month, day, tzinfo=timezone.utc) + timedelta(hours=hour)

def bisect_station(left, right):
    speed_left = speed_at(left)
    speed_right = speed_at(right)

    if speed_left * speed_right >= 0:
        raise ValueError("Station is not bracketed")

    for _ in range(70):
        middle = (left + right) / 2
        speed_middle = speed_at(middle)

        if speed_left * speed_middle <= 0:
            right = middle
            speed_right = speed_middle
        else:
            left = middle
            speed_left = speed_middle

    return (left + right) / 2

start = datetime(2024, 1, 1, tzinfo=timezone.utc)
end = datetime(2025, 1, 1, tzinfo=timezone.utc)

start_jd = jd_from_datetime(start)
end_jd = jd_from_datetime(end)

step = 6 / 24
left = start_jd
speed_left = speed_at(left)

events = []

while left < end_jd:
    right = min(left + step, end_jd)
    speed_right = speed_at(right)

    if speed_left * speed_right < 0:
        root_jd = bisect_station(left, right)
        root_speed = speed_at(root_jd)
        event_time = datetime_from_jd(root_jd)

        event_type = (
            "STATION_DIRECT"
            if speed_left < 0
            else "STATION_RETROGRADE"
        )

        events.append((root_jd, event_time, event_type, root_speed))

    left = right
    speed_left = speed_right

print("\nPRECISE MOSHIER TRUE RAHU SCAN")
print("-" * 75)
print("Total events:", len(events))

for jd, dt, event_type, speed in events:
    print(
        dt.isoformat(),
        event_type,
        f"JD={jd:.12f}",
        f"Speed={speed:.12e}"
    )
