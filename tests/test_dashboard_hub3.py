from datetime import date, datetime, timedelta
import json
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from backend.app.config import get_db_path
from longevidade.db.repository import LongevityRepository


def test_daily_guidance_history_is_anchored_to_the_requested_day(client: TestClient):
    repo = LongevityRepository(get_db_path())
    today = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    selected = today - timedelta(days=80)

    repo.upsert_user_profile({"target_sleep_hours": 7})

    def save_verified_day(day, *, hrv, rhr, sleep):
        source = "Scoring fixture"
        values = {
            "date_ref": day.isoformat(), "source": source, "hrv_ms": hrv,
            "hrv_method": "RMSSD_mean", "rhr_bpm": rhr, "sleep_minutes": sleep,
        }
        quality = [
            {
                "date_ref": day.isoformat(), "metric_key": metric_key, "source": source,
                "method": method, "device_id": "fixture-device", "quality_status": "high",
                "coverage_pct": 100, "sample_count": 1,
            }
            for metric_key, method in (
                ("hrv_ms", "RMSSD_mean"), ("rhr_bpm", "rhr_daily"),
                ("sleep_minutes", "sleep_duration_daily"),
            )
        ]
        repo.upsert_daily_metric(values, quality_items=quality)

    save_verified_day(selected, hrv=44, rhr=57, sleep=450)
    _save_night(repo, selected)
    for offset in range(1, 15):
        day = selected - timedelta(days=offset)
        save_verified_day(day, hrv=40, rhr=60, sleep=420)
        _save_night(repo, day)
    for offset in range(1, 71):
        day = selected + timedelta(days=offset)
        repo.upsert_daily_metric({"date_ref": day.isoformat(), "steps": 5000 + offset})

    response = client.get(f"/api/daily-guidance?date_ref={selected.isoformat()}")
    dashboard_response = client.get(f"/api/dashboard/day?date_ref={selected.isoformat()}")

    assert response.status_code == 200
    assert dashboard_response.status_code == 200
    assert response.json()["score"] is not None
    assert response.json()["score"] == dashboard_response.json()["score"]
    assert response.json()["method_version"] == dashboard_response.json()["method_version"]
    assert response.json()["date_ref"] == selected.isoformat()
    assert response.json()["indicators"]["hrv_nightly"]["baseline"]["valid_days"] == 14
    assert dashboard_response.json()["indicators"]["hrv_ms"]["value"] == 44
    assert dashboard_response.json()["indicators"]["hrv_nightly"]["value"] == 42
    point = client.get(
        f"/api/dashboard/series?metric=readiness&start_date={selected}&end_date={selected}",
    ).json()["points"][0]
    assert point["value"] == response.json()["score"]


def _save_night(
    repo,
    day,
    *,
    heart=True,
    sample_count_prefix=17,
    hrv_value=42,
    heart_value=62,
    light_minutes=235,
    device_suffix="012345ABCDEF",
):
    start = datetime.combine(day - timedelta(days=1), datetime.min.time(), ZoneInfo("America/Sao_Paulo"))
    start += timedelta(hours=23)
    total_minutes = 80 + light_minutes + 105 + 8
    end = start + timedelta(minutes=total_minutes)
    episode = {
        "start_time": start.isoformat(), "end_time": end.isoformat(),
        "minutes": {"deep": 80, "light": light_minutes, "rem": 105, "awake": 8},
    }
    repo.upsert_zepp_events([{
        "id": f"night-{day}", "event_type": "sleep_episode", "device_id": "fixture-sleep-watch",
        "start_time": episode["start_time"], "end_time": episode["end_time"],
        "normalized_json": json.dumps(episode),
    }])
    streams = [("hrv_rmssd.value", hrv_value, f"{sample_count_prefix},{device_suffix}")]
    if heart:
        streams.append(("heart_rate_band.value", heart_value, device_suffix))
    repo.insert_health_data_points([
        {"id": f"{stream}-{day}-{offset}", "provider": "zepp", "data_type": stream,
         "start_time": (start + timedelta(minutes=offset)).isoformat(), "value": value,
         "raw_json": json.dumps({"device_id": device})}
        for stream, value, device in streams for offset in range(0, total_minutes, 5)
    ])


