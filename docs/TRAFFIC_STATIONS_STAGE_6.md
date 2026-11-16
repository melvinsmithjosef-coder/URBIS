# Stage 6 — Traffic-station analytics (schema-safe foundation)

## What changed

- Added `GET /v1/analytics/traffic-stations?year=2025` and `GET /v1/analytics/traffic-stations/coverage`.
- Added a dedicated station-observation service with an explicit unavailable state when no validated normalized dataset exists.
- Added an aggregate-only CSV normalizer. It requires the operator to supply exact source header names after inspecting the source file; it retains only station label, year, total crashes and fatal crashes.
- Added Android's separate **Traffic stations** panel. It is not a map overlay and does not attach station values to wards.
- Added a source-registry entry documenting the dataset's catalogue listing and current validation limitation.

## Source and validation status

OpenCity's catalogue lists a 2025 Bengaluru Traffic Police resource titled **Station-wise Total and Fatal Road Crashes 2025**. Its description says total crashes and fatal crashes are present and fatalities are not given. The direct CSV and catalogue page were inaccessible during this build because the host presented a Cloudflare verification challenge. Therefore the actual header row, station names, record count, and numeric values remain unverified. No source observations have been fabricated or bundled.

Source URL: https://data.opencity.in/dataset/94e986d6-7836-4a8e-aa3f-273bee4ea795/resource/cf9acd17-f593-45b6-9b98-d3eab9d81143/download/btp_2025_station_wise.csv

## Import after the source file is independently retrieved and inspected

From the repository root, replace the example header labels with the exact headers observed in the downloaded CSV:

```bash
python backend/scripts/import_traffic_station_csv.py /path/to/source.csv \
  --year 2025 \
  --station-column "EXACT STATION HEADER" \
  --total-column "EXACT TOTAL HEADER" \
  --fatal-column "EXACT FATAL HEADER"
```

The output is `backend/data/btp_traffic_station_observations.csv`. The importer rejects blank station labels, duplicate normalized labels, non-integer or negative counts, and fatal counts exceeding total counts. It discards every source column except the three explicitly mapped aggregates. Review the source terms before redistribution.

Normalized file format:

`station,year,total_crashes,fatal_crashes`

## API behavior

Without the normalized file, the API returns `available: false`, zero stations and a clear reason. Once imported, it returns only station labels and aggregate counts. No station geometry, geocoding, ward assignment, neighbourhood estimate, victim/person record, or safety classification is generated.

## Why no map layer yet

A police-station label is not a jurisdiction polygon. A station's location point is not a boundary. A station-wise count cannot be assigned to nearby wards by proximity or visual interpolation. A future spatial layer requires an authoritative, versioned jurisdiction boundary source and a verified station-name crosswalk. Until then the app presents the counts in a separate list panel only.

## Test status

Backend tests cover unavailable-data honesty, aggregate-only field selection, duplicate station rejection, and invalid-count rejection. Android compilation and on-device rendering remain unverified in this environment.
