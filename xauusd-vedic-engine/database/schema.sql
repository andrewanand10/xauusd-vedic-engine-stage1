-- PostgreSQL schema. All timestamps are UTC (TIMESTAMPTZ).
CREATE TABLE IF NOT EXISTS data_sources (
  source_id BIGSERIAL PRIMARY KEY, source_name TEXT NOT NULL,
  source_type TEXT NOT NULL, vendor TEXT, symbol TEXT,
  timezone_name TEXT, price_basis TEXT, license_notes TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS calculation_runs (
  run_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  engine_version TEXT NOT NULL, pyswisseph_version TEXT,
  ephemeris_file_set TEXT, ephemeris_source TEXT NOT NULL,
  zodiac TEXT NOT NULL CHECK (zodiac='sidereal'),
  ayanamsa TEXT NOT NULL CHECK (ayanamsa='Lahiri'),
  node_primary TEXT NOT NULL CHECK (node_primary='mean'),
  node_comparison TEXT NOT NULL CHECK (node_comparison='true'),
  config_json JSONB NOT NULL, started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  completed_at TIMESTAMPTZ, status TEXT NOT NULL DEFAULT 'running'
);
CREATE TABLE IF NOT EXISTS market_bars (
  source_id BIGINT REFERENCES data_sources(source_id),
  symbol TEXT NOT NULL DEFAULT 'XAUUSD', timeframe TEXT NOT NULL,
  bar_open_utc TIMESTAMPTZ NOT NULL, bar_close_utc TIMESTAMPTZ NOT NULL,
  open NUMERIC(20,8) NOT NULL, high NUMERIC(20,8) NOT NULL,
  low NUMERIC(20,8) NOT NULL, close NUMERIC(20,8) NOT NULL,
  tick_volume NUMERIC(24,4), spread NUMERIC(20,8),
  PRIMARY KEY(source_id,symbol,timeframe,bar_open_utc),
  CHECK(high>=low), CHECK(high>=open AND high>=close), CHECK(low<=open AND low<=close)
);
CREATE TABLE IF NOT EXISTS planetary_positions (
  run_id UUID NOT NULL REFERENCES calculation_runs(run_id),
  timestamp_utc TIMESTAMPTZ NOT NULL, planet TEXT NOT NULL,
  node_model TEXT NOT NULL DEFAULT 'not_applicable',
  longitude_sidereal DOUBLE PRECISION NOT NULL CHECK(longitude_sidereal>=0 AND longitude_sidereal<360),
  longitude_tropical DOUBLE PRECISION NOT NULL CHECK(longitude_tropical>=0 AND longitude_tropical<360),
  latitude DOUBLE PRECISION NOT NULL, distance_au DOUBLE PRECISION NOT NULL,
  speed_longitude_deg_day DOUBLE PRECISION NOT NULL, retrograde BOOLEAN NOT NULL,
  sign_index SMALLINT NOT NULL CHECK(sign_index BETWEEN 0 AND 11), sign_name TEXT NOT NULL,
  sign_degree DOUBLE PRECISION NOT NULL, nakshatra_index SMALLINT NOT NULL CHECK(nakshatra_index BETWEEN 0 AND 26),
  nakshatra_name TEXT NOT NULL, nakshatra_pada SMALLINT NOT NULL CHECK(nakshatra_pada BETWEEN 1 AND 4),
  ayanamsa_degrees DOUBLE PRECISION NOT NULL, ephemeris_source TEXT NOT NULL,
  PRIMARY KEY(run_id,timestamp_utc,planet)
);
CREATE INDEX IF NOT EXISTS ix_positions_planet_time ON planetary_positions(planet,timestamp_utc);
CREATE TABLE IF NOT EXISTS aspect_observations (
  run_id UUID NOT NULL REFERENCES calculation_runs(run_id), timestamp_utc TIMESTAMPTZ NOT NULL,
  planet_a TEXT NOT NULL, planet_b TEXT NOT NULL, aspect_angle DOUBLE PRECISION NOT NULL,
  separation_degrees DOUBLE PRECISION NOT NULL, orb_degrees DOUBLE PRECISION NOT NULL,
  applying BOOLEAN NOT NULL, relative_speed_deg_day DOUBLE PRECISION NOT NULL,
  node_model TEXT NOT NULL,
  PRIMARY KEY(run_id,timestamp_utc,planet_a,planet_b,aspect_angle)
);
CREATE INDEX IF NOT EXISTS ix_aspects_time ON aspect_observations(timestamp_utc,aspect_angle);
CREATE TABLE IF NOT EXISTS planetary_events (
  event_id BIGSERIAL PRIMARY KEY, run_id UUID NOT NULL REFERENCES calculation_runs(run_id),
  event_type TEXT NOT NULL, event_key TEXT NOT NULL, timestamp_utc TIMESTAMPTZ NOT NULL,
  planet_a TEXT, planet_b TEXT, target_degrees DOUBLE PRECISION,
  observed_degrees DOUBLE PRECISION, node_model TEXT NOT NULL, details JSONB NOT NULL DEFAULT '{}'::jsonb,
  UNIQUE(run_id,event_type,event_key,timestamp_utc)
);
CREATE INDEX IF NOT EXISTS ix_events_time_type ON planetary_events(timestamp_utc,event_type);
CREATE TABLE IF NOT EXISTS lunar_phase_observations (
  run_id UUID NOT NULL REFERENCES calculation_runs(run_id), timestamp_utc TIMESTAMPTZ NOT NULL,
  phase_angle_degrees DOUBLE PRECISION NOT NULL, illumination_fraction DOUBLE PRECISION NOT NULL,
  phase_bucket TEXT NOT NULL, PRIMARY KEY(run_id,timestamp_utc)
);
CREATE TABLE IF NOT EXISTS feature_observations (
  run_id UUID NOT NULL REFERENCES calculation_runs(run_id), timestamp_utc TIMESTAMPTZ NOT NULL,
  symbol TEXT NOT NULL DEFAULT 'XAUUSD', timeframe TEXT NOT NULL,
  feature_version TEXT NOT NULL, features JSONB NOT NULL,
  PRIMARY KEY(run_id,timestamp_utc,symbol,timeframe,feature_version)
);
CREATE TABLE IF NOT EXISTS backtest_signals (
  signal_id BIGSERIAL PRIMARY KEY, run_id UUID NOT NULL REFERENCES calculation_runs(run_id),
  timestamp_utc TIMESTAMPTZ NOT NULL, symbol TEXT NOT NULL, timeframe TEXT NOT NULL,
  model_version TEXT NOT NULL, signal TEXT NOT NULL CHECK(signal IN ('LONG','SHORT','FLAT','VOLATILITY_WATCH','REVERSAL_WATCH')),
  score DOUBLE PRECISION, entry_price NUMERIC(20,8), stop_price NUMERIC(20,8),
  target_price NUMERIC(20,8), feature_snapshot JSONB NOT NULL,
  outcome_json JSONB, created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