def test_dashboard_day_keeps_unverified_values_visible_without_scoring_them(client: TestClient, monkeypatch):
    repo = LongevityRepository(get_db_path())
    from backend.app.routers import dashboard

    monkeypatch.setattr(dashboard, "_load_zepp_step_details", lambda: ({}, []))
    selected = datetime.now(ZoneInfo("America/Sao_Paulo")).date() - timedelta(days=1)
    repo.upsert_user_profile({"target_sleep_hours": 7})
    repo.upsert_daily_metric({"date_ref": selected.isoformat(), "hrv_ms": 31, "hrv_method": "RMSSD_mean"})
    repo.save_daily_metric_quality([{
        "date_ref": selected.isoformat(),
        "metric_key": "hrv_ms",
        "source": "Zepp",
        "method": "RMSSD_mean",
        "device_id": "watch-1",
        "quality_status": "not_verifiable",
        "sample_count": 1,
    }])

    response = client.get(f"/api/dashboard/day?date_ref={selected.isoformat()}")

    assert response.status_code == 200
    body = response.json()
    assert body["indicators"]["hrv_ms"]["value"] == 31
    assert body["indicators"]["hrv_ms"]["score"] is None
    assert body["indicators"]["hrv_ms"]["status"] == "quality_unverified"
    assert body["data_quality"]["observations"] == 1


def test_readiness_views_limit_only_the_nightly_history_window(client: TestClient, monkeypatch):
    from backend.app.routers import daily_guidance, dashboard

    today = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    selected = today - timedelta(days=1)
    calls = []
    original = dashboard.load_readiness_rows

    def observe_window(repo, first_day, last_day, timezone_name, *, night_first_day=None):
        calls.append((first_day, last_day, night_first_day))
        return original(
            repo, first_day, last_day, timezone_name, night_first_day=night_first_day,
        )

    monkeypatch.setattr(dashboard, "load_readiness_rows", observe_window)
    monkeypatch.setattr(daily_guidance, "load_readiness_rows", observe_window)
    monkeypatch.setattr(dashboard, "_load_zepp_step_details", lambda: ({}, []))

    assert client.get(f"/api/dashboard/day?date_ref={selected}").status_code == 200
    assert calls[-1][0] == selected - timedelta(days=90)
    assert calls[-1][2] == selected - timedelta(days=37)

    assert client.get(
        f"/api/dashboard/series?metric=readiness&start_date={selected}&end_date={selected}",
    ).status_code == 200
    assert calls[-1][0] == selected - timedelta(days=60)
    assert calls[-1][2] == selected - timedelta(days=30)

    assert client.get(f"/api/dashboard/weekly?week_of={today}").status_code == 200
    current_monday = today - timedelta(days=today.weekday())
    assert calls[-1][2] == current_monday - timedelta(days=37)

    assert client.get(f"/api/daily-guidance?date_ref={selected}").status_code == 200
    assert calls[-1][0] == selected - timedelta(days=60)
    assert calls[-1][2] == selected - timedelta(days=30)


