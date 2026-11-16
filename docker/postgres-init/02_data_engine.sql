-- Stage 4: aggregate-only, immutable, provenance-aware observations.
ALTER TABLE area_indicators
  ADD COLUMN IF NOT EXISTS suppressed BOOLEAN NOT NULL DEFAULT FALSE;

CREATE INDEX IF NOT EXISTS area_indicators_source_idx ON area_indicators(source_id);
CREATE INDEX IF NOT EXISTS area_indicators_period_idx ON area_indicators(period_start, period_end);

-- A source checksum is an immutable dataset-version identity. The importer
-- checks for an existing checksum before inserting a new source/version.
CREATE UNIQUE INDEX IF NOT EXISTS data_sources_checksum_version_uq
  ON data_sources(checksum_sha256, version_label)
  WHERE checksum_sha256 IS NOT NULL AND checksum_sha256 <> '';

-- Imported aggregates must never contain person-level fields. This registry
-- records a dataset's declared granularity and source metadata only.
CREATE TABLE IF NOT EXISTS dataset_imports (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  source_id UUID NOT NULL REFERENCES data_sources(id),
  boundary_set_id UUID NOT NULL REFERENCES boundary_sets(id),
  checksum_sha256 TEXT NOT NULL,
  row_count INTEGER NOT NULL,
  suppressed_row_count INTEGER NOT NULL DEFAULT 0,
  imported_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  status TEXT NOT NULL CHECK (status IN ('SUCCEEDED','REJECTED')),
  validation_report JSONB NOT NULL DEFAULT '{}'::jsonb,
  UNIQUE(checksum_sha256, boundary_set_id)
);

-- Non-spatial aggregates stay separate from ward indicators.
CREATE TABLE IF NOT EXISTS citywide_indicators (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  metric_code TEXT NOT NULL,
  period_year INTEGER NOT NULL CHECK (period_year BETWEEN 1900 AND 2100),
  value DOUBLE PRECISION NOT NULL CHECK (value >= 0),
  unit TEXT NOT NULL,
  geography TEXT NOT NULL,
  source_id UUID NOT NULL REFERENCES data_sources(id),
  notes TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE(metric_code, period_year, geography, source_id)
);
CREATE INDEX IF NOT EXISTS citywide_indicators_metric_year_idx
  ON citywide_indicators(metric_code, period_year);
