def test_get_daily_quality_summary(client):
    response = client.get("/api/quality/daily?date_ref=2026-08-05")
    assert response.status_code == 200
    data = response.json()
    assert data["date_ref"] == "2026-08-05"
    assert "confidence" in data
    assert "coverage_pct" in data
    assert "metrics_available" in data
    assert "metrics_expected" in data
    assert isinstance(data["items"], list)


def test_metrics_endpoints_expose_provenance_and_suppress_zero_sleep_sentinel(client):
    from backend.app.config import get_db_path
    from longevidade.db.repository import LongevityRepository

    post_resp = client.post(
        "/api/metrics",
        json={"date_ref": "2026-11-25", "rhr_bpm": 56.0, "steps": 5200},
    )
    assert post_resp.status_code == 200

    repo = LongevityRepository(get_db_path())
    repo.upsert_daily_metric(
        {
            "date_ref": "2026-11-24",
            "steps": 1720,
            "sleep_minutes": 0,
            "sleep_deep_min": 0,
            "sleep_light_min": 0,
            "sleep_rem_min": 0,
            "sleep_score": 0,
            "source": "Zepp",
        }
    )
    repo.save_daily_metric_quality(
        [
            {
                "date_ref": "2026-11-24",
                "metric_key": "steps",
                "source": "Zepp",
                "sample_count": 1,
                "quality_status": "not_verifiable",
                "warnings": [],
            },
            {
                "date_ref": "2026-11-24",
                "metric_key": "sleep_minutes",
                "source": "Zepp",
                "sample_count": 1,
                "quality_status": "low",
                "warnings": ["Métrica sleep_minutes abaixo do mínimo plausível (0.0 < 60.0)"],
            },
        ]
    )

    metrics_resp = client.get("/api/metrics?days=10")
    assert metrics_resp.status_code == 200
    rows = {row["date_ref"]: row for row in metrics_resp.json()}

    manual_day = rows["2026-11-25"]
    assert manual_day["metric_provenance"]["rhr_bpm"]["source"] == "Manual"
    if manual_day["metric_provenance"]["rhr_bpm"].get("method") is not None:
        assert manual_day["metric_provenance"]["rhr_bpm"]["method"] == "manual_entry"

    partial_day = rows["2026-11-24"]
    assert partial_day["steps"] == 1720
    assert partial_day["sleep_minutes"] is None
    assert partial_day.get("sleep_score") is None
    assert "sleep_minutes" not in partial_day["metric_provenance"]
    assert partial_day["metric_provenance"]["steps"]["source"] == "Zepp"

    quality_resp = client.get("/api/quality/daily?date_ref=2026-11-24")
    assert quality_resp.status_code == 200
    qdata = quality_resp.json()
    assert all(item["metric_key"] != "sleep_minutes" for item in qdata["items"])
    assert not any("sleep_minutes" in w for w in qdata["warnings"])
