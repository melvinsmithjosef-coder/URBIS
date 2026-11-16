"""Read-only GeoJSON boundary store. Never assigns safety scores to polygons."""
from __future__ import annotations
import json
import os
from pathlib import Path
from typing import Any

DATA_PATH = Path(os.getenv("ATLAS_BOUNDARIES_GEOJSON", Path(__file__).resolve().parents[2] / "data" / "gba_wards_2025.geojson"))


def load_collection() -> dict[str, Any] | None:
    if not DATA_PATH.exists():
        return None
    try:
        data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if data.get("type") != "FeatureCollection" or not isinstance(data.get("features"), list):
        return None
    return data


def area_code(feature: dict[str, Any]) -> str | None:
    props = feature.get("properties") or {}
    for key in ("ward_code", "ward_id", "ward_no", "ward_number", "Ward_No", "WARD_NO", "ward", "id"):
        value = props.get(key)
        if value is not None and str(value).strip():
            return str(value).strip()
    return None


def filter_collection(layer: str = "all", code: str | None = None) -> dict[str, Any]:
    collection = load_collection()
    if collection is None:
        return {"type": "FeatureCollection", "features": [], "metadata": {"status": "BOUNDARIES_NOT_INSTALLED", "classification": "GREY", "layer": layer}}
    features = collection["features"]
    if code is not None:
        features = [f for f in features if area_code(f) == code]
    # Boundary features are intentionally neutral. A boundary is not a safety rating.
    safe_features = []
    for feature in features:
        f = dict(feature)
        f["properties"] = dict(f.get("properties") or {})
        f["properties"].update({"classification": "GREY", "confidence": "INSUFFICIENT_DATA", "safety_score": None})
        safe_features.append(f)
    metadata = collection.get("metadata", {})
    return {"type": "FeatureCollection", "features": safe_features, "metadata": {**metadata, "status": "BOUNDARIES_LOADED_NO_SAFETY_DATA", "classification": "GREY", "layer": layer, "feature_count": len(safe_features)}}
