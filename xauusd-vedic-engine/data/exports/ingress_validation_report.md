# Ingress Scanner Validation Report (2020–2026)

## 1. Provenance & Configuration
- **Git revision:** `5161231`
- **Ephemeris directory:** `data\ephe` (`require_swiss_files=True`, source verified: `SWIEPH`)
- **Zodiac & Ayanamsa:** Sidereal Lahiri (`SIDM_LAHIRI`), 0-based 30° sign convention (`30.0°` belongs to next sign)
- **Historical audit window:** `2020-01-01T00:00:00+00:00` → `2026-01-01T00:00:00+00:00` (`outer_step=6h`, internal `_INGRESS_SAMPLE_CAP=15m`, runtime `104.05s`)
- **Sampling comparison window (Phase 5):** `2024-01-01T00:00:00+00:00` → `2025-01-01T00:00:00+00:00`

## 2. Phase 4 & 6 — Historical Dataset Audit (2020–2026)
- **Total events:** `1274`
- **Before/after `±60s` verified:** `1274 / 1274`
- **Adjacent sign transitions (`±1` mod 12):** `1274 / 1274`
- **0°/360° wraparound transitions (Pisces ↔ Aries):** `109`
- **Duplicates (`event_type, event_key, timestamp_utc`):** `0`
- **Strictly chronological:** `True`

| planet_a | node_model | total_events | forward_count | retrograde_count | verified_before_after | adjacent_sign_ok | duplicates | chronological | first_event_utc | last_event_utc |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| JUPITER | not_applicable | 12 | 9 | 3 | 12 | 12 | 0 | True | 2020-03-29T22:24:57.222221+00:00 | 2025-12-05T11:54:46.563739+00:00 |
| KETU_MEAN | mean | 4 | 0 | 4 | 4 | 4 | 0 | True | 2020-09-23T05:11:51.432585+00:00 | 2025-05-18T14:04:33.373565+00:00 |
| KETU_TRUE | true | 4 | 0 | 4 | 4 | 4 | 0 | True | 2020-09-19T15:52:34.147627+00:00 | 2025-05-29T18:47:37.112867+00:00 |
| MARS | not_applicable | 43 | 40 | 3 | 43 | 43 | 0 | True | 2020-02-07T22:21:52.237306+00:00 | 2025-12-07T14:47:49.569502+00:00 |
| MERCURY | not_applicable | 88 | 80 | 8 | 88 | 88 | 0 | True | 2020-01-13T06:04:51.915314+00:00 | 2025-12-29T01:53:56.746159+00:00 |
| MOON | not_applicable | 963 | 963 | 0 | 963 | 963 | 0 | True | 2020-01-01T16:08:15.654771+00:00 | 2025-12-31T03:53:13.140254+00:00 |
| RAHU_MEAN | mean | 4 | 0 | 4 | 4 | 4 | 0 | True | 2020-09-23T05:11:51.432585+00:00 | 2025-05-18T14:04:33.373565+00:00 |
| RAHU_TRUE | true | 4 | 0 | 4 | 4 | 4 | 0 | True | 2020-09-19T15:52:34.147627+00:00 | 2025-05-29T18:47:37.112867+00:00 |
| SATURN | not_applicable | 5 | 4 | 1 | 5 | 5 | 0 | True | 2020-01-24T04:26:32.057877+00:00 | 2025-03-29T16:15:09.212817+00:00 |
| SUN | not_applicable | 72 | 72 | 0 | 72 | 72 | 0 | True | 2020-01-14T20:38:04.932077+00:00 | 2025-12-15T22:50:05.881550+00:00 |
| VENUS | not_applicable | 75 | 73 | 2 | 75 | 75 | 0 | True | 2020-01-08T22:52:52.969117+00:00 | 2025-12-20T02:15:28.895498+00:00 |

## 3. Phase 5 — Sampling Interval Comparison (2024)
Because `scan_ingresses` caps its internal sampling interval at `_INGRESS_SAMPLE_CAP = 15 minutes`, outer steps of `6h`, `1h`, and `15m` all evaluate on the same 15-minute internal grid (not independent). The `5m` run drops the internal interval to 5 minutes and provides an independent finer check.

| outer_step | effective_sample | events | duplicates | elapsed_s | matched_vs_5m | missed_vs_5m | extra_vs_5m | sign_dir_mismatches | avg_diff_us_vs_5m | max_diff_us_vs_5m |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 6h | 15m | 211 | 0 | 18.42 | 211 | 0 | 0 | 0 | 0.0 | 0.0 |
| 1h | 15m | 211 | 0 | 17.22 | 211 | 0 | 0 | 0 | 0.0 | 0.0 |
| 15m | 15m | 211 | 0 | 18.08 | 211 | 0 | 0 | 0 | 0.0 | 0.0 |
| 5m | 5m | 211 | 0 | 171.69 | 211 | 0 | 0 | 0 | 0.0 | 0.0 |

## 4. Phase 7 — Full Regression Test Verification
- **Command:** `.venv\Scripts\python.exe -m pytest tests -v`
- **Result:** **`92 passed in 5.24s`** (`test_ingress.py`: `36`, `test_events.py`: `26`, `test_aspects.py`: `7`, `test_cli.py`: `7`, `test_geometry.py`: `6`, `test_ephemeris.py`: `5`, `test_lunar.py`: `5`).

## 5. Known Limitations
- Passing tests and historical verification demonstrate accuracy over the tested dates and configurations; they do not establish any predictive link between ingresses and XAUUSD price action.
- At outer steps `>= 15m`, the internal 15-minute cap means two crossings of the same boundary separated by `< 15m` inside a single 15-minute bucket would require passing `step <= 5m`.
