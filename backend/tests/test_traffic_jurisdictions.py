import json
from fastapi.testclient import TestClient
from app.main import app
from app.services import traffic_jurisdictions
from scripts import import_traffic_jurisdictions_kml as importer
from scripts.import_traffic_jurisdictions_kml import convert

client = TestClient(app)


def sample_kml():
    return '''<?xml version="1.0" encoding="UTF-8"?>
    <kml xmlns="http://www.opengis.net/kml/2.2"><Document><Placemark><name>Example Jurisdiction</name>
    <Polygon><outerBoundaryIs><LinearRing><coordinates>77.0,12.0,0 77.1,12.0,0 77.1,12.1,0 77.0,12.0,0</coordinates></LinearRing></outerBoundaryIs></Polygon>
    </Placemark></Document></kml>'''


def test_kml_import_converts_closed_wgs84_polygon(tmp_path):
    source = tmp_path / "source.kml"
    target = tmp_path / "out.geojson"
    source.write_text(sample_kml(), encoding="utf-8")
    assert convert(source, target) == 1
    data = json.loads(target.read_text())
    assert data["metadata"]["source_id"] == "BTP_JURISDICTIONS_2022"
    assert data["features"][0]["properties"]["name"] == "Example Jurisdiction"
    assert data["features"][0]["geometry"]["type"] == "Polygon"


def test_kml_import_rejects_out_of_range_coordinates(tmp_path):
    source = tmp_path / "bad.kml"
    target = tmp_path / "out.geojson"
    source.write_text(sample_kml().replace("77.1,12.1,0", "277.1,12.1,0"), encoding="utf-8")
    try:
        convert(source, target)
    except ValueError as exc:
        assert "WGS84" in str(exc)
    else:
        raise AssertionError("out-of-range coordinate was accepted")


def test_missing_jurisdiction_geometry_is_not_fabricated(monkeypatch, tmp_path):
    monkeypatch.setattr(traffic_jurisdictions, "DATA_PATH", tmp_path / "missing.geojson")
    result = traffic_jurisdictions.load_jurisdictions()
    assert result["features"] == []
    assert result["metadata"]["available"] is False
    assert result["metadata"]["status"] == "CATALOGUED_NOT_RETRIEVED"


def test_loaded_jurisdiction_geometry_is_never_scored(monkeypatch, tmp_path):
    path = tmp_path / "jurisdictions.geojson"
    path.write_text(json.dumps({
        "type": "FeatureCollection",
        "metadata": {"source_id": "BTP_JURISDICTIONS_2022"},
        "features": [{"type": "Feature", "properties": {"name": "J1"}, "geometry": {
            "type": "Polygon", "coordinates": [[[77.0, 12.0], [77.1, 12.0], [77.1, 12.1], [77.0, 12.0]]]
        }}]
    }), encoding="utf-8")
    monkeypatch.setattr(traffic_jurisdictions, "DATA_PATH", path)
    result = traffic_jurisdictions.load_jurisdictions()
    props = result["features"][0]["properties"]
    assert result["metadata"]["available"] is True
    assert props["safety_classification"] == "NOT_ASSESSED"
    assert props["safety_score"] is None


def test_api_exposes_traffic_jurisdiction_coverage(monkeypatch, tmp_path):
    monkeypatch.setattr(traffic_jurisdictions, "DATA_PATH", tmp_path / "missing.geojson")
    response = client.get("/v1/boundaries/traffic-jurisdictions")
    assert response.status_code == 200
    assert response.json()["metadata"]["available"] is False
    metadata = client.get("/v1/boundaries/traffic-jurisdictions/metadata")
    assert metadata.status_code == 200
    assert metadata.json()["status"] == "CATALOGUED_NOT_RETRIEVED"


def test_importer_marks_exact_registered_source_loaded(monkeypatch, tmp_path):
    catalogue = tmp_path / "catalogue.csv"
    catalogue.write_text(
        "source_id,title,publisher,source_url,period,geography_resolution,evidence_status,data_status,verified_fields,limitations\n"
        "BTP_JURISDICTIONS_2022,Map,KSRSAC,https://example.invalid,2022,TRAFFIC_POLICE_JURISDICTION,CATALOGUE_LISTED_NOT_RETRIEVED,NOT_LOADED,metadata,not retrieved\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(importer, "CATALOGUE_PATH", catalogue)
    importer.mark_catalogue_loaded()
    from app.services.data_catalogue import load_catalogue
    # Validate the written CSV contract directly; do not alter the app's active registry.
    import csv
    with catalogue.open(newline="", encoding="utf-8") as handle:
        row = next(csv.DictReader(handle))
    assert row["evidence_status"] == "VERIFIED_EXTRACT"
    assert row["data_status"] == "LOADED"
