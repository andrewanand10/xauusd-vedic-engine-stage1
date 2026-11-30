# XAUUSD Vedic Planetary Engine — Stage 1

A reproducible calculation and data-ingestion foundation for research into XAUUSD and Vedic sidereal planetary configurations. This project calculates astronomical features; it does **not** claim planetary positions cause gold-price movements or generate validated trading signals.

## Fixed research conventions

- Geocentric ecliptic positions.
- Sidereal zodiac using Swiss Ephemeris Lahiri/Chitrapaksha mode.
- Sun, Moon, Mercury, Venus, Mars, Jupiter and Saturn.
- Mean Rahu/Ketu as the primary node set; true Rahu/Ketu retained as a separate comparison set.
- Ketu is defined as the exact antipode of the corresponding Rahu, with identical angular speed.
- All timestamps stored in UTC. Convert to `Asia/Kolkata` only for display.
- Longitudes are normalized to [0, 360); sign index is zero-based.

## Important licensing and ephemeris-file note

`pyswisseph` is a Python binding to Swiss Ephemeris. Review the Swiss Ephemeris licensing terms (AGPL or professional license, depending on distribution/use) before commercial deployment. The Swiss Ephemeris data files are not bundled. Obtain and configure the appropriate ephemeris files and verify their licensing. `require_swiss_files: true` makes the wrapper reject fallback calculations if Swiss ephemeris files are unavailable. The default is `false` for initial local testing and may use the built-in Moshier fallback; record `ephemeris_source` and do not mix sources within one research run.

## Install

Python 3.10+ recommended.

```bash
python -m venv .venv
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[test]"
```

Set `ephemeris_path` in `config/settings.yaml` to the directory containing licensed Swiss Ephemeris files. For strict Swiss-file calculations set `require_swiss_files: true`. With the default `null` path and `false` setting, the library may use its built-in Moshier fallback; this is suitable only for initial smoke tests, not a mixed-source historical study.

## Run

```bash
vedic-engine validate
vedic-engine snapshot --at 2026-11-27T07:45:00Z
vedic-engine batch --start 2026-01-01T00:00:00Z --end 2026-01-03T00:00:00Z --step-minutes 1440
pytest
```

The snapshot command writes `planet_positions.csv`, `aspect_observations.csv` and `lunar_phase.json` to `data/exports/`.

## Data model

Apply `database/schema.sql` to PostgreSQL. Store market OHLC bars separately from ephemeris observations. Every calculation run records engine version, configuration, ephemeris source and node convention. This makes reruns auditable and prevents mean-node and true-node observations from being silently merged.

### Core tables

- `data_sources`: broker/feed provenance and license notes.
- `market_bars`: XAUUSD OHLC, timeframe, UTC candle boundaries, tick volume and spread.
- `calculation_runs`: code/config/ephemeris provenance.
- `planetary_positions`: tropical and sidereal longitude, speed, sign, nakshatra and source.
- `aspect_observations`: pairwise aspect proximity, orb, applying/separating estimate and relative speed.
- `planetary_events`: event calendar, including sign ingresses and future exact aspect/station events.
- `lunar_phase_observations`: phase angle and illumination.
- `feature_observations`: versioned model feature vectors.
- `backtest_signals`: later-stage signals and outcomes.

## Calculation details

- Sidereal longitude is calculated directly using `FLG_SIDEREAL` and `SIDM_LAHIRI`.
- Tropical longitude is calculated separately without the sidereal flag.
- Longitude speed is Swiss Ephemeris speed in degrees/day.
- Retrograde is represented by negative longitudinal speed. Station detection in Stage 1 is not yet an exact event solver; use a root-finding scan over speed in the event-calendar extension before treating a station timestamp as exact.
- Nakshatra spans are equal 13°20′ divisions; pada is one quarter of a nakshatra.
- Aspect observations use the configured orb. `applying` is estimated by comparing aspect error at the timestamp and a short look-ahead timestamp. Near exactness, this is a numerical local estimate.
- The current aspect observation routine includes all body pairs, including node variants; research filters should explicitly choose one node model at a time to avoid duplicated correlated tests.

## Data quality rules before backtesting

1. Keep one broker/source and one candle-boundary convention per dataset.
2. Store UTC open and close timestamps; never infer timezone from a naive timestamp.
3. Preserve missing bars; do not forward-fill OHLC.
4. Record spread/commission assumptions and broker daylight-saving session changes.
5. Calculate features only using information available at or before the signal timestamp.
6. Freeze the ephemeris version, file set, flags and configuration per run.
7. Compare selected timestamps against an independent Swiss Ephemeris reference output before large historical jobs.
8. Do not optimize event orbs and thresholds on the final holdout period.

## Stage 1 limitations / next engineering increment

This is the calculation and schema baseline. For full research-grade event production, next add (a) exact aspect-crossing root finding with angular unwrapping, (b) station root finding on longitudinal speed, (c) ingress scanning with wrap-safe bracketing, (d) bulk ephemeris caching and PostgreSQL loaders, (e) broker OHLC importers, and (f) independent benchmark fixtures. Do not label the engine production-validated until those checks pass against licensed ephemeris data and reference timestamps.
