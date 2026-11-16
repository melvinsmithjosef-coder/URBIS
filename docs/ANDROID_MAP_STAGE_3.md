# Android map integration

The Android client requests `GET /v1/boundaries/wards` and renders available Polygon/MultiPolygon exterior rings as neutral polygons. Tapping a polygon selects its area. Satellite/hybrid and street map modes are available, and Refresh reloads the boundaries and analytical layer coverage.

The data-layer menu now reports whether aggregate observations exist for women's safety, general crime, road safety and infrastructure. It is intentionally informational and disabled: raw observations do not constitute a validated safety score or a map-ready risk classification. No red/yellow/green overlay is published yet.

## Configure Google Maps

A restricted Google Maps SDK for Android API key is required. Keep it out of source control.

```bash
cd android
gradle :app:assembleDebug -PMAPS_API_KEY=YOUR_RESTRICTED_KEY
```

For Android Emulator, the default API URL `http://10.0.2.2:8000` reaches the host computer. For a physical phone on the same trusted Wi-Fi, pass the computer's LAN URL:

```bash
gradle :app:assembleDebug -PMAPS_API_KEY=YOUR_RESTRICTED_KEY -PAPI_BASE_URL=http://192.168.1.20:8000
```

Replace the example address. Do not expose the development server to the public internet. The development manifest allows cleartext HTTP; production must use HTTPS and disable cleartext traffic.

## Limitations

- A legally reconciled ward boundary GeoJSON must be installed/imported before ward polygons appear.
- Android renderer currently draws exterior rings only; interior polygon holes are not rendered.
- No verified ward-level crime, women's safety, road accident or infrastructure dataset is bundled.
- No calibrated safety scores or red/yellow/green classification is published.
- Android Gradle compilation and live on-device rendering have not been verified in this environment.
