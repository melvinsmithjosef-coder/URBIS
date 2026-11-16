import json
from pathlib import Path
from app.services import geojson_store


def test_missing_boundaries_return_empty_grey(monkeypatch, tmp_path):
    monkeypatch.setattr(geojson_store, "DATA_PATH", tmp_path / "missing.geojson")
    result = geojson_store.filter_collection()
    assert result["type"] == "FeatureCollection"
    assert result["features"] == []
    assert result["metadata"]["classification"] == "GREY"


def test_loaded_boundaries_never_get_safety_scores(monkeypatch, tmp_path):
    path = tmp_path / "wards.geojson"
    path.write_text(json.dumps({"type":"FeatureCollection","features":[{"type":"Feature","properties":{"ward_id":"W1"},"geometry":{"type":"Polygon","coordinates":[]}}],"metadata":{"boundary_version":"test"}}))
    monkeypatch.setattr(geojson_store, "DATA_PATH", path)
    result = geojson_store.filter_collection()
    props = result["features"][0]["properties"]
    assert props["classification"] == "GREY"
    assert props["safety_score"] is None
    assert result["metadata"]["feature_count"] == 1
