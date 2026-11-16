# URBIS Stage 12 — product identity and scope cleanup

## Changes
- Adopted the supplied URBIS logo in the Android application header and app launcher icon.
- Renamed the Android application label and API title to URBIS.
- Removed the CPCB/AQI screens, Android network client, backend routes, adapter, station snapshot, AQI-specific environment settings, and AQI catalogue records.
- Updated the active data catalogue to `catalogue_stage12.csv`.
- Kept only source-backed data already in the project. No synthetic observations or placeholder geometry were added.

## Verification
- Backend test suite: see `TEST_REPORT_STAGE_12.md`.
- Android Gradle build: not run in this environment; do not treat the app as an installable APK yet.
- Google Maps: requires a valid Maps SDK key.
- Physical-device API connectivity: requires a reachable HTTPS deployment or a deliberately configured local development endpoint.
- PostGIS/Docker: requires an environment with Docker and a configured database; not certified by this cleanup.

## Product rule
Unavailable, unverified, or unconfigured sources must be shown as unavailable. Do not generate demo values, synthetic polygons, inferred ward risk scores, or claims of live updates.
