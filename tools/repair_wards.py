
import json
from pathlib import Path
from shapely.geometry import shape, mapping, Polygon, MultiPolygon
from shapely import make_valid
from shapely.validation import explain_validity

SOURCE = Path.home() / "Downloads" / "wards_bengaluru_gba.geojson"
OUTPUT = Path.home() / "Downloads" / "wards_bengaluru_gba_fixed.geojson"


def extract_polygons(geom):
    """Keep polygon components, including nested GeometryCollections."""
    if geom.is_empty:
        return []

    if geom.geom_type == "Polygon":
        return [geom]

    if geom.geom_type in ("MultiPolygon", "GeometryCollection"):
        result = []
        for part in geom.geoms:
            result.extend(extract_polygons(part))
        return result

    return []


def main():
    data = json.loads(SOURCE.read_text(encoding="utf-8"))

    if data.get("type") != "FeatureCollection":
        raise ValueError("Input is not a GeoJSON FeatureCollection")

    features = data["features"]
    if len(features) != 369:
        raise ValueError(f"Expected 369 wards, found {len(features)}")

    fixed_features = []
    repaired = 0

    for index, feature in enumerate(features):
        geom = shape(feature["geometry"])

        if not geom.is_valid:
            print(f"Repairing feature {index}: {explain_validity(geom)}")
            geom = make_valid(geom)
            repaired += 1

        polygons = extract_polygons(geom)

        if not polygons:
            raise ValueError(
                f"Feature {index} has no polygon after repair"
            )

        result = MultiPolygon(polygons)

        if not result.is_valid:
            result = make_valid(result)
            polygons = extract_polygons(result)
            result = MultiPolygon(polygons)

        if result.is_empty or not result.is_valid:
            raise ValueError(f"Feature {index} remains invalid")

        new_feature = dict(feature)
        new_feature["geometry"] = mapping(result)
        fixed_features.append(new_feature)

    output_data = dict(data)
    output_data["features"] = fixed_features

    OUTPUT.write_text(
        json.dumps(output_data, ensure_ascii=False),
        encoding="utf-8"
    )

    print("\nRepair completed.")
    print("Original wards:", len(features))
    print("Output wards:", len(fixed_features))
    print("Geometries repaired:", repaired)
    print("Output:", OUTPUT)


if __name__ == "__main__":
    main()
