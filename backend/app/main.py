
from datetime import date
from enum import Enum
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from app.services import database
from app.services.geojson_store import (
    area_code,
    filter_collection,
    load_collection,
)
from app.services.traffic_stations import load_station_observations
from app.services.data_catalogue import load_catalogue, quality_summary
from app.services.traffic_jurisdictions import load_jurisdictions
from app.services.imd_weather import load_weather
from app.services.crime_statistics import load_citywide_crime_statistics


app = FastAPI(
    title="URBIS API",
    version="1.0.0",
    description=(
        "Evidence-led public safety indicators. "
        "Unsupported geography is returned as unknown, never guessed."
    ),
)


class Classification(str, Enum):
    red = "RED"
    yellow = "YELLOW"
    green = "GREEN"
    grey = "GREY"


class LayerSummary(BaseModel):
    layer: str
    classification: Classification = Classification.grey
    score: float | None = None
    confidence: str = "INSUFFICIENT_DATA"
    period_start: date | None = None
    period_end: date | None = None
    geography: str = "UNAVAILABLE"
    source_ids: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(
        default_factory=lambda: [
            "No verified area-level indicator dataset is currently loaded."
        ]
    )


INDICATOR_LAYERS = [
    "general_crime",
    "womens_safety",
    "road_safety",
    "infrastructure",
]

LAYERS = ["overall", *INDICATOR_LAYERS]


# ---------------------------------------------------------
# HEALTH
# ---------------------------------------------------------

@app.get("/health")
def health() -> dict[str, Any]:
    db = database.db_status()

    return {
        "status": (
            "ok"
            if not db["configured"] or db["connected"]
            else "degraded"
        ),
        "service": "urbis-api",
        "stage": "aggregate-data-engine",
        "database": db,
    }


# ---------------------------------------------------------
# CLASSIFICATION LAYER SUMMARIES
# ---------------------------------------------------------