def test_legacy_zepp_summary_is_corroborated_by_date_and_method(client: TestClient, monkeypatch, tmp_path):
    from backend.app import readiness_data
    from backend.app.routers import dashboard

    monkeypatch.setattr(readiness_data, "ZEPP_DATA_DIR", tmp_path)
    monkeypatch.setattr(dashboard, "_load_zepp_step_details", lambda: ({}, []))
    selected = datetime.now(ZoneInfo("America/Sao_Paulo")).date() - timedelta(days=1)
    dates = [(selected - timedelta(days=offset)).isoformat() for offset in range(10)]
    repo = LongevityRepository(get_db_path())
    repo.upsert_user_profile({"target_sleep_hours": 7})
    for day in dates:
        quality = [{
            "date_ref": day, "metric_key": metric_key, "source": "Zepp",
            "method": "zepp_daily_summary", "device_id": "test-watch",
            "quality_status": "not_verifiable", "sample_count": 1,
            "original_reference": "sha256:" + "b" * 64,
        } for metric_key in ("sleep_minutes", "rhr_bpm")]
        repo.upsert_daily_metric({
            "date_ref": day, "source": "Zepp", "sleep_minutes": 420, "rhr_bpm": 60,
        }, quality_items=quality)

    (tmp_path / "heart_rate.json").write_text('{"items":[]}', encoding="utf-8")
    (tmp_path / "readiness.json").write_text(json.dumps({
        "items": [{"date": day, "value": {"sleepRHR": 60}} for day in dates],
    }), encoding="utf-8")

    endpoint = f"/api/dashboard/day?date_ref={selected}"
    dashboard_payload = client.get(endpoint).json()
    guidance_payload = client.get(f"/api/daily-guidance?date_ref={selected}").json()
    series_payload = client.get(
        f"/api/dashboard/series?metric=readiness&start_date={selected}&end_date={selected}",
    ).json()["points"][0]
    assert dashboard_payload["score"] is guidance_payload["score"] is series_payload["value"] is None
    assert dashboard_payload["coverage"]["objective_components"] == 1
    assert dashboard_payload["confidence"] == guidance_payload["confidence"] == series_payload["confidence"] == "unavailable"
    provenance = dashboard_payload["indicators"]["rhr_bpm"]["metric_provenance"]
    assert provenance["method"] == "zepp_readiness_sleep_rhr"
    assert provenance["quality_status"] == "not_verifiable"
    assert repo.get_daily_metric_quality_map(dates)[selected.isoformat()]["rhr_bpm"]["method"] == "zepp_daily_summary"

    (tmp_path / "heart_rate.json").write_text(json.dumps({
        "items": [{"date": dates[-1], "type": 1, "value": 60}],
    }), encoding="utf-8")
    # Same number, but the last day now comes from the daily resting HR stream.
    changed = client.get(endpoint).json()
    assert changed["score"] is None
    assert changed["indicators"]["rhr_bpm"]["baseline"]["valid_days"] == 8
    assert changed["indicators"]["readiness_heart_rate"]["status"] == "calibrating"


def test_dashboard_rejects_future_days_and_unsupported_series(client: TestClient):
    tomorrow = datetime.now(ZoneInfo("America/Sao_Paulo")).date() + timedelta(days=1)
    future_response = client.get(f"/api/dashboard/day?date_ref={tomorrow.isoformat()}")
    guidance_future_response = client.get(f"/api/daily-guidance?date_ref={tomorrow.isoformat()}")
    unsupported_response = client.get(
        f"/api/dashboard/series?metric=spo2_avg_pct&start_date={tomorrow.isoformat()}&end_date={tomorrow.isoformat()}"
    )

    assert future_response.status_code == 422
    assert guidance_future_response.status_code == 422
    assert unsupported_response.status_code == 422


def test_awake_resting_context_requires_explicit_protocol(client: TestClient):
    selected = datetime.now(ZoneInfo("America/Sao_Paulo")).date() - timedelta(days=1)
    day_payload = {"date_ref": selected.isoformat(), "rhr_bpm": 72}
    endpoint = f"/api/dashboard/day?date_ref={selected}"
    assert client.post("/api/metrics", json=day_payload).status_code == 200
    before = client.get(endpoint).json()["indicators"]["readiness_heart_rate"]["cardiovascular"]
    assert "aha_context" not in before["awake_resting"]

    assert client.post("/api/metrics", json={**day_payload, "rhr_protocol": "awake_resting"}).status_code == 200
    assert client.post("/api/metrics", json={**day_payload, "rhr_bpm": None, "rhr_protocol": "awake_resting"}).status_code == 422
    after = client.get(endpoint).json()["indicators"]["readiness_heart_rate"]["cardiovascular"]
    assert after["awake_resting"]["aha_context"] == "dentro da faixa geral"
    assert after["awake_resting"]["status"] == "calibrating"


def test_dashboard_series_returns_auditable_daily_points(client: TestClient):
    repo = LongevityRepository(get_db_path())
    today = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    selected = today - timedelta(days=1)
    for offset in range(1, 31):
        day = selected - timedelta(days=offset)
        repo.upsert_daily_metric({
            "date_ref": day.isoformat(), "hrv_ms": 40, "hrv_method": "RMSSD",
        })
        repo.save_daily_metric_quality([{
            "date_ref": day.isoformat(), "metric_key": "hrv_ms", "source": "Fonte sintética",
            "method": "rmssd_daily", "device_id": "test-device", "quality_status": "high",
            "coverage_pct": 100, "sample_count": 1,
        }])
    repo.upsert_daily_metric({
        "date_ref": selected.isoformat(), "hrv_ms": 30, "hrv_method": "RMSSD",
    })
    repo.save_daily_metric_quality([{
        "date_ref": selected.isoformat(), "metric_key": "hrv_ms", "source": "Fonte sintética",
        "method": "rmssd_daily", "device_id": "test-device", "quality_status": "high",
        "coverage_pct": 100, "sample_count": 1,
    }])

    response = client.get(
        f"/api/dashboard/series?metric=hrv_ms&start_date={selected.isoformat()}&end_date={selected.isoformat()}"
    )

    assert response.status_code == 200
    point = response.json()["points"][0]
    assert point["date_ref"] == selected.isoformat()
    assert point["observed_value"] == 30
    assert point["has_observation"] is True
    assert point["status"] == "scored"
    assert point["value"] < 90


