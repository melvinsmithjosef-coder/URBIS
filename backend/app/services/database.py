
"""Optional PostGIS access. The API remains honest when no database is configured."""
from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Iterator


def database_url() -> str | None:
    return os.getenv("ATLAS_DATABASE_URL")


@contextmanager
def connection() -> Iterator:
    dsn = database_url()
    if not dsn:
        raise RuntimeError("ATLAS_DATABASE_URL is not configured")

    try:
        import psycopg
        from psycopg.rows import dict_row
    except ImportError as exc:
        raise RuntimeError(
            "Install backend requirements to enable PostGIS access"
        ) from exc

    with psycopg.connect(
        dsn,
        row_factory=dict_row,
        connect_timeout=4
    ) as conn:
        yield conn


def db_status() -> dict:
    if not database_url():
        return {
            "configured": False,
            "connected": False,
            "message": "PostGIS is not configured; using the local GeoJSON boundary store."
        }

    try:
        with connection() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT extensions.PostGIS_Full_Version() AS version"
            )
            row = cur.fetchone()

        return {
            "configured": True,
            "connected": True,
            "postgis": row["version"]
        }

    except Exception as exc:
        return {
            "configured": True,
            "connected": False,
            "message": f"Database connection failed: {type(exc).__name__}: {str(exc)[:300]}"
        }


def list_sources() -> list[dict]:
    with connection() as conn, conn.cursor() as cur:
        cur.execute("""
            SELECT id::text, name, publisher, source_url, licence,
                geography_resolution, collection_period, publication_date,
                retrieved_at, reliability_notes, limitations, checksum_sha256,
                version_label
            FROM data_sources
            ORDER BY retrieved_at DESC
        """)
        return list(cur.fetchall())


def area_indicators(
    area_code: str,
    layer: str | None = None
) -> list[dict]:
    sql = """
        SELECT ai.layer, ai.category_code, ai.period_start, ai.period_end,
            CASE WHEN ai.suppressed THEN NULL ELSE ai.numerator END AS numerator,
            CASE WHEN ai.suppressed THEN NULL ELSE ai.denominator END AS denominator,
            CASE WHEN ai.suppressed THEN NULL ELSE ai.rate END AS rate,
            ai.score, ai.classification, ai.confidence,
            ai.suppressed, ai.method_version, ai.limitations,
            ds.id::text AS source_id, ds.name AS source_name, ds.publisher,
            ds.source_url, ds.publication_date, ds.version_label,
            bs.version_label AS boundary_version
        FROM area_indicators ai
        JOIN data_sources ds ON ds.id = ai.source_id
        JOIN boundary_sets bs ON bs.id = ai.boundary_set_id
        WHERE ai.area_code = %s
          AND ai.boundary_set_id = (
            SELECT ir.boundary_set_id
            FROM ingestion_runs ir
            JOIN boundary_sets active_bs
                ON active_bs.id = ir.boundary_set_id
            WHERE ir.status = 'SUCCEEDED'
              AND ir.boundary_set_id IS NOT NULL
            ORDER BY
                active_bs.effective_from DESC NULLS LAST,
                ir.completed_at DESC NULLS LAST,
                ir.started_at DESC
            LIMIT 1
          )
    """

    params: list = [area_code]

    if layer:
        sql += " AND ai.layer = %s"
        params.append(layer)

    sql += " ORDER BY ai.period_end DESC, ai.layer, ai.category_code"

    with connection() as conn, conn.cursor() as cur:
        cur.execute(sql, params)
        rows = list(cur.fetchall())

    for row in rows:
        for key in (
            "period_start",
            "period_end",
            "publication_date",
            "retrieved_at"
        ):
            if row.get(key) is not None:
                row[key] = row[key].isoformat()

    return rows


def postgis_wards() -> dict | None:
    """Return administrative areas as GeoJSON from PostGIS, if configured."""
    if not database_url():
        return None

    with connection() as conn, conn.cursor() as cur:
        cur.execute("""
            SELECT ir.boundary_set_id::text AS id
            FROM ingestion_runs ir
            JOIN boundary_sets bs ON bs.id = ir.boundary_set_id
            WHERE ir.status = 'SUCCEEDED'
              AND ir.boundary_set_id IS NOT NULL
            ORDER BY
                bs.effective_from DESC NULLS LAST,
                ir.completed_at DESC NULLS LAST,
                ir.started_at DESC
            LIMIT 1
        """)

        latest = cur.fetchone()

        if not latest:
            return {
                "type": "FeatureCollection",
                "features": [],
                "metadata": {
                    "status": "BOUNDARIES_NOT_INSTALLED",
                    "classification": "GREY",
                    "feature_count": 0,
                    "safety_data_available": False
                }
            }

        cur.execute("""
            SELECT
                a.area_code,
                a.area_name,
                a.corporation_name,
                ST_AsGeoJSON(a.geom)::json AS geometry,
                bs.version_label AS boundary_version
            FROM administrative_areas a
            JOIN boundary_sets bs
                ON bs.id = a.boundary_set_id
            WHERE a.boundary_set_id = %s
            ORDER BY a.area_code
        """, (latest["id"],))

        rows = list(cur.fetchall())

    features = []
    versions = sorted({
        row["boundary_version"] for row in rows
    })

    for row in rows:
        features.append({
            "type": "Feature",
            "geometry": row["geometry"],
            "properties": {
                "ward_code": row["area_code"],
                "ward_name": row["area_name"],
                "corporation": row["corporation_name"],
                "classification": "GREY",
                "confidence": "INSUFFICIENT_DATA",
                "safety_score": None
            }
        })

    return {
        "type": "FeatureCollection",
        "features": features,
        "metadata": {
            "status": "BOUNDARIES_LOADED_NO_SAFETY_DATA",
            "boundary_versions": versions,
            "classification": "GREY",
            "feature_count": len(features),
            "safety_data_available": False
        }
    }


