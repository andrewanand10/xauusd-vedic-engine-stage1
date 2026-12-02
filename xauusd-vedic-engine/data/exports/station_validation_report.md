# Planetary Station Validation Report

Period: 2020-01-01 to 2026-01-01
Ephemeris: Swiss Ephemeris (SWIEPH required)
Timezone for stored timestamps: UTC
Event matching tolerance: 300 seconds

## 1. Historical Event Counts

| Planet / Node | 6-hour | 1-hour | 15-minute |
|---|---:|---:|---:|
| MERCURY | 38 | 38 | 38 |
| VENUS | 8 | 8 | 8 |
| MARS | 6 | 6 | 6 |
| JUPITER | 11 | 11 | 11 |
| SATURN | 12 | 12 | 12 |
| RAHU_TRUE | N/A | 320 | 320 |

## 2. Sampling Interval Comparisons

| Planet | Comparison | Matched | Unmatched first | Unmatched second | Max difference (sec) |
|---|---|---:|---:|---:|---:|
| MERCURY | 6h vs 1h | 38 | 0 | 0 | 0.010501 |
| MERCURY | 1h vs 15m | 38 | 0 | 0 | 0.000000 |
| VENUS | 6h vs 1h | 8 | 0 | 0 | 0.044658 |
| VENUS | 1h vs 15m | 8 | 0 | 0 | 0.000000 |
| MARS | 6h vs 1h | 6 | 0 | 0 | 0.042607 |
| MARS | 1h vs 15m | 6 | 0 | 0 | 0.000000 |
| JUPITER | 6h vs 1h | 11 | 0 | 0 | 0.183664 |
| JUPITER | 1h vs 15m | 11 | 0 | 0 | 0.000000 |
| SATURN | 6h vs 1h | 12 | 0 | 0 | 0.541739 |
| SATURN | 1h vs 15m | 12 | 0 | 0 | 0.000000 |
| RAHU_TRUE | 1h vs 15m | 320 | 0 | 0 | 0.000000 |

## 3. Interpretation

The five classical planets Mercury, Venus, Mars, Jupiter and Saturn showed agreement across the 6-hour, 1-hour and 15-minute scans in the tested 2020-2026 period.

True Rahu produced 316 events in the 6-hour scan and 320 events in both the 1-hour and 15-minute scans. Four additional events were found by the finer scans.

The 1-hour and 15-minute True Rahu scans matched all 320 events in the earlier comparison.

## 4. Provisional Working Intervals

| Planet / Node | Working interval |
|---|---|
| MERCURY | 6 hours |
| VENUS | 6 hours |
| MARS | 6 hours |
| JUPITER | 6 hours |
| SATURN | 6 hours |
| RAHU_TRUE | 1 hour |

## 5. Limitations

- These comparisons use the same station-detection algorithm and Swiss Ephemeris calculations.
- Agreement across sampling intervals is empirical convergence, not mathematical proof of completeness.
- The recursive midpoint scanner has a documented limitation: it can miss multiple crossings when endpoint and midpoint speed signs do not reveal them.
- The four-crossing synthetic test remains marked as strict xfail.
- Independent astronomical verification and broader historical testing remain necessary.
- These results do not establish predictive value for XAUUSD price movements.

## 6. Overall Status

**Status: Provisional sampling validation completed.**
Further scanner completeness and independent ephemeris validation are still required before research use.