def test_readiness_comparisons_require_the_same_eligible_components(client: TestClient, monkeypatch):
    repo = LongevityRepository(get_db_path())
    from backend.app.routers import dashboard

    monkeypatch.setattr(dashboard, "_load_zepp_step_details", lambda: ({}, []))
    repo.upsert_user_profile({"target_sleep_hours": 7})
    today = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    selected = today - timedelta(days=1)
    previous = selected - timedelta(days=1)
    for offset in range(0, 32):
        day = selected - timedelta(days=offset)
        _save_night(repo, day, heart=day != previous, sample_count_prefix=16 + offset)
        values = {"date_ref": day.isoformat(), "sleep_minutes": 420, "hrv_ms": 42, "hrv_method": "RMSSD", "rhr_bpm": 58}
        repo.upsert_daily_metric(values)
        for metric_key, method in (("sleep_minutes", "sleep_daily"), ("hrv_ms", "hrv_rmssd"), ("rhr_bpm", "rhr_daily")):
            repo.save_daily_metric_quality([{
                "date_ref": day.isoformat(), "metric_key": metric_key, "source": "Fonte sintética",
                "method": method, "device_id": "test-device",
                "quality_status": "not_verifiable" if day == previous and metric_key == "rhr_bpm" else "high",
                "coverage_pct": 100, "sample_count": 1,
            }])

    response = client.get(f"/api/dashboard/day?date_ref={selected.isoformat()}")

    assert response.status_code == 200
    body = response.json()
    assert body["score"] is not None
    assert body["coverage"]["status"] == "complete"
    assert body["comparisons"]["previous_day"]["score"] is None
    assert body["comparisons"]["previous_day"]["comparable"] is False


def test_sleep_insight_evidence_uses_its_own_seven_day_window(client: TestClient):
    repo = LongevityRepository(get_db_path())
    repo.upsert_user_profile({"target_sleep_hours": 8})
    selected = datetime.now(ZoneInfo("America/Sao_Paulo")).date() - timedelta(days=1)
    for offset in range(7):
        day = selected - timedelta(days=offset)
        repo.upsert_daily_metric({
            "date_ref": day.isoformat(), "sleep_minutes": 360 if offset == 0 else 470,
        })
        repo.save_daily_metric_quality([{
            "date_ref": day.isoformat(), "metric_key": "sleep_minutes", "source": "Fonte sintética",
            "method": "sleep_daily", "device_id": "test-device", "quality_status": "high",
            "coverage_pct": 100, "sample_count": 1,
        }])

    response = client.get(f"/api/dashboard/insights?date_ref={selected.isoformat()}")

    assert response.status_code == 200
    body = response.json()
    assert body["sleep_deficit"]["7"]["deficit_minutes"] == 180
    sleep_insight = next(item for item in body["insights"] if item["rule_id"] == "sleep-deficit-7d@2")
    assert sleep_insight["evidence"][0]["observed_days"] == 7
    assert len(sleep_insight["evidence"][0]["eligible_dates"]) == 7
    next_day = selected + timedelta(days=1)
    repo.upsert_daily_metric({"date_ref": next_day.isoformat(), "sleep_minutes": 360})
    repo.save_daily_metric_quality([{
        "date_ref": next_day.isoformat(), "metric_key": "sleep_minutes", "source": "Fonte sintética",
        "method": "sleep_daily", "device_id": "test-device", "quality_status": "high",
        "coverage_pct": 100, "sample_count": 1,
    }])
    repeated_response = client.get(f"/api/dashboard/insights?date_ref={next_day.isoformat()}")
    assert repeated_response.status_code == 200
    assert all(item["rule_id"] != "sleep-deficit-7d@2" for item in repeated_response.json()["insights"])


