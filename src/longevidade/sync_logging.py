"""Logging estruturado, sanitizado e pesquisável para todas as sincronizações."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import os
import re
import threading
from typing import Any

_LOG_WRITE_LOCK = threading.Lock()
_DEFAULT_MAX_READ_BYTES = 512 * 1024

_LINE_RE = re.compile(
    r"^\[(?P<timestamp>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\]\s+"
    r"\[(?P<level>[A-Z]+)\]\s+"
    r"(?:\[(?P<meta>[^\]]+)\]\s+)?(?P<message>.*)$"
)
_META_PAIR_RE = re.compile(r"([a-z_]+)=([^\s\]]+)")
_SENSITIVE_KV_RE = re.compile(
    r"(?i)\b(access_token|refresh_token|client_secret|apptoken|app_token|api_key|authorization|password|secret|code)\s*([=:])\s*([^\s&,;\"']+)"
)
_BEARER_RE = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+")
_PATH_RE = re.compile(
    r"(?:[A-Za-z]:\\|/[a-zA-Z]:[/\\]|\\\\|/Users/|/home/|/tmp/|/var/|/etc/)[^\s\"'()<>|;,]+"
)
_GENERIC_PATH_RE = re.compile(
    r"(/[a-zA-Z]:)?[/\\]{1,2}[^\\/:*?\"<>|\s]+[/\\][^\\/:*?\"<>|\s]+"
)
_IPV4_RE = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
_LONG_TOKEN_RE = re.compile(r"[A-Za-z0-9+/_-]{40,}={0,2}")
_DIVIDER_RE = re.compile(r"^=+$")

_VALID_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
_SAFE_TOKEN_RE = re.compile(r"^[A-Za-z0-9_.:-]+$")


def resolve_sync_log_path(db_path: Path | str | None = None) -> Path:
    """Resolve o arquivo sync.log junto ao banco ativo (isolado em testes)."""
    if db_path is not None:
        return Path(db_path).parent / "sync.log"
    env_db = os.environ.get("LONGEVIDADE_DB_PATH")
    if env_db:
        return Path(env_db).parent / "sync.log"
    hermes_home = os.environ.get("HERMES_HOME")
    if hermes_home:
        return Path(hermes_home) / "data" / "sync.log"
    return Path(__file__).resolve().parents[2] / "data" / "sync.log"


def sanitize_sync_log_text(text: str, *, max_len: int = 320) -> str:
    """Sanitiza mensagens de log removendo caminhos locais, IPs e tokens."""
    if not text:
        return ""
    single_line = " ".join(str(text).replace("\r", " ").replace("\n", " ").split())
    sanitized = _BEARER_RE.sub("Bearer [token]", single_line)
    sanitized = _SENSITIVE_KV_RE.sub(r"\1\2[redacted]", sanitized)
    sanitized = _PATH_RE.sub("[caminho]", sanitized)
    sanitized = _GENERIC_PATH_RE.sub("[caminho]", sanitized)
    sanitized = _IPV4_RE.sub("[ip]", sanitized)
    sanitized = _LONG_TOKEN_RE.sub("[token]", sanitized)
    return sanitized[:max_len]


def _safe_meta_value(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = str(value).strip()
    if not cleaned or not _SAFE_TOKEN_RE.match(cleaned):
        return None
    return cleaned


def append_sync_log(
    db_path: Path | str | None,
    level: str,
    *,
    origin: str,
    event: str,
    message: str,
    source: str | None = None,
    status: str | None = None,
    duration_s: float | None = None,
    error_type: str | None = None,
) -> None:
    """Acrescenta uma linha estruturada e sanitizada em sync.log sem manter handle aberto."""
    normalized_level = str(level or "INFO").upper()
    if normalized_level not in _VALID_LEVELS:
        normalized_level = "INFO"

    meta_parts: list[str] = []
    for key, raw_val in (
        ("origin", origin),
        ("source", source),
        ("event", event),
        ("status", status),
        ("error_type", error_type),
    ):
        safe_val = _safe_meta_value(raw_val)
        if safe_val:
            meta_parts.append(f"{key}={safe_val}")
    if duration_s is not None:
        try:
            meta_parts.append(f"duration_s={float(duration_s):.1f}")
        except (TypeError, ValueError):
            pass

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    meta_block = f"[{' '.join(meta_parts)}] " if meta_parts else ""
    safe_message = sanitize_sync_log_text(message)
    line = f"[{timestamp}] [{normalized_level}] {meta_block}{safe_message}\n"

    log_path = resolve_sync_log_path(db_path)
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with _LOG_WRITE_LOCK:
            with log_path.open("a", encoding="utf-8") as fh:
                fh.write(line)
                fh.flush()
    except OSError:
        # Falha ao escrever arquivo de log nunca deve interromper o fluxo de sincronização.
        return


def _infer_legacy_source(message: str) -> tuple[str | None, str | None]:
    low = message.lower()
    if "zepp" in low:
        return "zepp", None
    if "google health" in low:
        return "google_health", None
    if "hevy" in low:
        return "hevy", None
    if "kdm" in low:
        return "kdm", None
    if "lock" in low or "abortada" in low:
        return "lock", "lock_busy"
    if "sincronização agendada" in low or "sincronizacao agendada" in low:
        return "sync", None
    return None, None


def parse_sync_log_line(raw_line: str) -> dict[str, Any] | None:
    """Converte uma linha de sync.log (estruturada ou legada) em registro sanitizado."""
    text = raw_line.strip()
    if not text:
        return None
    match = _LINE_RE.match(text)
    if not match:
        return None

    message = match.group("message").strip()
    if not message or _DIVIDER_RE.match(message):
        return None

    level = match.group("level").upper()
    meta_raw = match.group("meta") or ""
    meta = dict(_META_PAIR_RE.findall(meta_raw)) if meta_raw else {}

    origin = meta.get("origin")
    source = meta.get("source")
    event = meta.get("event")
    status = meta.get("status")
    error_type = meta.get("error_type")
    duration_s: float | None = None
    if "duration_s" in meta:
        try:
            duration_s = float(meta["duration_s"])
        except ValueError:
            duration_s = None

    if not meta:
        origin = "scheduled"
        inferred_source, inferred_status = _infer_legacy_source(message)
        source = source or inferred_source
        status = status or inferred_status
        if "status: sucesso" in message.lower() or "status=sucesso" in message.lower():
            status = status or "success"
        elif "status: aviso" in message.lower():
            status = status or "partial"
        elif "status: erro" in message.lower() or level in {"ERROR", "CRITICAL"}:
            status = status or "error"

    return {
        "timestamp": match.group("timestamp"),
        "level": level,
        "origin": origin,
        "source": source,
        "event": event,
        "status": status,
        "error_type": error_type,
        "duration_s": duration_s,
        "message": sanitize_sync_log_text(message),
    }


def read_sync_log_entries(
    db_path: Path | str | None,
    *,
    limit: int = 100,
    level: str | None = None,
    source: str | None = None,
    origin: str | None = None,
    query: str | None = None,
    max_bytes: int = _DEFAULT_MAX_READ_BYTES,
) -> list[dict[str, Any]]:
    """Lê e filtra entradas recentes e sanitizadas de sync.log (mais recentes primeiro)."""
    log_path = resolve_sync_log_path(db_path)
    if not log_path.is_file():
        return []

    try:
        file_size = log_path.stat().st_size
        with log_path.open("rb") as fh:
            if file_size > max_bytes:
                fh.seek(file_size - max_bytes)
                # Descarta a primeira linha potencialmente cortada ao meio.
                fh.readline()
            raw_text = fh.read().decode("utf-8", errors="replace")
    except OSError:
        return []

    level_filter = level.strip().upper() if level and level.strip() else None
    source_filter = source.strip().lower() if source and source.strip() else None
    origin_filter = origin.strip().lower() if origin and origin.strip() else None
    query_filter = query.strip().lower() if query and query.strip() else None

    entries: list[dict[str, Any]] = []
    for raw_line in reversed(raw_text.splitlines()):
        parsed = parse_sync_log_line(raw_line)
        if parsed is None:
            continue
        if level_filter:
            if level_filter == "ERROR":
                if parsed["level"] not in {"ERROR", "CRITICAL"}:
                    continue
            elif parsed["level"] != level_filter:
                continue
        if source_filter and (parsed.get("source") or "").lower() != source_filter:
            continue
        if origin_filter and (parsed.get("origin") or "").lower() != origin_filter:
            continue
        if query_filter:
            haystack = " ".join(
                str(parsed.get(field) or "")
                for field in ("message", "source", "origin", "event", "status", "error_type", "level")
            ).lower()
            if query_filter not in haystack:
                continue
        entries.append(parsed)
        if len(entries) >= limit:
            break

    return entries
