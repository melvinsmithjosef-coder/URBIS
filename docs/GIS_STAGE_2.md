# Stage 2 — GIS boundary foundation

## What this stage adds

- GeoJSON-backed ward boundary API endpoints.
- A fail-closed boundary store: missing/malformed data produces an empty FeatureCollection, not guessed polygons.
- A downloader/structural validator for a candidate 2025 Greater Bengaluru ward layer.
- A PostGIS importer that writes a new boundary vintage and immutable ingestion audit record.
- Administrative-area storage with source properties preserved.
- Tests asserting that boundary polygons never receive fabricated safety scores.

## Boundary vintage decision

Do **not** use the historical 198-, 243-, or 225-ward BBMP layers as if they were current. The candidate current layer is the 2025 Greater Bengaluru Authority (GBA) delimitation across five city corporations. The Bharat Atlas catalogue lists a 369-feature layer and CC0-1.0, but another published report gives a total of 368 (63 + 50 + 72 + 72 + 111). This discrepancy is unresolved in this package. The downloader therefore records the candidate as `GBA_2025_CANDIDATE`; it does not assert that the boundary is legally verified. Reconcile the feature count, ward identifiers, corporation totals, corrections and controlling Gazette before production use.

## Download and inspect

From `backend/` using Python 3.11+:

```bash
python scripts/fetch_and_validate_boundaries.py
python scripts/inspect_geojson.py data/gba_wards_2025.geojson
```

The fetch script writes the file only after structural GeoJSON checks. It preserves original feature properties and adds provenance metadata including retrieval timestamp and SHA-256. It does not repair geometry or infer missing wards.

## PostGIS import

Apply `sql/schema.sql` to a PostgreSQL database with PostGIS enabled, install `psycopg[binary]`, then:

```bash
# Set ATLAS_DATABASE_URL in your shell; do not commit credentials.
python scripts/import_boundaries_postgis.py data/gba_wards_2025.geojson --version GBA_2025_CANDIDATE
```

The importer inserts a new boundary set; it does not overwrite an existing vintage. It requires a recognisable ward-code property. If the source uses a different property name, inspect the properties and explicitly add that key to `CODE_KEYS` before import. Geometry validity is checked by PostGIS; invalid geometry rolls back the transaction by default.

## API

- `GET /v1/boundaries/metadata`
- `GET /v1/boundaries/wards`
- `GET /v1/boundaries/wards/{ward_code}`
- `GET /v1/layers/{layer}/areas`
- `GET /v1/areas/{area_id}/profile`

At this stage every polygon remains `GREY / INSUFFICIENT_DATA`, and every `safety_score` is null. A boundary is not a safety rating. The API currently serves the validated local GeoJSON file; the PostGIS importer prepares the durable spatial store, but the API has not yet been switched to database-backed queries.

## Tests

```bash
pip install pytest
PYTHONPATH=. pytest -q
```

Tests use deliberately tiny test geometries only to verify software behavior; they are not Bengaluru data and must never be presented as such.

## Provenance and caveats

- Candidate layer: [Greater Bengaluru Wards 2025 catalogue](https://bharatlas.com/), linked to OpenCity / Oorvani Foundation.
- Historical BBMP ward dataset: [OpenCity BBMP Ward Information](https://data.opencity.in/dataset/bbmp-ward-information); historical versions must remain separate.
- 2025 delimitation context: [Government of Karnataka notification surfaced through OpenCity](https://data.opencity.in/dataset/0e306495-0031-43b9-b7cb-e30ba37ce595/resource/c1417295-c4ba-480b-9d2c-d9ea02e30a60/download/bcc-central-udd-289-bbs-2025-dated-19-11-2025.pdf).
- Feature-count discrepancy: [published report on five-corporation ward totals](https://timesofindia.indiatimes.com/city/bengaluru/find-maps-of-newly-formed-wards-on-greater-bengaluru-authority-website/articleshow/124278291.cms).

The Bharat Atlas catalogue's licence label is a catalogue assertion, not a substitute for checking the upstream dataset's terms. Verify redistribution rights and cite both the original publisher and catalogue before a public release.
