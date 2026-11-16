# Stage 7 test report

- Backend pytest: **22 passed**.
- Python `compileall`: passed for backend application and scripts.
- API smoke checks: `/health`, `/v1/data-catalogue`, `/v1/quality/summary`, `/v1/analytics/citywide/road-safety`, and `/v1/analytics/traffic-stations?year=2025` all returned HTTP 200 without PostGIS.
- Catalogue response: 4 source entries; 1 loaded extract and 3 pending/unverified entries.
- Quality summary: 0 spatial safety layers; no ward safety classifications; no verified station jurisdiction geometry.
- Android Gradle compilation/on-device rendering: not run; Android SDK/Gradle toolchain unavailable.
- Docker/PostGIS integration: not run; Docker unavailable.
- APK: not generated.
