
import swisseph as swe
from datetime import datetime, timedelta, timezone
from pathlib import Path
import csv

swe.set_ephe_path("data/ephe")
swe.set_sid_mode(swe.SIDM_LAHIRI)

START = datetime(2024, 11, 22, 22, 9, 50, tzinfo=timezone.utc)
INTERVAL_MINUTES = 5
DURATION_HOURS = 24

def get_longitude(dt):
    jd_ut = swe.utc_to_jd(
        dt.year, dt.month, dt.day,
        dt.hour, dt.minute, dt.second,
        swe.GREG_CAL
    )[1]

    result = swe.calc_ut(
        jd_ut,
        swe.TRUE_NODE,
        swe.FLG_SWIEPH | swe.FLG_SIDEREAL | swe.FLG_SPEED
    )

    if not (result[1] & swe.FLG_SWIEPH):
        raise RuntimeError("Swiss Ephemeris was not used.")

    return result[0][0], result[0][3]

samples = []
total_steps = int(DURATION_HOURS * 60 / INTERVAL_MINUTES)

for i in range(total_steps + 1):
    dt = START + timedelta(minutes=i * INTERVAL_MINUTES)
    longitude, speed = get_longitude(dt)

    samples.append({
        "datetime_utc": dt.isoformat(),
        "longitude": longitude,
        "speed": speed
    })

# Calculate changes between consecutive longitude samples.
for i in range(len(samples)):
    if i == 0:
        samples[i]["change_arcsec"] = None
    else:
        change = (
            samples[i]["longitude"] - samples[i - 1]["longitude"]
        ) * 3600
        samples[i]["change_arcsec"] = change

# Find candidate direction changes.
candidates = []

for i in range(2, len(samples)):
    previous = samples[i - 1]["change_arcsec"]
    current = samples[i]["change_arcsec"]

    if previous is None or current is None:
        continue

    if previous < 0 and current > 0:
        candidates.append(("MINIMUM", i))

    elif previous > 0 and current < 0:
        candidates.append(("MAXIMUM", i))

output = Path("data/exports/swiss_true_node_curve_2024.csv")
output.parent.mkdir(parents=True, exist_ok=True)

with output.open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=samples[0].keys())
    writer.writeheader()
    writer.writerows(samples)

print("\nSWISS TRUE RAHU LONGITUDE SCAN")
print("-" * 75)
print(f"Samples: {len(samples)}")
print(f"Interval: {INTERVAL_MINUTES} minutes")
print(f"Duration: {DURATION_HOURS} hours")
print(f"First longitude: {samples[0]['longitude']:.10f}")
print(f"Last longitude:  {samples[-1]['longitude']:.10f}")

print("\nCANDIDATE DIRECTION CHANGES")
print("-" * 75)

if not candidates:
    print("No direction changes detected in this interval.")
else:
    for event_type, index in candidates:
        print(
            f"{event_type}: "
            f"{samples[index - 1]['datetime_utc']} to "
            f"{samples[index]['datetime_utc']}"
        )
        print(
            f"  Previous change: "
            f"{samples[index - 1]['change_arcsec']:.8f} arcsec / 5 min"
        )
        print(
            f"  Current change:  "
            f"{samples[index]['change_arcsec']:.8f} arcsec / 5 min"
        )

print(f"\nCSV saved: {output}")
