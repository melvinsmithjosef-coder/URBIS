# Stage 7 — Data provenance and evidence-quality audit

## Purpose

Stage 7 adds a machine-readable source catalogue and a quality summary so the app distinguishes an inspected data extract from a catalogue listing or an uninspected portal. This is a provenance/readiness feature, not a safety-scoring feature.

## New API

- `GET /v1/data-catalogue` — source title, publisher, URL, reporting period, geographic resolution, evidence status, ingestion status, verified fields and limitations.
- `GET /v1/quality/summary` — counts of loaded and pending sources, source-evidence categories, spatial coverage readiness, and explicit limitations.

## Status definitions

- `VERIFIED_EXTRACT`: the specific packaged extract and its stated fields were checked.
- `CATALOGUE_LISTED_NOT_RETRIEVED`: a catalogue entry exists, but the underlying file was not inspected.
- `PORTAL_DISCOVERED_CONTENT_UNVERIFIED`: a portal was identified, but its contents were not independently inspected.
- `LOADED`: a source-backed extract is included in application data.
- `NOT_LOADED` / `NOT_INGESTED`: no observations from that source are included.

## Catalogue entries

1. BTP annual citywide road-safety series, 2022–2024 — verified packaged extract and loaded. It remains citywide only. The 2024 discrepancy against another published report remains documented and unreconciled.
2. BTP station-wise crash dataset, 2025 — catalogue-listed, not retrieved. The catalogue description says total and fatal crashes; the CSV headers, rows and values remain unverified.
3. Bengaluru Traffic Police statistics portal — portal discovered, content unverified and not ingested.
4. Bengaluru GIS portal — portal discovered, content unverified and not ingested. No traffic-station jurisdiction geometry is considered verified.

## Safety and geographic safeguards

- Citywide values are never assigned to wards.
- Station labels are not treated as jurisdiction polygons or neighbourhood estimates.
- No person-level crime, victim or suspect data is ingested.
- No ward-level crime or women's-safety observations are loaded.
- No ward safety classification is published. GREY means insufficient evidence, not safe or unsafe.

## Android

The map screen now includes a **Data audit** panel that reads the API catalogue and displays evidence/ingestion statuses and limitations. The panel is separate from map overlays.

## Validation

Backend tests verify unique source IDs, status definitions, separation of loaded and unverified sources, and that the quality summary does not claim spatial safety coverage. Android compilation remains unverified because Gradle/Android SDK are not available in the build environment.
