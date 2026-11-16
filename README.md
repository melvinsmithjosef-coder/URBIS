# URBIS — Bengaluru public-data atlas

A privacy-first, evidence-led Android/GIS project branded with the supplied URBIS logo. The Jetpack Compose map client connects to the FastAPI GeoJSON ward endpoint and renders only boundary data that has actually been installed and validated.

**This is not yet a production safety atlas or an installation-ready APK.** No authoritative ward GeoJSON is bundled because the published 2025 GBA ward count remains unreconciled against the controlling Gazette and corrections. No crime records, victim details, or safety scores are included. All boundaries are shown as GREY until valid area-level safety evidence exists.

## Project layout
- `android/` — Kotlin + Jetpack Compose + Google Maps SDK map client
- `backend/` — FastAPI service, GeoJSON boundary store, PostGIS schema and ingestion scripts
- `backend/data/` — verified ward GeoJSON goes here (not bundled until validated)
- `data_registry/` — dataset provenance and boundary source registry
- `docs/` — methodology, data policy, GIS and Android map integration notes

## Backend setup
Python 3.11+ and PostgreSQL with PostGIS are recommended.

```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Open `http://127.0.0.1:8000/docs` on the development computer.

## GIS boundary workflow
See [`docs/GIS_STAGE_2.md`](docs/GIS_STAGE_2.md). The downloader needs internet access in the user's build environment. Inspect the candidate source and reconcile its feature count with official notifications before installing it. Do not guess a count to make validation pass.

## Android setup
See [`docs/ANDROID_MAP_STAGE_3.md`](docs/ANDROID_MAP_STAGE_3.md). A restricted Google Maps SDK for Android API key is required. For an emulator, the app defaults to `http://10.0.2.2:8000`; for a physical phone, override `API_BASE_URL` with the development computer's LAN address. The development manifest allows HTTP; production must use HTTPS.

## API
- `GET /health`
- `GET /v1/layers`
- `GET /v1/boundaries/metadata`
- `GET /v1/boundaries/wards`
- `GET /v1/boundaries/wards/{ward_code}`
- `GET /v1/boundaries/traffic-jurisdictions` — separately versioned traffic-police jurisdiction geometry (empty until the source KML is retrieved and validated)
- `GET /v1/boundaries/traffic-jurisdictions/metadata`
- `GET /v1/layers/{layer}/areas`
- `GET /v1/areas/{area_id}/profile`

The API serves the local GeoJSON file when installed. If it is absent, the map endpoint returns an empty FeatureCollection. The API supports PostGIS-backed boundary retrieval, source provenance, and aggregate indicator queries when a database is configured.

## Tests

```bash
cd backend
PYTHONPATH=. pytest -q
```

## Known limitations
- Official ward-boundary reconciliation and topology audit are pending.
- Android renderer currently draws exterior rings; polygon holes are not rendered.
- Layer dropdown is a UI selector; crime/safety/infrastructure layers are not yet data-backed.
- No verified ward-level crime, women's safety or road accident datasets are loaded.
- Statistical scoring, calibration, automated updates, deployment, security review and release APK remain outstanding.
- Android Gradle build and on-device rendering have not been verified in this environment.

## Stage 4 — PostGIS data engine

The backend now supports a PostGIS-backed API and strict aggregate-only dataset imports. See [`docs/DATA_ENGINE_STAGE_4.md`](docs/DATA_ENGINE_STAGE_4.md).

### Start the complete local backend with Docker

Install Docker Desktop (Windows/macOS) or Docker Engine + Compose (Linux), then from the project root:

```bash
cp .env.example .env
# Edit .env and set a long random ATLAS_DB_PASSWORD.
docker compose up --build
```

The API will be available at `http://localhost:8000`; interactive API documentation is at `http://localhost:8000/docs`. The PostGIS database persists in a named Docker volume. The default password is for local development only and must be changed before use.

The stack starts with an empty database: it does not fabricate ward polygons or crime statistics. Import a legally reconciled boundary vintage first, then import permitted aggregate data using the Stage 4 guide. The app reports data coverage but does not display a coloured safety overlay until a validated scoring method exists.

### Stage 4 API additions

- `GET /v1/data-sources` — source and version provenance.
- `GET /v1/areas/{area_code}/indicators` — area-level aggregate observations with source metadata.
- `GET /v1/areas/{area_code}/indicators?layer=womens_safety` — filter by analytical layer.
- `GET /v1/analytics/citywide/road-safety` — sourced citywide annual road-crash series.
- `GET /v1/analytics/coverage` — database coverage and readiness summary.

