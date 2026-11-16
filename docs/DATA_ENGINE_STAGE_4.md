# Stage 4 — Aggregate data engine and provenance API

## What is implemented

- Optional PostGIS connection via `ATLAS_DATABASE_URL`.
- API readiness reports whether PostGIS is configured and reachable.
- PostGIS-backed ward GeoJSON, when a validated boundary vintage has been imported.
- `GET /v1/data-sources` exposes registered dataset provenance.
- `GET /v1/areas/{area_id}/indicators?layer=...` returns source-attributed area aggregates.
- `GET /v1/areas/{area_id}/profile` combines the boundary with available aggregate observations.
- Aggregate CSV importer accepts a strict, fixed header and rejects extra fields (including person-level fields).
- CSV import validates dates, numeric values, layer names and area codes against a boundary vintage.
- Dataset versions are checksum-identified and duplicate imports are rejected.
- Counts below five are suppressed and not returned by the API.
- Imported observations are stored as unscored with GREY classification until a separately reviewed and calibrated scoring method is approved.
- Data source, licence, publisher, URL, reporting period, geography, version, checksum and limitations are retained.

## What is not implemented / not claimed

- No official ward boundary vintage is bundled or certified.
- No genuine crime, women's safety, transport accident or infrastructure dataset is bundled.
- No safety scores or red/yellow/green classifications are calculated.
- No automatic source crawling or scheduled refresh is enabled.
- No deployment, TLS, authentication or production security audit is complete.
- A successful CSV import proves structural acceptance only, not that the source is authoritative or that its statistics are unbiased.

## Setup

1. Install PostgreSQL with PostGIS.
2. Create an empty database and enable PostGIS.
3. Set `ATLAS_DATABASE_URL`, for example:

   `postgresql://atlas_user:YOUR_PASSWORD@localhost:5432/atlas`

4. Apply the schema and migration:

   ```bash
   psql "$ATLAS_DATABASE_URL" -f sql/schema.sql
   psql "$ATLAS_DATABASE_URL" -f sql/migrations/003_data_engine.sql
   ```

5. Import a legally reconciled boundary vintage using the Stage 2 boundary importer.
6. Import a source's aggregate CSV only after confirming its licence, reporting period, geographic resolution and category definitions.

## Aggregate CSV contract

The CSV must contain exactly these columns:

`area_code,layer,category_code,period_start,period_end,numerator,denominator,rate`

Allowed `layer` values: `general_crime`, `womens_safety`, `road_safety`, `infrastructure`.

Example invocation (replace all values with verified source metadata):

```bash
python scripts/import_aggregate_csv.py data/verified_ward_aggregates.csv \
  --boundary-set-id YOUR_BOUNDARY_SET_UUID \
  --name "Dataset title" --publisher "Publishing authority" \
  --source-url "https://source.example/dataset" --licence "Verified licence" \
  --collection-period "2025 calendar year" --publication-date 2026-06-01 \
  --version "publisher-version-1" --reliability-notes "Describe source reliability and validation" \
  --limitations "Geographic and reporting limitations"
```

The example URL is illustrative only; it is not a real source. The importer does not geocode incidents, infer ward allocations, calculate risk scores, or turn citywide totals into ward statistics.

## API checks

- `GET /health`
- `GET /v1/layers`
- `GET /v1/data-sources`
- `GET /v1/boundaries/wards`
- `GET /v1/areas/{area_code}/indicators`
- `GET /v1/areas/{area_code}/profile`

When PostGIS is configured but unavailable, database-backed endpoints return HTTP 503 rather than silently hiding the failure or substituting stale local data.
