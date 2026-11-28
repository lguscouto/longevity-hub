from fastapi.testclient import TestClient

from longevidade.db.repository import LongevityRepository
from backend.app.config import get_db_path


def test_zepp_series_and_capabilities(client: TestClient):
    repo = LongevityRepository(get_db_path())
    repo.insert_health_data_points([
        {"id": "zepp-a", "provider": "zepp", "data_type": "hrv_rmssd.value", "source": "Zepp",
         "start_time": "2026-08-01T10:00:00-03:00", "value": 40, "unit": "ms"},
        {"id": "zepp-b", "provider": "zepp", "data_type": "hrv_rmssd.value", "source": "Zepp",
         "start_time": "2026-08-01T10:15:00-03:00", "value": 60, "unit": "ms"},
        {"id": "google-a", "provider": "google_health", "data_type": "hrv_rmssd.value", "source": "Google",
         "start_time": "2026-08-01T10:30:00-03:00", "value": 100, "unit": "ms"},
    ])
    response = client.get("/api/zepp/series", params={"data_type": "hrv_rmssd.value", "start": "2026-08-01", "end": "2026-08-01"})
    assert response.status_code == 200
    assert [point["value"] for point in response.json()["points"]] == [40, 60]
    assert response.json()["next_cursor"] is None


def test_zepp_series_rejects_more_than_ninety_days(client: TestClient):
    response = client.get("/api/zepp/series", params={"data_type": "hrv_rmssd.value", "start": "2026-01-01", "end": "2026-04-01"})
    assert response.status_code == 422


def test_zepp_series_caps_response_at_two_thousand_points(client: TestClient):
    response = client.get("/api/zepp/series", params={
        "data_type": "hrv_rmssd.value", "start": "2026-08-01", "end": "2026-08-01", "limit": 2001,
    })
    assert response.status_code == 422


def test_zepp_raw_series_cursor_keeps_equal_timestamps(client: TestClient):
    repo = LongevityRepository(get_db_path())
    repo.insert_health_data_points([
        {"id": "page-a", "provider": "zepp", "data_type": "hrv_rmssd.value", "source": "Zepp",
         "start_time": "2026-08-03T10:00:00-03:00", "value": 40, "unit": "ms"},
        {"id": "page-b", "provider": "zepp", "data_type": "hrv_rmssd.value", "source": "Zepp",
         "start_time": "2026-08-03T10:00:00-03:00", "value": 41, "unit": "ms"},
        {"id": "page-c", "provider": "zepp", "data_type": "hrv_rmssd.value", "source": "Zepp",
         "start_time": "2026-08-03T10:01:00-03:00", "value": 42, "unit": "ms"},
    ])
    params = {"data_type": "hrv_rmssd.value", "start": "2026-08-03", "end": "2026-08-03", "limit": 1}
    first = client.get("/api/zepp/series", params=params).json()
    second = client.get("/api/zepp/series", params={**params, "cursor": first["next_cursor"]}).json()
    third = client.get("/api/zepp/series", params={**params, "cursor": second["next_cursor"]}).json()
    assert [first["points"][0]["value"], second["points"][0]["value"], third["points"][0]["value"]] == [40, 41, 42]
    assert third["next_cursor"] is None


def test_zepp_hourly_series_aggregates_in_sql(client: TestClient):
    repo = LongevityRepository(get_db_path())
    repo.insert_health_data_points([
        {"id": "hour-a", "provider": "zepp", "data_type": "body_battery.total", "source": "Zepp",
         "start_time": "2026-08-04T10:00:00-03:00", "value": 40, "unit": "index"},
        {"id": "hour-b", "provider": "zepp", "data_type": "body_battery.total", "source": "Zepp",
         "start_time": "2026-08-04T10:40:00-03:00", "value": 60, "unit": "index"},
    ])
    response = client.get("/api/zepp/series", params={
        "data_type": "body_battery.total", "start": "2026-08-04", "end": "2026-08-04", "resolution": "hour",
    })
    assert response.status_code == 200
    assert response.json()["points"] == [{
        "timestamp": "2026-08-04T10", "value": 50.0, "unit": "index", "source": "Zepp",
        "min": 40.0, "mean": 50.0, "max": 60.0, "count": 2,
    }]


def test_zepp_aggregated_series_cursor_continues_after_last_bucket(client: TestClient):
    repo = LongevityRepository(get_db_path())
    repo.insert_health_data_points([
        {"id": "bucket-a", "provider": "zepp", "data_type": "stress.value", "source": "Zepp",
         "start_time": "2026-08-04T10:00:00-03:00", "value": 40, "unit": "index"},
        {"id": "bucket-b", "provider": "zepp", "data_type": "stress.value", "source": "Zepp",
         "start_time": "2026-08-04T11:00:00-03:00", "value": 50, "unit": "index"},
    ])
    params = {"data_type": "stress.value", "start": "2026-08-04", "end": "2026-08-04", "resolution": "hour", "limit": 1}
    first = client.get("/api/zepp/series", params=params).json()
    second = client.get("/api/zepp/series", params={**params, "cursor": first["next_cursor"]}).json()
    assert [first["points"][0]["timestamp"], second["points"][0]["timestamp"]] == [
        "2026-08-04T10", "2026-08-04T11",
    ]
    assert second["next_cursor"] is None


