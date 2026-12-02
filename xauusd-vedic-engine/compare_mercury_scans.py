
import pandas as pd
from pathlib import Path

file_1h = Path("data/exports/mercury_stations_1h_2020_2026.csv")
file_15m = Path("data/exports/mercury_stations_15min_2020_2026.csv")

df1 = pd.read_csv(file_1h)
df15 = pd.read_csv(file_15m)

for df in (df1, df15):
    df["timestamp_utc"] = pd.to_datetime(
        df["timestamp_utc"], utc=True
    )

df1 = df1.sort_values("timestamp_utc").reset_index(drop=True)
df15 = df15.sort_values("timestamp_utc").reset_index(drop=True)

tolerance = pd.Timedelta(minutes=5)

matched = []
unmatched_1h = []
unmatched_15m = []

used_15m = set()

for _, row1 in df1.iterrows():
    candidates = df15[
        (df15["event_key"] == row1["event_key"]) &
        (
            (df15["timestamp_utc"] - row1["timestamp_utc"]).abs()
            <= tolerance
        )
    ].copy()

    candidates = candidates[
        ~candidates.index.isin(used_15m)
    ]

    if candidates.empty:
        unmatched_1h.append(row1)
        continue

    candidates["difference"] = (
        candidates["timestamp_utc"] - row1["timestamp_utc"]
    ).abs()

    best_index = candidates["difference"].idxmin()
    row15 = df15.loc[best_index]

    used_15m.add(best_index)

    difference = abs(
        (
            row15["timestamp_utc"] -
            row1["timestamp_utc"]
        ).total_seconds()
    )

    matched.append(difference)

for index, row in df15.iterrows():
    if index not in used_15m:
        unmatched_15m.append(row)

print("\nMERCURY 1-HOUR VS 15-MINUTE COMPARISON")
print("1-hour events:", len(df1))
print("15-minute events:", len(df15))
print("Matched events:", len(matched))
print("Unmatched 1-hour events:", len(unmatched_1h))
print("Unmatched 15-minute events:", len(unmatched_15m))

if matched:
    print(
        "Maximum timestamp difference (seconds):",
        max(matched)
    )
    print(
        "Average timestamp difference (seconds):",
        sum(matched) / len(matched)
    )

print("\nUNMATCHED 1-HOUR EVENTS")
for row in unmatched_1h:
    print(row["event_key"], row["timestamp_utc"])

print("\nUNMATCHED 15-MINUTE EVENTS")
for row in unmatched_15m:
    print(row["event_key"], row["timestamp_utc"])
