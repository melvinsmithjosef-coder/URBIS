
import getpass
import hashlib
import json
from pathlib import Path

import psycopg
from shapely.geometry import shape, mapping, MultiPolygon, Polygon
from shapely.ops import unary_union

SOURCE_FILE = (
    Path.home() / "Downloads" / "wards_bengaluru_gba_fixed.geojson"
)

EXPECTED_SHA256 = (
    "F0229BE45D51D89817357D469E869B46"
    "E8F2510A21462DC35F7A91040775A36B"
)

DATASET_NAME = "Greater Bengaluru Authority Wards (2025)"
VERSION = "gba-wards-2025-v1"

HOST = "aws-0-ap-southeast-2.pooler.supabase.com"
PORT = 5432
DATABASE = "postgres"
USERNAME = "postgres.yiljlwzicdhjodyjwaix"


def load_and_validate():
    raw = SOURCE_FILE.read_bytes()
    checksum = hashlib.sha256(raw).hexdigest().upper()

    if checksum != EXPECTED_SHA256:
        raise ValueError("GeoJSON checksum does not match.")

    data = json.loads(raw)
    features = data["features"]

    if len(features) != 369:
        raise ValueError(f"Expected 369 wards, got {len(features)}")

    prepared = []
    geometries = []
    area_codes = set()

    for feature in features:
        properties = feature["properties"]
        geom = shape(feature["geometry"])

        if geom.geom_type != "MultiPolygon" or not geom.is_valid:
            raise ValueError("Invalid or unexpected ward geometry.")

        corporation_id = properties["corporation_id"]
        ward_id = properties["ward_id"]
        area_code = f"{corporation_id}:{ward_id}"

        if area_code in area_codes:
            raise ValueError(f"Duplicate ward code: {area_code}")

        area_codes.add(area_code)
        geometries.append(geom)

        prepared.append({
            "area_code": area_code,
            "area_name": properties["ward_name"],
            "corporation_name": properties["Corporation"],
            "properties": properties,
            "geometry": json.dumps(mapping(geom)),
        })

    overall = unary_union(geometries)

    if overall.geom_type == "Polygon":
        overall = MultiPolygon([overall])

    if overall.geom_type != "MultiPolygon" or not overall.is_valid:
        raise ValueError("Overall boundary geometry is invalid.")

    return checksum, prepared, json.dumps(mapping(overall))