def test_zepp_nutrition_exposes_only_explicit_macro_units_and_totals(client: TestClient):
    repo = LongevityRepository(get_db_path())
    repo.upsert_zepp_events([
        {"id": "meal-1", "event_type": "nutrition", "start_time": "2026-08-05T12:00:00-03:00",
         "normalized_json": '{"schema_version":1,"item":{"name":"Refeição A","calories_kcal":500,"protein_g":30,"carbohydrates_g":60,"fat_g":12}}'},
        {"id": "meal-2", "event_type": "nutrition", "start_time": "2026-08-06T12:00:00-03:00",
         "normalized_json": '{"schema_version":1,"item":{"name":"Refeição B","energy":900}}'},
    ])
    response = client.get("/api/zepp/nutrition", params={"start": "2026-08-05", "end": "2026-08-06"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["totals"] == {
        "items_count": 2, "calories_kcal": 500.0, "protein_g": 30.0,
        "carbohydrates_g": 60.0, "fat_g": 12.0,
    }


def test_zepp_daily_includes_lactate_and_charge_events(client: TestClient):
    repo = LongevityRepository(get_db_path())
    repo.upsert_zepp_events([
        {"id": "lactate-1", "event_type": "lactate_threshold", "start_time": "2026-08-07T08:00:00-03:00",
         "normalized_json": '{"schema_version":1,"item":{"threshold":4.1,"unit":"mmol/L"}}'},
        {"id": "charge-1", "event_type": "charge_insight", "start_time": "2026-08-07T09:00:00-03:00",
         "normalized_json": '{"schema_version":1,"item":{"message":"recovery summary"}}'},
    ])
    response = client.get("/api/zepp/daily", params={"date": "2026-08-07"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["lactate_threshold"][0]["item"]["threshold"] == 4.1
    assert payload["charge_insights"][0]["item"]["message"] == "recovery summary"


def test_zepp_daily_exposes_metric_method_device_and_snapshot_provenance(client: TestClient):
    repo = LongevityRepository(get_db_path())
    repo.save_daily_metric_quality([{
        "date_ref": "2026-08-08", "metric_key": "hrv_ms", "source": "Zepp",
        "observed_at": "2026-08-09T00:00:00+00:00", "sample_count": 8,
        "coverage_pct": None, "quality_status": "not_verifiable", "method": "RMSSD_mean",
        "device_id": "watch-1", "original_reference": "sha256:" + "a" * 64,
        "parser_version": "zepp-daily-v1",
    }])
    response = client.get("/api/zepp/daily", params={"date": "2026-08-08"})
    assert response.status_code == 200
    quality = response.json()["quality"][0]
    assert quality["method"] == "RMSSD_mean"
    assert quality["device_id"] == "watch-1"
    assert quality["original_reference"] == "sha256:" + "a" * 64
    assert quality["parser_version"] == "zepp-daily-v1"


def test_zepp_sync_state_preserves_last_success_after_failed_attempt(client: TestClient):
    repo = LongevityRepository(get_db_path())
    repo.upsert_zepp_sync_state({
        "stream": "hrv", "window_start": "2026-08-01", "window_end": "2026-08-07",
        "status": "available", "fetched_at": "2026-08-08T00:00:00+00:00",
        "last_success_at": "2026-08-08T00:00:00+00:00", "received_count": 4, "accepted_count": 4,
    })
    repo.upsert_zepp_sync_state({
        "stream": "hrv", "status": "error", "fetched_at": "2026-08-09T00:00:00+00:00",
        "last_success_at": None, "received_count": 0, "accepted_count": 0, "error_code": "auth_error",
    })
    state = client.get("/api/zepp/capabilities").json()["streams"]
    hrv = next(item for item in state if item["stream"] == "hrv")
    assert hrv["status"] == "error"
    assert hrv["last_success_at"] == "2026-08-08T00:00:00+00:00"
    assert hrv["window_start"] == "2026-08-01"
    assert hrv["error_code"] == "auth_error"


def test_zepp_daily_unpacks_hourly_steps_and_advanced_sleep(client: TestClient):
    repo = LongevityRepository(get_db_path())
    hourly = [0] * 24
    hourly[9] = 1500
    repo.upsert_daily_metric({
        "date_ref": "2026-11-20",
        "steps": 1500,
        "sleep_minutes": 420,
        "sleep_time_in_bed_min": 470,
        "sleep_latency_min": 12,
        "sleep_efficiency_pct": 89.4,
        "nap_minutes": 25,
        "nap_count": 1,
        "daily_distance_m": 1200.5,
        "vo2_max": 46.0,
        "vo2_max_modality": "run",
        "vo2_max_run": 46.0,
        "vo2_max_walking": 41.0,
        "hourly_steps_json": '{"hourly":' + str(hourly) + ',"total_steps":1500,"active_minutes":20,"sedentary_minutes":1420}',
        "source": "Zepp",
    })

    response = client.get("/api/zepp/daily", params={"date": "2026-11-20"})
    assert response.status_code == 200
    metrics = response.json()["metrics"]
    assert metrics["sleep_efficiency_pct"] == 89.4
    assert metrics["nap_minutes"] == 25
    assert metrics["vo2_max_modality"] == "run"
    assert metrics["hourly_steps"]["hourly"][9] == 1500
    assert metrics["hourly_steps"]["active_minutes"] == 20
    assert "hourly_steps_json" not in metrics
