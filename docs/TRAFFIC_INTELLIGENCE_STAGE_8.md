# Stage 8 — Citywide traffic-congestion intelligence foundation

## What was verified

The Bengaluru Traffic Police statistics page is indexed with a description of congestion length (km) and distribution by hour of day. The official page could not be fetched during this stage (the retrieval service returned a proxy error), so the underlying dashboard observations, timestamps, refresh cadence, and downloadable schema remain unverified.

A separate public GitHub repository, `Vonter/btp-enforcement-stats`, documents monthly enforcement observations (challans, field traffic violation reports, and contact/contactless enforcement). Its data dictionary confirms the rows are enforcement counts, not congestion-length observations. It is therefore not imported into this traffic-congestion module.

## Backend

- `GET /v1/traffic/congestion/hourly` returns validated citywide hourly observations when a source-backed CSV has been installed; otherwise it explicitly returns `available: false` and an empty observation list.
- `GET /v1/traffic/congestion/coverage` exposes coverage, unit, geographic scope, freshness metadata, source and limitations.
- `backend/scripts/import_congestion_csv.py` validates timestamps with timezone offsets, ordered periods, non-negative km values, unique periods, source IDs, and `CITYWIDE` scope before installation.
- `backend/data/congestion_hourly_import_template.csv` defines the expected schema. It intentionally contains only a header; no congestion values have been fabricated.

## Android

A separate **Congestion** panel calls the API and displays observations with period and observation timestamps. When no validated source values exist, it displays the reason instead of fabricated numbers. It is not a map overlay.

## Important limitations

- No live feed is connected. An observation timestamp and its age are surfaced; the module does not claim real-time status.
- No road-segment, junction, ward, or neighbourhood geometry is verified. Citywide values are not spatially distributed.
- Congestion length is not a personal safety score, route-risk score, or recommendation.
- The BTP portal's live dashboard has not been scraped or reverse-engineered. No unsupported API endpoint is assumed.

## Importing later

After obtaining a source-backed export and confirming its metadata, prepare a CSV matching `backend/data/congestion_hourly_import_template.csv`, then run:

```bash
cd backend
python scripts/import_congestion_csv.py path/to/verified_citywide_congestion.csv
```

Do not use this importer for station-level or road-segment records. Such sources require separate schemas and independently verified geography.
