# Stage 14 Test Report

- Backend pytest: 42 passed.
- Python compileall: passed.
- FastAPI endpoint test: `/v1/analytics/citywide/crime` returns the three NCRB Bengaluru annual rows.
- Data catalogue: crime source provenance and retrieval status validated.
- Android Gradle build: not run; Android SDK/build toolchain was not verified in this environment.
- Live external source refresh: not run. The loaded NCRB extract is a published 2022–2024 table snapshot, not a live feed.
