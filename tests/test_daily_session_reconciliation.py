from datetime import datetime, timedelta, timezone

from longevidade.db.repository import LongevityRepository
from longevidade.db.schema import initialize_db
from longevidade.ingestion.google_health_client import GoogleHealthClient, GoogleHealthCredentials
from longevidade.metrics.nightly_observations import select_zepp_rmssd


def _batch(day, source, **values):
    return {"date_ref": day, "source": source, **values}, [
        {"date_ref": day, "metric_key": key, "source": source, "method": "daily",
         "quality_status": "not_verifiable"} for key in values
    ]


def test_sleep_projection_keeps_one_session_in_both_import_orders(tmp_path):
    day = "2026-12-10"
    zepp = _batch(day, "Zepp", sleep_minutes=410, sleep_deep_min=80, sleep_start=day + "T00:00:00")
    google = _batch(day, "GoogleHealthAPI", sleep_minutes=430, sleep_rem_min=110, sleep_end=day + "T07:00:00")
    for index, order in enumerate(((zepp, google), (google, zepp))):
        path = tmp_path / f"order-{index}.sqlite3"
        initialize_db(path)
        repo = LongevityRepository(path)
        for batch in order:
            repo.project_daily_import([batch])
        row = repo.get_daily_metric_by_date(day)
        assert (row["sleep_minutes"], row["sleep_deep_min"], row["sleep_rem_min"], row["sleep_end"]) == (410, 80, None, None)
        quality = repo.get_daily_metric_quality_map([day], include_reference=True)[day]
        assert quality["sleep_minutes"]["source"] == quality["sleep_deep_min"]["source"] == "Zepp"
        assert "sleep_rem_min" not in quality and "sleep_end" not in quality
        assert repo.project_daily_import([zepp]) == (0, 0)


def test_legacy_sleep_is_preserved_and_partial_stage_cannot_fill_another_session(tmp_path):
    path = tmp_path / "legacy.sqlite3"
    initialize_db(path)
    repo = LongevityRepository(path)
    day = "2026-12-10"
    repo.upsert_daily_metric({"date_ref": day, "sleep_minutes": 400, "source": "Manual"})
    repo.project_daily_import([_batch(day, "Zepp", sleep_minutes=420, sleep_deep_min=70)])
    repo.project_daily_import([_batch(day, "GoogleHealthAPI", sleep_rem_min=90)])
    row = repo.get_daily_metric_by_date(day)
    assert row["sleep_minutes"] == 400
    assert row["sleep_deep_min"] is None and row["sleep_rem_min"] is None


def test_zepp_rmssd_uses_one_device_and_deduplicates_instants():
    samples = [
        ("2026-12-10T01:00:00Z", 40, "2,AABBCCDDEEFF"),
        ("2026-12-10T01:00:00Z", 40, "3,AABBCCDDEEFF"),
        ("2026-12-10T02:00:00Z", 50, "AABBCCDDEEFF"),
        ("2026-12-10T03:00:00Z", 90, "112233445566"),
    ]
    assert [sample[1] for sample in select_zepp_rmssd(samples)] == [40, 50]
    assert select_zepp_rmssd(samples) == select_zepp_rmssd(samples[::-1])
    assert select_zepp_rmssd([samples[0], ("2026-12-10T01:00:00Z", 41, "AABBCCDDEEFF")]) == []


def test_google_fallback_per_date_and_sleep_window(tmp_path, monkeypatch):
    day = (datetime.now(timezone.utc) - timedelta(days=1)).date()
    prior = day - timedelta(days=1)
    device = {"device": {"displayName": "Watch"}}
    def point(key, value, stamp, identifier):
        return {"id": identifier, key: {"sampleTime": {"physicalTime": stamp}, **value}, "dataSource": device}
    def fetch(kind, **_kwargs):
        if kind == "sleep":
            return [{"id": "night", "dataSource": device, "sleep": {
                "metadata": {"mainSleep": True}, "summary": {"minutesAsleep": 400},
                "interval": {"startTime": f"{prior}T23:00:00Z", "endTime": f"{day}T06:00:00Z"}}},
                {"id": "nap", "sleep": {"metadata": {"nap": True}, "summary": {"minutesAsleep": 45},
                 "interval": {"startTime": f"{day}T13:00:00Z", "endTime": f"{day}T14:00:00Z"}}}], None
        if kind == "daily-heart-rate-variability":
            return [{"id": "daily", "dailyHeartRateVariability": {
                "date": {"year": prior.year, "month": prior.month, "day": prior.day},
                "averageHeartRateVariabilityMilliseconds": 55}}], None
        if kind == "heart-rate-variability":
            return [point("heartRateVariability", {"rmssdMs": value}, stamp, key) for key, value, stamp in (
                ("inside", 40, f"{prior}T23:30:00Z"), ("inside2", 44, f"{day}T04:00:00Z"),
                ("nap-hrv", 80, f"{day}T13:30:00Z"))], None
        if kind == "daily-respiratory-rate":
            return [], None
        if kind == "respiratory-rate-sleep-summary":
            return [point("respiratoryRateSleepSummary", {"fullSleepStats": {"breathsPerMinute": value}}, stamp, key)
                    for key, value, stamp in (("rr-night", 15, f"{day}T05:00:00Z"), ("rr-nap", 20, f"{day}T13:30:00Z"))], None
        if kind == "daily-oxygen-saturation":
            return [{"id": "spo2-daily", "dailyOxygenSaturation": {
                "date": {"year": prior.year, "month": prior.month, "day": prior.day}, "averagePercentage": 98}}], None
        if kind == "oxygen-saturation":
            return [point("oxygenSaturation", {"percentage": 96}, f"{day}T05:00:00Z", "spo2-sample")], None
        return [], None

    client = GoogleHealthClient(credentials=GoogleHealthCredentials(access_token="synthetic"), token_path=tmp_path / "token.json")
    monkeypatch.setattr(client, "fetch_data_points", fetch)
    rows, errors = client.fetch_daily_metrics_summary(days=3, selected_types=[
        "sleep", "daily-heart-rate-variability", "heart-rate-variability", "daily-respiratory-rate",
        "respiratory-rate-sleep-summary", "daily-oxygen-saturation", "oxygen-saturation",
    ])
    assert errors == []
    by_day = {row["date_ref"]: row for row in rows}
    assert by_day[str(prior)]["hrv_ms"] == 55
    assert by_day[str(day)]["sleep_minutes"] == 400
    assert by_day[str(day)]["hrv_ms"] == 42
    assert by_day[str(day)]["respiratory_rate_rpm"] == 15
    assert by_day[str(day)]["spo2_avg_pct"] == 96
    assert client.last_collected_metric_provenance[(str(day), "hrv_ms")]["raw_ids"] == ["inside", "inside2"]
