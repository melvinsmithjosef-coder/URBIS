# Stage 5 — Citywide analytics and source-backed road-safety series

## What is implemented

- Added a separate `citywide_indicators` table. It is intentionally distinct from `area_indicators` so city totals cannot accidentally be joined to ward polygons.
- Added an initial sourced Bengaluru Traffic Police citywide road-accident series for 2022–2024, transcribed from the BTP New Year Press Note table titled **ACCIDENT SCENARIO**.
- Added `/v1/analytics/citywide/road-safety` and `/v1/analytics/coverage`.
- The citywide endpoint reports `geography_resolution: CITYWIDE`, returns source metadata and limitations, and explicitly says it must not be displayed as ward-level estimates.
- Fresh Docker database initialization seeds the 15 aggregate metric values and source record through `03_seed_citywide_road_safety.sql`.

## Seeded figures

| Year | Total crashes | Fatal crashes | Non-fatal crashes | Killed | Injured |
|---:|---:|---:|---:|---:|---:|
| 2022 | 3,822 | 752 | 3,070 | 772 | 3,189 |
| 2023 | 4,974 | 882 | 4,092 | 910 | 4,191 |
| 2024 | 4,784 | 871 | 3,913 | 893 | 4,052 |

Source: Bengaluru Traffic Police New Year Press Note (2024), mirrored in the OpenCity catalogue. Source URL is recorded in `data_sources` and the API response. These are citywide values, not ward, police-station, road-segment, or neighbourhood values.

## Source reconciliation warning

A separate 2024 road-accident report surfaced in the OpenCity catalogue reports 4,769 Bengaluru City cases for 2024, while the BTP New Year Press Note table reports 4,784. The two reports may use different cut-offs or definitions. This implementation preserves the BTP press-note series as one named source/version and does not blend the two. The discrepancy must be resolved from source methodology before any combined trend is published.

## Existing Docker volume upgrade

Docker's `/docker-entrypoint-initdb.d` scripts run only when the database volume is first initialized. If you already created the Stage 4 volume, run the migration and seed manually from the project root:

```bash
docker compose exec -T db psql -U atlas -d atlas < backend/sql/migrations/004_citywide_analytics.sql
docker compose exec -T db psql -U atlas -d atlas < docker/postgres-init/03_seed_citywide_road_safety.sql
```

For a new install, `docker compose up --build` runs the schema and seed scripts automatically.

## API examples

- `GET /v1/analytics/citywide/road-safety`
- `GET /v1/analytics/coverage`

The road-safety series is a dashboard dataset only. It is not used to colour map polygons. Ward classifications remain GREY until matched, sufficiently granular, independently validated datasets and a defensible statistical method exist.

## Verification boundary

The CSV in `backend/data/btp_citywide_road_safety_2022_2024.csv` is a transparent human-readable copy of the cited published table. The Docker seed inserts the same values. The source PDF itself was not downloaded into this repository. The PostGIS SQL has not been executed against a live database in this environment; unit/API tests cover the no-database behavior and contract only.

## Local API without Docker

The API also reads the packaged CSV directly when `ATLAS_DATABASE_URL` is not set. This makes the citywide dashboard endpoint usable in a plain Python/FastAPI run. In this mode, the endpoint is read-only and reports zero ward observations and zero installed administrative polygons. The PostGIS seed is used when the database is configured.

## Other available crash data not yet imported

The OpenCity catalogue also lists station-wise BTP crash CSVs for 2018–2025, including 2025 station totals. They are not imported in Stage 5 because station names alone do not establish ward boundaries or exact police-jurisdiction geometry. A separate police-jurisdiction layer requires the corresponding validated jurisdiction data and a station-name crosswalk.