def test_insights_keep_only_the_latest_sustained_episode_per_metric(client: TestClient, monkeypatch):
    from backend.app.routers import dashboard

    selected = datetime.now(ZoneInfo("America/Sao_Paulo")).date() - timedelta(days=1)
    episodes = {
        selected - timedelta(days=12), selected - timedelta(days=11), selected - timedelta(days=10),
        selected - timedelta(days=2), selected - timedelta(days=1), selected,
    }

    def score_indicator(metric_key, _row, _history, date_ref, **_kwargs):
        if date_ref not in episodes:
            return {"score": None, "delta_pct": None, "value": None}
        return {
            "score": 50,
            "delta_pct": 6 if metric_key == "rhr_bpm" else -20,
            "value": 64 if metric_key == "rhr_bpm" else 22,
        }

    monkeypatch.setattr(dashboard, "score_indicator", score_indicator)

    response = client.get(f"/api/dashboard/insights?date_ref={selected.isoformat()}")

    assert response.status_code == 200
    sustained = [item for item in response.json()["insights"] if item["rule_id"].startswith("sustained-")]
    assert {item["rule_id"] for item in sustained} == {"sustained-rhr_bpm@2", "sustained-hrv_ms@2"}
    assert all(item["period"]["start"] == (selected - timedelta(days=2)).isoformat() for item in sustained)
    assert all(item["evidence"][0]["days"] == 3 for item in sustained)


def test_weekly_summary_compares_compatible_weeks_and_exports_auditable_data(
    client: TestClient, monkeypatch,
):
    repo = LongevityRepository(get_db_path())
    from backend.app.routers import dashboard

    profile_timezone = "America/Sao_Paulo"
    # Keep a complete seven-day week so this test doesn't become date-sensitive
    # when the real test runner happens to execute on a Monday.
    today = date(2026, 11, 29)
    monday = today - timedelta(days=today.weekday())
    previous_history_available = []
    repo.upsert_user_profile({"timezone": profile_timezone})
    history_days = (today - (monday - timedelta(days=67))).days
    for offset in range(history_days, 0, -1):
        day = today - timedelta(days=offset)
        repo.upsert_daily_metric({"date_ref": day.isoformat(), "steps": 1000})
    repo.upsert_daily_metric({"date_ref": today.isoformat(), "sleep_minutes": 480})
    repo.save_daily_metric_quality([{
        "date_ref": today.isoformat(), "metric_key": "sleep_minutes", "source": "Fonte sintética",
        "method": "sleep_daily", "device_id": "test-device", "quality_status": "high",
        "coverage_pct": 100, "sample_count": 1,
    }])
    repo.upsert_workouts([
        {
            "id": f"weekly-test-hevy-{index}", "workout_date": today.isoformat(),
            "source": "Hevy", "duration_min": 30, "category": "Treino Força",
        }
        for index in range(101)
    ] + [{
        "id": "weekly-test-zepp-1", "workout_date": today.isoformat(),
        "source": "Zepp", "duration_min": 30, "category": "Corrida",
    }])

    monkeypatch.setattr(dashboard, "_local_date", lambda _profile: (today, profile_timezone))

    def readiness_for_day(selected_day, *_args, **_kwargs):
        rows_by_date = _args[0]
        if selected_day == monday - timedelta(days=7):
            previous_history_available.append(
                (selected_day - timedelta(days=60)).isoformat() in rows_by_date
            )
        score = 70 if selected_day >= monday else 50
        provenance = {
            "source": "Fonte sintética", "method": "synthetic_v1", "device_id": "test-device",
            "quality_status": "high", "coverage_pct": 100,
        }
        return {
            "score": score,
            "method_version": "test-readiness@1",
            "coverage": {"status": "complete"},
            "components": [{"metric_key": "sleep_minutes", "weight": 1.0}],
            "indicators": {
                "sleep_minutes": {
                    "method": "sleep_duration", "baseline": {"window_days": 30},
                    "reference": {"type": "personal"}, "metric_provenance": provenance,
                },
            },
            "primary_action": "Orientação sintética para validação.",
        }

    monkeypatch.setattr(dashboard, "_readiness_for_day", readiness_for_day)

    response = client.get(f"/api/dashboard/weekly?week_of={today.isoformat()}")

    assert response.status_code == 200
    body = response.json()
    assert body["average_readiness"] == 70
    assert body["previous_week"]["average_readiness"] == 50
    assert body["previous_week"]["comparable_days"] == 7
    assert body["previous_week"]["delta"] == 20
    assert previous_history_available == [True]
    assert body["days"][-1]["sleep_eligible"] is True
    assert body["training"]["record_count"] == 102
    assert body["training"]["source_counts"] == [
        {"source": "Hevy", "records": 101}, {"source": "Zepp", "records": 1},
    ]
    assert "Força pelo Hevy" in body["report_markdown"]
    assert body["days"][-1]["workout_count"] == 102
    assert "Orientação sintética para validação." in body["report_markdown"]


