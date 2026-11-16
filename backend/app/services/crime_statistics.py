"""Published Bengaluru citywide crime statistics; no inferred spatial allocation."""
from __future__ import annotations
import csv
from pathlib import Path

DATA_PATH = Path(__file__).resolve().parents[2] / "data" / "ncrb_bengaluru_citywide_crime_2022_2024.csv"
SOURCE = {
    "source_id": "NCRB_METRO_CRIME_2022_2024",
    "title": "IPC/BNS Crimes in Metropolitan Cities — Table 1B.1",
    "publisher": "National Crime Records Bureau, Ministry of Home Affairs, Government of India",
    "source_url": "https://www.ncrb.mha.gov.in/uploads/files/TABLE1B16.pdf",
    "period": "2022-2024",
    "geography_resolution": "BENGALURU_CITYWIDE",
    "source_vintage": "2024 publication",
}

def load_citywide_crime_statistics() -> dict:
    if not DATA_PATH.exists():
        return {"available": False, "years": [], "source": SOURCE,
                "message": "The published NCRB extract is not installed."}
    years = []
    with DATA_PATH.open(newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            years.append({
                "year": int(row["year"]),
                "reported_crimes": int(row["reported_crimes"]),
                "ipc_crimes": int(row["ipc_crimes"]) if row["ipc_crimes"] else None,
                "bns_crimes": int(row["bns_crimes"]) if row["bns_crimes"] else None,
                "crime_rate_per_lakh": float(row["crime_rate_per_lakh"]) if row["crime_rate_per_lakh"] else None,
                "chargesheeting_rate_percent": float(row["chargesheeting_rate_percent"]) if row["chargesheeting_rate_percent"] else None,
                "population_lakhs_census_2011": float(row["population_lakhs_census_2011"]) if row["population_lakhs_census_2011"] else None,
            })
    years.sort(key=lambda x: x["year"])
    return {
        "available": bool(years), "geography": "BENGALURU_CITYWIDE",
        "geography_resolution": "CITYWIDE_NOT_WARD_LEVEL",
        "years": years, "source": SOURCE,
        "message": "Published NCRB metropolitan-city totals. The 2024 total combines IPC and BNS cases; 2022–2023 are reported in the table's earlier annual columns.",
        "limitations": [
            "Citywide totals cannot be assigned to wards, neighbourhoods, streets or map polygons.",
            "Registered/reported crime counts are not a direct measure of an individual's risk or the safety of a location.",
            "The table cautions against comparing cities purely by crime figures.",
            "The 2024 total combines 20,300 IPC and 14,415 BNS cases; do not interpret this legal-code transition as a like-for-like trend.",
            "The crime rate uses 2011 Census population; it is not a current-population rate.",
            "No individual case, victim, accused person, address or FIR-level data is included.",
        ],
    }
