"""Citywide aggregate congestion observations; no inferred road or ward geometry."""
from __future__ import annotations
import csv
from datetime import datetime, timezone
from pathlib import Path

DATA_PATH = Path(__file__).resolve().parents[2] / "data" / "btp_citywide_congestion_hourly.csv"
SOURCE = {
    "name": "Bengaluru Traffic Police Statistics / congestion dashboard",
    "publisher": "Bengaluru Traffic Police",
    "url": "https://btp.karnataka.gov.in/195/statistics/en",
    "geography_resolution": "CITYWIDE_AGGREGATE_ONLY",
    "evidence_status": "PORTAL_DISCOVERED_CONTENT_UNVERIFIED",
}
REQUIRED = {"period_start_utc", "period_end_utc", "observed_at_utc", "congestion_length_km", "geography_scope", "source_id"}


def _parse_utc(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("timestamps must include a UTC offset or Z")
    return parsed.astimezone(timezone.utc)


def load_congestion_observations() -> dict:
    if not DATA_PATH.exists():
        return {
            "available": False, "observations": [], "observation_count": 0,
            "source": SOURCE, "unit": "km", "geography": "CITYWIDE",
            "message": "The BTP statistics portal advertises congestion length by hour, but its underlying observations and update timestamps could not be independently retrieved and validated. No values are loaded.",
            "freshness": {"status": "NO_VERIFIED_OBSERVATIONS", "latest_observed_at_utc": None, "age_minutes": None},
            "limitations": [
                "No live traffic feed is connected; this is not real-time navigation data.",
                "No road-segment, junction, ward or neighbourhood location is verified.",
                "No congestion value or timestamp has been inferred or fabricated.",
                "Citywide congestion length is not a personal safety or route-risk score.",
            ],
        }
    rows = []
    seen = set()
    with DATA_PATH.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if not REQUIRED.issubset(set(reader.fieldnames or [])):
            raise ValueError("Congestion CSV is missing required columns")
        for row in reader:
            if row["geography_scope"] != "CITYWIDE":
                raise ValueError("Only CITYWIDE aggregate observations are accepted")
            start, end, observed = (_parse_utc(row[k]) for k in ("period_start_utc", "period_end_utc", "observed_at_utc"))
            if end <= start:
                raise ValueError("period_end_utc must be after period_start_utc")
            value = float(row["congestion_length_km"])
            if value < 0:
                raise ValueError("congestion_length_km cannot be negative")
            if not row["source_id"].strip():
                raise ValueError("source_id is required")
            key = (start.isoformat(), end.isoformat())
            if key in seen:
                raise ValueError("duplicate observation period")
            seen.add(key)
            rows.append({
                "period_start_utc": start.isoformat().replace("+00:00", "Z"),
                "period_end_utc": end.isoformat().replace("+00:00", "Z"),
                "observed_at_utc": observed.isoformat().replace("+00:00", "Z"),
                "congestion_length_km": value,
                "geography_scope": "CITYWIDE", "source_id": row["source_id"].strip(),
            })
    rows.sort(key=lambda item: item["period_start_utc"])
    latest = max((_parse_utc(r["observed_at_utc"]) for r in rows), default=None)
    age = max(0, int((datetime.now(timezone.utc) - latest).total_seconds() // 60)) if latest else None
    freshness_status = "NO_VERIFIED_OBSERVATIONS" if not latest else ("FRESHNESS_UNKNOWN" if age is None else "OBSERVATION_AGE_REPORTED")
    return {
        "available": bool(rows), "observations": rows, "observation_count": len(rows),
        "source": SOURCE, "unit": "km", "geography": "CITYWIDE",
        "message": "Verified citywide aggregate observations only; not a live feed and not spatially resolved.",
        "freshness": {"status": freshness_status, "latest_observed_at_utc": latest.isoformat().replace("+00:00", "Z") if latest else None, "age_minutes": age},
        "limitations": ["No road-segment, junction, ward or neighbourhood location is verified.", "Citywide congestion length is not a personal safety or route-risk score."],
    }
