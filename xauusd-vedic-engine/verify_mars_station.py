
import csv
from datetime import datetime, timedelta

from vedic_engine.ephemeris import SwissEphemeris

# Initialize Swiss Ephemeris using the existing ephemeris files
engine = SwissEphemeris("data/ephe", require_swiss_files=True)

# Mars historical station data
csv_path = "data/exports/mars_stations_1h_2020_2026.csv"

with open(csv_path, newline="", encoding="utf-8") as file:
    rows = list(csv.DictReader(file))

if not rows:
    raise RuntimeError("No Mars station events found.")

# Select the first Mars station
station = rows[0]

station_time = datetime.fromisoformat(station["timestamp_utc"])
event_key = station["event_key"]


def get_position(moment):
    # Swiss Ephemeris body ID 4 = Mars
    result = engine.calculate(moment, 4, sidereal=True)

    longitude = result[0][0]
    speed = result[0][3]
    source = result[1]

    return longitude, speed, source


print("\nMARS STATION VERIFICATION")
print("=" * 75)

print("Event:", station["event_type"])
print("Event key:", event_key)
print("Station UTC:", station_time.isoformat())
print("CSV details:", station["details"])

print("\nOffset (sec) | Longitude       | Speed (deg/day)       | Source")
print("-" * 75)

for seconds in [-120, -60, -30, -10, 0, 10, 30, 60, 120]:

    moment = station_time + timedelta(seconds=seconds)

    longitude, speed, source = get_position(moment)

    print(
        f"{seconds:>+12} | "
        f"{longitude:>15.10f} | "
        f"{speed:>21.12f} | "
        f"{source}"
    )

print("\nVerification complete.")
