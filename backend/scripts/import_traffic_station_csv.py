#!/usr/bin/env python3
"""Convert a verified source CSV to the Atlas's aggregate-only station format.

The source schema is intentionally not assumed. Supply exact header names after
manually inspecting the downloaded source file. Only selected aggregate columns
are written; all other source columns are discarded.
"""
import argparse, csv, re
from pathlib import Path


def clean_station(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").strip())


def run(args) -> int:
    src, out = Path(args.input), Path(args.output)
    if not src.is_file():
        raise SystemExit(f"Input CSV not found: {src}")
    seen = set(); converted = []
    with src.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        headers = reader.fieldnames or []
        required = [args.station_column, args.total_column, args.fatal_column]
        missing = [h for h in required if h not in headers]
        if missing:
            raise SystemExit(f"Configured source headers not found: {missing}; actual headers: {headers}")
        for line, row in enumerate(reader, start=2):
            station = clean_station(row.get(args.station_column, ""))
            if not station:
                raise SystemExit(f"Blank station label at CSV line {line}")
            key = station.casefold()
            if key in seen:
                raise SystemExit(f"Duplicate normalized station label at CSV line {line}: {station!r}")
            seen.add(key)
            try:
                total, fatal = int(row[args.total_column]), int(row[args.fatal_column])
            except (TypeError, ValueError):
                raise SystemExit(f"Non-integer crash count at CSV line {line}")
            if total < 0 or fatal < 0 or fatal > total:
                raise SystemExit(f"Invalid counts at CSV line {line}: total={total}, fatal={fatal}")
            converted.append({"station": station, "year": args.year, "total_crashes": total, "fatal_crashes": fatal})
    if not converted:
        raise SystemExit("No observations found; refusing to write an empty dataset")
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["station", "year", "total_crashes", "fatal_crashes"])
        writer.writeheader(); writer.writerows(converted)
    print(f"Imported {len(converted)} aggregate station observations to {out}")
    print("Only station label, year, total crashes and fatal crashes were retained. No coordinates, people, victims or case details were imported.")
    return 0

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input"); p.add_argument("--output", default="backend/data/btp_traffic_station_observations.csv")
    p.add_argument("--year", type=int, required=True)
    p.add_argument("--station-column", required=True); p.add_argument("--total-column", required=True); p.add_argument("--fatal-column", required=True)
    raise SystemExit(run(p.parse_args()))
