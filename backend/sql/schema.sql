CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS data_sources (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name TEXT NOT NULL,
  publisher TEXT NOT NULL,
  source_url TEXT NOT NULL,
  licence TEXT,
  geography_resolution TEXT,
  collection_period TEXT,
  publication_date DATE,
  retrieved_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  reliability_notes TEXT,
  limitations TEXT,
  checksum_sha256 TEXT,
  version_label TEXT
);

CREATE TABLE IF NOT EXISTS boundary_sets (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name TEXT NOT NULL,
  publisher TEXT NOT NULL,
  version_label TEXT NOT NULL,
  effective_from DATE,
  effective_to DATE,
  source_id UUID REFERENCES data_sources(id),
  geom geometry(MultiPolygon, 4326) NOT NULL
);
CREATE INDEX IF NOT EXISTS boundary_sets_geom_gix ON boundary_sets USING GIST (geom);

CREATE TABLE IF NOT EXISTS area_indicators (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  boundary_set_id UUID NOT NULL REFERENCES boundary_sets(id),
  area_code TEXT NOT NULL,
  layer TEXT NOT NULL CHECK (layer IN ('general_crime','womens_safety','road_safety','infrastructure')),
  category_code TEXT NOT NULL,
  period_start DATE NOT NULL,
  period_end DATE NOT NULL,
  numerator BIGINT,
  denominator DOUBLE PRECISION,
  rate DOUBLE PRECISION,
  score DOUBLE PRECISION,
  classification TEXT NOT NULL CHECK (classification IN ('RED','YELLOW','GREEN','GREY')),
  confidence TEXT NOT NULL CHECK (confidence IN ('HIGH','MEDIUM','LOW','INSUFFICIENT_DATA')),
  source_id UUID NOT NULL REFERENCES data_sources(id),
  method_version TEXT NOT NULL,
  limitations TEXT,
  suppressed BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE(boundary_set_id, area_code, layer, category_code, period_start, period_end, source_id, method_version)
);
CREATE INDEX IF NOT EXISTS area_indicators_lookup_idx ON area_indicators(area_code, layer, period_end);

-- Intentionally no victim, suspect, accused-person or household-level tables.

-- Current administrative geography. Keep boundary vintage explicit: the 2025
-- GBA ward scheme supersedes historical BBMP ward vintages for current views.
CREATE TABLE IF NOT EXISTS administrative_areas (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  boundary_set_id UUID NOT NULL REFERENCES boundary_sets(id) ON DELETE CASCADE,
  area_code TEXT NOT NULL,
  area_name TEXT,
  corporation_name TEXT,
  source_properties JSONB NOT NULL DEFAULT '{}'::jsonb,
  geom geometry(MultiPolygon, 4326) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE(boundary_set_id, area_code)
);
CREATE INDEX IF NOT EXISTS administrative_areas_geom_gix ON administrative_areas USING GIST (geom);
CREATE INDEX IF NOT EXISTS administrative_areas_code_idx ON administrative_areas(area_code);

-- Store immutable ingestion snapshots; never silently overwrite a prior boundary vintage.
CREATE TABLE IF NOT EXISTS ingestion_runs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  source_id UUID REFERENCES data_sources(id),
  boundary_set_id UUID REFERENCES boundary_sets(id),
  started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  completed_at TIMESTAMPTZ,
  status TEXT NOT NULL CHECK (status IN ('STARTED','SUCCEEDED','FAILED','REJECTED')),
  feature_count INTEGER,
  checksum_sha256 TEXT,
  validation_report JSONB NOT NULL DEFAULT '{}'::jsonb,
  error_message TEXT
);

-- Non-spatial aggregates stay separate from ward indicators. This prevents
-- citywide or police-station totals from being displayed as ward-level values.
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
