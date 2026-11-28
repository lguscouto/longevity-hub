from __future__ import annotations

import sys
import importlib
import os
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "integrations" / "zepp" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import fetch_zepp_data


def test_optional_collector_streams_are_disabled_by_default_and_can_be_enabled_individually(monkeypatch):
    monkeypatch.delenv("ZEPP_ENABLED_OPTIONAL_STREAMS", raising=False)
    assert fetch_zepp_data.resolve_enabled_optional_streams() == set()
    monkeypatch.setenv("ZEPP_ENABLED_OPTIONAL_STREAMS", "food,spo2_all")
    assert fetch_zepp_data.resolve_enabled_optional_streams() == {"food", "spo2_all"}
    try:
        fetch_zepp_data.resolve_enabled_optional_streams(["unknown_flow"])
    except ValueError as exc:
        assert "unknown_flow" in str(exc)
    else:
        raise AssertionError("Fluxos não reconhecidos precisam ser rejeitados")


def test_unavailable_optional_endpoint_has_explicit_capability_status():
    stats = fetch_zepp_data._stream_stats_entry(
        "food", {"items": [], "error": "endpoint_unavailable", "error_code": "404", "unavailable": True}
    )
    assert stats["status"] == "unavailable"
    assert stats["error_code"] == "404"


def test_empty_successful_optional_endpoint_is_no_data():
    stats = fetch_zepp_data._stream_stats_entry("food", {"items": [], "error": None})
    assert stats["status"] == "no_data"
    assert stats["error_code"] is None


def test_optional_event_collection_calls_only_explicitly_enabled_flows(monkeypatch):
    calls: list[tuple[str, str]] = []

    def user_events(preset, *_args, **_kwargs):
        calls.append(("user", preset))
        return {"items": []}

    def v2_events(preset, *_args, **_kwargs):
        calls.append(("v2", preset))
        return {"items": []}

    monkeypatch.setattr(fetch_zepp_data, "_fetch_user_events_chunks", user_events)
    monkeypatch.setattr(fetch_zepp_data, "_fetch_v2_events_chunks", v2_events)
    assert fetch_zepp_data._fetch_optional_event_streams(set(), "a", "b", "UTC") == {}
    result = fetch_zepp_data._fetch_optional_event_streams(
        {"food", "charge_insight"}, "a", "b", "UTC",
    )
    assert set(result) == {"food", "charge_insight"}
    assert calls == [("v2", "food"), ("v2", "charge-insight")]


def test_optional_failure_does_not_prevent_other_streams(monkeypatch):
    calls = []

    def user_events(preset, *_args, **_kwargs):
        calls.append(("user", preset))
        return {"items": [{"timestamp": "synthetic"}], "error": None}

    def v2_events(preset, *_args, **_kwargs):
        calls.append(("v2", preset))
        if preset == "food":
            raise TimeoutError("synthetic timeout")
        return {"items": [{"timestamp": "synthetic"}], "error": None}

    monkeypatch.setattr(fetch_zepp_data, "_fetch_user_events_chunks", user_events)
    monkeypatch.setattr(fetch_zepp_data, "_fetch_v2_events_chunks", v2_events)

    result = fetch_zepp_data._fetch_optional_event_streams(
        {"food", "charge_insight"}, "a", "b", "UTC",
    )

    assert result["food"]["error_code"] == "optional_fetch_failed"
    assert len(result["charge_insight"]["items"]) == 1
    assert calls == [("v2", "food"), ("v2", "charge-insight")]


def test_authentication_failure_still_stops_optional_collection(monkeypatch):
    def auth_failure(*_args, **_kwargs):
        raise fetch_zepp_data.ZeppAuthenticationError("authentication rejected")

    monkeypatch.setattr(fetch_zepp_data, "_fetch_v2_events_chunks", auth_failure)

    try:
        fetch_zepp_data._fetch_optional_event_streams({"food", "charge_insight"}, "a", "b", "UTC")
    except fetch_zepp_data.ZeppAuthenticationError:
        pass
    else:
        raise AssertionError("A falha de autenticação deve interromper a coleta automática")


def test_zepp_cron_fetch_only_skips_legacy_workbook_and_reports(monkeypatch):
    original_config = os.environ.get("ZEPP_CONFIG")
    monkeypatch.setenv("ZEPP_CONFIG", original_config or "")
    monkeypatch.syspath_prepend(str(SCRIPTS))
    zepp_cron = importlib.import_module("zepp_cron")
    monkeypatch.setattr(sys, "argv", ["zepp_cron.py", "--fetch-only", "--days", "2"])
    monkeypatch.setattr(zepp_cron, "check_config", lambda: True)
    fetch = patch.object(zepp_cron, "fetch_all_data", return_value={})
    workbook_record = patch.object(zepp_cron, "build_zepp_daily_record")
    workbook_write = patch.object(zepp_cron, "upsert_daily_record")
    summary = patch.object(zepp_cron, "generate_summary")

    with fetch as fetch_mock, workbook_record as record_mock, workbook_write as write_mock, summary as summary_mock:
        zepp_cron.main()

    fetch_mock.assert_called_once_with(days=2, mode="incremental", enabled_streams=None)
    record_mock.assert_not_called()
    write_mock.assert_not_called()
    summary_mock.assert_not_called()


