from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import subprocess
from time import perf_counter

import pandas as pd

from vedic_engine.ephemeris import SIGNS, SwissEphemeris
from vedic_engine.events import _INGRESS_SAMPLE_CAP, scan_ingresses
from vedic_engine.planets import positions_at


EPHE_DIR = Path("data/ephe")
EXPORT_DIR = Path("data/exports")

AUDIT_START = datetime(2020, 1, 1, tzinfo=timezone.utc)
AUDIT_END = datetime(2026, 1, 1, tzinfo=timezone.utc)
AUDIT_OUTER_STEP = timedelta(hours=6)

COMP_START = datetime(2024, 1, 1, tzinfo=timezone.utc)
COMP_END = datetime(2025, 1, 1, tzinfo=timezone.utc)
COMP_STEPS = (
    ("6h", timedelta(hours=6)),
    ("1h", timedelta(hours=1)),
    ("15m", timedelta(minutes=15)),
    ("5m", timedelta(minutes=5)),
)

EVENTS_CSV = EXPORT_DIR / "ingress_events_2020_2026.csv"
SUMMARY_CSV = EXPORT_DIR / "ingress_validation_summary.csv"
REPORT_MD = EXPORT_DIR / "ingress_validation_report.md"


def _to_markdown(df: pd.DataFrame) -> str:
    cols = list(df.columns)
    lines = [
        "| " + " | ".join(cols) + " |",
        "| " + " | ".join("---" for _ in cols) + " |",
    ]
    for row in df.itertuples(index=False):
        lines.append("| " + " | ".join(str(v) for v in row) + " |")
    return "\n".join(lines)


def _git_revision() -> str:
    try:
        return (
            subprocess.check_output(
                ["git", "rev-parse", "--short", "HEAD"],
                stderr=subprocess.DEVNULL,
                text=True,
            )
            .strip()
        )
    except Exception:
        return "unknown"


def _verify_event_before_after(
    engine: SwissEphemeris,
    ev: dict,
    probe: timedelta = timedelta(seconds=60),
) -> dict:
    ts = datetime.fromisoformat(ev["timestamp_utc"])
    name = ev["planet_a"]

    pos_before = positions_at(engine, ts - probe, include_true_node=True)[name]
    pos_after = positions_at(engine, ts + probe, include_true_node=True)[name]

    idx_before = SIGNS.index(ev["previous_sign"])
    idx_after = SIGNS.index(ev["new_sign"])
    expected_delta_sign = 1 if ev["direction"] == "FORWARD" else 11
    adjacent_ok = ((idx_after - idx_before) % 12) == expected_delta_sign

    # Verify target boundary degree matches the sign transition.
    if ev["direction"] == "FORWARD":
        expected_boundary = ((idx_before + 1) * 30.0) % 360.0
    else:
        expected_boundary = (idx_before * 30.0) % 360.0
    boundary_ok = abs(ev["target_degrees"] - expected_boundary) < 1e-9

    before_ok = pos_before.sign_name == ev["previous_sign"]
    after_ok = pos_after.sign_name == ev["new_sign"]
    swiss_ok = (
        pos_before.ephemeris_source == "SWIEPH"
        and pos_after.ephemeris_source == "SWIEPH"
    )

    return {
        "before_lon_60s": pos_before.longitude_sidereal,
        "after_lon_60s": pos_after.longitude_sidereal,
        "before_sign_60s": pos_before.sign_name,
        "after_sign_60s": pos_after.sign_name,
        "ephemeris_source": pos_after.ephemeris_source,
        "adjacent_ok": adjacent_ok,
        "boundary_ok": boundary_ok,
        "verified": adjacent_ok and boundary_ok and before_ok and after_ok and swiss_ok,
    }


