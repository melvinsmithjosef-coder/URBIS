# Build and verification notes

1. Install Android Studio and Android SDK Platform 35.
2. Open the `android` folder.
3. Configure a restricted Maps SDK for Android key locally; never commit it.
4. Sync Gradle and build the debug APK.
5. Run the FastAPI backend separately; configure PostgreSQL/PostGIS before enabling data-backed endpoints.

A successful Android compile has not been claimed in this environment. The APK must be built and tested in Android Studio. The initial Compose screen provides map-type controls and an explicit grey data-coverage state; layer selection is currently presentation-only pending API and dataset integration.
