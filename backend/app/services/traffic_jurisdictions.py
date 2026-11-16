"""Versioned traffic-police jurisdiction geometry; never a safety or crime layer."""
from __future__ import annotations
import json
import os
from pathlib import Path
from typing import Any

DATA_PATH = Path(os.getenv("ATLAS_TRAFFIC_JURISDICTIONS_GEOJSON", Path(__file__).resolve().parents[2] / "data" / "btp_traffic_jurisdictions_2022.geojson"))
SOURCE = {
    "source_id": "BTP_JURISDICTIONS_2022",
    "title": "Bengaluru Traffic Police Jurisdictions Map 2022",
    "publisher": "Karnataka State Remote Sensing Applications Centre (KSRSAC), via OpenCity",
    "source_url": "https://data.opencity.in/dataset/bengaluru-traffic-police-jurisdictions/resource/3e7e6a4d-4dce-44ec-aef3-64278c30c06f",
    "source_format": "KML",
    "catalogue_format": "KML",
    "catalogue_license": "Other (Public Domain)",
    "catalogue_credit": "OpenCity.in",
    "catalogue_metadata_updated": "2025-11-27",
    "source_vintage": "2022",
    "geography_resolution": "TRAFFIC_POLICE_JURISDICTION",
    "evidence_status": "CATALOGUE_LISTED_NOT_RETRIEVED",
}


def _feature_valid(feature: dict[str, Any]) -> bool:
    geometry = feature.get("geometry") or {}
    if geometry.get("type") not in {"Polygon", "MultiPolygon"}:
        return False
    coordinates = geometry.get("coordinates")
    if not isinstance(coordinates, list) or not coordinates:
        return False
    polygons = [coordinates] if geometry["type"] == "Polygon" else coordinates
    for polygon in polygons:
        if not isinstance(polygon, list) or not polygon:
            return False
        for ring in polygon:
            if not isinstance(ring, list) or len(ring) < 4:
                return False
            if ring[0] != ring[-1]:
                return False
            for point in ring:
                if not isinstance(point, list) or len(point) < 2:
                    return False
                lon, lat = point[0], point[1]
                if not isinstance(lon, (int, float)) or not isinstance(lat, (int, float)):
                    return False
                if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                    return False
    return True


def load_jurisdictions() -> dict[str, Any]:
    if not DATA_PATH.exists():
        return {
            "type": "FeatureCollection", "features": [],
            "metadata": {
                "available": False, "status": "CATALOGUED_NOT_RETRIEVED",
                "feature_count": 0, "source": SOURCE,
                "message": "A 2022 traffic-police jurisdiction KML is listed in the public catalogue, but the underlying file has not yet been retrieved and geometry-validated. No polygons are displayed.",
                "limitations": [
                    "This is a 2022 source vintage, not verified as the current jurisdiction layout.",
                    "A police jurisdiction is not a ward, neighbourhood, crime-rate area or safety rating.",
                    "No crash, crime, women's-safety or congestion values are joined to these polygons.",
                    "Catalogue metadata lists Public Domain and credits OpenCity; verify the source file's embedded attribution before redistribution.",
                ],
            },
        }
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    if data.get("type") != "FeatureCollection" or not isinstance(data.get("features"), list):
        raise ValueError("Traffic jurisdiction file must be a GeoJSON FeatureCollection")
    features = data["features"]
    if not features:
        raise ValueError("Traffic jurisdiction FeatureCollection is empty")
    for feature in features:
        if not _feature_valid(feature):
            raise ValueError("Traffic jurisdiction file contains invalid polygon geometry")
    metadata = data.get("metadata") or {}
    if metadata.get("source_id") != SOURCE["source_id"]:
        raise ValueError("Traffic jurisdiction source_id does not match the registered source vintage")
    for feature in features:
        props = feature.setdefault("properties", {})
        props["boundary_type"] = "TRAFFIC_POLICE_JURISDICTION"
        props["source_vintage"] = "2022"
        props["safety_classification"] = "NOT_ASSESSED"
        props["safety_score"] = None
    return {
        "type": "FeatureCollection", "features": features,
        "metadata": {
            **metadata, "available": True, "status": "GEOMETRY_VALIDATED_SOURCE_VINTAGE_2022",
            "feature_count": len(features), "source": SOURCE,
            "message": "Source-vintage 2022 traffic-police jurisdiction polygons. Administrative reference only; no safety inference.",
            "limitations": [
                "Not verified as current jurisdiction boundaries.",
                "Not ward or neighbourhood boundaries.",
                "No crime, crash, women's-safety or congestion data is spatially joined.",
            ],
        },
    }
