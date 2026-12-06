from datetime import date, timedelta
import os
from pathlib import Path

from fastapi.testclient import TestClient
import pytest


def _save_metric(client: TestClient, day: date, **values: object) -> None:
    response = client.post(
        "/api/metrics",
        json={"date_ref": day.isoformat(), **values},
    )
    assert response.status_code == 200


def test_metrics_interval_is_inclusive_ascending_and_keeps_legacy_days(client: TestClient) -> None:
    first = date(2026, 11, 1)
    _save_metric(client, first - timedelta(days=1), steps=111)
    _save_metric(client, first, steps=0, hrv_ms=40)
    _save_metric(client, first + timedelta(days=2), hrv_ms=51)
    _save_metric(client, first + timedelta(days=3), steps=999)

    response = client.get(
        "/api/metrics",
        params={"start_date": first.isoformat(), "end_date": (first + timedelta(days=2)).isoformat()},
    )
    assert response.status_code == 200
    assert [row["date_ref"] for row in response.json()] == [
        first.isoformat(),
        (first + timedelta(days=2)).isoformat(),
    ]
    assert response.json()[0]["steps"] == 0

    legacy = client.get("/api/metrics", params={"days": 2})
    assert legacy.status_code == 200
    assert [row["date_ref"] for row in legacy.json()] == [
        (first + timedelta(days=3)).isoformat(),
        (first + timedelta(days=2)).isoformat(),
    ]


def test_metrics_interval_validates_boundaries_and_empty_result(client: TestClient) -> None:
    start = date(2026, 1, 1)
    end = start + timedelta(days=89)

    accepted = client.get(
        "/api/metrics",
        params={"start_date": start.isoformat(), "end_date": end.isoformat()},
    )
    assert accepted.status_code == 200
    assert accepted.json() == []

    too_long = client.get(
        "/api/metrics",
        params={"start_date": start.isoformat(), "end_date": (end + timedelta(days=1)).isoformat()},
    )
    assert too_long.status_code == 422

    reversed_dates = client.get(
        "/api/metrics",
        params={"start_date": end.isoformat(), "end_date": start.isoformat()},
    )
    assert reversed_dates.status_code == 422

    partial_interval = client.get("/api/metrics", params={"start_date": start.isoformat()})
    assert partial_interval.status_code == 422

    conflicting_parameters = client.get(
        "/api/metrics",
        params={"start_date": start.isoformat(), "end_date": end.isoformat(), "days": 7},
    )
    assert conflicting_parameters.status_code == 422


def test_manual_metric_endpoint_returns_matching_provenance(client: TestClient) -> None:
    day = "2026-11-20"
    saved = client.post("/api/metrics", json={"date_ref": day, "steps": 7000})
    assert saved.status_code == 200

    response = client.get("/api/metrics", params={"start_date": day, "end_date": day})
    assert response.status_code == 200
    provenance = response.json()[0]["metric_provenance"]["steps"]
    assert provenance["source"] == "Manual"
    assert provenance["method"] == "manual_entry"
    assert provenance["quality_status"] == "high"


def test_pressure_only_preserves_weight_and_provenance(client: TestClient) -> None:
    day = date(2026, 11, 20)
    params = {"start_date": day.isoformat(), "end_date": day.isoformat()}
    _save_metric(client, day, weight_kg=81.3, source="Zepp")
    before = client.get("/api/metrics", params=params).json()[0]

    _save_metric(client, day, systolic_bp=118, diastolic_bp=76)

    after = client.get("/api/metrics", params=params).json()[0]
    assert (after["systolic_bp"], after["diastolic_bp"]) == (118, 76)
    assert after["weight_kg"] == before["weight_kg"] == 81.3
    quality = after["metric_provenance"]
    assert quality["weight_kg"]["source"] == "Zepp"
    assert quality["weight_kg"] == before["metric_provenance"]["weight_kg"]
    assert quality["systolic_bp"]["source"] == quality["diastolic_bp"]["source"] == "Manual"


def test_metric_value_rolls_back_when_quality_persistence_fails(
    client: TestClient, monkeypatch: pytest.MonkeyPatch,
):
    from longevidade.db.repository import LongevityRepository

    repo = LongevityRepository(Path(os.environ["LONGEVIDADE_DB_PATH"]))

    def fail_quality_write(_conn, _items):
        raise RuntimeError("quality write failed")

    monkeypatch.setattr(LongevityRepository, "_save_daily_metric_quality", staticmethod(fail_quality_write))
    with pytest.raises(RuntimeError, match="quality write failed"):
        repo.upsert_daily_metric(
            {"date_ref": "2026-11-21", "steps": 7000},
            quality_items=[{
                "date_ref": "2026-11-21", "metric_key": "steps", "source": "Manual",
                "quality_status": "high", "method": "manual_entry",
            }],
        )

    assert repo.get_daily_metric_by_date("2026-11-21") is None