def _match_runs(ref_events: list[dict], cand_events: list[dict], tol_sec: float = 60.0) -> dict:
    used = set()
    diffs_us: list[float] = []
    only_ref: list[dict] = []
    sign_or_dir_mismatches = 0

    for er in ref_events:
        tr = datetime.fromisoformat(er["timestamp_utc"])
        best_j = None
        best_dt = None
        for j, ec in enumerate(cand_events):
            if j in used or ec["planet_a"] != er["planet_a"]:
                continue
            if abs(ec["target_degrees"] - er["target_degrees"]) > 1e-6:
                continue
            dt = abs((datetime.fromisoformat(ec["timestamp_utc"]) - tr).total_seconds())
            if dt <= tol_sec and (best_dt is None or dt < best_dt):
                best_dt = dt
                best_j = j
        if best_j is not None:
            used.add(best_j)
            ec = cand_events[best_j]
            diffs_us.append(best_dt * 1e6)
            if (
                ec["previous_sign"] != er["previous_sign"]
                or ec["new_sign"] != er["new_sign"]
                or ec["direction"] != er["direction"]
            ):
                sign_or_dir_mismatches += 1
        else:
            only_ref.append(er)

    only_cand = [ec for j, ec in enumerate(cand_events) if j not in used]
    return {
        "matched": len(diffs_us),
        "only_in_ref": len(only_ref),
        "only_in_cand": len(only_cand),
        "sign_or_dir_mismatches": sign_or_dir_mismatches,
        "avg_diff_us": sum(diffs_us) / len(diffs_us) if diffs_us else 0.0,
        "max_diff_us": max(diffs_us) if diffs_us else 0.0,
    }


