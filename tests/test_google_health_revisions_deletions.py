import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from longevidade.db.repository import LongevityRepository
from longevidade.db.schema import initialize_db
from longevidade.ingestion.google_deletions import process_deletions, queue_deletions
from longevidade.integrations.google_health.client import GoogleHealthClient, GoogleHealthCredentials, _build_raw_point
from longevidade.integrations.google_health.registry import SCOPE_ACTIVITY
from longevidade.integrations.google_health.webhooks import (
    extract_notification_events,
    normalize_webhook_payloads,
)


def make_repo(tmp_path):
    path = tmp_path / "test.sqlite3"
    initialize_db(path)
    return LongevityRepository(path)


def google_batch(day, value, record="users/u/dataTypes/weight/dataPoints/a"):
    point = {"id": record, "provider": "google_health", "data_type": "weight",
             "start_time": day + "T10:00:00Z", "raw_json": json.dumps({"weight": value}), "value": value}
    quality = {"date_ref": day, "metric_key": "weight_kg", "source": "GoogleHealthAPI",
               "method": "google_daily", "raw_ids": [record], "quality_status": "not_verifiable",
               "measured_at": day + "T10:00:00Z"}
    return [({"date_ref": day, "source": "GoogleHealthAPI", "weight_kg": value}, [quality])], [point]


def test_revision_replay_reversion_and_moved_date(tmp_path):
    repo = make_repo(tmp_path)
    day, next_day = "2026-12-10", "2026-12-11"
    first, raw = google_batch(day, 80)
    repo.project_daily_import(first, raw)
    changed, raw_changed = google_batch(day, 81)
    repo.project_daily_import(changed, raw_changed)
    assert repo.get_daily_metric_by_date(day)["weight_kg"] == 81
    assert repo.project_daily_import(changed, raw_changed) == (0, 0)
    with repo._get_connection() as conn:
        rows = conn.execute("SELECT id,value FROM health_data_points WHERE provider='google_health'").fetchall()
    assert len(rows) == 2
    assert dict((r["id"], r["value"]) for r in rows)[raw[0]["id"]] == 80
    repo.project_daily_import(first, raw)
    assert repo.get_daily_metric_by_date(day)["weight_kg"] == 80
    moved, raw_moved = google_batch(next_day, 82)
    repo.project_daily_import(moved, raw_moved)
    assert repo.get_daily_metric_by_date(day)["weight_kg"] is None
    assert repo.get_daily_metric_by_date(next_day)["weight_kg"] == 82


def test_delete_restores_other_source_and_blocks_stale_replay(tmp_path):
    repo = make_repo(tmp_path)
    day = "2026-12-10"
    zepp = {"date_ref": day, "source": "Zepp", "weight_kg": 79}
    quality = [{"date_ref": day, "metric_key": "weight_kg", "source": "Zepp",
                "quality_status": "not_verifiable", "method": "zepp_daily"}]
    repo.project_daily_import([(zepp, quality)])
    batch, raw = google_batch(day, 80)
    repo.project_daily_import(batch, raw)
    changed, changed_raw = google_batch(day, 81)
    repo.project_daily_import(changed, changed_raw)
    assert repo.delete_google_records("weight", {"a"}, tombstone=True) == 2
    assert repo.get_daily_metric_by_date(day)["weight_kg"] == 79
    assert repo.get_daily_metric_quality_map([day])[day]["weight_kg"]["source"] == "Zepp"
    assert repo.project_daily_import(changed, changed_raw) == (0, 0)
    assert repo.get_daily_metric_by_date(day)["weight_kg"] == 79
    with repo._get_connection() as conn:
        assert conn.execute("SELECT count(*) FROM health_data_points WHERE provider='google_health'").fetchone()[0] == 0
        assert conn.execute("SELECT count(*) FROM health_data_points WHERE provider='daily_projection' AND source='GoogleHealthAPI'").fetchone()[0] == 0


def test_queue_is_account_scoped_and_retries_on_failure(tmp_path):
    repo = make_repo(tmp_path)
    batch, raw = google_batch("2026-12-10", 80)
    repo.project_daily_import(batch, raw)
    event = {"dataType": "weight", "recordId": "a", "intervals": []}
    queue_deletions(repo.db_path, "owner", [event, event])
    wrong = SimpleNamespace(credentials=SimpleNamespace(health_user_id="other"))
    assert process_deletions(repo, wrong) == 1
    assert repo.get_daily_metric_by_date("2026-12-10")["weight_kg"] == 80
    owner = SimpleNamespace(credentials=SimpleNamespace(health_user_id="owner"))
    assert process_deletions(repo, owner) == 0
    assert repo.get_daily_metric_by_date("2026-12-10")["weight_kg"] is None


