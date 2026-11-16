import csv
from argparse import Namespace
from pathlib import Path
import pytest
from app.services import traffic_stations
from scripts.import_traffic_station_csv import run


def test_station_api_reports_unavailable_without_fabricating_data(tmp_path, monkeypatch):
    monkeypatch.setattr(traffic_stations, "DATA_PATH", tmp_path / "missing.csv")
    result = traffic_stations.load_station_observations(2025)
    assert result["available"] is False
    assert result["observations"] == []
    assert result["station_count"] == 0
    assert "could not be retrieved" in result["message"]


def test_importer_retains_only_aggregate_fields(tmp_path):
    source = tmp_path / "source.csv"
    source.write_text("Police Station,Total Crashes,Fatal Crashes,Officer Name,Phone\nAlpha PS,12,3,Person,9999999999\n", encoding="utf-8")
    target = tmp_path / "out.csv"
    args = Namespace(input=str(source), output=str(target), year=2025, station_column="Police Station", total_column="Total Crashes", fatal_column="Fatal Crashes")
    assert run(args) == 0
    with target.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert rows == [{"station":"Alpha PS", "year":"2025", "total_crashes":"12", "fatal_crashes":"3"}]
    assert "Officer Name" not in target.read_text()


def test_importer_rejects_duplicate_station_labels(tmp_path):
    source = tmp_path / "source.csv"
    source.write_text("station,total,fatal\nAlpha PS,12,3\n alpha   ps ,9,2\n", encoding="utf-8")
    args = Namespace(input=str(source), output=str(tmp_path / "out.csv"), year=2025, station_column="station", total_column="total", fatal_column="fatal")
    with pytest.raises(SystemExit, match="Duplicate normalized"):
        run(args)


def test_importer_rejects_invalid_counts(tmp_path):
    source = tmp_path / "source.csv"
    source.write_text("station,total,fatal\nAlpha PS,2,3\n", encoding="utf-8")
    args = Namespace(input=str(source), output=str(tmp_path / "out.csv"), year=2025, station_column="station", total_column="total", fatal_column="fatal")
    with pytest.raises(SystemExit, match="Invalid counts"):
        run(args)


def test_loader_returns_only_station_aggregate_counts(tmp_path, monkeypatch):
    path = tmp_path / "observations.csv"
    path.write_text("station,year,total_crashes,fatal_crashes\nAlpha PS,2025,12,3\nBeta PS,2025,7,1\n", encoding="utf-8")
    monkeypatch.setattr(traffic_stations, "DATA_PATH", path)
    result = traffic_stations.load_station_observations(2025)
    assert result["available"] is True
    assert result["station_count"] == 2
    assert result["observations"][0] == {"station": "Alpha PS", "year": 2025, "total_crashes": 12, "fatal_crashes": 3}
    assert "geometry" not in result
    assert "ward" not in result["observations"][0]
