"""Validate and install a source-backed citywide hourly congestion CSV."""
from __future__ import annotations
import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.services.congestion import REQUIRED, DATA_PATH, _parse_utc


def validate(path: Path) -> list[dict]:
    rows, seen = [], set()
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if not REQUIRED.issubset(set(reader.fieldnames or [])):
            raise ValueError(f"CSV must contain: {', '.join(sorted(REQUIRED))}")
        for line, row in enumerate(reader, start=2):
            if row["geography_scope"] != "CITYWIDE":
                raise ValueError(f"line {line}: only CITYWIDE rows are accepted")
            start, end, observed = (_parse_utc(row[k]) for k in ("period_start_utc", "period_end_utc", "observed_at_utc"))
            if end <= start:
                raise ValueError(f"line {line}: end must be after start")
            value = float(row["congestion_length_km"])
            if value < 0:
                raise ValueError(f"line {line}: congestion length cannot be negative")
            if not row["source_id"].strip():
                raise ValueError(f"line {line}: source_id is required")
            key = (start.isoformat(), end.isoformat())
            if key in seen:
                raise ValueError(f"line {line}: duplicate period")
            seen.add(key)
            rows.append({**row, "congestion_length_km": str(value)})
    if not rows:
        raise ValueError("CSV contains no observations")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_path", type=Path)
    args = parser.parse_args()
    rows = validate(args.csv_path)
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    with DATA_PATH.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=sorted(REQUIRED))
        writer.writeheader(); writer.writerows(rows)
    print(f"Validated and installed {len(rows)} citywide observations at {DATA_PATH}")

if __name__ == "__main__":
    main()
