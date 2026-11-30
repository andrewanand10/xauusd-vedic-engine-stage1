
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

from vedic_engine.ephemeris import SwissEphemeris
from vedic_engine.events import scan_retrograde_stations


# Use the project's actual Swiss Ephemeris files.
EPHE_DIR = Path("data/ephe")

engine = SwissEphemeris(
    ephe_path=EPHE_DIR,
    require_swiss_files=True,
)

# Historical scan window: calendar year 2024, UTC.
start = datetime(2024, 1, 1, tzinfo=timezone.utc)
end = datetime(2025, 1, 1, tzinfo=timezone.utc)

print("Starting planetary station scan...")
print("Period:", start.isoformat(), "to", end.isoformat())

events = scan_retrograde_stations(engine,start,end,step=timedelta(hours=3))

output_dir = Path("data/exports")
output_dir.mkdir(parents=True, exist_ok=True)

output_file = output_dir / "retrograde_stations_2024.csv"

columns = [
    "event_type",
    "event_key",
    "timestamp_utc",
    "planet_a",
    "planet_b",
    "target_degrees",
    "observed_degrees",
    "node_model",
    "details",
]

df = pd.DataFrame(events, columns=columns)
df.to_csv(output_file, index=False)

print("\nScan completed.")
print("Total events:", len(events))
print("Output:", output_file)

if not df.empty:
    print("\nEvents by planet and station type:")
    print(
        df.groupby(["planet_a", "event_key"])
        .size()
        .to_string()
    )

    print("\nDetected events:")
    print(
        df[
            [
                "timestamp_utc",
                "planet_a",
                "event_key",
                "observed_degrees",
                "details",
            ]
        ].to_string(index=False)
    )
else:
    print("No stations were detected in the selected period.")
