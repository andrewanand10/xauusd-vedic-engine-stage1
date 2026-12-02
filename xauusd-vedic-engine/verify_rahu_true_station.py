
import csv
from datetime import datetime, timedelta

from vedic_engine.ephemeris import SwissEphemeris

engine = SwissEphemeris("data/ephe", require_swiss_files=True)

csv_path = "data/exports/rahu_true_stations_1h_2020_2026.csv"

with open(csv_path, newline="", encoding="utf-8") as file:
    rows = list(csv.DictReader(file))

if not rows:
    raise RuntimeError("No True Rahu station events found.")

# Select one event of each type using event_key.
selected = {}

for row in rows:
    key = row["event_key"]

    if key == "RAHU_TRUE:STATION_DIRECT":
        selected.setdefault("DIRECT", row)

    elif key == "RAHU_TRUE:STATION_RETROGRADE":
        selected.setdefault("RETROGRADE", row)

if len(selected) != 2:
    raise RuntimeError(
        f"Expected both station types; found: {list(selected)}"
    )


def get_position(moment):
    # Swiss Ephemeris body ID 11 = True Node (True Rahu)
    result = engine.calculate(moment, 11, sidereal=True)

    return result[0][0], result[0][3], result[1]


for station_type in ("DIRECT", "RETROGRADE"):

    station = selected[station_type]

    station_time = datetime.fromisoformat(
        station["timestamp_utc"]
    )

    print("\nTRUE RAHU STATION VERIFICATION")
    print("=" * 75)

    print("Station type:", station_type)
    print("Event key:", station["event_key"])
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

print("\nTrue Rahu verification complete.")
