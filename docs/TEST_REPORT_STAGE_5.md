# Stage 5 test report

- Backend pytest: **10 passed**.
- Python application and scripts compile: passed.
- Packaged CSV checks: 3 annual rows; fatal + non-fatal equals total for each year.
- FastAPI smoke test without PostGIS: citywide road-safety endpoint returns 2022–2024; 2024 total is 4,784; coverage reports 15 citywide observations, zero area observations, zero administrative areas, and no ward classifications.
- ZIP integrity: verified at packaging.

Not verified in this environment:
- Docker/PostGIS startup and SQL seed execution (Docker is not installed here).
- Android Gradle compilation and device/emulator rendering (Gradle/Android SDK are not installed here).
- Source-PDF binary download and independent page-image review. The values are transcribed from the published BTP press-note table and the source is linked in the registry/API; this remains an explicit provenance limitation.
