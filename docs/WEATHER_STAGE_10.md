# Stage 10 — official IMD weather connector

## Official source verified
The India Meteorological Department publishes an API management portal and an API reference. The reference documents current weather (`current_wx`), city 7-day forecast (`cityforecast` / `cityforecastloc`), district rainfall (`districtrainfall`), district warnings (`districtwarning`) and district nowcast (`districtnowcast`). The current-weather reference describes station name, observation date/time (UTC), temperature, wind, humidity and 24-hour rainfall fields.

- Portal: https://api.imd.gov.in/public/index.php
- Registration: https://api.imd.gov.in/public/register.php
- API reference: https://api.imd.gov.in/public/api_reference.html
- Contact: https://api.imd.gov.in/public/contact.php

## Integration
`GET /v1/weather/imd` exposes live source responses only when `IMD_API_TOKEN` is configured. Optional `IMD_CITY_ID` enables the city forecast request only after the operator confirms the correct Bengaluru ID from IMD mapping. The connector supports configurable auth header/scheme because the public reference page documents endpoints and fields but does not state a definitive credential header format.

Set values in the backend environment (never commit credentials):

- `IMD_API_TOKEN`
- `IMD_AUTH_HEADER` (default `Authorization`)
- `IMD_AUTH_SCHEME` (default `Bearer`)
- `IMD_CITY_ID` (optional, must be verified)

Without credentials, the endpoint returns `AUTH_NOT_CONFIGURED` and empty arrays; it never inserts sample observations. Responses are filtered to explicit Bengaluru/Bangalore station or district names where appropriate. Forecasts are not converted into observations. No neighbourhood/ward weather interpolation is performed.

## Verification boundary
The official API reference and registration portal were retrieved and inspected during Stage 10. This environment did not receive an IMD API credential, so authenticated upstream requests and actual live Bengaluru records were not verified. This stage adds the connector and contract tests, not a claim that live weather is already flowing.
