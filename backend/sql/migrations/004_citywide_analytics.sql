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
