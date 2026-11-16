"""Transparent catalogue of evidence sources and their ingestion state."""
from __future__ import annotations
import csv
from pathlib import Path

CATALOGUE_PATH = Path(__file__).resolve().parents[3] / "data_registry" / "catalogue_stage13.csv"
ALLOWED_EVIDENCE = {"VERIFIED_EXTRACT", "CATALOGUE_LISTED_NOT_RETRIEVED", "PORTAL_DISCOVERED_CONTENT_UNVERIFIED"}
ALLOWED_DATA = {"LOADED", "METADATA_ONLY", "NOT_LOADED", "NOT_INGESTED"}


def load_catalogue() -> dict:
    entries = []
    with CATALOGUE_PATH.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        required = {"source_id", "title", "publisher", "source_url", "period", "geography_resolution", "evidence_status", "data_status", "verified_fields", "limitations"}
        if not required.issubset(set(reader.fieldnames or [])):
            raise ValueError("Stage 9 catalogue is missing required columns")
        for row in reader:
            if row["evidence_status"] not in ALLOWED_EVIDENCE or row["data_status"] not in ALLOWED_DATA:
                raise ValueError(f"Unsupported catalogue status for {row['source_id']}")
            entries.append({
                "source_id": row["source_id"], "title": row["title"], "publisher": row["publisher"],
                "source_url": row["source_url"], "period": row["period"],
                "geography_resolution": row["geography_resolution"],
                "evidence_status": row["evidence_status"], "data_status": row["data_status"],
                "verified_fields": [x.strip() for x in row["verified_fields"].split(";") if x.strip()],
                "limitations": [x.strip() for x in row["limitations"].split(";") if x.strip()],
            })
    entries.sort(key=lambda x: (x["data_status"] != "LOADED", x["source_id"]))
    return {"available": True, "source_count": len(entries), "sources": entries,
            "notice": "Catalogue status describes evidence and ingestion, not the real-world safety of a place.",
            "status_definitions": {
                "VERIFIED_EXTRACT": "The specific packaged extract and its stated fields were checked.",
                "CATALOGUE_LISTED_NOT_RETRIEVED": "A catalogue entry exists, but the underlying file was not inspected.",
                "PORTAL_DISCOVERED_CONTENT_UNVERIFIED": "A portal was identified, but its contents were not independently inspected.",
                "LOADED": "A source-backed extract is included in the application data.",
                "NOT_LOADED": "No observations from this source are included.",
                "NOT_INGESTED": "No data from this portal has been ingested.",
                "METADATA_ONLY": "A source-backed reference directory is included, but no measurement observations are loaded.",
            }}


def quality_summary() -> dict:
    catalogue = load_catalogue()
    sources = catalogue["sources"]
    try:
        from app.services.traffic_jurisdictions import load_jurisdictions
        traffic_geometry_loaded = bool(load_jurisdictions().get("metadata", {}).get("available"))
    except Exception:
        traffic_geometry_loaded = False
    loaded = [s for s in sources if s["data_status"] == "LOADED"]
    metadata_only = [s for s in sources if s["data_status"] == "METADATA_ONLY"]
    pending = [s for s in sources if s["data_status"] not in {"LOADED", "METADATA_ONLY"}]
    return {
        "available": True,
        "source_count": len(sources),
        "loaded_source_count": len(loaded),
        "pending_source_count": len(pending),
        "metadata_only_source_count": len(metadata_only),
        "verified_extract_count": sum(s["evidence_status"] == "VERIFIED_EXTRACT" for s in sources),
        "catalogue_only_count": sum(s["evidence_status"] == "CATALOGUE_LISTED_NOT_RETRIEVED" for s in sources),
        "portal_unverified_count": sum(s["evidence_status"] == "PORTAL_DISCOVERED_CONTENT_UNVERIFIED" for s in sources),
        "spatial_safety_layers_loaded": 0,
        "ward_safety_classifications_published": False,
        "station_jurisdiction_geometry_verified": False,
        "traffic_jurisdiction_boundary_file_loaded": traffic_geometry_loaded,
        "message": ("Two source-backed citywide annual statistical extracts are included: road-safety counts and NCRB crime totals. Neither is allocated to wards; station-wise crash observations and congestion measurements have not been loaded." + (" The 2022 traffic-jurisdiction geometry is also loaded as an administrative reference." if traffic_geometry_loaded else " The 2022 traffic-jurisdiction geometry remains unverified.")),
        "limitations": [
            "Citywide crash observations cannot be used as ward or neighbourhood estimates.",
            "No ward-level crime or women's-safety observations are loaded; NCRB crime counts are citywide only.",
            ("The 2022 traffic-police jurisdiction geometry is loaded as an administrative reference only; its present-day validity is not established." if traffic_geometry_loaded else "The 2022 traffic-police jurisdiction KML is catalogue-listed but its file is not retrieved or geometry-validated; no polygons are served."),
            "No road-segment congestion geometry is verified.",
            "GREY means insufficient evidence, not safe or unsafe.",
        ],
    }
