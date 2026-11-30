from __future__ import annotations
from datetime import datetime, timezone
from .ephemeris import SwissEphemeris
from .planets import positions_at

def validate_engine(engine: SwissEphemeris) -> dict:
    # Reproducibility and geometry checks; not a substitute for an external ephemeris benchmark.
    t=datetime(2024,1,1,tzinfo=timezone.utc)
    p=positions_at(engine,t,True)
    checks={
      "all_expected_bodies_present": all(k in p for k in ["SUN","MOON","MERCURY","VENUS","MARS","JUPITER","SATURN","RAHU_MEAN","KETU_MEAN","RAHU_TRUE","KETU_TRUE"]),
      "longitudes_in_range": all(0 <= x.longitude_sidereal < 360 for x in p.values()),
      "mean_node_opposition": abs(((p["KETU_MEAN"].longitude_sidereal-p["RAHU_MEAN"].longitude_sidereal)-180+180)%360-180) < 1e-8,
      "true_node_opposition": abs(((p["KETU_TRUE"].longitude_sidereal-p["RAHU_TRUE"].longitude_sidereal)-180+180)%360-180) < 1e-8,
      "mean_true_node_separate": abs(((p["RAHU_MEAN"].longitude_sidereal-p["RAHU_TRUE"].longitude_sidereal+180)%360)-180) > 1e-10,
    }
    return {"reference_timestamp":t.isoformat(),"checks":checks,"passed":all(checks.values()),
            "note":"Geometry and runtime sanity checks only; benchmark against trusted Swiss Ephemeris output before research use."}
