"""Station-level aggregate crash observations. No station geometry or ward joins."""
from __future__ import annotations
import csv
from pathlib import Path

DATA_PATH = Path(__file__).resolve().parents[2] / "data" / "btp_traffic_station_observations.csv"
SOURCE = {
    "name": "Bengaluru Road Crashes Data — Station-wise Total and Fatal Road Crashes 2025",
    "publisher": "Bengaluru Traffic Police, catalogued by OpenCity",
    "url": "https://data.opencity.in/dataset/94e986d6-7836-4a8e-aa3f-273bee4ea795/resource/cf9acd17-f593-45b6-9b98-d3eab9d81143/download/btp_2025_station_wise.csv",
    "period": "2025",
    "geography_resolution": "TRAFFIC_POLICE_STATION_LABEL_ONLY",
}

def load_station_observations(year: int | None = None) -> dict:
    if not DATA_PATH.exists():
        return {
            "available": False, "year": year, "observations": [], "station_count": 0,
            "source": SOURCE,
            "message": "The public catalogue lists this station-wise dataset, but its CSV could not be retrieved for schema validation. No station observations have been loaded.",
            "limitations": [
                "Station labels are not verified jurisdiction polygons.",
                "No station observation is assigned to an administrative ward or neighbourhood.",
                "The catalogue describes total and fatal crashes; fatalities are not provided.",
                "No safety score or RED/YELLOW/GREEN classification is calculated.",
            ],
        }
    rows = []
    with DATA_PATH.open(newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            row_year = int(row["year"])
            if year is not None and row_year != year:
                continue
            rows.append({
                "station": row["station"],
                "year": row_year,
                "total_crashes": int(row["total_crashes"]),
                "fatal_crashes": int(row["fatal_crashes"]),
            })
    rows.sort(key=lambda x: (x["year"], x["station"].casefold()))
    years = sorted({r["year"] for r in rows})
    return {
        "available": bool(rows), "year": year, "observations": rows,
        "station_count": len({r["station"] for r in rows}),
        "source": SOURCE,
        "message": "Reported station-label counts only; these are not neighbourhood risk rates or mapped jurisdiction estimates.",
        "limitations": [
            "Station labels are not verified jurisdiction polygons.",
            "No station observation is assigned to an administrative ward or neighbourhood.",
            "The source does not provide fatalities in this dataset.",
            "No safety score or RED/YELLOW/GREEN classification is calculated.",
        ],
        "years": years,
    }
