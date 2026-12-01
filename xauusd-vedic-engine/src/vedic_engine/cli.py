from __future__ import annotations
import argparse, json
from datetime import datetime, timezone
from pathlib import Path
import yaml
import pandas as pd
from .ephemeris import SwissEphemeris
from .features import feature_snapshot
from .validation import validate_engine

# File extensions that must never be used as an --out directory name.
_FILE_SUFFIXES = {".csv", ".json", ".txt", ".parquet", ".xlsx", ".tsv"}

def _dt(s: str) -> datetime:
    d=datetime.fromisoformat(s.replace("Z","+00:00"))
    if d.tzinfo is None: raise argparse.ArgumentTypeError("Use ISO-8601 with timezone, e.g. 2026-01-01T00:00:00Z")
    return d.astimezone(timezone.utc)

def _validate_out(value: str) -> str:
    """Reject --out paths that look like file names (e.g. my_run.csv, snapshot.json).
    --out must be a directory path, not a file path.  The engine always writes
    named files (planet_positions.csv, aspect_observations.csv, lunar_phase.json)
    into that directory; passing a file name as --out causes Python to silently
    create a *directory* with that name and place the outputs inside it."""
    p = Path(value)
    if p.suffix.lower() in _FILE_SUFFIXES:
        raise argparse.ArgumentTypeError(
            f"--out must be a directory path, not a file name.\n"
            f"  Got:      {value!r}  (looks like a {p.suffix} file)\n"
            f"  Fix:      pass the containing directory instead, e.g.\n"
            f"              --out data/exports\n"
            f"            or a named sub-directory such as\n"
            f"              --out data/exports/my_batch_run"
        )
    return value

def main() -> None:
    ap=argparse.ArgumentParser(prog="vedic-engine")
    ap.add_argument("--config",default="config/settings.yaml")
    sub=ap.add_subparsers(dest="command",required=True)
    v=sub.add_parser("validate")
    s=sub.add_parser("snapshot"); s.add_argument("--at",required=True,type=_dt); s.add_argument("--out",default="data/exports",type=_validate_out)
    b=sub.add_parser("batch"); b.add_argument("--start",required=True,type=_dt); b.add_argument("--end",required=True,type=_dt); b.add_argument("--step-minutes",type=int,default=1440); b.add_argument("--out",default="data/exports",type=_validate_out)
    args=ap.parse_args()
    cfg=yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    c=cfg["calculation"]
    engine=SwissEphemeris(c.get("ephemeris_path"),c.get("require_swiss_files",False))
    if args.command=="validate": print(json.dumps(validate_engine(engine),indent=2)); return
    out=Path(args.out); out.mkdir(parents=True,exist_ok=True)
    if args.command=="snapshot":
        pos,asp,lun=feature_snapshot(engine,args.at,cfg["aspects"]["default_orb_degrees"],cfg["aspects"]["applying_lookahead_minutes"])
        pd.DataFrame(pos).to_csv(out/"planet_positions.csv",index=False)
        pd.DataFrame(asp).to_csv(out/"aspect_observations.csv",index=False)
        (out/"lunar_phase.json").write_text(json.dumps(lun,indent=2),encoding="utf-8")
    elif args.command=="batch":
        if args.end<=args.start: raise SystemExit("--end must be after --start")
        pos_rows=[]; asp_rows=[]; t=args.start
        while t<=args.end:
            p,a,l=feature_snapshot(engine,t,cfg["aspects"]["default_orb_degrees"],cfg["aspects"]["applying_lookahead_minutes"])
            pos_rows.extend(p); asp_rows.extend(a); t+=__import__('datetime').timedelta(minutes=args.step_minutes)
        pd.DataFrame(pos_rows).to_csv(out/"planet_positions.csv",index=False)
        pd.DataFrame(asp_rows).to_csv(out/"aspect_observations.csv",index=False)
