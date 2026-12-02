
from datetime import datetime, timedelta, timezone
from pathlib import Path
from time import perf_counter

import pandas as pd

from vedic_engine.ephemeris import SwissEphemeris
from vedic_engine.events import scan_retrograde_stations


EPHE_DIR = Path("data/ephe")
OUTPUT_DIR = Path("data/exports")

START = datetime(2020, 1, 1, tzinfo=timezone.utc)
END = datetime(2026, 1, 1, tzinfo=timezone.utc)

# The scanner internally caps its sampling interval at 15 minutes.
OUTER_STEP = timedelta(hours=6)

PLANETS = (
    "MERCURY",
    "VENUS",
    "MARS",
    "JUPITER",
    "SATURN",
    "RAHU_TRUE",
)

engine = SwissEphemeris(
    ephe_path=EPHE_DIR,
    require_swiss_files=True,
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

print("=" * 65)
print("PLANETARY STATION SCANNER PERFORMANCE BENCHMARK")
print("=" * 65)
print("Period:", START.isoformat(), "to", END.isoformat())
print("Outer step:", OUTER_STEP)
print("Internal sampling cap:", "15 minutes")
print("Planets:", ", ".join(PLANETS))
print()

start_time = perf_counter()

events = scan_retrograde_stations(
    engine=engine,
    start=START,
    end=END,
    step=OUTER_STEP,
    planet_names=PLANETS,
)

elapsed = perf_counter() - start_time

df = pd.DataFrame(events)

if not df.empty:
    df["timestamp_utc"] = pd.to_datetime(
        df["timestamp_utc"], utc=True
    )

    df = df.sort_values("timestamp_utc").reset_index(drop=True)

    duplicate_count = df.duplicated(
        subset=["event_key", "timestamp_utc"]
    ).sum()

    chronological = df["timestamp_utc"].is_monotonic_increasing

    print("RESULTS BY PLANET")
    print("-" * 65)

    summary = (
        df.groupby(["planet_a", "event_type"])
        .size()
        .unstack(fill_value=0)
    )

    print(summary.to_string())

    print()
    print("Total events:", len(df))
    print("Duplicate events:", duplicate_count)
    print("Chronologically sorted:", chronological)
else:
    duplicate_count = 0
    chronological = True
    summary = pd.DataFrame()
    print("No stations detected.")

print()
print("Total execution time:", f"{elapsed:.2f} seconds")

# Save detailed station events separately.
events_file = OUTPUT_DIR / "station_benchmark_events_2020_2026.csv"
df.to_csv(events_file, index=False)

# Save benchmark summary.
summary_rows = []

for planet in PLANETS:
    planet_events = df[df["planet_a"] == planet] if not df.empty else pd.DataFrame()

    direct = (
        int((planet_events["event_type"] == "DIRECT_STATION").sum())
        if not planet_events.empty else 0
    )

    retrograde = (
        int((planet_events["event_type"] == "RETROGRADE_STATION").sum())
        if not planet_events.empty else 0
    )

    summary_rows.append({
        "planet": planet,
        "total_events": len(planet_events),
        "direct_stations": direct,
        "retrograde_stations": retrograde,
    })

summary_df = pd.DataFrame(summary_rows)

summary_file = OUTPUT_DIR / "station_benchmark_summary_2020_2026.csv"
summary_df.to_csv(summary_file, index=False)

print()
print("OUTPUT FILES")
print("-" * 65)
print("Events:", events_file)
print("Summary:", summary_file)
print("=" * 65)
