from datetime import datetime, timedelta, timezone

from longevidade.integrations.google_health.client import (
    GoogleHealthClient,
    GoogleHealthCredentials,
    _extract_date_ref_from_point,
    _extract_raw_value_and_unit,
    _parse_sleep_session,
)


def test_sleep_uses_recorded_offset_and_does_not_count_awake_time():
    point = {"sleep": {
        "interval": {
            "startTime": "2026-12-17T19:00:00Z",
            "endTime": "2026-12-18T01:00:00Z",
            "endUtcOffset": "-10800s",
        },
        "summary": {"minutesInSleepPeriod": "360", "minutesAwake": "40"},
    }}
    assert _extract_date_ref_from_point(point, "sleep") == "2026-12-17"
    assert "sleep_minutes" not in _parse_sleep_session(point)
    point["sleep"]["summary"]["stagesSummary"] = [
        {"type": "LIGHT", "minutes": "180"},
        {"type": "DEEP", "minutes": "60"},
        {"type": "REM", "minutes": "80"},
    ]
    assert _parse_sleep_session(point)["sleep_minutes"] == 320


def test_google_summary_keeps_hrv_streams_separate_and_rejects_invalid_values(tmp_path, monkeypatch):
    day = (datetime.now(timezone.utc) - timedelta(days=1)).date()
    date = {"year": day.year, "month": day.month, "day": day.day}
    points = [
        {"id": "fitbit", "dataSource": {"platform": "FITBIT"},
         "dailyHeartRateVariability": {"date": date, "averageHeartRateVariabilityMilliseconds": 20}},
        {"id": "partner", "dataSource": {"platform": "HEALTH_CONNECT"},
         "dailyHeartRateVariability": {"date": date, "averageHeartRateVariabilityMilliseconds": 80}},
        {"id": "invalid", "dailyHeartRateVariability": {"date": date, "averageHeartRateVariabilityMilliseconds": 0}},
        {"id": "deep-only", "dailyHeartRateVariability": {
            "date": date, "deepSleepRootMeanSquareOfSuccessiveDifferencesMilliseconds": 30}},
    ]
    client = GoogleHealthClient(credentials=GoogleHealthCredentials(access_token="synthetic"), token_path=tmp_path / "unused")
    results = []
    for ordered in (points, list(reversed(points))):
        monkeypatch.setattr(client, "fetch_data_points", lambda *args, samples=ordered, **kwargs: (samples, None))
        rows, errors = client.fetch_daily_metrics_summary(days=3, selected_types=["daily-heart-rate-variability"])
        assert not errors
        row = next(row for row in rows if row["date_ref"] == day.isoformat())
        provenance = client.last_collected_metric_provenance[(day.isoformat(), "hrv_ms")]
        results.append((row["hrv_ms"], provenance["method"], provenance["raw_ids"]))
    assert results[0] == results[1]
    assert results[0][0] in (20, 80)
    assert len(results[0][2]) == 1
    assert _extract_raw_value_and_unit("daily-heart-rate-variability", points[-1])[0] is None


def test_temperature_without_baseline_is_not_a_delta():
    point = {"dailySleepTemperatureDerivations": {"nightlyTemperatureCelsius": 34}}
    assert _extract_raw_value_and_unit("daily-sleep-temperature-derivations", point)[0] is None


def test_spo2_confidence_bounds_are_not_sample_extrema(tmp_path, monkeypatch):
    day = (datetime.now(timezone.utc) - timedelta(days=1)).date()
    date = {"year": day.year, "month": day.month, "day": day.day}
    client = GoogleHealthClient(credentials=GoogleHealthCredentials(access_token="synthetic"), token_path=tmp_path / "unused")
    daily = {"dailyOxygenSaturation": {
        "date": date, "averagePercentage": 97, "lowerBoundPercentage": 94, "upperBoundPercentage": 99,
    }}
    monkeypatch.setattr(client, "fetch_data_points", lambda *args, **kwargs: ([daily], None))
    rows, _ = client.fetch_daily_metrics_summary(days=3, selected_types=["daily-oxygen-saturation"])
    assert rows[0]["spo2_avg_pct"] == 97
    assert "spo2_min_pct" not in rows[0]
    assert "spo2_max_pct" not in rows[0]

    samples = [
        {"id": str(index), "oxygenSaturation": {
            "sampleTime": {"physicalTime": f"{day}T05:0{index}:00Z"}, "percentage": value,
        }}
        for index, value in enumerate((95, 98, float("nan")))
    ]
    monkeypatch.setattr(client, "fetch_data_points", lambda *args, **kwargs: (samples, None))
    rows, _ = client.fetch_daily_metrics_summary(days=3, selected_types=["oxygen-saturation"])
    assert (rows[0]["spo2_avg_pct"], rows[0]["spo2_min_pct"], rows[0]["spo2_max_pct"]) == (96.5, 95, 98)
