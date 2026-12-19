"""Identity and immutable versions of Google Health data points."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from typing import Any


REVISION_PREFIX = "google-revision:"


def logical_key(record_id: str) -> str:
    if record_id.startswith(REVISION_PREFIX):
        return record_id.split(":", 2)[1]
    return hashlib.sha256(record_id.encode()).hexdigest()


def deleted_key(data_type: str, record_id: str) -> str:
    """Identify a resource by type and final name segment across API name formats."""
    identity = f"{data_type}\0{record_id.rsplit('/', 1)[-1]}"
    return "google-deleted:" + hashlib.sha256(identity.encode()).hexdigest()


def _content_hash(point: dict[str, Any]) -> str:
    raw = point.get("raw_json") or "{}"
    try:
        raw = json.loads(raw)
    except (TypeError, ValueError):
        pass
    return hashlib.sha256(json.dumps(raw, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()


def prepare_google_versions(conn: sqlite3.Connection, points: list[dict]) -> tuple[list[dict], dict[str, str], set[str], set[str]]:
    """Keep the first point immutable and assign content-addressed IDs to revisions."""
    prepared, remap = [], {}
    superseded, activated = set(), set()
    google_ids = [str(p["id"]) for p in points if p.get("provider") == "google_health"]
    existing = {}
    for offset in range(0, len(google_ids), 500):
        chunk = google_ids[offset:offset + 500]
        slots = ",".join("?" for _ in chunk)
        existing.update({row["id"]: dict(row) for row in conn.execute(
            f"SELECT * FROM health_data_points WHERE id IN ({slots})", chunk
        )})
    states = {}
    deleted = set()
    deletion_keys = [deleted_key(str(p.get("data_type") or ""), str(p["id"]))
                     for p in points if p.get("provider") == "google_health"]
    for offset in range(0, len(deletion_keys), 500):
        chunk = deletion_keys[offset:offset + 500]
        slots = ",".join("?" for _ in chunk)
        deleted.update(row[0] for row in conn.execute(
            f"SELECT id FROM health_data_points WHERE id IN ({slots}) AND provider='google_health_deleted'", chunk
        ))
    for offset in range(0, len(google_ids), 500):
        chunk = ["google-current:" + logical_key(key) for key in google_ids[offset:offset + 500]]
        slots = ",".join("?" for _ in chunk)
        states.update({row["id"]: json.loads(row["raw_json"])["active_id"] for row in conn.execute(
            f"SELECT id,raw_json FROM health_data_points WHERE id IN ({slots}) AND provider='google_health_state'", chunk
        )})
    for point in points:
        record_id = str(point["id"])
        if (point.get("provider") == "google_health"
                and deleted_key(str(point.get("data_type") or ""), record_id) in deleted):
            # A delayed list response must not resurrect a confirmed deletion.
            remap[record_id] = "google-deleted-unavailable:" + logical_key(record_id)
            continue
        old = existing.get(record_id) if point.get("provider") == "google_health" else None
        version = dict(point)
        if old and old["provider"] == "google_health" and _content_hash(old) != _content_hash(point):
            version["id"] = f"{REVISION_PREFIX}{logical_key(record_id)}:{_content_hash(point)}"
        if point.get("provider") == "google_health":
            state_id = "google-current:" + logical_key(record_id)
            active = states.get(state_id, record_id if old else None)
            if active is not None and active != version["id"]:
                superseded.add(active)
                activated.add(version["id"])
                conn.execute("""INSERT OR REPLACE INTO health_data_points
                    (id,provider,data_type,recorded_at,raw_json,updated_at) VALUES (?,?,?,?,?,CURRENT_TIMESTAMP)""",
                    (state_id, "google_health_state", point.get("data_type"), point.get("recorded_at"),
                     json.dumps({"active_id": version["id"]})))
                states[state_id] = version["id"]
        remap[record_id] = version["id"]
        prepared.append(version)
    return prepared, remap, superseded, activated
