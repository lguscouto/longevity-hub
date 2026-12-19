from __future__ import annotations

import json
import sqlite3
import sys
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from longevidade.db.repository import LongevityRepository
from longevidade.db.schema import initialize_db
import scripts.reconcile_zepp_history as reconcile


def test_zepp_hrv_reconciliation_applies_and_rolls_back_in_temporary_database(tmp_path, monkeypatch, capsys):
    db_path = tmp_path / "isolated.sqlite3"
    initialize_db(db_path)
    repo = LongevityRepository(db_path)
    day = "2026-08-01"
    repo.upsert_daily_metric({"date_ref": day, "hrv_ms": 31.0, "hrv_method": "Zepp_sleep_summary",
                              "hrv_source": "readiness/watch_score.sleepHRV", "source": "Zepp"})
    repo.save_daily_metric_quality([{
        "date_ref": day, "metric_key": "hrv_ms", "source": "Zepp", "quality_status": "not_verifiable",
        "sample_count": 1, "warnings": [], "coverage_pct": None,
        "observed_at": "2026-08-02T00:00:00+00:00",
    }])

    scripts_dir = tmp_path / "integrations" / "zepp" / "scripts"
    data_dir = tmp_path / "integrations" / "zepp" / "data"
    scripts_dir.mkdir(parents=True)
    data_dir.mkdir(parents=True)
    (scripts_dir / "health_metrics.py").write_text(
        "from zoneinfo import ZoneInfo\nAPP_TIMEZONE=ZoneInfo('America/Sao_Paulo')\n",
        encoding="utf-8",
    )
    stamp = int(datetime(2026, 8, 1, 12, 0, tzinfo=ZoneInfo("America/Sao_Paulo")).timestamp())
    (data_dir / "hrv.json").write_text(json.dumps({"items": [{
        "timestamp": stamp,
        "value": {"startTime": stamp, "samples": [{"s": 0, "hrv": 42}]},
    }]}), encoding="utf-8")

    @contextmanager
    def fake_lock(*_args, **_kwargs):
        yield tmp_path / "sync.lock"

    monkeypatch.setattr(reconcile, "ROOT", tmp_path)
    monkeypatch.setattr(reconcile, "get_db_path", lambda: db_path)
    monkeypatch.setattr(reconcile, "create_verified_backup", lambda *_args: None)
    monkeypatch.setattr(reconcile, "file_sync_lock", fake_lock)
    monkeypatch.setattr(reconcile, "_record", lambda _data_dir, _ref: (42.0, "RMSSD_mean"))

    monkeypatch.setattr(sys, "argv", ["reconcile_zepp_history.py", "--start", day, "--end", day, "--apply"])
    assert reconcile.main() == 0
    applied = json.loads(capsys.readouterr().out)
    assert applied["changes"][0]["new_value"] == 42.0
    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT hrv_ms FROM daily_metrics WHERE date_ref=?", (day,)).fetchone()[0] == 42.0
        reconciliation_id = conn.execute("SELECT id FROM zepp_reconciliation_log").fetchone()[0]

    monkeypatch.setattr(sys, "argv", ["reconcile_zepp_history.py", "--rollback", reconciliation_id])
    assert reconcile.main() == 0
    assert json.loads(capsys.readouterr().out)["status"] == "reverted"
    current = repo.get_daily_metric_by_date(day)
    assert current["hrv_ms"] == 31.0
    assert current["hrv_method"] == "Zepp_sleep_summary"
    quality = next(item for item in repo.get_daily_metric_quality(day) if item["metric_key"] == "hrv_ms")
    assert quality["source"] == "Zepp"