@pytest.mark.parametrize("complete", [True, False])
def test_weekly_review_explains_coverage_and_device_changes(client: TestClient, monkeypatch, complete):
    from backend.app.routers import dashboard

    repo = LongevityRepository(get_db_path())
    monday = date(2026, 11, 23)
    sunday = monday + timedelta(days=6)
    monkeypatch.setattr(dashboard, "_local_date", lambda _profile: (sunday, "America/Sao_Paulo"))
    monkeypatch.setattr(dashboard, "resolve_daily_step_goal", lambda *_args: (8000, "synthetic"))
    for offset in (range(7) if complete else (0, 2)):
        ref = (monday + timedelta(days=offset)).isoformat()
        repo.upsert_daily_metric({"date_ref": ref, "sleep_minutes": 450, "steps": 8200 if offset == 0 else 2000})
        repo.save_daily_metric_quality([{
            "date_ref": ref, "metric_key": key, "source": "Zepp", "method": "sintetico",
            "device_id": "sleep-a" if offset == 0 else "sleep-b",
            "quality_status": "not_verifiable" if not complete and key == "sleep_minutes" and offset == 2 else "verified",
        } for key in ("steps", "sleep_minutes")])
    repo.upsert_daily_checkin({"date_ref": monday.isoformat(), "notes": "Registro sintético"})

    response = client.get("/api/dashboard/weekly", params={"week_of": monday.isoformat()})
    assert response.status_code == 200
    result = response.json()
    assert result["coverage"]["days_elapsed"] == 7
    assert result["checkin_days"] == 1
    assert result["step_adherence"] == {"days_meeting_goal": 1, "eligible_days": 7 if complete else 2}
    assert sum(day["sleep_eligible"] for day in result["days"]) == (7 if complete else 1)
    assert sum(day["sleep_device_changed"] for day in result["days"]) == 1
    assert result["days"][0]["checkin"] is True
    assert "troca de dispositivo registrada" in result["report_markdown"]
    if not complete:
        assert result["days"][1]["sleep_status"] == "no_observation"
        assert result["days"][1]["step_adherence"] is None
        assert result["days"][2]["sleep_status"] == "not_verifiable"
        assert "qualidade não verificável" in result["report_markdown"]


def test_weekly_summary_accepts_granular_sleep_episode_when_daily_summary_is_not_verifiable(
    client: TestClient, monkeypatch,
):
    from backend.app.routers import dashboard

    repo = LongevityRepository(get_db_path())
    monday = date(2026, 10, 19)
    tuesday = date(2026, 10, 20)
    repo.upsert_user_profile({"timezone": "America/Sao_Paulo", "target_sleep_hours": 7})
    monkeypatch.setattr(dashboard, "_local_date", lambda _profile: (tuesday, "America/Sao_Paulo"))
    monkeypatch.setattr(dashboard, "resolve_daily_step_goal", lambda *_args: (8000, "synthetic"))

    for day, minutes in ((monday, 380), (tuesday, 395)):
        repo.upsert_daily_metric({"date_ref": day.isoformat(), "source": "Zepp", "sleep_minutes": minutes})
        repo.save_daily_metric_quality([{
            "date_ref": day.isoformat(), "metric_key": "sleep_minutes", "source": "Zepp",
            "method": "zepp_daily_summary", "device_id": None, "quality_status": "not_verifiable",
        }])
        _save_night(repo, day)

    response = client.get("/api/dashboard/weekly", params={"week_of": tuesday.isoformat()})
    assert response.status_code == 200
    body = response.json()
    assert len(body["days"]) == 2
    assert all(day["sleep_eligible"] is True for day in body["days"])
    assert all(day["sleep_status"] == "eligible" for day in body["days"])
    assert all(day["sleep_minutes"] == 420 for day in body["days"])
    assert "2 noites elegíveis" in body["report_markdown"]