def test_event_day_collector_splits_large_windows():
    calls: list[tuple[str, str]] = []

    def fake_run(_command: str, *_args: str) -> dict:
        args = list(_args)
        start = args[args.index("--start") + 1]
        end = args[args.index("--end") + 1]
        calls.append((start, end))
        if start[:10] == "2026-08-01" and end[:10] == "2026-08-03":
            return {"items": [{"timestamp": str(i)} for i in range(999)]}
        return {"items": [{"timestamp": f"{start}-{i}"} for i in range(2)]}

    with patch.object(fetch_zepp_data, "run_zepp_cmd", side_effect=fake_run):
        result = fetch_zepp_data._fetch_user_events_day_chunks(
            "spo2-odi", "2026-08-01T00:00:00", "2026-08-06T23:59:59", "UTC"
        )
    assert result["collection_complete"] is True
    assert len(result["items"]) == 6
    assert len(calls) == 4


def test_event_day_collector_marks_saturated_single_day_incomplete():
    def fake_run(_command: str, *_args: str) -> dict:
        return {"items": [{"timestamp": str(i)} for i in range(999)]}

    with patch.object(fetch_zepp_data, "run_zepp_cmd", side_effect=fake_run):
        result = fetch_zepp_data._fetch_user_events_day_chunks(
            "spo2-odi", "2026-08-01T00:00:00", "2026-08-01T23:59:59", "UTC"
        )
    assert result["collection_complete"] is False
    assert len(result["items"]) == 999


def test_user_events_are_fetched_in_seven_day_chunks():
    ranges: list[tuple[str, str]] = []

    def fake_run(_command: str, *_args: str) -> dict:
        args = list(_args)
        ranges.append((args[args.index("--start") + 1], args[args.index("--end") + 1]))
        return {"items": [{"timestamp": str(len(ranges))}]}

    with patch.object(fetch_zepp_data, "run_zepp_cmd", side_effect=fake_run):
        result = fetch_zepp_data._fetch_user_events_chunks(
            "spo2", "2026-08-01T00:00:00", "2026-08-14T23:59:59", "UTC"
        )
    assert len(ranges) == 2
    assert len(result["items"]) == 2
    assert result["collection_complete"] is True


def test_v2_event_limit_is_split_until_each_window_is_complete():
    calls = []

    def fake_run(_command: str, *_args: str) -> dict:
        args = list(_args)
        start = args[args.index("--start") + 1]
        end = args[args.index("--end") + 1]
        calls.append((start, end))
        count = 3 if start[:10] != end[:10] else 1
        return {"items": [{"timestamp": f"{start}-{i}"} for i in range(count)]}

    with patch.object(fetch_zepp_data, "run_zepp_cmd", side_effect=fake_run):
        result = fetch_zepp_data._fetch_v2_events_chunks(
            "hrv-rmssd", "2026-08-01T00:00:00", "2026-08-10T23:59:59", "UTC", limit=3
        )
    assert result["collection_complete"] is True
    assert len(result["items"]) == 10
    assert len(calls) > 2


def test_workout_history_uses_track_id_windows_when_capped():
    calls = []

    def fake_run(_command: str, *_args: str) -> dict:
        args = list(_args)
        lo = int(args[args.index("--start-track-id") + 1])
        hi = int(args[args.index("--stop-track-id") + 1])
        calls.append((lo, hi))
        return {"data": {"summary": [{"trackid": str(track)} for track in range(lo, hi + 1)]}}

    with patch.object(fetch_zepp_data, "run_zepp_cmd", side_effect=fake_run):
        result = fetch_zepp_data._fetch_workout_history_chunks(1, 8, limit=4)
    assert result["collection_complete"] is True
    assert [item["trackid"] for item in result["data"]["summary"]] == [str(value) for value in range(1, 9)]
    assert len(calls) > 1


def test_zepp_client_events_omits_subtype_for_food_and_keeps_it_for_others():
    cli_dir = ROOT / "integrations" / "zepp" / "zepp-health-cli"
    if str(cli_dir) not in sys.path:
        sys.path.insert(0, str(cli_dir))
    import zepp_health

    client = zepp_health.ZeppClient("tok", "uid")
    captured: list[tuple[str, dict]] = []

    def fake_get_json(path: str, params: dict):
        captured.append((path, params))
        return {"items": []}

    with patch.object(client, "get_json", side_effect=fake_get_json):
        event_type, sub_type = zepp_health._EVENT_PRESETS["food"]
        client.events(event_type, sub_type, 1000, 2000)
        client.events("readiness", "watch_score", 1000, 2000)

    assert captured[0][0] == "/v2/users/me/events"
    assert captured[0][1]["eventType"] == "Food"
    assert "subType" not in captured[0][1]
    assert captured[1][1]["subType"] == "watch_score"