def test_unverifiable_interval_remains_pending(tmp_path):
    repo = make_repo(tmp_path)
    event = {"dataType": "sleep", "intervals": [{"startTime": "2026-12-10T00:00:00Z",
                                                "endTime": "2026-12-11T00:00:00Z"}]}
    queue_deletions(repo.db_path, "owner", [event])
    owner = SimpleNamespace(credentials=SimpleNamespace(health_user_id="owner"))
    assert process_deletions(repo, owner) == 1


def test_interval_deletion_requires_complete_listing(tmp_path):
    repo = make_repo(tmp_path)
    points = [{"startTime": f"2026-12-10T10:0{i}:00Z", "steps": {"count": 100 + i}} for i in range(2)]
    raw = [_build_raw_point("steps", point) for point in points]
    repo.project_daily_import([], raw)
    event = {"dataType": "steps", "intervals": [{"physicalTimeInterval": {
        "startTime": "2026-12-10T10:00:00Z", "endTime": "2026-12-10T11:00:00Z"}}]}
    queue_deletions(repo.db_path, "owner", [event])
    owner = SimpleNamespace(credentials=SimpleNamespace(health_user_id="owner", scopes=[SCOPE_ACTIVITY]),
                            fetch_data_points=lambda *_: (points[:1], "partial"))
    assert process_deletions(repo, owner) == 1
    with repo._get_connection() as conn:
        assert conn.execute("SELECT count(*) FROM health_data_points WHERE provider='google_health'").fetchone()[0] == 2
    owner.fetch_data_points = lambda *_: (points[:1], None)
    assert process_deletions(repo, owner) == 0
    with repo._get_connection() as conn:
        assert [r[0] for r in conn.execute("SELECT id FROM health_data_points WHERE provider='google_health'")] == [raw[0]["id"]]
    assert repo.project_daily_import([], raw) == (0, 0)


def test_top_level_delete_is_preserved():
    payload = [{"operation": "DELETE", "data": {"dataType": "sleep", "recordId": "a"}}]
    event, = extract_notification_events(normalize_webhook_payloads(payload))
    assert event.operation == "DELETE"


def test_daily_rollup_replaces_legacy_and_revises_by_window(tmp_path):
    repo = make_repo(tmp_path)
    day = "2026-12-10"
    method = "google_health_v4:steps:daily_rollup"

    def batch(record, value):
        raw = [{"id": record, "provider": "google_health", "data_type": "steps",
                "raw_json": json.dumps({"count": value}), "value": value}]
        quality = [{"date_ref": day, "metric_key": "steps", "source": "GoogleHealthAPI",
                    "method": method, "raw_ids": [record], "quality_status": "not_verifiable"}]
        return [({"date_ref": day, "source": "GoogleHealthAPI", "steps": value}, quality)], raw

    old, old_raw = batch("google_health_steps_legacy", 100)
    repo.project_daily_import(old, old_raw)
    new, new_raw = batch("google-rollup:steps:" + day, 120)
    repo.project_daily_import(new, new_raw)
    assert repo.get_daily_metric_by_date(day)["steps"] == 120
    revised, revised_raw = batch("google-rollup:steps:" + day, 110)
    repo.project_daily_import(revised, revised_raw)
    assert repo.get_daily_metric_by_date(day)["steps"] == 110
    assert repo.project_daily_import(revised, revised_raw) == (0, 0)


def test_client_uses_stable_daily_rollup_identity(tmp_path, monkeypatch):
    day = (datetime.now(timezone.utc) - timedelta(days=1)).date().isoformat()
    client = GoogleHealthClient(credentials=GoogleHealthCredentials(access_token="synthetic"),
                               token_path=tmp_path / "token.json")
    ids = []
    for count in (100, 120):
        monkeypatch.setattr(client, "daily_roll_up", lambda *args, value=count, **kwargs:
                            ([{"date": day, "steps": {"countSum": value}}], None))
        client.fetch_daily_metrics_summary(days=2, selected_types=["steps"], prefer_rollup=True)
        ids.append(client.last_collected_raw_points[0]["id"])
    assert ids == [f"google-rollup:steps:{day}"] * 2
