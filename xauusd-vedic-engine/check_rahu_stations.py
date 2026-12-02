
from datetime import datetime, timedelta
from vedic_engine.ephemeris import SwissEphemeris

engine = SwissEphemeris("data/ephe", require_swiss_files=True)

events = [
    ("2023-01-28T15:22:11.131122+00:00", "DIRECT"),
    ("2023-01-28T15:51:20.072189+00:00", "RETROGRADE"),
    ("2024-12-22T22:31:16.749593+00:00", "DIRECT"),
    ("2024-12-22T23:20:01.696190+00:00", "RETROGRADE"),
]

for timestamp, label in events:
    station = datetime.fromisoformat(timestamp)

    print("\n" + "=" * 75)
    print(f"Candidate: {label} | {station.isoformat()}")
    print("Offset (minutes) | Calculation result")

    for offset in [-30, -15, -5, -1, 0, 1, 5, 15, 30]:
        t = station + timedelta(minutes=offset)

        result = engine.calculate(t, 11, sidereal=True)

        print(f"{offset:>+16} | {repr(result)}")
