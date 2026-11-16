# Stage 4 — Initial public-data discovery

Research date: 2026-11-15. This is a discovery register, not a claim that any data has been imported or validated. See `data_registry/research_candidates_stage4.csv` for source URLs and restrictions.

## Administrative boundaries

The Greater Bengaluru Authority's official ward-delimitation portal describes 369 new ward maps. The OpenCity catalogue lists a final 369-ward KML and a later final map with ward-name changes. An earlier news report describes 368 wards. This discrepancy is not resolved by search snippets alone: download the official final KML, count features, compare corporation totals, and reconcile the final Gazette and subsequent renaming notifications before importing any boundary set.

Official portal: https://bbmp.gov.in/gba-corporations-delimitation-2025/
Catalogue: https://data.opencity.in/dataset/gba-wards-delimitation-2025

## Road safety

The Bengaluru Traffic Police road-crashes catalogue exposes a 2025 CSV resource whose data dictionary identifies Zone, Sub-division, Station, non-fatal crashes, fatal crashes and total crashes. This is police-station-level aggregation, not ward-level data. It can support a distinct police-jurisdiction layer only after obtaining and validating jurisdiction polygons and matching station names. It must not be painted onto ward polygons as though the geography matched.

Resource: https://www.data.opencity.in/dataset/bengaluru-road-crashes-data/resource/cf9acd17-f593-45b6-9b98-d3eab9d81143

## Crime and women's safety

The Karnataka Crime Data 2024 catalogue includes the SCRB annual report and CSV resources for state/district and crime-category tables, including a crimes-against-women/children resource. The catalogue describes district-wise data, not ward-level data. It may support state/district/city-level context only where the resource's actual rows support that geography. Do not interpolate or distribute district totals across wards.

The Bengaluru Crime Data 2023 catalogue describes annual FIR-based city crime counts. The catalogue summary does not establish ward-level geography. It must remain citywide context unless the underlying resource proves a finer valid geography.

Resources:
- https://data.opencity.in/dataset/karnataka-crime-data-2024
- https://data.opencity.in/dataset?organization=bengaluru-city-police

## Import decisions

No candidate dataset was automatically downloaded or imported in this stage. Each file still requires direct inspection, checksum capture, source/licence confirmation, category and period review, geography validation, missingness assessment, and a boundary crosswalk where applicable. The current importer deliberately accepts only already-aggregated rows keyed to a verified area code.

**Current app behavior remains correct:** GREY for areas without sufficient verified evidence. Station-level crash counts and district-level crime totals are not ward-level safety scores.
