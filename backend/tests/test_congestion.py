import csv
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.services import congestion

client = TestClient(app)

def test_congestion_endpoint_is_explicitly_unavailable_without_verified_data(monkeypatch, tmp_path):
    monkeypatch.setattr(congestion, "DATA_PATH", tmp_path / "missing.csv")
    result = client.get("/v1/traffic/congestion/hourly").json()
    assert result["available"] is False
    assert result["observations"] == []
    assert result["geography"] == "CITYWIDE"
    assert result["freshness"]["status"] == "NO_VERIFIED_OBSERVATIONS"
    assert "not real-time" in result["limitations"][0]

def test_congestion_loader_accepts_only_citywide_aggregate(monkeypatch, tmp_path):
    path = tmp_path / "congestion.csv"
    path.write_text(
        "period_start_utc,period_end_utc,observed_at_utc,congestion_length_km,geography_scope,source_id\n"
        "2026-01-01T10:00:00Z,2026-01-01T11:00:00Z,2026-01-01T11:05:00Z,12.4,CITYWIDE,BTP_PORTAL\n",
        encoding="utf-8"
    )
    monkeypatch.setattr(congestion, "DATA_PATH", path)
    result = congestion.load_congestion_observations()
    assert result["available"] is True
    assert result["observation_count"] == 1
    assert result["observations"][0]["congestion_length_km"] == 12.4
    assert result["observations"][0]["geography_scope"] == "CITYWIDE"

def test_congestion_rejects_non_citywide_scope(monkeypatch, tmp_path):
    path = tmp_path / "congestion.csv"
    path.write_text(
        "period_start_utc,period_end_utc,observed_at_utc,congestion_length_km,geography_scope,source_id\n"
        "2026-01-01T10:00:00Z,2026-01-01T11:00:00Z,2026-01-01T11:05:00Z,12.4,WARD,BTP_PORTAL\n",
        encoding="utf-8"
    )
    monkeypatch.setattr(congestion, "DATA_PATH", path)
    with pytest.raises(ValueError, match="CITYWIDE"):
        congestion.load_congestion_observations()

def test_congestion_rejects_naive_timestamp(monkeypatch, tmp_path):
    path = tmp_path / "congestion.csv"
    path.write_text(
        "period_start_utc,period_end_utc,observed_at_utc,congestion_length_km,geography_scope,source_id\n"
        "2026-01-01T10:00:00,2026-01-01T11:00:00Z,2026-01-01T11:05:00Z,12.4,CITYWIDE,BTP_PORTAL\n",
        encoding="utf-8"
    )
    monkeypatch.setattr(congestion, "DATA_PATH", path)
    with pytest.raises(ValueError, match="UTC offset"):
        congestion.load_congestion_observations()

def test_congestion_coverage_endpoint_reports_no_spatial_resolution(monkeypatch, tmp_path):
    monkeypatch.setattr(congestion, "DATA_PATH", tmp_path / "missing.csv")
    result = client.get("/v1/traffic/congestion/coverage").json()
    assert result["available"] is False
    assert result["geography"] == "CITYWIDE"
    assert result["unit"] == "km"
