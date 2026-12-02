
from datetime import datetime, timedelta, timezone
from pathlib import Path
import time

import pandas as pd

from vedic_engine.ephemeris import SwissEphemeris
from vedic_engine.events import scan_retrograde_stations


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

START = datetime(2020, 1, 1, tzinfo=timezone.utc)
END = datetime(2026, 1, 1, tzinfo=timezone.utc)

STEP = timedelta(minutes=15)

PLANETS = ("JUPITER",)

OUTPUT_DIR = Path("data/exports")
OUTPUT_FILE = OUTPUT_DIR / "jupiter_stations_15min_2020_2026.csv"


# --------------------------------------------------
# INITIALIZE SWISS EPHEMERIS
# --------------------------------------------------

print("Initializing Swiss Ephemeris...")

engine = SwissEphemeris(
    ephe_path=Path("data/ephe"),
    require_swiss_files=True,
)


# --------------------------------------------------
# SCAN RETROGRADE STATIONS
# --------------------------------------------------

print("Starting Jupiter historical station scan...")
print(f"Period: {START} to {END}")
print(f"Sampling interval: {STEP}")

start_time = time.perf_counter()

events = scan_retrograde_stations(
    engine=engine,
    start=START,
    end=END,
    step=STEP,
    planet_names=PLANETS,
)

elapsed = time.perf_counter() - start_time


# --------------------------------------------------
# EXPORT RESULTS
# --------------------------------------------------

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

rows = []

for event in events:
    rows.append({
        "event_type": event.get("event_type"),
        "event_key": event.get("event_key"),
        "timestamp_utc": event.get("timestamp_utc"),
        "planet_a": event.get("planet_a"),
        "planet_b": event.get("planet_b"),
        "target_degrees": event.get("target_degrees"),
        "observed_degrees": event.get("observed_degrees"),
        "node_model": event.get("node_model"),
        "details": event.get("details"),
    })

df = pd.DataFrame(rows, columns=columns)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
df.to_csv(OUTPUT_FILE, index=False)


# --------------------------------------------------
# SUMMARY
# --------------------------------------------------

print("\n----------------------------------------")
print("JUPITER 15-MINUTE STATION SCAN COMPLETED")
print("----------------------------------------")

print(f"Total events: {len(df)}")
print(f"Execution time: {elapsed:.2f} seconds")

if not df.empty:
    print("\nEvents by type:")
    print(df["event_key"].value_counts().to_string())

    print("\nAll detected events:")
    print(
        df[["event_key", "timestamp_utc"]]
        .to_string(index=False)
    )

print(f"\nOutput saved to: {OUTPUT_FILE}")
