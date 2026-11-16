# URBIS Stage 13 — GBA final ward-boundary ingestion gate

## Scope

This stage replaces the earlier candidate 2025 ward file reference with the final 369-ward GBA release. No new safety-data category is added. The ward layer is administrative geography only and does not imply a safety rating.

## Source research

- Government of Karnataka notification dated 19 November 2025 describes final ward delimitation across five city corporations; the OpenCity dataset catalogue lists the final 369-ward KML and a later December 2025 resource with ward-name changes.
- The Bharat Atlas OpenCity-derived mirror exposes a GeoJSON snapshot dated 26 May 2026 and reports 369 wards.
- Licence metadata is inconsistent: OpenCity resource metadata lists Public Domain while the mirror labels the layer ODbL-1.0. URBIS records this conflict and does not assert a settled redistribution licence.

## Implementation

- Updated the active data catalogue to Stage 13.
- Replaced the old candidate boundary downloader with a fail-closed downloader for the 369-feature GeoJSON snapshot.
- Validation requires exactly 369 Polygon/MultiPolygon features, unique ward identifiers, non-empty coordinates, and a broad Bengaluru WGS84 coordinate envelope.
- Writes atomically only after validation succeeds; failed downloads or validation do not overwrite an existing boundary file.
- Stores retrieval time, source URLs, raw SHA-256, canonical SHA-256, feature count and validation limitations in GeoJSON metadata.
- Added tests for correct feature count, duplicate identifiers, non-polygon geometry, missing identifiers and out-of-area coordinates.

## Not completed / honest status

The GeoJSON bytes could not be downloaded in this execution environment because outbound DNS/network access is unavailable. Therefore no boundary file is bundled, the ward map remains unavailable until the downloader is run successfully, and the app must continue to show the boundary layer as unavailable. The script's validation is structural and geographic-envelope validation only; it does not prove polygon topology, gap/overlap freedom, or legal equivalence to every Gazette corrigendum.

## Run on a network-enabled machine

From `URBIS/backend`:

```bash
PYTHONPATH=. python scripts/fetch_and_validate_boundaries.py
```

Then verify:

```bash
PYTHONPATH=. python -c "from app.services.geojson_store import load_collection; d=load_collection(); print(len(d['features']) if d else 'NOT_LOADED')"
PYTHONPATH=. pytest -q
```

Do not mark the boundary layer production-verified until the downloaded file, topology checks, ward/corporation totals, and legal-version reconciliation have been independently reviewed.
