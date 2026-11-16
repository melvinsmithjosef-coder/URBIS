#!/usr/bin/env python3
"""Print a non-destructive structural audit of a ward GeoJSON file."""
import argparse, json
from collections import Counter
from pathlib import Path
p = argparse.ArgumentParser(); p.add_argument("file"); a = p.parse_args()
doc = json.loads(Path(a.file).read_text(encoding="utf-8")); fs = doc.get("features", [])
keys = Counter(k for f in fs for k in (f.get("properties") or {}).keys())
geom = Counter((f.get("geometry") or {}).get("type", "MISSING") for f in fs)
print(json.dumps({"type": doc.get("type"), "feature_count": len(fs), "geometry_types": dict(geom), "property_keys": dict(keys), "metadata": doc.get("metadata", {})}, indent=2, ensure_ascii=False))
