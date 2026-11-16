# Stage 14 — Published Crime Statistics

## What is loaded

URBIS now includes the Bengaluru row from NCRB Table 1B.1, *IPC/BNS Crimes in Metropolitan Cities — 2022–2024*.

Source: National Crime Records Bureau, Ministry of Home Affairs, Government of India  
PDF: https://www.ncrb.mha.gov.in/uploads/files/TABLE1B16.pdf

| Year | Published Bengaluru total |
|---|---:|
| 2022 | 28,666 |
| 2023 | 41,637 |
| 2024 | 34,715 |

The 2024 figure is explicitly split into 20,300 IPC cases and 14,415 BNS cases. The table also reports a 2024 crime rate of 408.5 per lakh and a charge-sheeting rate of 63.4%; the population denominator shown is 85.0 lakh based on the 2011 Census.

## Important interpretation

- These are Bengaluru citywide figures, not ward, neighbourhood, street or police-station statistics.
- The 2024 total combines IPC and BNS cases. The legal-code transition means a simple year-to-year comparison should not be presented as a like-for-like trend.
- The 2024 rate uses 2011 Census population, not a current population estimate.
- NCRB itself cautions against comparing cities purely on crime figures.
- Registered crime counts do not measure an individual's personal risk or the safety of a place.
- No FIR-level records, names, victim details, accused-person details, addresses or person-level data are included.

## Bengaluru City Police 2023 dataset

OpenCity's Bengaluru City Police catalogue lists a 2023 city crime dataset with a CSV and PDF, described as crime types and reported/detected counts for 2021–2023. Automated retrieval was blocked during this stage, so the CSV schema and values were not inspected and the dataset is catalogued as `CATALOGUE_LISTED_NOT_RETRIEVED` / `NOT_LOADED`. Search snippets are not used as data.

Catalogue page: https://data.opencity.in/dataset/bengaluru-crime-data-2023

## API and app

- `GET /v1/analytics/citywide/crime`
- Android panel: **Crime statistics**
- The endpoint marks geography as `CITYWIDE_NOT_WARD_LEVEL` and returns explicit limitations.
- Crime statistics are not painted onto ward polygons.

## Validation

Backend tests cover the source-backed values, endpoint and non-spatial limitation. Android/Gradle build and device testing were not run in this environment.