def main() -> None:
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    engine = SwissEphemeris(ephe_path=EPHE_DIR, require_swiss_files=True)

    print("=== PHASE 4 & 6: 2020-2026 HISTORICAL INGRESS AUDIT ===", flush=True)
    t0 = perf_counter()
    audit_events = scan_ingresses(
        engine=engine,
        start=AUDIT_START,
        end=AUDIT_END,
        step=AUDIT_OUTER_STEP,
    )
    audit_elapsed = perf_counter() - t0
    print(f"Scanned 2020-2026 in {audit_elapsed:.2f}s -> {len(audit_events)} events", flush=True)

    enriched_rows = []
    for ev in audit_events:
        check = _verify_event_before_after(engine, ev)
        enriched_rows.append({**ev, **check})

    df = pd.DataFrame(enriched_rows)
    df["timestamp_dt"] = pd.to_datetime(df["timestamp_utc"], utc=True)

    chronological = bool(df["timestamp_dt"].is_monotonic_increasing)
    duplicate_count = int(
        df.duplicated(subset=["event_type", "event_key", "timestamp_utc"]).sum()
    )
    total_verified = int(df["verified"].sum())
    total_adjacent_ok = int(df["adjacent_ok"].sum())
    wraparound_count = int(
        (
            ((df["previous_sign"] == "Pisces") & (df["new_sign"] == "Aries"))
            | ((df["previous_sign"] == "Aries") & (df["new_sign"] == "Pisces"))
        ).sum()
    )

    df.drop(columns=["timestamp_dt"]).to_csv(EVENTS_CSV, index=False)

    # Per-body summary table
    summary_rows = []
    for body, grp in df.groupby("planet_a", sort=False):
        fwd = int((grp["direction"] == "FORWARD").sum())
        rev = int((grp["direction"] == "RETROGRADE").sum())
        dups = int(grp.duplicated(subset=["event_type", "event_key", "timestamp_utc"]).sum())
        mono = bool(grp["timestamp_dt"].is_monotonic_increasing)
        summary_rows.append({
            "planet_a": body,
            "node_model": grp["node_model"].iloc[0],
            "total_events": len(grp),
            "forward_count": fwd,
            "retrograde_count": rev,
            "verified_before_after": int(grp["verified"].sum()),
            "adjacent_sign_ok": int(grp["adjacent_ok"].sum()),
            "duplicates": dups,
            "chronological": mono,
            "first_event_utc": grp["timestamp_utc"].iloc[0],
            "last_event_utc": grp["timestamp_utc"].iloc[-1],
        })
    summary_df = pd.DataFrame(summary_rows).sort_values("planet_a").reset_index(drop=True)
    summary_df.to_csv(SUMMARY_CSV, index=False)

    print("\n=== PHASE 5: SAMPLING INTERVAL COMPARISON (2024-01-01 -> 2025-01-01) ===", flush=True)
    comp_results: dict[str, tuple[float, list[dict], int]] = {}
    for label, step in COMP_STEPS:
        ts0 = perf_counter()
        evs = scan_ingresses(engine=engine, start=COMP_START, end=COMP_END, step=step)
        dt_s = perf_counter() - ts0
        ev_df = pd.DataFrame(evs)
        dups = int(ev_df.duplicated(subset=["event_type", "event_key", "timestamp_utc"]).sum()) if not ev_df.empty else 0
        comp_results[label] = (dt_s, evs, dups)
        print(f"  step={label:>3s}: {len(evs)} events, dups={dups}, elapsed={dt_s:.2f}s", flush=True)

    ref_evs = comp_results["5m"][1]
    diff_rows = []
    for label, _ in COMP_STEPS:
        dt_s, evs, dups = comp_results[label]
        m = _match_runs(ref_evs, evs)
        diff_rows.append({
            "outer_step": label,
            "effective_sample": f"{int(min(dict(COMP_STEPS)[label], _INGRESS_SAMPLE_CAP).total_seconds() // 60)}m",
            "events": len(evs),
            "duplicates": dups,
            "elapsed_s": round(dt_s, 2),
            "matched_vs_5m": m["matched"],
            "missed_vs_5m": m["only_in_ref"],
            "extra_vs_5m": m["only_in_cand"],
            "sign_dir_mismatches": m["sign_or_dir_mismatches"],
            "avg_diff_us_vs_5m": round(m["avg_diff_us"], 2),
            "max_diff_us_vs_5m": round(m["max_diff_us"], 2),
        })
    diff_df = pd.DataFrame(diff_rows)

    # Render Markdown Report
    rev = _git_revision()
    report_lines = [
        "# Ingress Scanner Validation Report (2020–2026)",
        "",
        "## 1. Provenance & Configuration",
        f"- **Git revision:** `{rev}`",
        f"- **Ephemeris directory:** `{EPHE_DIR}` (`require_swiss_files=True`, source verified: `SWIEPH`)",
        "- **Zodiac & Ayanamsa:** Sidereal Lahiri (`SIDM_LAHIRI`), 0-based 30° sign convention (`30.0°` belongs to next sign)",
        f"- **Historical audit window:** `{AUDIT_START.isoformat()}` → `{AUDIT_END.isoformat()}` (`outer_step=6h`, internal `_INGRESS_SAMPLE_CAP=15m`, runtime `{audit_elapsed:.2f}s`)",
        f"- **Sampling comparison window (Phase 5):** `{COMP_START.isoformat()}` → `{COMP_END.isoformat()}`",
        "",
        "## 2. Phase 4 & 6 — Historical Dataset Audit (2020–2026)",
        f"- **Total events:** `{len(df)}`",
        f"- **Before/after `±60s` verified:** `{total_verified} / {len(df)}`",
        f"- **Adjacent sign transitions (`±1` mod 12):** `{total_adjacent_ok} / {len(df)}`",
        f"- **0°/360° wraparound transitions (Pisces ↔ Aries):** `{wraparound_count}`",
        f"- **Duplicates (`event_type, event_key, timestamp_utc`):** `{duplicate_count}`",
        f"- **Strictly chronological:** `{chronological}`",
        "",
        _to_markdown(summary_df),
        "",
        "## 3. Phase 5 — Sampling Interval Comparison (2024)",
        "Because `scan_ingresses` caps its internal sampling interval at `_INGRESS_SAMPLE_CAP = 15 minutes`, outer steps of `6h`, `1h`, and `15m` all evaluate on the same 15-minute internal grid (not independent). The `5m` run drops the internal interval to 5 minutes and provides an independent finer check.",
        "",
        _to_markdown(diff_df),
        "",
        "## 4. Known Limitations",
        "- Passing tests and historical verification demonstrate accuracy over the tested dates and configurations; they do not establish any predictive link between ingresses and XAUUSD price action.",
        "- At outer steps `>= 15m`, the internal 15-minute cap means two crossings of the same boundary separated by `< 15m` inside a single 15-minute bucket would require passing `step <= 5m`.",
    ]
    REPORT_MD.write_text("\n".join(report_lines) + "\n", encoding="utf-8")
    print(f"\nSaved:\n  {EVENTS_CSV}\n  {SUMMARY_CSV}\n  {REPORT_MD}", flush=True)


if __name__ == "__main__":
    main()