def citywide_road_safety() -> dict:
    """Return sourced citywide BTP annual road-safety figures, never ward values."""

    with connection() as conn, conn.cursor() as cur:
        cur.execute("""
            SELECT
                ci.metric_code,
                ci.period_year,
                ci.value,
                ci.unit,
                ci.geography,
                ci.notes,
                ds.id::text AS source_id,
                ds.name AS source_name,
                ds.publisher,
                ds.source_url,
                ds.licence,
                ds.publication_date,
                ds.version_label,
                ds.limitations
            FROM citywide_indicators ci
            JOIN data_sources ds ON ds.id = ci.source_id
            WHERE ci.geography = 'Bengaluru city'
              AND ci.metric_code IN (
                  'total_crashes',
                  'fatal_crashes',
                  'non_fatal_crashes',
                  'killed',
                  'injured'
              )
            ORDER BY ci.period_year, ci.metric_code
        """)

        rows = list(cur.fetchall())

    series: dict[int, dict] = {}

    for row in rows:
        year = int(row["period_year"])

        item = series.setdefault(year, {
            "year": year,
            "geography": row["geography"],
            "metrics": {}
        })

        item["metrics"][row["metric_code"]] = {
            "value": row["value"],
            "unit": row["unit"]
        }

        item["source"] = {
            "id": row["source_id"],
            "name": row["source_name"],
            "publisher": row["publisher"],
            "url": row["source_url"],
            "licence": row["licence"],
            "publication_date": (
                row["publication_date"].isoformat()
                if row["publication_date"] else None
            ),
            "version": row["version_label"],
            "limitations": row["limitations"]
        }

    return {
        "available": bool(series),
        "geography": "Bengaluru city",
        "geography_resolution": "CITYWIDE",
        "years": [
            series[year] for year in sorted(series)
        ],
        "notice": (
            "Citywide reported crash totals are not ward-level estimates "
            "and must not be mapped to ward polygons."
        )
    }


def analytics_coverage() -> dict:
    with connection() as conn, conn.cursor() as cur:
        cur.execute("""
            SELECT
                COUNT(*) AS observations,
                COUNT(DISTINCT source_id) AS sources,
                MIN(period_year) AS first_year,
                MAX(period_year) AS last_year
            FROM citywide_indicators
        """)

        city = dict(cur.fetchone())

        cur.execute("""
            SELECT COUNT(*) AS observations
            FROM area_indicators
        """)
        area = dict(cur.fetchone())

        cur.execute("""
            SELECT COUNT(*) AS areas
            FROM administrative_areas
        """)
        boundaries = dict(cur.fetchone())

    return {
        "citywide_observations": city["observations"],
        "citywide_sources": city["sources"],
        "citywide_year_range": (
            [city["first_year"], city["last_year"]]
            if city["first_year"] is not None else None
        ),
        "area_observations": area["observations"],
        "administrative_areas": boundaries["areas"],
        "ward_safety_classifications_published": False
    }


def citywide_road_safety_from_csv() -> dict:
    """Local read-only fallback for the packaged, source-attributed BTP series."""
    import csv
    from pathlib import Path

    csv_path = (
        Path(__file__).resolve().parents[2]
        / "data"
        / "btp_citywide_road_safety_2022_2024.csv"
    )

    if not csv_path.exists():
        return {
            "available": False,
            "geography": "Bengaluru city",
            "geography_resolution": "CITYWIDE",
            "years": [],
            "notice": "Packaged citywide dataset is not present."
        }

    metric_units = {
        "total_crashes": "crashes",
        "fatal_crashes": "crashes",
        "non_fatal_crashes": "crashes",
        "killed": "people",
        "injured": "people"
    }

    years = []

    with csv_path.open(
        newline="",
        encoding="utf-8-sig"
    ) as handle:
        for row in csv.DictReader(handle):
            metrics = {
                code: {
                    "value": int(row[code]),
                    "unit": unit
                }
                for code, unit in metric_units.items()
            }

            years.append({
                "year": int(row["year"]),
                "geography": "Bengaluru city",
                "metrics": metrics
            })

    return {
        "available": bool(years),
        "geography": "Bengaluru city",
        "geography_resolution": "CITYWIDE",
        "years": years,
        "source": {
            "id": "BTP_ROAD_2022_2024",
            "name": (
                "Bengaluru Traffic Police New Year Press Note "
                "— accident scenario 2022–2024"
            ),
            "publisher": "Bengaluru Traffic Police (catalogued by OpenCity)",
            "url": (
                "https://data.opencity.in/dataset/"
                "03d4d85b-7743-4af8-bc08-2155705688f3/resource/"
                "9ecd5c73-045e-4b39-93b9-0c5c9e1378b7/download/"
                "92622f36-6abd-4ac7-a0cb-1b096eaeaa7f.pdf"
            ),
            "version": "btp-press-note-2024-v1"
        },
        "notice": (
            "Citywide reported crash totals are not ward-level estimates "
            "and must not be mapped to ward polygons. A separate 2024 "
            "report lists 4,769 cases; the source discrepancy is unresolved."
        )
    }
