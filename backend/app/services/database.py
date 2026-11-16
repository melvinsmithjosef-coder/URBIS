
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



def postgis_wards(layer: str = "overall") -> dict | None:
    """Return ward GeoJSON with classifications from the latest successful run."""
    allowed_layers = {
        "overall",
        "general_crime",
        "womens_safety",
        "road_safety",
        "infrastructure",
    }

    if layer not in allowed_layers:
        raise ValueError(f"Unsupported classification layer: {layer}")

    if not database_url():
        return None

    with connection() as conn, conn.cursor() as cur:
        # Find the active boundary version.
        cur.execute("""
            SELECT
                ir.boundary_set_id::text AS id,
                bs.version_label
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

        boundary = cur.fetchone()

        if not boundary:
            return {
                "type": "FeatureCollection",
                "features": [],
                "metadata": {
                    "status": "BOUNDARIES_NOT_INSTALLED",
                    "layer": layer,
                    "classification": "GREY",
                    "feature_count": 0,
                    "classification_results_available": False,
                    "safety_data_available": False,
                },
            }

        boundary_id = boundary["id"]

        # Find the latest successful classification run for this boundary.
        cur.execute("""
            SELECT
                id::text AS run_id,
                methodology_version,
                completed_at
            FROM classification_runs
            WHERE boundary_set_id = %s
              AND status = 'SUCCEEDED'
            ORDER BY completed_at DESC NULLS LAST, started_at DESC
            LIMIT 1
        """, (boundary_id,))

        run = cur.fetchone()

        # Fetch every ward, preserving its complete PostGIS geometry.
        # Classification results are joined only from the selected run.
        cur.execute("""
            SELECT
                a.area_code,
                a.area_name,
                a.corporation_name,
                ST_AsGeoJSON(a.geom)::json AS geometry,

                ac.classification,
                ac.score,
                ac.confidence,
                ac.period_start,
                ac.period_end,
                ac.source_ids,
                ac.methodology_version,
                ac.rationale,
                ac.created_at,

                EXISTS (
                    SELECT 1
                    FROM area_indicators ai
                    WHERE ai.boundary_set_id = a.boundary_set_id
                      AND ai.area_code = a.area_code
                      AND ai.layer = %s
                ) AS data_observation_available

            FROM administrative_areas a

            LEFT JOIN area_classifications ac
                ON ac.boundary_set_id = a.boundary_set_id
               AND ac.area_code = a.area_code
               AND ac.layer = %s
               AND ac.run_id = %s

            WHERE a.boundary_set_id = %s
            ORDER BY a.area_code
        """, (
            layer,
            layer,
            run["run_id"] if run else None,
            boundary_id,
        ))

        rows = list(cur.fetchall())

    features = []
    classified_count = 0
    grey_count = 0

    for row in rows:
        classification = row["classification"] or "GREY"
        confidence = row["confidence"] or "INSUFFICIENT_DATA"

        if classification == "GREY":
            grey_count += 1
        else:
            classified_count += 1

        source_ids = [
            str(source_id)
            for source_id in (row["source_ids"] or [])
        ]

        features.append({
            "type": "Feature",
            "geometry": row["geometry"],
            "properties": {
                "ward_code": row["area_code"],
                "ward_name": row["area_name"],
                "corporation": row["corporation_name"],
                "classification": classification,
                "confidence": confidence,
                "safety_score": row["score"],
                "score": row["score"],
                "layer": layer,
                "period_start": (
                    row["period_start"].isoformat()
                    if row["period_start"] else None
                ),
                "period_end": (
                    row["period_end"].isoformat()
                    if row["period_end"] else None
                ),
                "source_ids": source_ids,
                "methodology_version": row["methodology_version"],
                "rationale": row["rationale"],
                "last_updated": (
                    row["created_at"].isoformat()
                    if row["created_at"] else None
                ),
                "data_observation_available": bool(
                    row["data_observation_available"]
                ),
            },
        })

    non_grey_safety_count = (
        classified_count if layer != "infrastructure" else 0
    )

    return {
        "type": "FeatureCollection",
        "features": features,
        "metadata": {
            "status": (
                "CLASSIFICATIONS_AVAILABLE"
                if run and classified_count > 0
                else "BOUNDARIES_LOADED_INSUFFICIENT_EVIDENCE"
            ),
            "boundary_version": boundary["version_label"],
            "boundary_versions": [boundary["version_label"]],
            "layer": layer,
            "classification": (
                "MIXED"
                if classified_count > 0 and grey_count > 0
                else "GREY"
                if classified_count == 0
                else "CLASSIFIED"
            ),
            "feature_count": len(features),
            "classification_results_available": bool(run),
            "classified_ward_count": classified_count,
            "grey_ward_count": grey_count,
            "safety_data_available": non_grey_safety_count > 0,
            "classification_run_id": run["run_id"] if run else None,
            "methodology_version": (
                run["methodology_version"] if run else None
            ),
            "classification_completed_at": (
                run["completed_at"].isoformat()
                if run and run["completed_at"] else None
            ),
        },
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