def main():
    checksum, wards, overall_geometry = load_and_validate()

    print("GeoJSON validated:", len(wards), "wards")
    print("SHA-256:", checksum)

    password = getpass.getpass("Supabase database password: ")

    connection = psycopg.connect(
        host=HOST,
        port=PORT,
        dbname=DATABASE,
        user=USERNAME,
        password=password,
        sslmode="require",
        connect_timeout=20,
    )

    source_id = None

    try:
        # Register or reuse the exact source dataset.
        with connection.cursor() as cur:
            cur.execute(
                """
                SELECT id
                FROM public.data_sources
                WHERE checksum_sha256 = %s
                """,
                (checksum,),
            )
            existing = cur.fetchone()

            if existing:
                source_id = existing[0]
            else:
                cur.execute(
                    """
                    INSERT INTO public.data_sources (
                        name, publisher, source_url, licence,
                        geography_resolution, collection_period,
                        reliability_notes, limitations,
                        checksum_sha256, version_label
                    )
                    VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                    )
                    RETURNING id
                    """,
                    (
                        DATASET_NAME,
                        "OpenCity / Oorvani Foundation",
                        "https://pub-0429b8e3b5a946e69ea007df844a6f1c.r2.dev/admin/wards-bengaluru-gba/wards_bengaluru_gba.geojson",
                        "CC0-1.0",
                        "Ward-level, 369 wards",
                        "2025",
                        "Administrative ward boundary dataset.",
                        "Boundaries do not represent crime rates or safety classifications.",
                        checksum,
                        VERSION,
                    ),
                )
                source_id = cur.fetchone()[0]

        connection.commit()

        # Import all boundaries atomically.
        try:
            with connection.transaction():
                with connection.cursor() as cur:

                    cur.execute(
                        """
                        SELECT id
                        FROM public.boundary_sets
                        WHERE name = %s AND version_label = %s
                        """,
                        (DATASET_NAME, VERSION),
                    )

                    if cur.fetchone():
                        raise ValueError(
                            "This boundary version already exists. "
                            "Stopping to prevent duplicate import."
                        )

                    cur.execute(
                        """
                        INSERT INTO public.boundary_sets (
                            name, publisher, version_label,
                            source_id, geom
                        )
                        VALUES (
                            %s, %s, %s, %s,
                            ST_SetSRID(
                                ST_GeomFromGeoJSON(%s), 4326
                            )::geometry(MultiPolygon,4326)
                        )
                        RETURNING id
                        """,
                        (
                            DATASET_NAME,
                            "OpenCity / Oorvani Foundation",
                            VERSION,
                            source_id,
                            overall_geometry,
                        ),
                    )

                    boundary_set_id = cur.fetchone()[0]

                    cur.execute(
                        """
                        INSERT INTO public.ingestion_runs (
                            source_id, boundary_set_id,
                            status, feature_count,
                            checksum_sha256, validation_report
                        )
                        VALUES (
                            %s, %s, 'STARTED', %s, %s, %s::jsonb
                        )
                        RETURNING id
                        """,
                        (
                            source_id,
                            boundary_set_id,
                            len(wards),
                            checksum,
                            json.dumps({
                                "expected_wards": 369,
                                "validated_before_import": True,
                            }),
                        ),
                    )

                    run_id = cur.fetchone()[0]

                    for ward in wards:
                        cur.execute(
                            """
                            INSERT INTO public.administrative_areas (
                                boundary_set_id,
                                area_code,
                                area_name,
                                corporation_name,
                                source_properties,
                                geom
                            )
                            VALUES (
                                %s, %s, %s, %s, %s::jsonb,
                                ST_SetSRID(
                                    ST_GeomFromGeoJSON(%s), 4326
                                )::geometry(MultiPolygon,4326)
                            )
                            """,
                            (
                                boundary_set_id,
                                ward["area_code"],
                                ward["area_name"],
                                ward["corporation_name"],
                                json.dumps(ward["properties"]),
                                ward["geometry"],
                            ),
                        )

                    cur.execute(
                        """
                        SELECT
                            COUNT(*),
                            COUNT(*) FILTER (WHERE ST_IsValid(geom)),
                            COUNT(*) FILTER (
                                WHERE ST_SRID(geom) = 4326
                                AND GeometryType(geom) = 'MULTIPOLYGON'
                            )
                        FROM public.administrative_areas
                        WHERE boundary_set_id = %s
                        """,
                        (boundary_set_id,),
                    )

                    total, valid, correct_type = cur.fetchone()

                    if (total, valid, correct_type) != (369, 369, 369):
                        raise ValueError(
                            "Database geometry verification failed."
                        )

                    cur.execute(
                        """
                        UPDATE public.ingestion_runs
                        SET status = 'SUCCEEDED',
                            completed_at = now(),
                            validation_report = %s::jsonb
                        WHERE id = %s
                        """,
                        (
                            json.dumps({
                                "wards_imported": total,
                                "valid_geometries": valid,
                                "multipolygon_4326": correct_type,
                                "sha256": checksum,
                            }),
                            run_id,
                        ),
                    )

            print("\nIMPORT SUCCESSFUL")
            print("Wards imported:", 369)
            print("Boundary set:", boundary_set_id)
            print("Ingestion run:", run_id)

        except Exception as error:
            # The failed import transaction is rolled back.
            # Record its failure separately for auditing.
            with connection.transaction():
                with connection.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO public.ingestion_runs (
                            source_id, status, completed_at,
                            checksum_sha256, validation_report,
                            error_message
                        )
                        VALUES (
                            %s, 'FAILED', now(), %s,
                            %s::jsonb, %s
                        )
                        """,
                        (
                            source_id,
                            checksum,
                            json.dumps({"import_failed": True}),
                            str(error)[:2000],
                        ),
                    )
            raise

    finally:
        connection.close()


if __name__ == "__main__":
    main()
