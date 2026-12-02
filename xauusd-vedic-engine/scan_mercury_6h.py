
from datetime import datetime, timedelta, timezone
from pathlib import Path
import time

import pandas as pd

from vedic_engine.ephemeris import SwissEphemeris
from vedic_engine.events import scan_retrograde_stations

engine = SwissEphemeris(
    ephe_path=Path("data/ephe"),
    require_swiss_files=True,
)

start = datetime(2020, 1, 1, tzinfo=timezone.utc)
end = datetime(2026, 1, 1, tzinfo=timezone.utc)

step = timedelta(hours=6)

print("Starting Mercury 6-hour station scan...")
print("Period:", start.isoformat(), "to", end.isoformat())

start_time = time.time()

events = scan_retrograde_stations(
    engine,
    start,
    end,
    step=step,
    planet_names=("MERCURY",),
)

elapsed = time.time() - start_time

output_dir = Path("data/exports")
output_dir.mkdir(parents=True, exist_ok=True)

output_file = output_dir / "mercury_stations_6h_2020_2026.csv"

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
print("Execution time:", round(elapsed, 2), "seconds")
print("Output:", output_file)

if not df.empty:
    print("\nEvents by station type:")
    print(df.groupby("event_key").size().to_string())
