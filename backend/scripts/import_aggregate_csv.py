"""Import source-attributed area-level observations; never accepts person-level rows.

CSV columns: area_code,layer,category_code,period_start,period_end,numerator,
denominator,rate. Rows are aggregate observations for a documented boundary
vintage. Counts below five are suppressed at import and are never returned.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, math, os, sys
from pathlib import Path
from datetime import date

ALLOWED_COLUMNS = {"area_code", "layer", "category_code", "period_start", "period_end", "numerator", "denominator", "rate"}
ALLOWED_LAYERS = {"general_crime", "womens_safety", "road_safety", "infrastructure"}
MIN_PUBLIC_COUNT = 5


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv_file")
    p.add_argument("--boundary-set-id", required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--publisher", required=True)
    p.add_argument("--source-url", required=True)
    p.add_argument("--licence", required=True)
    p.add_argument("--geography-resolution", default="ward")
    p.add_argument("--collection-period", required=True)
    p.add_argument("--publication-date", required=True)
    p.add_argument("--version", required=True)
    p.add_argument("--reliability-notes", required=True)
    p.add_argument("--limitations", required=True)
    a = p.parse_args()
    path = Path(a.csv_file); raw = path.read_bytes(); digest = hashlib.sha256(raw).hexdigest()
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        header = reader.fieldnames or []
        columns = set(header)
        if len(header) != len(ALLOWED_COLUMNS) or columns != ALLOWED_COLUMNS:
            raise SystemExit(f"CSV header must contain exactly: {', '.join(sorted(ALLOWED_COLUMNS))}. Person-level or extra fields are rejected.")
        rows = list(reader)
    if not rows: raise SystemExit("CSV has no aggregate observations")
    clean = []
    for line, row in enumerate(rows, start=2):
        code = row["area_code"].strip(); layer = row["layer"].strip(); category = row["category_code"].strip()
        if not code or not category or layer not in ALLOWED_LAYERS: raise SystemExit(f"Invalid area_code/category_code/layer at CSV line {line}")
        start = date.fromisoformat(row["period_start"]); end = date.fromisoformat(row["period_end"])
        if end < start: raise SystemExit(f"period_end precedes period_start at CSV line {line}")
        num = int(row["numerator"]) if row["numerator"].strip() else None
        den = float(row["denominator"]) if row["denominator"].strip() else None
        rate = float(row["rate"]) if row["rate"].strip() else None
        if (num is not None and num < 0) or (den is not None and (not math.isfinite(den) or den <= 0)) or (rate is not None and (not math.isfinite(rate) or rate < 0)):
            raise SystemExit(f"Negative, non-finite or invalid aggregate value at CSV line {line}")
        suppressed = num is not None and num < MIN_PUBLIC_COUNT
        clean.append((code, layer, category, start, end, None if suppressed else num, den, rate, suppressed))
    dsn = os.getenv("ATLAS_DATABASE_URL")
    if not dsn: raise SystemExit("Set ATLAS_DATABASE_URL to a PostGIS connection string")
    try:
        import psycopg
    except ImportError as exc:
        raise SystemExit("Install backend requirements to enable PostGIS imports") from exc
    with psycopg.connect(dsn) as conn, conn.cursor() as cur:
        cur.execute("SELECT id FROM data_sources WHERE checksum_sha256=%s AND version_label=%s", (digest, a.version))
        if cur.fetchone(): raise SystemExit("This exact dataset version has already been imported; immutable duplicate rejected")
        cur.execute("SELECT id FROM boundary_sets WHERE id=%s", (a.boundary_set_id,))
        if not cur.fetchone(): raise SystemExit("Unknown boundary_set_id; import and validate boundaries first")
        cur.execute("""INSERT INTO data_sources(name,publisher,source_url,licence,geography_resolution,collection_period,publication_date,checksum_sha256,version_label,reliability_notes,limitations)
          VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
          (a.name,a.publisher,a.source_url,a.licence,a.geography_resolution,a.collection_period,a.publication_date,digest,a.version,a.reliability_notes,a.limitations))
        source_id = cur.fetchone()[0]
        cur.execute("SELECT area_code FROM administrative_areas WHERE boundary_set_id=%s", (a.boundary_set_id,))
        valid_codes = {r[0] for r in cur.fetchall()}
        unknown = sorted({r[0] for r in clean} - valid_codes)
        if unknown: raise SystemExit(f"CSV contains area codes absent from this boundary vintage: {', '.join(unknown[:10])}")
        cur.execute("INSERT INTO ingestion_runs(source_id,boundary_set_id,status,feature_count,checksum_sha256,validation_report) VALUES (%s,%s,'STARTED',%s,%s,%s)", (source_id,a.boundary_set_id,len(clean),digest,json.dumps({"type":"aggregate_csv","suppression_threshold":MIN_PUBLIC_COUNT})))
        for code,layer,category,start,end,num,den,rate,suppressed in clean:
            cur.execute("""INSERT INTO area_indicators(boundary_set_id,area_code,layer,category_code,period_start,period_end,numerator,denominator,rate,score,classification,confidence,source_id,method_version,limitations,suppressed)
              VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,NULL,'GREY','LOW',%s,'unscored-v1',%s,%s)""",
              (a.boundary_set_id,code,layer,category,start,end,num,den,rate,source_id,a.limitations,suppressed))
        cur.execute("INSERT INTO dataset_imports(source_id,boundary_set_id,checksum_sha256,row_count,suppressed_row_count,status,validation_report) VALUES (%s,%s,%s,%s,%s,'SUCCEEDED',%s)",
          (source_id,a.boundary_set_id,digest,len(clean),sum(1 for r in clean if r[-1]),json.dumps({"score_published":False,"classification":"GREY","threshold":MIN_PUBLIC_COUNT})))
        cur.execute("UPDATE ingestion_runs SET status='SUCCEEDED',completed_at=now(),validation_report=%s WHERE source_id=%s AND checksum_sha256=%s", (json.dumps({"rows_imported":len(clean),"suppressed_rows":sum(1 for r in clean if r[-1]),"scores_created":0}),source_id,digest))
        conn.commit()
    print(json.dumps({"status":"SUCCEEDED","source_id":str(source_id),"rows_imported":len(clean),"suppressed_rows":sum(1 for r in clean if r[-1]),"scores_created":0,"sha256":digest},indent=2))

if __name__ == "__main__":
    try: main()
    except Exception as exc: print(f"IMPORT_FAILED: {exc}", file=sys.stderr); raise
