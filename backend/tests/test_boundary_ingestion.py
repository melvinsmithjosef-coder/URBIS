import importlib.util
from pathlib import Path
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "fetch_and_validate_boundaries.py"
spec = importlib.util.spec_from_file_location("boundary_ingest", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def feature(ward):
    return {
        "type": "Feature",
        "properties": {"ward_no": ward, "ward_name": f"Ward {ward}"},
        "geometry": {"type": "Polygon", "coordinates": [[[77.5, 12.9], [77.51, 12.9], [77.51, 12.91], [77.5, 12.9]]]},
    }


def collection(n=369):
    return {"type": "FeatureCollection", "features": [feature(i) for i in range(1, n + 1)]}


def test_accepts_369_unique_polygon_wards():
    count, digest = module.validate_collection(collection())
    assert count == 369
    assert len(digest) == 64


def test_rejects_wrong_feature_count():
    with pytest.raises(module.ValidationError, match="Feature count mismatch"):
        module.validate_collection(collection(368))


def test_rejects_duplicate_ward_identifiers():
    data = collection()
    data["features"][-1]["properties"]["ward_no"] = 1
    with pytest.raises(module.ValidationError, match="duplicated"):
        module.validate_collection(data)


def test_rejects_non_polygon_geometry():
    data = collection()
    data["features"][0]["geometry"] = {"type": "Point", "coordinates": [77.5, 12.9]}
    with pytest.raises(module.ValidationError, match="not a Polygon"):
        module.validate_collection(data)


def test_rejects_coordinates_outside_bengaluru_envelope():
    data = collection()
    data["features"][0]["geometry"]["coordinates"][0][1] = [78.8, 12.9]
    with pytest.raises(module.ValidationError, match="outside"):
        module.validate_collection(data)


def test_rejects_missing_ward_identifier():
    data = collection()
    data["features"][0]["properties"] = {"ward_name": "No ID"}
    with pytest.raises(module.ValidationError, match="no stable ward identifier"):
        module.validate_collection(data)
