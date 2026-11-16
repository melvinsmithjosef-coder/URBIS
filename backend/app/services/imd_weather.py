"""Live IMD weather adapter. No sample values are substituted when access is unavailable."""
from __future__ import annotations
import json
import os
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASE = "https://api.imd.gov.in/api/v1"
PORTAL = "https://api.imd.gov.in/public/index.php"
REFERENCE = "https://api.imd.gov.in/public/api_reference.html"


def _request_json(path: str, token: str, timeout: int = 12):
    headers = {"Accept": "application/json", "User-Agent": "BengaluruSafetyAtlas/1.0"}
    header_name = os.getenv("IMD_AUTH_HEADER", "Authorization").strip()
    scheme = os.getenv("IMD_AUTH_SCHEME", "Bearer").strip()
    headers[header_name] = f"{scheme} {token}".strip() if scheme else token
    req = Request(f"{BASE}/{path.lstrip('/')}", headers=headers)
    with urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _records(payload):
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in ("data", "Data", "records", "result"):
            value = payload.get(key)
            if isinstance(value, list):
                return value
            if isinstance(value, dict):
                return [value]
        return [payload]
    return []


def _matches_bengaluru(record: dict) -> bool:
    text = " ".join(str(record.get(k, "")) for k in (
        "Station", "Station_Name", "STATION", "District", "DISTRICT", "City", "CITY", "name"
    )).casefold()
    return "bengaluru" in text or "bangalore" in text


def _fetch(path: str, token: str):
    try:
        payload = _request_json(path, token)
        return {"ok": True, "records": _records(payload), "error": None}
    except HTTPError as exc:
        status = exc.code
        label = "AUTH_REJECTED" if status in (401, 403) else f"HTTP_{status}"
        return {"ok": False, "records": [], "error": label}
    except (URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError):
        return {"ok": False, "records": [], "error": "UPSTREAM_UNAVAILABLE_OR_INVALID_RESPONSE"}


def load_weather() -> dict:
    """Return official observations/forecasts when configured; never fabricate data."""
    token = os.getenv("IMD_API_TOKEN", "").strip()
    city_id = os.getenv("IMD_CITY_ID", "").strip()
    if not token:
        return {
            "available": False, "status": "AUTH_NOT_CONFIGURED", "provider": "India Meteorological Department",
            "retrieved_at_utc": None, "observations": [], "forecast": [], "rainfall": [], "warnings": [], "nowcast": [],
            "message": "IMD's official API portal and endpoint reference are published, but this app has no IMD API credential configured. No live values are shown.",
            "access": {"portal": PORTAL, "registration": "https://api.imd.gov.in/public/register.php", "reference": REFERENCE,
                       "credential_env": "IMD_API_TOKEN", "city_id_env": "IMD_CITY_ID"},
            "limitations": ["Live API access has not been authenticated from this installation.", "No weather values are cached or invented.", "IMD station and district coverage may not represent every Bengaluru neighbourhood."],
        }

    paths = {
        "observations": "current_wx",
        "rainfall": "districtrainfall",
        "warnings": "districtwarning",
        "nowcast": "districtnowcast",
    }
    if city_id:
        paths["forecast"] = f"cityforecast?id={city_id}"

    results = {key: _fetch(path, token) for key, path in paths.items()}
    # Current-weather is a national feed; retain only records explicitly named Bengaluru/Bangalore.
    observations = [r for r in results.get("observations", {}).get("records", []) if _matches_bengaluru(r)]
    rainfall = [r for r in results.get("rainfall", {}).get("records", []) if _matches_bengaluru(r)]
    warnings = [r for r in results.get("warnings", {}).get("records", []) if _matches_bengaluru(r)]
    nowcast = [r for r in results.get("nowcast", {}).get("records", []) if _matches_bengaluru(r)]
    forecast = results.get("forecast", {}).get("records", [])
    succeeded = [v for v in results.values() if v["ok"]]
    any_data = bool(observations or rainfall or warnings or nowcast or forecast)
    return {
        "available": any_data, "status": "LIVE_DATA_RETURNED" if any_data else ("UPSTREAM_ERROR" if not succeeded else "NO_BENGALURU_MATCHES"),
        "provider": "India Meteorological Department", "retrieved_at_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "observations": observations, "forecast": forecast, "rainfall": rainfall, "warnings": warnings, "nowcast": nowcast,
        "request_status": {key: ("OK" if value["ok"] else value["error"]) for key, value in results.items()},
        "message": "Live responses from the official IMD API; each record retains its source observation/issue time. Missing Bengaluru matches are not interpreted as zero or clear weather.",
        "access": {"portal": PORTAL, "reference": REFERENCE, "city_forecast_enabled": bool(city_id)},
        "limitations": ["National station observations are filtered by station/district name; unmatched aliases may be omitted.",
                        "City forecast is requested only when IMD_CITY_ID is explicitly configured.",
                        "A successful API response does not guarantee a current observation for every locality."],
    }
