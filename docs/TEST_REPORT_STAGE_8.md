# Stage 8 test report

## Backend checks

- `pytest`: **27 passed**.
- Python `compileall`: passed.
- API smoke checks: `/health`, `/v1/data-catalogue`, `/v1/quality/summary`, `/v1/traffic/congestion/hourly`, `/v1/traffic/congestion/coverage`, `/v1/analytics/citywide/road-safety`, and `/v1/analytics/traffic-stations?year=2025` all returned HTTP 200.
- Catalogue contains five source records; only the pre-existing citywide annual road-safety extract is loaded. Congestion observations remain unavailable.

- API endpoint contract for empty/unavailable congestion observations.
- Valid citywide observation parsing.
- Rejection of non-citywide geography.
- Rejection of timestamps without timezone offsets.
- Coverage endpoint explicitly reports citywide scope and no verified observations.
- Existing API, catalogue, GIS and import-contract regression tests.

## External validation

- BTP statistics page search listing indicates congestion length in km by hour of day.
- Direct official-page retrieval failed with a proxy error; no underlying values or update timestamp were independently validated.
- Public BTP enforcement dataset documentation was inspected and confirmed to describe enforcement counts, not congestion lengths; it was not imported.

## Build status

Android Gradle compilation and on-device rendering were not run because Android SDK/Gradle are unavailable in this environment. Docker/PostGIS integration was not run because Docker is unavailable. No APK was generated.