def test_workout_details_always_uses_run_route_and_unblocks_legacy_pending(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(fetch_zepp_data, "DATA_DIR", tmp_path)
    (tmp_path / "workout_details.json").write_text(
        '{"items":[{"timestamp":"1795000001","trackid":"1795000001","sport":"strength","source":"run.huami.com","status":"pending","last_error":"detail_fetch_failed"}]}',
        encoding="utf-8",
    )
    sport_flags: list[tuple[str, str]] = []

    def fake_cmd(subcommand: str, *args: str):
        arg_list = list(args)
        if subcommand == "workout-detail":
            track = arg_list[arg_list.index("--track-id") + 1]
            sport = arg_list[arg_list.index("--sport") + 1]
            sport_flags.append((track, sport))
            return {"data": {"trackid": track, "lap": ""}}
        if subcommand == "run-history":
            return {"data": {"summary": [
                {"trackid": "1795000001", "type": 52, "source": "run.huami.com"},
                {"trackid": "1795000002", "type": 6, "source": "run.huami.com"},
            ]}}
        if subcommand == "band-data":
            return {"data": []}
        return {"items": []}

    with (
        patch.object(fetch_zepp_data, "run_zepp_cmd", side_effect=fake_cmd),
        patch.object(fetch_zepp_data, "archive_snapshot_payloads", return_value=0),
    ):
        res = fetch_zepp_data.fetch_all_data(days=2, mode="custom", enabled_streams={"workout_details"})

    assert ("1795000001", "run") in sport_flags
    assert ("1795000002", "run") in sport_flags
    items_by_id = {item["trackid"]: item for item in res["workout_details"]["items"]}
    assert items_by_id["1795000001"]["status"] == "complete"
    assert items_by_id["1795000001"]["sport_code"] == 52
    assert items_by_id["1795000002"]["sport_code"] == 6
    assert "last_error" not in items_by_id["1795000001"]


def test_backfill_workout_details_checkpoints_and_preserves_auth_boundary(tmp_path: Path):
    import json as _json
    import requests

    (tmp_path / "workout_history.json").write_text(
        _json.dumps({
            "data": {
                "summary": [
                    {"trackid": "1795000010", "type": 52, "source": "run.huami.com"},
                    {"trackid": "1795000020", "type": 6, "source": "run.huami.com"},
                    {"trackid": "1795000030", "type": 1, "source": "run.huami.com"},
                ]
            }
        }),
        encoding="utf-8",
    )
    (tmp_path / "workout_details.json").write_text(
        _json.dumps({
            "items": [
                {"timestamp": "1795000010", "trackid": "1795000010", "sport": "run", "sport_code": 52, "status": "pending", "last_error": "detail_fetch_failed"},
            ]
        }),
        encoding="utf-8",
    )

    calls: list[tuple[str, str, str]] = []

    class FakeClient:
        def sport_detail(self, track_id: str, sport: str = "run", source: str = ""):
            calls.append((track_id, sport, source))
            if track_id == "1795000020":
                resp = requests.Response()
                resp.status_code = 401
                raise requests.HTTPError("unauthorized", response=resp)
            return {"data": {"trackid": track_id, "lap": ""}}

    # Without retry_failed, 1795000010 is skipped; newest 1795000030 succeeds, then 1795000020 stops with auth error after saving 1795000030!
    try:
        fetch_zepp_data.backfill_workout_details(
            tmp_path, checkpoint_every=1, delay_seconds=0.0, retry_failed=False, client=FakeClient()
        )
    except fetch_zepp_data.ZeppAuthenticationError:
        pass
    else:
        raise AssertionError("Esperava interrupção em HTTP 401")

    assert calls == [("1795000030", "run", "run.huami.com"), ("1795000020", "run", "run.huami.com")]
    saved = _json.loads((tmp_path / "workout_details.json").read_text(encoding="utf-8"))
    by_track = {item["trackid"]: item for item in saved["items"]}
    assert by_track["1795000030"]["status"] == "complete"
    assert by_track["1795000030"]["sport_code"] == 1
    assert by_track["1795000010"]["status"] == "pending"

    class OkClient:
        def sport_detail(self, track_id: str, sport: str = "run", source: str = ""):
            return {"data": {"trackid": track_id, "lap": ""}}

    summary = fetch_zepp_data.backfill_workout_details(
        tmp_path, checkpoint_every=1, delay_seconds=0.0, retry_failed=True, client=OkClient()
    )
    assert summary["processed"] == 2
    assert summary["completed"] == 2
    assert summary["remaining_pending"] == 0
    assert summary["collection_complete"] is True
