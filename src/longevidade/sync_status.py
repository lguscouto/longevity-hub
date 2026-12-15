"""Persisted synchronization progress in the existing pipeline history."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
import logging
from pathlib import Path
import sqlite3
from typing import Any

from longevidade.db.repository import LongevityRepository
from longevidade.sync_lock import SyncLockTimeoutError, file_sync_lock, read_sync_lock_owner

_SOURCE_LABELS = {
    "zepp": "Zepp",
    "google_health": "Google Health",
    "hevy": "Hevy",
}


SOURCES = {
    "zepp": ("Zepp",),
    "google_health": ("GoogleHealthAPI", "GoogleHealth"),
    "hevy": ("Hevy",),
}
_RUN = "SyncState:run"
_LOCK = "SyncState:lock"
_SUCCESS = ("success", "no_new_data", "SUCESSO", "ok")
_RECOVERY = {
    "error": "retry",
    "partial": "retry",
    "interrupted": "retry",
    "lock_busy": "wait",
    "running": "wait",
    "not_configured": "configure",
}
_DISPLAY = {"success": "completed", "no_new_data": "completed", "not_configured": "skipped", "interrupted": "error"}
_LOGGER = logging.getLogger(__name__)


def sync_outcome(result: Mapping[str, Any] | int | None) -> str:
    if isinstance(result, int):
        return "success" if result > 0 else "no_new_data"
    if result is None:
        return "not_configured"
    outcome = result.get("outcome")
    if outcome in ("success", "partial", "error", "no_new_data", "not_configured"):
        return outcome
    if result.get("exception_type") == "MISSING_CONFIGURATION":
        return "not_configured"
    status = str(result.get("status", "")).lower()
    if status in {"not_configured", "skipped"}:
        return "not_configured"
    if status in {"erro", "error"}:
        return "error"
    if status in {"aviso", "warning", "partial"} or result.get("warnings") or result.get("exception_type") == "ADVERTENCIA":
        return "partial"
    if status in {"sucesso", "ok", "success", "no_new_data"}:
        if any(result.get(field) for field in ("records_inserted", "records_updated", "workouts_inserted", "raw_inserted")):
            return "success"
        return "no_new_data"
    return "error"


def aggregate_sync(outcomes: list[str]) -> str:
    effective = set(outcomes) - {"not_configured"}
    if not effective:
        return "not_configured"
    if effective == {"error"}:
        return "error"
    if effective & {"partial", "error"}:
        return "partial"
    return "success" if "success" in effective else "no_new_data"


class SyncRun:
    def __init__(self, repo: LongevityRepository, origin: str):
        self.repo = repo
        self.origin = origin
        self.outcomes: dict[str, str] = {}

    def start(self, source: str) -> None:
        self.outcomes[source] = "running"
        self.repo.log_pipeline_run(f"SyncState:{source}", 0, "running", self.origin)

    def finish(self, source: str, result: Mapping[str, Any] | int | None) -> str:
        outcome = sync_outcome(result)
        self.outcomes[source] = outcome
        count = result.get("records_inserted", 0) if isinstance(result, Mapping) else result
        self.repo.log_pipeline_run(f"SyncState:{source}", count if isinstance(count, int) else 0, outcome, self.origin)
        return outcome

    @property
    def outcome(self) -> str:
        return aggregate_sync(list(self.outcomes.values()))


@contextmanager
def track_sync(repo: LongevityRepository, origin: str) -> Iterator[SyncRun]:
    run = SyncRun(repo, origin)
    repo.log_pipeline_run(_RUN, 0, "running", origin)
    try:
        yield run
    except BaseException:
        for source, state in list(run.outcomes.items()):
            if state == "running":
                run.finish(source, {"status": "error"})
        repo.log_pipeline_run(_RUN, 0, "error", origin)
        raise
    else:
        repo.log_pipeline_run(_RUN, 0, run.outcome, origin)


def record_sync_contention(db_path: Path, origin: str) -> None:
    if db_path.is_file():
        try:
            LongevityRepository(db_path).log_pipeline_run(_LOCK, 0, "lock_busy", origin, busy_timeout_ms=100)
        except sqlite3.Error:
            _LOGGER.warning("Não foi possível registrar a tentativa com lock ocupado.")


def _saved_outcome(row: dict | None) -> str | None:
    if row is None:
        return None
    state = row["status"]
    if state in ("SUCESSO", "ok"):
        return "success" if row["records_inserted"] else "no_new_data"
    return {"ERRO": "error", "AVISO": "partial"}.get(state, state)


def get_sync_snapshot(repo: LongevityRepository, *, live_details: bool = False) -> dict[str, Any]:
    run_names = (_RUN, "SyncAll", "ScheduledSync")
    overall = repo.get_latest_pipeline_event(run_names)
    active = False
    state = _saved_outcome(overall)
    lock_path = Path(repo.db_path).parent / "sync.lock"
    if state == "running":
        try:
            with file_sync_lock(lock_path=lock_path, timeout_seconds=0):
                # The writer may have finished between our read and the lock probe.
                overall = repo.get_latest_pipeline_event(run_names)
                state = _saved_outcome(overall)
                if state == "running":
                    state = "interrupted"
        except SyncLockTimeoutError:
            active = True
    attempt = repo.get_latest_pipeline_event((*run_names, _LOCK))
    last_sync = repo.get_latest_pipeline_event(run_names, (*_SUCCESS, "partial", "AVISO"))
    last_start = repo.get_latest_pipeline_event((_RUN,), ("running",)) if overall and overall["source"] == _RUN else None
    skip_hevy = bool(overall and overall["source"] == _RUN and overall["logs"] == "http-zepp")
    lock_holder = read_sync_lock_owner(lock_path) if active else None
    result: dict[str, Any] = {
        "is_syncing": active, "current_source": None, "source_statuses": {"hevy": "skipped"} if skip_hevy else {},
        "started_at": overall["run_at"] if active else None,
        "last_sync": last_sync["run_at"] if last_sync else None,
        "last_status": "success" if state == "no_new_data" else state,
        "last_error": {
            "error": "Falha na sincronização integrada.",
            "interrupted": "A sincronização anterior foi interrompida.",
        }.get(state),
        "last_attempt": attempt["run_at"] if attempt else None,
        "last_attempt_status": "interrupted" if attempt == overall and state == "interrupted" else _saved_outcome(attempt),
        "lock_holder": lock_holder,
    }
    sources = {}
    interrupted_stages: list[str] = []
    latest_data = repo.get_latest_sync_data() if live_details else {}
    for source, legacy_names in SOURCES.items():
        progress_name = f"SyncState:{source}"
        names = (progress_name, *legacy_names)
        # Importers write their own legacy audit row during collection. Prefer a
        # normalized outcome, with legacy history as a fallback for old databases.
        row = repo.get_latest_pipeline_event(names)
        status = _saved_outcome(row)
        in_run = row is not None and last_start is not None and row["id"] > last_start["id"]
        if status == "running":
            if active and in_run:
                result["current_source"] = source
            else:
                status = "interrupted"
                if in_run:
                    interrupted_stages.append(_SOURCE_LABELS.get(source, source))
        if status is not None and (last_start is None or in_run):
            result["source_statuses"][source] = _DISPLAY.get(status, status)
        if live_details:
            succeeded = repo.get_latest_pipeline_event((progress_name,), _SUCCESS)
            if succeeded is None:
                succeeded = repo.get_latest_pipeline_event(legacy_names, _SUCCESS, older_than_source=progress_name)
            started = repo.get_latest_pipeline_event((progress_name,), ("running",))
            sources[source] = {
                "status": status, "recovery": _RECOVERY.get(status),
                "last_attempt": (started or row)["run_at"] if row else None,
                "last_success": succeeded["run_at"] if succeeded else None,
                "latest_data": latest_data.get(source),
            }
    if state == "interrupted" and interrupted_stages:
        result["last_error"] = f"A sincronização anterior foi interrompida na etapa {', '.join(interrupted_stages)}."
    if live_details:
        result["sources"] = sources
    if active and not result["current_source"]:
        result["current_source"] = "finalizing"
    return result
