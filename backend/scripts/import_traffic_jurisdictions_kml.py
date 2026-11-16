#!/usr/bin/env python3
"""Convert the registered 2022 BTP jurisdiction KML into validated GeoJSON.

Obtain the exact KML from the registered OpenCity resource yourself; this script
never downloads, guesses, or silently substitutes a different vintage.
"""
from __future__ import annotations
import argparse
import csv
import json
import xml.etree.ElementTree as ET
from pathlib import Path

from app.services.traffic_jurisdictions import SOURCE, _feature_valid

KML_NS = {"k": "http://www.opengis.net/kml/2.2"}
CATALOGUE_PATH = Path(__file__).resolve().parents[2] / "data_registry" / "catalogue_stage9.csv"


def parse_ring(text: str) -> list[list[float]]:
    points = []
    for token in text.strip().split():
        values = token.split(",")
        if len(values) < 2:
            raise ValueError("KML coordinate must contain longitude and latitude")
        lon, lat = float(values[0]), float(values[1])
        if not (-180 <= lon <= 180 and -90 <= lat <= 90):
            raise ValueError("KML coordinate is outside WGS84 bounds")
        points.append([lon, lat])
    if len(points) < 4:
        raise ValueError("KML polygon ring has fewer than four coordinates")
    if points[0] != points[-1]:
        points.append(points[0])
    return points


def parse_polygon(node: ET.Element) -> list[list[list[float]]]:
    rings = []
    outer = node.find("k:outerBoundaryIs/k:LinearRing/k:coordinates", KML_NS)
    if outer is None or not outer.text:
        raise ValueError("KML polygon has no outer boundary")
    rings.append(parse_ring(outer.text))
    for inner in node.findall("k:innerBoundaryIs/k:LinearRing/k:coordinates", KML_NS):
        if inner.text:
            rings.append(parse_ring(inner.text))
    return rings


def convert(input_path: Path, output_path: Path) -> int:
    root = ET.parse(input_path).getroot()
    features = []
    for placemark in root.findall(".//k:Placemark", KML_NS):
        name_node = placemark.find("k:name", KML_NS)
        name = name_node.text.strip() if name_node is not None and name_node.text else f"Jurisdiction {len(features)+1}"
        polygons = [parse_polygon(p) for p in placemark.findall(".//k:Polygon", KML_NS)]
        if not polygons:
            continue
        if len(polygons) == 1:
            geometry = {"type": "Polygon", "coordinates": polygons[0]}
        else:
            geometry = {"type": "MultiPolygon", "coordinates": polygons}
        props = {"name": name}
        for data in placemark.findall(".//k:Data", KML_NS):
            key = data.attrib.get("name", "").strip()
            value = data.find("k:value", KML_NS)
            if key and value is not None and value.text:
                props[key] = value.text.strip()
        feature = {"type": "Feature", "properties": props, "geometry": geometry}
        if not _feature_valid(feature):
            raise ValueError(f"Invalid geometry in placemark {name!r}")
        features.append(feature)
    if not features:
        raise ValueError("No polygon placemarks found in KML")
    output = {
        "type": "FeatureCollection", "features": features,
        "metadata": {
            "source_id": SOURCE["source_id"], "source_vintage": "2022",
            "source_url": SOURCE["source_url"], "publisher": SOURCE["publisher"],
            "source_format": "KML", "converted_from": input_path.name,
            "feature_count": len(features), "crs": "EPSG:4326",
            "boundary_type": "TRAFFIC_POLICE_JURISDICTION",
            "validation": "Polygon rings closed; coordinate bounds checked; feature geometry validated.",
        },
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(output, ensure_ascii=False), encoding="utf-8")
    return len(features)

def mark_catalogue_loaded() -> None:
    """Promote only the exact registered source after successful conversion."""
    with CATALOGUE_PATH.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        fieldnames = reader.fieldnames or []
        rows = list(reader)
    matched = False
    for row in rows:
        if row.get("source_id") == SOURCE["source_id"]:
            row["evidence_status"] = "VERIFIED_EXTRACT"
            row["data_status"] = "LOADED"
            row["verified_fields"] = "polygon geometry; WGS84 coordinates; placemark names; feature count"
            row["limitations"] = "2022 source vintage; not verified as current; not a ward boundary; no safety data joined"
            matched = True
    if not matched:
        raise ValueError("Registered 2022 jurisdiction source not found in Stage 9 catalogue")
    with CATALOGUE_PATH.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("input_kml", type=Path)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] / "data" / "btp_traffic_jurisdictions_2022.geojson")
    args = parser.parse_args()
    count = convert(args.input_kml, args.output)
    mark_catalogue_loaded()
    print(f"Validated {count} jurisdiction polygons -> {args.output}")
    print("Catalogue updated: BTP_JURISDICTIONS_2022 is VERIFIED_EXTRACT / LOADED")
