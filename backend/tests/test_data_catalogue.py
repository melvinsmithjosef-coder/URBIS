from app.services.data_catalogue import load_catalogue, quality_summary
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_catalogue_exposes_provenance_and_distinguishes_unverified_sources():
    result = client.get('/v1/data-catalogue').json()
    assert result['available'] is True
    assert result['source_count'] == 11
    by_id = {item['source_id']: item for item in result['sources']}
    assert by_id['BTP_ROAD_2022_2024']['data_status'] == 'LOADED'
    assert by_id['NCRB_METRO_CRIME_2022_2024']['data_status'] == 'LOADED'
    assert by_id['BENGALURU_POLICE_CRIME_2023']['data_status'] == 'NOT_LOADED'
    assert by_id['BENGALURU_POLICE_CRIME_2023']['evidence_status'] == 'CATALOGUE_LISTED_NOT_RETRIEVED'
    assert by_id['BTP_STATION_CRASHES_2025']['data_status'] == 'NOT_LOADED'
    assert by_id['BTP_JURISDICTIONS_2022']['data_status'] == 'NOT_LOADED'
    assert by_id['BTP_JURISDICTIONS_2022']['evidence_status'] == 'CATALOGUE_LISTED_NOT_RETRIEVED'
    assert by_id['IMD_WEATHER_API']['data_status'] == 'NOT_INGESTED'
    assert by_id['GBA_WARDS_FINAL_369_2025']['data_status'] == 'NOT_LOADED'
    assert by_id['GBA_WARDS_FINAL_369_2025']['evidence_status'] == 'CATALOGUE_LISTED_NOT_RETRIEVED'
    assert by_id['BTP_STATION_CRASHES_2025']['verified_fields'] == ['catalogue description: total crashes', 'fatal crashes']
    assert 'blocked' in by_id['BTP_STATION_CRASHES_2025']['limitations'][0]
    assert 'not verified' in by_id['BTP_STATION_CRASHES_2025']['limitations'][1]


def test_quality_summary_never_claims_spatial_safety_data():
    result = client.get('/v1/quality/summary').json()
    assert result['loaded_source_count'] == 2
    assert result['metadata_only_source_count'] == 0
    assert result['pending_source_count'] == 9
    assert result['spatial_safety_layers_loaded'] == 0
    assert result['ward_safety_classifications_published'] is False
    assert result['station_jurisdiction_geometry_verified'] is False


def test_catalogue_source_ids_are_unique():
    ids = [row['source_id'] for row in load_catalogue()['sources']]
    assert len(ids) == len(set(ids))


def test_catalogue_has_status_definitions():
    assert 'VERIFIED_EXTRACT' in load_catalogue()['status_definitions']


def test_published_citywide_crime_statistics_are_source_backed_and_not_spatial():
    result = client.get('/v1/analytics/citywide/crime').json()
    assert result['available'] is True
    assert result['geography_resolution'] == 'CITYWIDE_NOT_WARD_LEVEL'
    years = {row['year']: row for row in result['years']}
    assert years[2022]['reported_crimes'] == 28666
    assert years[2023]['reported_crimes'] == 41637
    assert years[2024]['reported_crimes'] == 34715
    assert years[2024]['ipc_crimes'] == 20300
    assert years[2024]['bns_crimes'] == 14415
    assert 'cannot be assigned to wards' in result['limitations'][0]
