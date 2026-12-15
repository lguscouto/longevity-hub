"""Reconciliação coordenada, precedida de backup verificável."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
import sqlite3

from longevidade.backup import create_backup, verify_backup
from longevidade.sync_lock import file_sync_lock

_TRACKED_BACKFILL_SOURCES = ("workouts", "lab_results", "supplement_stack")


def needs_timeline_reconcile(db_path: Path) -> bool:
    """Verifica em modo somente leitura se a projeção health_events exige reconciliação."""
    path = Path(db_path)
    if not path.is_file():
        return False

    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=5.0)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            "SELECT source_type, status, updated_at FROM health_events_backfill_state;"
        ).fetchall()
        states = {str(row["source_type"]): dict(row) for row in rows}
        if any(
            source not in states or states[source].get("status") != "completed"
            for source in _TRACKED_BACKFILL_SOURCES
        ):
            return True

        timestamps = [
            str(states[source]["updated_at"])
            for source in _TRACKED_BACKFILL_SOURCES
            if states[source].get("updated_at")
        ]
        if len(timestamps) < len(_TRACKED_BACKFILL_SOURCES):
            return True
        last_reconciled_at = min(timestamps)

        source_checks = (
            ("workouts", "workout", "MAX(COALESCE(updated_at, created_at))"),
            ("lab_results", "lab_result", "MAX(created_at)"),
            ("supplement_stack", "supplement_stack", "MAX(created_at)"),
        )
        for table_name, event_source_type, latest_expr in source_checks:
            src_count, src_latest = conn.execute(
                f"SELECT COUNT(*), {latest_expr} FROM {table_name};"
            ).fetchone()
            ev_count = conn.execute(
                "SELECT COUNT(*) FROM health_events WHERE source_type = ?;",
                (event_source_type,),
            ).fetchone()[0]
            if src_count != ev_count:
                return True
            if src_latest and str(src_latest) > last_reconciled_at:
                return True

        has_manual = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='manual_entries';"
        ).fetchone()
        if has_manual:
            manual_count, manual_latest = conn.execute(
                "SELECT COUNT(*), MAX(created_at) FROM manual_entries;"
            ).fetchone()
            ev_manual_count = conn.execute(
                "SELECT COUNT(*) FROM health_events WHERE source_type = 'manual_entry';"
            ).fetchone()[0]
            if manual_count != ev_manual_count:
                return True
            if manual_latest and str(manual_latest) > last_reconciled_at:
                return True

        return False
    except sqlite3.Error:
        return True
    finally:
        conn.close()


def reconcile_with_backup(
    service,
    db_path: Path,
    *,
    lock_owner: str = "timeline_reconcile",
):
    db_path = Path(db_path)
    with file_sync_lock(
        lock_path=db_path.parent / "sync.lock",
        timeout_seconds=0.1,
        owner=lock_owner,
    ):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        archive = db_path.parent / "backups" / f"longevity_backup_{timestamp}.zip"
        create_backup(db_path, archive, notes="Backup anterior à reconciliação da linha do tempo")
        verify_backup(archive)
        return service.reconcile()