def test_reconciliation_refuses_rollback_after_later_value_change(tmp_path, monkeypatch, capsys):
    db_path = tmp_path / "isolated.sqlite3"
    initialize_db(db_path)
    repo = LongevityRepository(db_path)
    day = "2026-08-01"
    repo.upsert_daily_metric({"date_ref": day, "hrv_ms": 31.0, "hrv_method": "Zepp_sleep_summary",
                              "hrv_source": "readiness/watch_score.sleepHRV", "source": "Zepp"})
    repo.save_daily_metric_quality([{
        "date_ref": day, "metric_key": "hrv_ms", "source": "Zepp", "quality_status": "not_verifiable",
        "sample_count": 1, "warnings": [], "coverage_pct": None,
        "observed_at": "2026-08-02T00:00:00+00:00",
    }])
    scripts_dir = tmp_path / "integrations" / "zepp" / "scripts"
    data_dir = tmp_path / "integrations" / "zepp" / "data"
    scripts_dir.mkdir(parents=True)
    data_dir.mkdir(parents=True)
    (scripts_dir / "health_metrics.py").write_text("from zoneinfo import ZoneInfo\nAPP_TIMEZONE=ZoneInfo('UTC')\n", encoding="utf-8")
    stamp = int(datetime(2026, 8, 1, 12, 0, tzinfo=ZoneInfo("UTC")).timestamp())
    (data_dir / "hrv.json").write_text(json.dumps({"items": [{"timestamp": stamp, "value": {"startTime": stamp, "samples": [{"s": 0, "hrv": 42}]}}]}), encoding="utf-8")

    @contextmanager
    def fake_lock(*_args, **_kwargs):
        yield tmp_path / "sync.lock"

    monkeypatch.setattr(reconcile, "ROOT", tmp_path)
    monkeypatch.setattr(reconcile, "get_db_path", lambda: db_path)
    monkeypatch.setattr(reconcile, "create_verified_backup", lambda *_args: None)
    monkeypatch.setattr(reconcile, "file_sync_lock", fake_lock)
    monkeypatch.setattr(reconcile, "_record", lambda _data_dir, _ref: (42.0, "RMSSD_mean"))
    monkeypatch.setattr(sys, "argv", ["reconcile_zepp_history.py", "--start", day, "--end", day, "--apply"])
    assert reconcile.main() == 0
    output = json.loads(capsys.readouterr().out)
    with sqlite3.connect(db_path) as conn:
        reconciliation_id = conn.execute("SELECT id FROM zepp_reconciliation_log").fetchone()[0]
        conn.execute("UPDATE daily_metrics SET hrv_ms=45 WHERE date_ref=?", (day,))

    monkeypatch.setattr(sys, "argv", ["reconcile_zepp_history.py", "--rollback", reconciliation_id])
    import pytest
    with pytest.raises(RuntimeError, match="alterado depois"):
        reconcile.main()


def test_reconciliation_restores_all_quality_fields_and_guards_provenance(tmp_path, monkeypatch, capsys):
    db = tmp_path / "isolated.sqlite3"
    initialize_db(db)
    repo = LongevityRepository(db)
    day = "2026-08-01"
    repo.upsert_daily_metric({"date_ref": day, "hrv_ms": 30, "source": "Zepp",
                              "hrv_method": "old", "hrv_source": "old"})
    repo.save_daily_metric_quality([{
        "date_ref": day, "metric_key": "hrv_ms", "source": "Zepp", "quality_status": "not_verifiable",
        "method": "old", "device_id": "test-device", "original_reference": "old-reference",
        "parser_version": "old-version", "warnings": ["old warning"],
    }])
    with sqlite3.connect(db) as conn:
        before = conn.execute("SELECT * FROM daily_metric_quality WHERE date_ref=?", (day,)).fetchone()
    @contextmanager
    def fake_lock(*_args, **_kwargs):
        yield tmp_path / "sync.lock"
    monkeypatch.setattr(reconcile, "ROOT", tmp_path)
    monkeypatch.setattr(reconcile, "get_db_path", lambda: db)
    monkeypatch.setattr(reconcile, "create_verified_backup", lambda *_args: None)
    monkeypatch.setattr(reconcile, "file_sync_lock", fake_lock)
    monkeypatch.setattr(reconcile, "_affected_hrv_dates", lambda *_args: {day})
    monkeypatch.setattr(reconcile, "_record", lambda *_args: (42, "RMSSD_mean"))
    monkeypatch.setattr(sys, "argv", ["reconcile", "--start", day, "--end", day, "--apply"])
    assert reconcile.main() == 0
    capsys.readouterr()
    with sqlite3.connect(db) as conn:
        identifier = conn.execute("SELECT id FROM zepp_reconciliation_log").fetchone()[0]
        assert conn.execute("SELECT method FROM daily_metric_quality").fetchone()[0] == "RMSSD_mean"
    monkeypatch.setattr(sys, "argv", ["reconcile", "--rollback", identifier])
    assert reconcile.main() == 0
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT * FROM daily_metric_quality WHERE date_ref=?", (day,)).fetchone() == before
