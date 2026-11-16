#!/usr/bin/env python3
"""Fetch and validate the final 369-ward GBA GeoJSON snapshot.

The source is an OpenCity-derived public dataset mirrored by Bharat Atlas.
The geometry is administrative reference data only: it is never a safety layer.
The downloader fails closed and writes atomically only after all checks pass.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

SOURCE_URL = "https://pub-0429b8e3b5a946e69ea007df844a6f1c.r2.dev/admin/wards-bengaluru-gba/wards_bengaluru_gba.geojson"
SOURCE_PAGE = "https://bharatlas.com/view/wards_bengaluru_gba"
UPSTREAM_DATASET = "https://data.opencity.in/dataset/gba-wards-delimitation-2025"
SOURCE_NAME = "Greater Bengaluru Wards (2025) — final 369-ward release"
EXPECTED_FEATURES = 369
# Broad validation envelope around Greater Bengaluru, WGS84 coordinates.
LON_MIN, LON_MAX = 77.0, 78.2
LAT_MIN, LAT_MAX = 12.4, 13.6
WARD_ID_KEYS = ("ward_code", "ward_id", "ward_no", "ward_number", "ward", "id", "ward no", "ward number")


class ValidationError(ValueError):
    pass


def walk_positions(value: Any) -> Iterator[tuple[float, float]]:
    if isinstance(value, list):
        if len(value) >= 2 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in value[:2]):
            yield float(value[0]), float(value[1])
        else:
            for child in value:
                yield from walk_positions(child)


def normal_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def feature_identifier(feature: dict[str, Any]) -> str | None:
    props = feature.get("properties") or {}
    if not isinstance(props, dict):
        return None
    normalized = {normal_key(str(k)): v for k, v in props.items()}
    for key in WARD_ID_KEYS:
        value = normalized.get(normal_key(key))
        if value is not None and str(value).strip():
            return str(value).strip()
    fid = feature.get("id")
    return str(fid).strip() if fid is not None and str(fid).strip() else None


def validate_collection(doc: Any, expected_count: int = EXPECTED_FEATURES) -> tuple[int, str]:
    if not isinstance(doc, dict) or doc.get("type") != "FeatureCollection":
        raise ValidationError("Expected a GeoJSON FeatureCollection")
    features = doc.get("features")
    if not isinstance(features, list) or len(features) != expected_count:
        actual = len(features) if isinstance(features, list) else "missing"
        raise ValidationError(f"Feature count mismatch: got {actual}; expected {expected_count}")

    identifiers: list[str] = []
    coordinate_count = 0
    for index, feature in enumerate(features):
        if not isinstance(feature, dict) or feature.get("type") != "Feature":
            raise ValidationError(f"Feature {index} is malformed")
        geometry = feature.get("geometry")
        if not isinstance(geometry, dict) or geometry.get("type") not in ("Polygon", "MultiPolygon"):
            raise ValidationError(f"Feature {index} is not a Polygon or MultiPolygon")
        coords = geometry.get("coordinates")
        if not isinstance(coords, list) or not coords:
            raise ValidationError(f"Feature {index} has empty geometry")
        positions = list(walk_positions(coords))
        if not positions:
            raise ValidationError(f"Feature {index} has no coordinate pairs")
        for lon, lat in positions:
            coordinate_count += 1
            if not (LON_MIN <= lon <= LON_MAX and LAT_MIN <= lat <= LAT_MAX):
                raise ValidationError(f"Feature {index} has coordinates outside the Bengaluru validation envelope")
        identifier = feature_identifier(feature)
        if identifier is None:
            raise ValidationError(f"Feature {index} has no stable ward identifier")
        identifiers.append(identifier.casefold())

    if len(set(identifiers)) != expected_count:
        raise ValidationError("Ward identifiers are missing or duplicated")
    if coordinate_count < expected_count * 4:
        raise ValidationError("Geometry coordinate count is implausibly small")
    return len(features), hashlib.sha256(json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default=str(Path(__file__).resolve().parents[1] / "data" / "gba_wards_2025.geojson"))
    parser.add_argument("--url", default=SOURCE_URL)
    parser.add_argument("--expected-count", type=int, default=EXPECTED_FEATURES)
    args = parser.parse_args()
    if args.expected_count != EXPECTED_FEATURES:
        print(f"REFUSED: this source is expected to contain exactly {EXPECTED_FEATURES} wards", file=sys.stderr)
        return 2
    try:
        request = urllib.request.Request(args.url, headers={"User-Agent": "URBIS/1.0 boundary-ingestion"})
        with urllib.request.urlopen(request, timeout=60) as response:
            raw = response.read()
        doc = json.loads(raw)
        count, canonical_hash = validate_collection(doc, args.expected_count)
    except Exception as exc:
        print(f"BOUNDARY_INGESTION_FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 3

    metadata = {
        **(doc.get("metadata") or {}),
        "dataset_name": SOURCE_NAME,
        "publisher": "Greater Bengaluru Authority (notifying authority); OpenCity / Oorvani Foundation (distribution); Bharat Atlas (mirror)",
        "source_url": args.url,
        "source_page": SOURCE_PAGE,
        "upstream_dataset": UPSTREAM_DATASET,
        "licence_note": "OpenCity resource metadata lists Public Domain; Bharat Atlas snapshot labels ODbL-1.0. Confirm applicable upstream terms before redistribution.",
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "raw_sha256": hashlib.sha256(raw).hexdigest(),
        "canonical_sha256": canonical_hash,
        "feature_count": count,
        "boundary_version": "GBA_FINAL_369_2025_SNAPSHOT_2026-05-26",
        "validation": "369 polygon features; unique ward identifiers; WGS84 coordinate envelope checked; topology and gazette-by-gazette legal reconciliation not performed",
        "classification": "GREY",
        "safety_data_available": False,
    }
    doc["metadata"] = metadata
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=output.name + ".", suffix=".tmp", dir=output.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(doc, stream, ensure_ascii=False, separators=(",", ":"))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_name, output)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)
    print(json.dumps({"status": "DOWNLOADED_STRUCTURALLY_VALIDATED", "output": str(output), "feature_count": count, "sha256": metadata["raw_sha256"], "warning": "Administrative boundary geometry only; topology and legal alignment to all corrigenda still require independent review."}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