def test_dashboard_insights_sleep_deficit_accepts_granular_sleep_episodes(client: TestClient, monkeypatch):
    from backend.app.routers import dashboard

    repo = LongevityRepository(get_db_path())
    selected = date(2026, 10, 25)
    repo.upsert_user_profile({"timezone": "America/Sao_Paulo", "target_sleep_hours": 7})
    monkeypatch.setattr(dashboard, "_local_date", lambda _profile: (selected, "America/Sao_Paulo"))

    # 6 prior nights with 405 min (15 min deficit each -> previous window 90 min < 120)
    # + selected night with 360 min (60 min deficit -> current 7d window 150 min >= 120).
    for offset in range(7):
        day = selected - timedelta(days=offset)
        light_min = 175 if offset == 0 else 220
        total_sleep = 80 + light_min + 105
        repo.upsert_daily_metric({"date_ref": day.isoformat(), "source": "Zepp", "sleep_minutes": total_sleep})
        repo.save_daily_metric_quality([{
            "date_ref": day.isoformat(), "metric_key": "sleep_minutes", "source": "Zepp",
            "method": "zepp_daily_summary", "device_id": None, "quality_status": "not_verifiable",
        }])
        _save_night(repo, day, light_minutes=light_min)

    response = client.get(f"/api/dashboard/insights?date_ref={selected.isoformat()}")
    assert response.status_code == 200
    body = response.json()
    assert body["rule_version"] == "dashboard-insights@1.2.0"
    seven_day = body["sleep_deficit"]["7"]
    assert seven_day["status"] == "available"
    assert seven_day["observed_days"] == 7
    assert seven_day["deficit_minutes"] == 150  # 6 * 15 + 60 min
    assert any(item["rule_id"] == "sleep-deficit-7d@2" for item in body["insights"])


def test_dashboard_insights_detects_sustained_nightly_hrv_and_heart_rate_episodes(client: TestClient, monkeypatch):
    from backend.app.routers import dashboard

    repo = LongevityRepository(get_db_path())
    selected = date(2026, 10, 25)
    repo.upsert_user_profile({"timezone": "America/Sao_Paulo", "target_sleep_hours": 7})
    monkeypatch.setattr(dashboard, "_local_date", lambda _profile: (selected, "America/Sao_Paulo"))

    # 14 baseline nights (HRV=50 ms, HR=60 bpm) + 3 consecutive deviated nights (HRV=35 ms <= -15%, HR=68 bpm >= +5%).
    for offset in range(16, -1, -1):
        day = selected - timedelta(days=offset)
        deviated = offset <= 2
        hrv_val = 35 if deviated else 50
        hr_val = 68 if deviated else 60
        repo.upsert_daily_metric({
            "date_ref": day.isoformat(), "source": "Zepp",
            "sleep_minutes": 420, "hrv_ms": hrv_val, "rhr_bpm": hr_val,
        })
        repo.save_daily_metric_quality([
            {
                "date_ref": day.isoformat(), "metric_key": key, "source": "Zepp",
                "method": "zepp_daily_summary", "device_id": None, "quality_status": "not_verifiable",
            }
            for key in ("sleep_minutes", "hrv_ms", "rhr_bpm")
        ])
        _save_night(repo, day, hrv_value=hrv_val, heart_value=hr_val, sample_count_prefix=16 + offset)

    response = client.get(f"/api/dashboard/insights?date_ref={selected.isoformat()}")
    assert response.status_code == 200
    body = response.json()
    sustained = {item["rule_id"]: item for item in body["insights"] if item["rule_id"].startswith("sustained-")}
    assert set(sustained) == {"sustained-readiness_heart_rate@2", "sustained-hrv_nightly@2"}
    assert sustained["sustained-readiness_heart_rate@2"]["evidence"][0]["days"] == 3
    assert "FC no sono" in sustained["sustained-readiness_heart_rate@2"]["message"]
    assert sustained["sustained-hrv_nightly@2"]["evidence"][0]["days"] == 3
    assert "VFC noturna" in sustained["sustained-hrv_nightly@2"]["message"]

