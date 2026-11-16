from fastapi.testclient import TestClient
from app.main import app
from app.services import database

client = TestClient(app)


def test_health_without_database_is_explicit():
    result = client.get('/health').json()
    assert result['status'] == 'ok'
    assert result['database']['configured'] is False


def test_layers_are_unavailable_without_database():
    result = client.get('/v1/layers').json()
    assert len(result['layers']) == 4
    assert all(not layer['available'] and layer['classification'] == 'GREY' for layer in result['layers'])


def test_indicator_endpoint_does_not_invent_values():
    result = client.get('/v1/areas/WARD-01/indicators').json()
    assert result['available'] is False
    assert result['indicators'] == []


def test_data_sources_endpoint_reports_unconfigured_database():
    result = client.get('/v1/data-sources').json()
    assert result['available'] is False
    assert result['sources'] == []


def test_citywide_analytics_uses_packaged_source_extract_without_database():
    result = client.get('/v1/analytics/citywide/road-safety').json()
    assert result['available'] is True
    assert result['geography_resolution'] == 'CITYWIDE'
    assert [item['year'] for item in result['years']] == [2022, 2023, 2024]
    assert result['years'][-1]['metrics']['total_crashes']['value'] == 4784
    assert 'not ward-level estimates' in result['notice']
    assert result['source']['publisher'].startswith('Bengaluru Traffic Police')


def test_analytics_coverage_reports_citywide_but_no_spatial_data_without_database():
    result = client.get('/v1/analytics/coverage').json()
    assert result['available'] is True
    assert result['citywide_observations'] == 15
    assert result['area_observations'] == 0
    assert result['administrative_areas'] == 0
    assert result['ward_safety_classifications_published'] is False


def test_citywide_analytics_returns_source_backed_series_when_database_is_configured(monkeypatch):
    expected = {
        'available': True,
        'geography': 'Bengaluru city',
        'geography_resolution': 'CITYWIDE',
        'years': [{'year': 2024, 'metrics': {'total_crashes': {'value': 4784, 'unit': 'crashes'}}}],
        'notice': 'Citywide reported crash totals are not ward-level estimates.'
    }
    monkeypatch.setattr(database, 'database_url', lambda: 'postgresql://test')
    monkeypatch.setattr(database, 'citywide_road_safety', lambda: expected)
    result = client.get('/v1/analytics/citywide/road-safety').json()
    assert result == expected
    assert result['geography_resolution'] == 'CITYWIDE'


def test_packaged_citywide_series_has_consistent_crash_totals():
    result = client.get('/v1/analytics/citywide/road-safety').json()
    for item in result['years']:
        metrics = item['metrics']
        assert metrics['fatal_crashes']['value'] + metrics['non_fatal_crashes']['value'] == metrics['total_crashes']['value']


def test_traffic_station_analytics_is_explicitly_unavailable_until_validated_import(monkeypatch, tmp_path):
    from app.services import traffic_stations
    monkeypatch.setattr(traffic_stations, 'DATA_PATH', tmp_path / 'not-imported.csv')
    result = client.get('/v1/analytics/traffic-stations?year=2025').json()
    assert result['available'] is False
    assert result['observations'] == []
    assert result['station_count'] == 0
    assert 'could not be retrieved' in result['message']
    assert 'is assigned' in result['limitations'][1]


def test_traffic_station_year_validation():
    assert client.get('/v1/analytics/traffic-stations?year=1800').status_code == 422


def test_imd_weather_reports_auth_not_configured_without_credentials(monkeypatch):
    monkeypatch.delenv("IMD_API_TOKEN", raising=False)
    result = client.get('/v1/weather/imd').json()
    assert result['available'] is False
    assert result['status'] == 'AUTH_NOT_CONFIGURED'
    assert result['observations'] == []
    assert 'No live values' in result['message']


def test_imd_weather_returns_filtered_official_records_when_configured(monkeypatch):
    from app.services import imd_weather
    monkeypatch.setenv("IMD_API_TOKEN", "test-token")
    monkeypatch.setattr(imd_weather, '_request_json', lambda path, token: ([
        {"Station": "BENGALURU", "Temperature": 25},
        {"Station": "MYSURU", "Temperature": 24},
    ] if path == "current_wx" else []))
    result = client.get('/v1/weather/imd').json()
    assert result['available'] is True
    assert result['observations'] == [{"Station": "BENGALURU", "Temperature": 25}]
    assert result['status'] == 'LIVE_DATA_RETURNED'





