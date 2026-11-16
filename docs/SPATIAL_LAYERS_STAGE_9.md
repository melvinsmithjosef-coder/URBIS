# Stage 9 — Versioned traffic-jurisdiction spatial layer

## Source research

OpenCity's public catalogue lists two KML resources under Bengaluru Traffic Police Jurisdictions:

- Pre-2022 map, catalogue resource `65302179-fb7f-46f4-8dbf-d9600a83e1ca`, 571.5 KiB.
- 2022 map, catalogue resource `3e7e6a4d-4dce-44ec-aef3-64278c30c06f`, 795.8 KiB.

The 2022 resource metadata identifies KML, credits OpenCity.in, names KSRSAC as source, and lists Public Domain. The resource page and raw KML could not be retrieved by the research environment (403/bot-blocked). Therefore the actual geometry, feature count, attributes, completeness, and present-day validity have **not** been verified. No KML/GeoJSON is bundled and no boundary is drawn by default.

Source catalogue pages:
- https://data.opencity.in/dataset/bengaluru-traffic-police-jurisdictions
- https://data.opencity.in/dataset/bengaluru-traffic-police-jurisdictions/resource/65302179-fb7f-46f4-8dbf-d9600a83e1ca
- https://data.opencity.in/dataset/bengaluru-traffic-police-jurisdictions/resource/3e7e6a4d-4dce-44ec-aef3-64278c30c06f

## Implementation

- Added `GET /v1/boundaries/traffic-jurisdictions` and `/metadata`.
- Added a strict KML-to-GeoJSON converter for the registered 2022 vintage. It checks polygon rings, closes open rings, checks WGS84 coordinate bounds, retains placemark names and ExtendedData, and writes explicit source metadata.
- Runtime validation checks GeoJSON FeatureCollection shape, Polygon/MultiPolygon geometry, closed rings, coordinate bounds, and exact source-vintage ID.
- Added a separate Android **Police boundaries** overlay toggle. It draws administrative jurisdiction outlines only if a validated GeoJSON file has been installed. The source vintage is displayed; no risk colouring or safety score is applied.
- Added source entries for both catalogue-listed vintages. The app does not treat the older map as current or silently replace the 2022 source.

## Installing the source after independent retrieval

Obtain the exact 2022 KML from its registered OpenCity resource, verify the file's embedded source attribution and vintage, then run:

```bash
cd backend
PYTHONPATH=. python scripts/import_traffic_jurisdictions_kml.py /path/to/verified_btp_traffic_jurisdictions_2022.kml
```

The generated file is `backend/data/btp_traffic_jurisdictions_2022.geojson`. The importer also promotes only the matching 2022 catalogue row to `VERIFIED_EXTRACT` / `LOADED`. Restart the API and call `/v1/boundaries/traffic-jurisdictions/metadata` to verify the geometry count and source metadata.

## Strict interpretation rules

- A traffic-police jurisdiction is not a BBMP/GBA ward or a neighbourhood.
- This 2022 vintage is not asserted to be the current boundary layout.
- No station crash counts, citywide road-safety totals, crime reports, women's-safety data, or congestion observations are joined to these polygons.
- A boundary alone does not indicate safety, danger, crime prevalence, or police response quality.
- Do not map person-level reports, victim addresses, alleged offender identities, or individual case records.
- Ward safety classifications remain GREY / unscored until appropriate area-level aggregate evidence and a validated methodology exist.
