"""Durable, account-scoped processing of Google Health deletion notifications."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import tempfile
from typing import TYPE_CHECKING

from longevidade.integrations.google_health.registry import GoogleHealthDataTypeRegistry

if TYPE_CHECKING:
    from longevidade.db.repository import LongevityRepository


def _account_key(user_id: str) -> str:
    return hashlib.sha256(user_id.encode()).hexdigest()


def _queue_dir(db_path: Path) -> Path:
    return db_path.with_suffix(".google-deletions")


def queue_deletions(db_path: Path, user_id: str, events: list[dict]) -> None:
    """Persist each notification before acquiring the shared sync lock."""
    if not user_id or not events:
        return
    directory = _queue_dir(db_path)
    directory.mkdir(parents=True, exist_ok=True)
    for event in events:
        if not GoogleHealthDataTypeRegistry.is_webhook_supported(str(event.get("dataType") or "")):
            continue
        data = json.dumps({"account": _account_key(user_id), "event": event}, sort_keys=True).encode()
        target = directory / (hashlib.sha256(data).hexdigest() + ".json")
        with tempfile.NamedTemporaryFile(dir=directory, delete=False) as temp:
            temp.write(data)
            temp.flush()
            os.fsync(temp.fileno())
            temporary = Path(temp.name)
        try:
            os.replace(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)


def _physical(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return stamp.astimezone(timezone.utc) if stamp.tzinfo else None


def _interval_ids(repo: LongevityRepository, client, event: dict) -> set[str] | None:
    from longevidade.integrations.google_health.client import _build_raw_point

    kind = event["dataType"]
    # Session identifiers and civil-day aggregates need their own identities.
    if kind in {"sleep", "exercise"} or kind.startswith("daily-"):
        return None
    scopes = getattr(getattr(client, "credentials", None), "scopes", None) or []
    if not GoogleHealthDataTypeRegistry.is_scope_authorized_for_type(kind, scopes):
        return None
    intervals = event.get("intervals") or []
    if not intervals:
        return None
    candidates = set()
    with repo._get_connection() as conn:
        rollups = set()
        for row in conn.execute("""SELECT raw_json FROM health_data_points WHERE provider='daily_projection'
                AND json_extract(raw_json,'$.source')='GoogleHealthAPI'
                AND json_extract(raw_json,'$.method') LIKE '%:daily_rollup%'"""):
            rollups.update(json.loads(row[0]).get("source_points") or [])
    for interval in intervals:
        physical = interval.get("physicalTimeInterval") or {}
        start = _physical(physical.get("startTime") or interval.get("startTime"))
        end = _physical(physical.get("endTime") or interval.get("endTime"))
        if not start or not end or not timedelta(0) < end - start <= timedelta(days=31):
            return None
        with repo._get_connection() as conn:
            rows = conn.execute("""SELECT id,start_time,end_time FROM health_data_points
                WHERE provider='google_health' AND data_type=? AND substr(id,1,16) != 'google-revision:'""",
                (kind,)).fetchall()
        for row in rows:
            stamp = _physical(row["start_time"])
            finish = _physical(row["end_time"])
            if stamp is None:
                return None
            if stamp < start and finish is None:
                return None
            if stamp >= end or (stamp < start and finish <= start):
                continue
            if row["id"] in rollups:
                # A daily aggregate is absent from the raw list by definition.
                return None
            if not row["id"].startswith(f"google_health_{kind}_"):
                # Identifiable records need an explicit record ID or individual verification.
                return None
            candidates.add(row["id"])
    if not candidates:
        return set()
    # A time-filtered list may omit points with different interval semantics. Compare
    # against the complete, paginated type listing before removing local hashes.
    points, error = client.fetch_data_points(kind)
    if error:
        return None
    remote = {_build_raw_point(kind, point)["id"] for point in points}
    return candidates - remote


def process_deletions(repo: LongevityRepository, client) -> int:
    """Run under the shared sync lock. Retain failed or unverified requests for retry."""
    user_id = getattr(getattr(client, "credentials", None), "health_user_id", None)
    directory = _queue_dir(repo.db_path)
    if not directory.is_dir():
        return 0
    if not user_id:
        return sum(1 for _ in directory.glob("*.json"))
    pending = 0
    for path in sorted(directory.glob("*.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            if payload.get("account") != _account_key(user_id):
                pending += 1
                continue
            event = payload["event"]
            kind = event.get("dataType")
            if not isinstance(kind, str) or not GoogleHealthDataTypeRegistry.is_webhook_supported(kind):
                pending += 1
                continue
            record = event.get("recordId")
            ids = {str(record)} if record else _interval_ids(repo, client, event)
            if ids is None:
                pending += 1
                continue
            repo.delete_google_records(kind, ids, tombstone=True)
            path.unlink(missing_ok=True)
        except (OSError, ValueError, KeyError, TypeError):
            pending += 1
    return pending