@app.get("/v1/layers")
def layers() -> dict[str, Any]:

    summaries = {
        name: {
            "id": name,
            "available": False,
            "classification_results_available": False,
            "classified_wards": 0,
            "grey_wards": 0,
            "classification": "GREY",
            "reason": "No successful classification run is available.",
        }
        for name in LAYERS
    }

    if not database.database_url():
        return {
            "layers": list(summaries.values()),
            "message": "PostGIS is not configured.",
        }

    try:
        with database.connection() as conn, conn.cursor() as cur:

            # Find the latest successfully installed boundary version.
            cur.execute("""
                SELECT ir.boundary_set_id
                FROM ingestion_runs ir
                JOIN boundary_sets bs
                    ON bs.id = ir.boundary_set_id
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
                return {"layers": list(summaries.values())}

            # Find the latest successful classification run.
            cur.execute("""
                SELECT
                    cr.id,
                    cr.methodology_version,
                    cr.completed_at
                FROM classification_runs cr
                WHERE cr.boundary_set_id = %s
                  AND cr.status = 'SUCCEEDED'
                ORDER BY
                    cr.completed_at DESC NULLS LAST,
                    cr.started_at DESC
                LIMIT 1
            """, (boundary["boundary_set_id"],))

            run = cur.fetchone()

            if not run:
                return {"layers": list(summaries.values())}

            # Summarise actual persisted classification results.
            cur.execute("""
                SELECT
                    layer,
                    COUNT(*) AS total_wards,
                    COUNT(*) FILTER (
                        WHERE classification != 'GREY'
                    ) AS classified_wards,
                    COUNT(*) FILTER (
                        WHERE classification = 'GREY'
                    ) AS grey_wards
                FROM area_classifications
                WHERE run_id = %s
                GROUP BY layer
            """, (run["id"],))

            for row in cur.fetchall():

                name = row["layer"]

                if name not in summaries:
                    continue

                classified = int(row["classified_wards"])
                grey = int(row["grey_wards"])

                summaries[name].update({
                    "classification_results_available": True,
                    "classified_wards": classified,
                    "grey_wards": grey,
                    "total_wards": int(row["total_wards"]),
                    "available": classified > 0,
                    "classification": (
                        "CLASSIFIED" if classified > 0 else "GREY"
                    ),
                    "reason": (
                        "Validated classifications are available."
                        if classified > 0
                        else (
                            "Results exist, but evidence is insufficient "
                            "to publish a classification."
                        )
                    ),
                })

        return {
            "layers": list(summaries.values()),
            "classification_run_id": str(run["id"]),
            "methodology_version": run["methodology_version"],
            "completed_at": (
                run["completed_at"].isoformat()
                if run["completed_at"]
                else None
            ),
        }

    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=(
                "Unable to retrieve classification summaries: "
                f"{type(exc).__name__}"
            ),
        )


# ---------------------------------------------------------
# DATA SOURCES
# ---------------------------------------------------------

@app.get("/v1/data-sources")
def data_sources() -> dict[str, Any]:

    if not database.database_url():
        return {
            "available": False,
            "sources": [],
            "message": (
                "Configure PostGIS to view registered source provenance."
            ),
        }

    try:
        return {
            "available": True,
            "sources": database.list_sources(),
        }

    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=(
                "Configured database unavailable: "
                f"{type(exc).__name__}"
            ),
        )


# ---------------------------------------------------------
# WARD BOUNDARY METADATA
# ---------------------------------------------------------

@app.get("/v1/boundaries/metadata")
def boundary_metadata() -> dict[str, Any]:

    if database.database_url():
        try:
            data = database.postgis_wards(layer="overall")

            if not data or not data["features"]:
                return {
                    "available": False,
                    "status": "BOUNDARIES_NOT_INSTALLED",
                    "feature_count": 0,
                    "safety_data_available": False,
                    "metadata": {},
                }

            return {
                "available": True,
                "status": data["metadata"].get(
                    "status",
                    "BOUNDARIES_LOADED_INSUFFICIENT_EVIDENCE",
                ),
                "feature_count": len(data["features"]),
                "safety_data_available": data["metadata"].get(
                    "safety_data_available",
                    False,
                ),
                "metadata": data["metadata"],
            }

        except Exception as exc:
            raise HTTPException(
                status_code=503,
                detail=(
                    "Configured database unavailable: "
                    f"{type(exc).__name__}"
                ),
            )

    collection = load_collection()

    if collection is None:
        return {
            "available": False,
            "status": "BOUNDARIES_NOT_INSTALLED",
            "feature_count": 0,
            "safety_data_available": False,
        }

    return {
        "available": True,
        "status": "BOUNDARIES_LOADED_NO_SAFETY_DATA",
        "feature_count": len(collection["features"]),
        "metadata": collection.get("metadata", {}),
        "safety_data_available": False,
    }


# ---------------------------------------------------------
# ALL WARD BOUNDARIES
# ---------------------------------------------------------

@app.get("/v1/boundaries/wards")
def ward_boundaries():

    if database.database_url():
        try:
            data = database.postgis_wards(layer="overall")

            return data or {
                "type": "FeatureCollection",
                "features": [],
                "metadata": {
                    "status": "BOUNDARIES_NOT_INSTALLED",
                    "classification": "GREY",
                },
            }

        except Exception as exc:
            raise HTTPException(
                status_code=503,
                detail=(
                    "Configured database unavailable: "
                    f"{type(exc).__name__}"
                ),
            )

    return filter_collection()


# ---------------------------------------------------------
# SINGLE WARD BOUNDARY
# ---------------------------------------------------------

@app.get("/v1/boundaries/wards/{ward_code}")
def ward_boundary(ward_code: str):

    result = filter_collection(code=ward_code)

    if not result["features"]:

        if database.database_url():
            try:
                data = database.postgis_wards(layer="overall")

                if data:
                    result = {
                        **data,
                        "features": [
                            feature
                            for feature in data["features"]
                            if feature["properties"].get("ward_code")
                            == ward_code
                        ],
                    }

            except Exception as exc:
                raise HTTPException(
                    status_code=503,
                    detail=(
                        "Configured database unavailable: "
                        f"{type(exc).__name__}"
                    ),
                )

        if not result["features"]:
            raise HTTPException(
                status_code=404,
                detail=(
                    "Ward boundary not found in the installed "
                    "boundary version"
                ),
            )

    return result


# ---------------------------------------------------------
# LAYER-SPECIFIC WARD MAPS
# ---------------------------------------------------------

@app.get("/v1/layers/{layer}/areas")
def layer_areas(layer: str):

    allowed = set(LAYERS) | {"all"}

    if layer not in allowed:
        raise HTTPException(
            status_code=400,
            detail="Unknown layer",
        )

    selected_layer = "overall" if layer == "all" else layer

    if database.database_url():
        try:
            result = database.postgis_wards(
                layer=selected_layer
            ) or {
                "type": "FeatureCollection",
                "features": [],
                "metadata": {
                    "status": "BOUNDARIES_NOT_INSTALLED",
                    "classification": "GREY",
                },
            }

            # The database layer query supplies the classification
            # and observation-availability status for each ward.
            result["metadata"]["layer"] = selected_layer

            return result

        except Exception as exc:
            raise HTTPException(
                status_code=503,
                detail=(
                    "Configured database unavailable: "
                    f"{type(exc).__name__}"
                ),
            )

    return filter_collection(layer=selected_layer)


# ---------------------------------------------------------
# AREA INDICATOR OBSERVATIONS
# ---------------------------------------------------------

@app.get("/v1/areas/{area_id}/indicators")
def area_indicators(
    area_id: str,
    layer: str | None = Query(default=None),
):

    # Overall is a derived classification, not an observation layer.
    if layer is not None and layer not in INDICATOR_LAYERS:
        raise HTTPException(
            status_code=400,
            detail=(
                "Unknown indicator layer. Overall is a derived "
                "classification and cannot be queried as a raw indicator."
            ),
        )

    if not database.database_url():
        return {
            "area_id": area_id,
            "available": False,
            "indicators": [],
            "message": (
                "No PostGIS database is configured; "
                "no area-level indicators are available."
            ),
        }

    try:
        rows = database.area_indicators(area_id, layer)

        return {
            "area_id": area_id,
            "available": bool(rows),
            "indicators": rows,
            "message": (
                "Observed aggregate data only; no calibrated "
                "safety score is currently published."
                if rows
                else "No aggregate observations for this area and filter."
            ),
        }

    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=(
                "Configured database unavailable: "
                f"{type(exc).__name__}"
            ),
        )


# ---------------------------------------------------------
# COMPLETE WARD PROFILE
# ---------------------------------------------------------

@app.get("/v1/areas/{area_id}/profile")
def area_profile(area_id: str) -> dict[str, Any]:

    boundaries = ward_boundary(area_id)

    feature = boundaries["features"][0]
    props = feature.get("properties", {})

    indicators = area_indicators(area_id)["indicators"]

    return {
        "area_id": area_id,
        "area_name": next(
            (
                props.get(key)
                for key in (
                    "ward_name",
                    "Ward_Name",
                    "WARD_NAME",
                    "name",
                    "Name",
                )
                if props.get(key)
            ),
            None,
        ),
        "administrative_boundary_version": (
            boundaries.get("metadata", {}).get(
                "boundary_version",
                "unknown",
            )
        ),
        "classification": props.get(
            "classification",
            "GREY",
        ),
        "score": props.get("safety_score"),
        "confidence": props.get(
            "confidence",
            "INSUFFICIENT_DATA",
        ),
        "methodology_version": props.get(
            "methodology_version"
        ),
        "last_updated": props.get("last_updated"),
        "indicators": indicators,
        "notice": (
            "GREY means insufficient evidence, not safe or unsafe. "
            "Observations are not equivalent to a validated safety score."
        ),
    }


# ---------------------------------------------------------
# CITYWIDE ROAD SAFETY
# ---------------------------------------------------------

@app.get("/v1/analytics/citywide/road-safety")
def citywide_road_safety() -> dict[str, Any]:
    """BTP annual citywide totals; never exposed as ward polygons."""

    if not database.database_url():
        return database.citywide_road_safety_from_csv()

    try:
        return database.citywide_road_safety()

    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=(
                "Configured database unavailable: "
                f"{type(exc).__name__}"
            ),
        )


# ---------------------------------------------------------
# CITYWIDE CRIME STATISTICS
# ---------------------------------------------------------

@app.get("/v1/analytics/citywide/crime")
def citywide_crime_statistics() -> dict[str, Any]:
    """Published NCRB Bengaluru city totals; never allocated to wards."""

    return load_citywide_crime_statistics()


# ---------------------------------------------------------
# ANALYTICS COVERAGE
# ---------------------------------------------------------

@app.get("/v1/analytics/coverage")
def analytics_coverage() -> dict[str, Any]:

    if not database.database_url():

        series = database.citywide_road_safety_from_csv()
        years = series.get("years", [])

        observations = sum(
            len(item.get("metrics", {}))
            for item in years
        )

        return {
            "available": bool(years),
            "citywide_observations": observations,
            "citywide_sources": 1 if years else 0,
            "citywide_year_range": (
                [years[0]["year"], years[-1]["year"]]
                if years
                else None
            ),
            "area_observations": 0,
            "administrative_areas": 0,
            "ward_safety_classifications_published": False,
            "message": (
                "Citywide dataset is available from the packaged "
                "source extract; PostGIS is not configured."
            ),
        }

    try:
        return {
            "available": True,
            **database.analytics_coverage(),
        }

    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=(
                "Configured database unavailable: "
                f"{type(exc).__name__}"
            ),
        )


# ---------------------------------------------------------
# TRAFFIC STATION ANALYTICS
# ---------------------------------------------------------

@app.get("/v1/analytics/traffic-stations")
def traffic_station_analytics(
    year: int | None = Query(
        default=None,
        ge=2000,
        le=2100,
    ),
) -> dict[str, Any]:
    """Station-label aggregate observations; no ward joins."""

    return load_station_observations(year)


@app.get("/v1/analytics/traffic-stations/coverage")
def traffic_station_coverage() -> dict[str, Any]:

    result = load_station_observations()

    return {
        key: result[key]
        for key in (
            "available",
            "station_count",
            "years",
            "source",
            "message",
            "limitations",
        )
        if key in result
    }


# ---------------------------------------------------------
# DATA CATALOGUE
# ---------------------------------------------------------

@app.get("/v1/data-catalogue")
def data_catalogue() -> dict[str, Any]:

    try:
        return load_catalogue()

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=(
                "Data catalogue validation failed: "
                f"{type(exc).__name__}"
            ),
        )


# ---------------------------------------------------------
# DATA QUALITY
# ---------------------------------------------------------

@app.get("/v1/quality/summary")
def data_quality_summary() -> dict[str, Any]:

    try:
        return quality_summary()

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=(
                "Data quality summary failed: "
                f"{type(exc).__name__}"
            ),
        )


# ---------------------------------------------------------
# HOURLY CONGESTION
# ---------------------------------------------------------

@app.get("/v1/traffic/congestion/hourly")
def hourly_congestion() -> dict[str, Any]:
    """Verified citywide hourly congestion; never a spatial overlay."""

    from app.services.congestion import load_congestion_observations

    try:
        return load_congestion_observations()

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=(
                "Congestion dataset validation failed: "
                f"{type(exc).__name__}"
            ),
        )


@app.get("/v1/traffic/congestion/coverage")
def congestion_coverage() -> dict[str, Any]:

    from app.services.congestion import load_congestion_observations

    try:
        result = load_congestion_observations()

        return {
            key: result[key]
            for key in (
                "available",
                "observation_count",
                "source",
                "unit",
                "geography",
                "freshness",
                "message",
                "limitations",
            )
        }

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=(
                "Congestion coverage validation failed: "
                f"{type(exc).__name__}"
            ),
        )


# ---------------------------------------------------------
# TRAFFIC JURISDICTION BOUNDARIES
# ---------------------------------------------------------

@app.get("/v1/boundaries/traffic-jurisdictions")
def traffic_jurisdiction_boundaries() -> dict[str, Any]:
    """Versioned administrative geometry only; not a safety score."""

    try:
        return load_jurisdictions()

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=(
                "Traffic jurisdiction geometry validation failed: "
                f"{type(exc).__name__}"
            ),
        )


@app.get("/v1/boundaries/traffic-jurisdictions/metadata")
def traffic_jurisdiction_metadata() -> dict[str, Any]:

    try:
        result = load_jurisdictions()
        return result.get("metadata", {})

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=(
                "Traffic jurisdiction metadata failed: "
                f"{type(exc).__name__}"
            ),
        )


# ---------------------------------------------------------
# IMD WEATHER
# ---------------------------------------------------------

@app.get("/v1/weather/imd")
def imd_weather() -> dict[str, Any]:
    """Live IMD observations/forecasts when credentials are configured."""

    try:
        return load_weather()

    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=(
                "IMD weather adapter failed: "
                f"{type(exc).__name__}"
            ),
        )