If PostGIS is configured but unavailable, database-backed API requests fail with HTTP 503 rather than silently returning stale data. Without PostGIS configuration, the local GeoJSON boundary fallback remains available.


## Stage 5 — Citywide analytics

A sourced Bengaluru Traffic Police road-safety series for 2022–2024 is included as citywide context only. It is stored separately from ward-level indicators and is never drawn as a ward heatmap. See [`docs/ANALYTICS_STAGE_5.md`](docs/ANALYTICS_STAGE_5.md).

New endpoints: `GET /v1/analytics/citywide/road-safety` and `GET /v1/analytics/coverage`. Fresh Docker installs seed the dataset automatically. Existing Stage 4 database volumes need the Stage 5 migration and seed commands in the documentation.

## Stage 6 — Traffic-station analytics foundation

The project now has a separate station-label analytics endpoint and Android panel, plus a strict CSV normalizer for the listed BTP 2025 station-wise crash dataset. The public catalogue describes total and fatal crashes, but the actual CSV could not be inspected during this build because the host returned a Cloudflare verification challenge. Therefore no station counts are bundled and the endpoint correctly reports `available: false` until the source is retrieved, its exact headers are checked, and the aggregate-only importer is run. Station labels are not treated as jurisdiction polygons and are never assigned to wards. See [`docs/TRAFFIC_STATIONS_STAGE_6.md`](docs/TRAFFIC_STATIONS_STAGE_6.md).


## Stage 7 — Data provenance audit

A source catalogue now distinguishes verified extracts, catalogue-listed files that could not be retrieved, and portals whose contents remain unverified. The Android **Data audit** panel exposes publisher, reporting period, geographic resolution, ingestion status and limitations. New endpoints: `GET /v1/data-catalogue` and `GET /v1/quality/summary`. This does not add ward-level safety data or scoring. See [`docs/DATA_CATALOGUE_STAGE_7.md`](docs/DATA_CATALOGUE_STAGE_7.md).


## Stage 8 — traffic congestion foundation

Stage 8 adds citywide hourly congestion observation endpoints, a strict aggregate-only CSV validator, freshness metadata, and an Android Congestion panel. The BTP portal's listing describes congestion length in km by hour, but its live page could not be independently retrieved during this stage. Consequently, no congestion values are loaded and the app clearly reports the dataset as unavailable until a verified export is supplied. See `docs/TRAFFIC_INTELLIGENCE_STAGE_8.md`.


## Stage 9 — Traffic jurisdiction spatial layer

The project now has a strict KML-to-GeoJSON importer and a separate map outline toggle for the catalogue-listed 2022 traffic-police jurisdiction vintage. The source file itself could not be retrieved and geometry-validated in this stage, so no polygons are bundled or shown. See [`docs/SPATIAL_LAYERS_STAGE_9.md`](docs/SPATIAL_LAYERS_STAGE_9.md).


## URBIS branding and data scope

The Android application uses the supplied URBIS logo. Air-quality/AQI functionality has been removed from this build. The product focuses on verified public-safety, road-safety, traffic and boundary information. A missing or unverified source must remain unavailable; no demo or synthetic observations are displayed.

## Stage 13 — final GBA ward boundary ingestion

URBIS now references the final 369-ward GBA release rather than the earlier candidate boundary URL. The downloader validates the feature count, unique ward identifiers, polygon geometry and Bengaluru coordinate envelope, then writes atomically. The GeoJSON itself was not retrieved in the current build environment, so the ward layer remains unavailable until the download and validation command in [`docs/URBIS_STAGE_13.md`](docs/URBIS_STAGE_13.md) succeeds. The boundary is administrative reference data only, not a safety classification. The source catalogue records the unresolved upstream licence metadata discrepancy.


## Stage 14 — Published crime statistics
- Added the NCRB Bengaluru citywide crime totals for 2022–2024 with provenance and limitations.
- Added `GET /v1/analytics/citywide/crime` and an Android Crime statistics panel.
- Crime figures are citywide only and are not assigned to ward or neighbourhood polygons.
- Bengaluru City Police's 2021–2023 category dataset is catalogued but not loaded because the underlying CSV could not be inspected.
- See `docs/CRIME_STATISTICS_STAGE_14.md` and `docs/TEST_REPORT_STAGE_14.md`.
