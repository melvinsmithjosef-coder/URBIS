#!/usr/bin/env python3
"""Import a structurally checked ward GeoJSON into PostGIS as a new version.

Requires psycopg[binary]. Uses PostGIS for geometry validity checks and never
updates/deletes an existing boundary vintage.
"""
import argparse, hashlib, json, os, sys
from pathlib import Path
import psycopg

CODE_KEYS = ("ward_code", "ward_id", "ward_no", "ward_number", "Ward_No", "WARD_NO", "ward", "id")
NAME_KEYS = ("ward_name", "Ward_Name", "WARD_NAME", "name", "Name")
CORP_KEYS = ("corporation", "corporation_name", "Corporation", "ULB")

def first(props, keys):
    return next((str(props[k]).strip() for k in keys if props.get(k) is not None and str(props[k]).strip()), None)

def main():
    p = argparse.ArgumentParser(); p.add_argument("geojson"); p.add_argument("--version", default="GBA_2025_CANDIDATE"); p.add_argument("--effective-from", default=None); p.add_argument("--allow-invalid", action="store_true")
    a = p.parse_args(); raw = Path(a.geojson).read_bytes(); digest = hashlib.sha256(raw).hexdigest(); doc = json.loads(raw)
    if doc.get("type") != "FeatureCollection" or not doc.get("features"): raise SystemExit("Expected non-empty GeoJSON FeatureCollection")
    meta = doc.get("metadata") or {}; features = doc["features"]
    for i, f in enumerate(features):
        props = f.get("properties") or {}
        if not first(props, CODE_KEYS): raise SystemExit(f"Feature {i} has no recognised stable ward code field; inspect properties and map keys explicitly")
        if not isinstance(f.get("geometry"), dict): raise SystemExit(f"Feature {i} has no geometry")
    dsn = os.environ.get("ATLAS_DATABASE_URL")
    if not dsn: raise SystemExit("Set ATLAS_DATABASE_URL to a PostGIS connection string")
    with psycopg.connect(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute("INSERT INTO data_sources(name,publisher,source_url,licence,geography_resolution,retrieved_at,checksum_sha256,version_label,reliability_notes,limitations) VALUES (%s,%s,%s,%s,'ward',now(),%s,%s,%s,%s) RETURNING id",
                (meta.get("dataset_name","Greater Bengaluru wards"), meta.get("publisher","Unverified publisher"), meta.get("source_url",""), meta.get("license_as_catalogued"), digest, a.version, "Structural GeoJSON checks only; official legal boundary reconciliation required.", "Feature count and topology must be checked against the controlling Gazette; candidate catalogue reports 369 while another report states 368."))
            source_id = cur.fetchone()[0]
            geometry_json = [json.dumps(f["geometry"]) for f in features]
            cur.execute("INSERT INTO boundary_sets(name,publisher,version_label,effective_from,source_id,geom) SELECT %s,%s,%s,%s,%s,ST_Multi(ST_CollectionExtract(ST_Collect(ST_SetSRID(ST_GeomFromGeoJSON(g),4326)),3)) FROM unnest(%s::text[]) AS t(g) RETURNING id",
                (meta.get("dataset_name","Greater Bengaluru wards"), meta.get("publisher","Unverified publisher"), a.version, a.effective_from, source_id, geometry_json))
            boundary_id = cur.fetchone()[0]
            # boundary_sets.geom is a required aggregate envelope/collection; actual ward geometry is stored per row below.
            cur.execute("INSERT INTO ingestion_runs(source_id,boundary_set_id,status,feature_count,checksum_sha256,validation_report) VALUES (%s,%s,'STARTED',%s,%s,%s)", (source_id,boundary_id,len(features),digest,json.dumps({"source_feature_count":len(features),"version":a.version})))
            inserted = 0
            for feature in features:
                props = feature.get("properties") or {}; code = first(props,CODE_KEYS); name = first(props,NAME_KEYS); corp = first(props,CORP_KEYS)
                cur.execute("""INSERT INTO administrative_areas(boundary_set_id,area_code,area_name,corporation_name,source_properties,geom)
                    VALUES (%s,%s,%s,%s,%s,ST_Multi(ST_SetSRID(ST_GeomFromGeoJSON(%s),4326)))""",
                    (boundary_id,code,name,corp,json.dumps(props),json.dumps(feature["geometry"])))
                cur.execute("SELECT ST_IsValid(geom) FROM administrative_areas WHERE boundary_set_id=%s AND area_code=%s",(boundary_id,code))
                valid = cur.fetchone()[0]
                if not valid and not a.allow_invalid: raise RuntimeError(f"Invalid geometry for area {code}; transaction rolled back")
                inserted += 1
            cur.execute("UPDATE ingestion_runs SET status='SUCCEEDED',completed_at=now(),validation_report=%s WHERE boundary_set_id=%s",(json.dumps({"inserted":inserted,"invalid_geometries_allowed":a.allow_invalid}),boundary_id))
        conn.commit()
    print(json.dumps({"status":"SUCCEEDED","boundary_set_id":str(boundary_id),"source_id":str(source_id),"feature_count":inserted,"sha256":digest},indent=2))

if __name__ == "__main__":
    try: main()
    except Exception as exc: print(f"IMPORT_FAILED: {exc}",file=sys.stderr); raise
