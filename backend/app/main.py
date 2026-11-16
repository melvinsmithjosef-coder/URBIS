from datetime import date
from enum import Enum
from typing import Any
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from app.services import database
from app.services.geojson_store import area_code, filter_collection, load_collection
from app.services.traffic_stations import load_station_observations
from app.services.data_catalogue import load_catalogue, quality_summary
from app.services.traffic_jurisdictions import load_jurisdictions
from app.services.imd_weather import load_weather
from app.services.crime_statistics import load_citywide_crime_statistics

app = FastAPI(
    title="URBIS API",
    version="1.0.0",
    description="Evidence-led public safety indicators. Unsupported geography is returned as unknown, never guessed.",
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
    limitations: list[str] = Field(default_factory=lambda: ["No verified area-level indicator dataset is currently loaded."])

LAYERS = ["general_crime", "womens_safety", "road_safety", "infrastructure"]

@app.get("/health")
def health() -> dict[str, Any]:
    db = database.db_status()
    return {"status": "ok" if not db["configured"] or db["connected"] else "degraded",
            "service": "urbis-api", "stage": "aggregate-data-engine", "database": db}

@app.get("/v1/layers")
def layers() -> dict[str, Any]:
    available = {name: False for name in LAYERS}
    if database.database_url():
        try:
            with database.connection() as conn, conn.cursor() as cur:
                cur.execute("SELECT DISTINCT layer FROM area_indicators")
                for row in cur.fetchall(): available[row["layer"]] = True
        except Exception as exc:
            raise HTTPException(status_code=503, detail=f"Configured database unavailable: {type(exc).__name__}")
    return {"layers": [{"id": n, "available": available[n],
        "classification": "GREY", "reason": "Aggregate observations exist; no calibrated classification methodology is active" if available[n] else "No verified area-level indicator data loaded"} for n in LAYERS]}

@app.get("/v1/data-sources")
def data_sources() -> dict[str, Any]:
    if not database.database_url():
        return {"available": False, "sources": [], "message": "Configure PostGIS to view registered source provenance."}
    try:
        return {"available": True, "sources": database.list_sources()}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Configured database unavailable: {type(exc).__name__}")

@app.get("/v1/boundaries/metadata")
def boundary_metadata() -> dict[str, Any]:
    if database.database_url():
        try:
            data = database.postgis_wards()
            return {"available": bool(data and data["features"]), "status": "BOUNDARIES_LOADED_NO_SAFETY_DATA" if data and data["features"] else "BOUNDARIES_NOT_INSTALLED", "feature_count": len(data["features"]) if data else 0, "safety_data_available": False, "metadata": data["metadata"] if data else {}}
        except Exception as exc:
            raise HTTPException(status_code=503, detail=f"Configured database unavailable: {type(exc).__name__}")
    collection = load_collection()
    if collection is None:
        return {"available": False, "status": "BOUNDARIES_NOT_INSTALLED", "feature_count": 0, "safety_data_available": False}
    return {"available": True, "status": "BOUNDARIES_LOADED_NO_SAFETY_DATA", "feature_count": len(collection["features"]), "metadata": collection.get("metadata", {}), "safety_data_available": False}

@app.get("/v1/boundaries/wards")
def ward_boundaries():
    if database.database_url():
        try:
            data = database.postgis_wards()
            return data or {"type": "FeatureCollection", "features": [], "metadata": {"status": "BOUNDARIES_NOT_INSTALLED", "classification": "GREY"}}
        except Exception as exc:
            raise HTTPException(status_code=503, detail=f"Configured database unavailable: {type(exc).__name__}")
    return filter_collection()

@app.get("/v1/boundaries/wards/{ward_code}")
def ward_boundary(ward_code: str):
    result = filter_collection(code=ward_code)
    if not result["features"]:
        if database.database_url():
            try:
                data = database.postgis_wards()
                if data:
                    result = {**data, "features": [f for f in data["features"] if f["properties"].get("ward_code") == ward_code]}
            except Exception as exc:
                raise HTTPException(status_code=503, detail=f"Configured database unavailable: {type(exc).__name__}")
        if not result["features"]:
            raise HTTPException(status_code=404, detail="Ward boundary not found in the installed boundary version")
    return result

@app.get("/v1/layers/{layer}/areas")
def layer_areas(layer: str):
    allowed = set(LAYERS) | {"all"}
    if layer not in allowed:
        raise HTTPException(status_code=400, detail="Unknown layer")
    if database.database_url():
        try:
            result = database.postgis_wards() or {"type": "FeatureCollection", "features": [], "metadata": {"status": "BOUNDARIES_NOT_INSTALLED", "classification": "GREY"}}
            if layer != "all":
                with database.connection() as conn, conn.cursor() as cur:
                    cur.execute("SELECT DISTINCT area_code FROM area_indicators WHERE layer=%s", (layer,))
                    known = {r["area_code"] for r in cur.fetchall()}
                # Observations are discoverable, but classification remains GREY until calibrated.
                for feature in result["features"]:
                    if feature["properties"].get("ward_code") in known:
                        feature["properties"]["data_observation_available"] = True
            result["metadata"]["layer"] = layer
            return result
        except Exception as exc:
            raise HTTPException(status_code=503, detail=f"Configured database unavailable: {type(exc).__name__}")
    return filter_collection(layer=layer)

@app.get("/v1/areas/{area_id}/indicators")
def area_indicators(area_id: str, layer: str | None = Query(default=None)):
    if layer is not None and layer not in LAYERS:
        raise HTTPException(status_code=400, detail="Unknown layer")
    if not database.database_url():
        return {"area_id": area_id, "available": False, "indicators": [], "message": "No PostGIS database is configured; no area-level indicators are available."}
    try:
        rows = database.area_indicators(area_id, layer)
        return {"area_id": area_id, "available": bool(rows), "indicators": rows,
                "message": "Observed aggregate data only; no calibrated safety score is currently published." if rows else "No aggregate observations for this area and filter."}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Configured database unavailable: {type(exc).__name__}")

@app.get("/v1/areas/{area_id}/profile")
def area_profile(area_id: str) -> dict[str, Any]:
    boundaries = ward_boundary(area_id)
    feature = boundaries["features"][0]
    props = feature.get("properties", {})
    try:
        indicators = area_indicators(area_id)["indicators"]
    except HTTPException:
        raise
    return {
        "area_id": area_id,
        "area_name": next((props.get(k) for k in ("ward_name", "Ward_Name", "WARD_NAME", "name", "Name") if props.get(k)), None),
        "administrative_boundary_version": boundaries.get("metadata", {}).get("boundary_version", "unknown"),
        "classification": "GREY",
        "last_updated": None,
        "indicators": indicators,
        "notice": "GREY means insufficient evidence, not safe or unsafe. Observations are not equivalent to a validated safety score."
    }


@app.get("/v1/analytics/citywide/road-safety")
def citywide_road_safety() -> dict[str, Any]:
    """BTP annual citywide totals; deliberately not exposed as ward polygons."""
    if not database.database_url():
        return database.citywide_road_safety_from_csv()
    try:
        return database.citywide_road_safety()
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Configured database unavailable: {type(exc).__name__}")




@app.get("/v1/analytics/citywide/crime")
def citywide_crime_statistics() -> dict[str, Any]:
    """Published NCRB Bengaluru city totals; never allocated to wards or map polygons."""
    return load_citywide_crime_statistics()


@app.get("/v1/analytics/coverage")
def analytics_coverage() -> dict[str, Any]:
    if not database.database_url():
        series = database.citywide_road_safety_from_csv()
        years = series.get("years", [])
        observations = sum(len(item.get("metrics", {})) for item in years)
        return {"available": bool(years), "citywide_observations": observations,
                "citywide_sources": 1 if years else 0,
                "citywide_year_range": [years[0]["year"], years[-1]["year"]] if years else None,
                "area_observations": 0, "administrative_areas": 0,
                "ward_safety_classifications_published": False,
                "message": "Citywide dataset is available from the packaged source extract; PostGIS is not configured."}
    try:
        return {"available": True, **database.analytics_coverage()}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Configured database unavailable: {type(exc).__name__}")


@app.get("/v1/analytics/traffic-stations")
def traffic_station_analytics(year: int | None = Query(default=None, ge=2000, le=2100)) -> dict[str, Any]:
    """Station-label aggregate observations; intentionally no map geometry or ward joins."""
    return load_station_observations(year)

@app.get("/v1/analytics/traffic-stations/coverage")
def traffic_station_coverage() -> dict[str, Any]:
    result = load_station_observations()
    return {k: result[k] for k in ("available", "station_count", "years", "source", "message", "limitations") if k in result}


@app.get("/v1/data-catalogue")
def data_catalogue() -> dict[str, Any]:
    try:
        return load_catalogue()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Data catalogue validation failed: {type(exc).__name__}")


@app.get("/v1/quality/summary")
def data_quality_summary() -> dict[str, Any]:
    try:
        return quality_summary()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Data quality summary failed: {type(exc).__name__}")

@app.get("/v1/traffic/congestion/hourly")
def hourly_congestion() -> dict[str, Any]:
    """Verified citywide hourly congestion observations; never a spatial overlay."""
    from app.services.congestion import load_congestion_observations
    try:
        return load_congestion_observations()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Congestion dataset validation failed: {type(exc).__name__}")

@app.get("/v1/traffic/congestion/coverage")
def congestion_coverage() -> dict[str, Any]:
    from app.services.congestion import load_congestion_observations
    try:
        result = load_congestion_observations()
        return {key: result[key] for key in ("available", "observation_count", "source", "unit", "geography", "freshness", "message", "limitations")}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Congestion coverage validation failed: {type(exc).__name__}")


@app.get("/v1/boundaries/traffic-jurisdictions")
def traffic_jurisdiction_boundaries() -> dict[str, Any]:
    """Versioned administrative geometry only; never a safety classification."""
    try:
        return load_jurisdictions()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Traffic jurisdiction geometry validation failed: {type(exc).__name__}")


@app.get("/v1/boundaries/traffic-jurisdictions/metadata")
def traffic_jurisdiction_metadata() -> dict[str, Any]:
    try:
        result = load_jurisdictions()
        return result.get("metadata", {})
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Traffic jurisdiction metadata validation failed: {type(exc).__name__}")


@app.get("/v1/weather/imd")
def imd_weather() -> dict[str, Any]:
    """Live IMD observations/forecasts when API credentials are configured."""
    try:
        return load_weather()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"IMD weather adapter failed: {type(exc).__name__}")



