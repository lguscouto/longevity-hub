"""Módulo de coordenação de concorrência e sincronização de dados via lock de arquivo.

Impede execuções concorrentes entre processos distintos (ex: tarefa agendada
Longevidade_DailySync no Agendador do Windows e sincronizações manuais acionadas
pelo FastAPI / Dashboard).
"""

from __future__ import annotations

import contextlib
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import time
from typing import Any, Generator


_LOCK_OWNER_LABELS: dict[str, str] = {
    "startup_reconcile": "reconciliação/backup de inicialização",
    "timeline_reconcile": "reconciliação da linha do tempo",
    "scheduled_sync": "sincronização agendada",
    "http_sync": "sincronização manual",
    "http_zepp": "sincronização manual Zepp",
    "http_google": "sincronização Google Health",
    "http_hevy": "sincronização Hevy",
    "webhook_google": "webhook Google Health",
    "historical_sync": "sincronização histórica Zepp",
}


def _owner_meta_path(lock_path: Path) -> Path:
    return lock_path.with_name(f"{lock_path.name}.owner")


def describe_sync_lock_owner(owner: str | None) -> str | None:
    """Retorna rótulo legível em português para o detentor atual do lock."""
    if not owner:
        return None
    return _LOCK_OWNER_LABELS.get(owner, owner)


def read_sync_lock_owner(lock_path: Path | str | None = None) -> dict[str, Any] | None:
    """Lê metadados sanitizados (operação e início UTC) do detentor atual do lock."""
    path = Path(lock_path) if lock_path is not None else _get_default_lock_path()
    meta_path = _owner_meta_path(path)
    if not meta_path.is_file():
        return None
    try:
        payload = json.loads(meta_path.read_text(encoding="utf-8"))
        if isinstance(payload, dict) and isinstance(payload.get("owner"), str):
            owner = payload["owner"]
            started_at = payload.get("started_at") if isinstance(payload.get("started_at"), str) else None
            return {
                "owner": owner,
                "label": describe_sync_lock_owner(owner),
                "started_at": started_at,
            }
    except (OSError, ValueError, json.JSONDecodeError):
        return None
    return None


def _write_owner_meta(lock_path: Path, owner: str) -> None:
    meta_path = _owner_meta_path(lock_path)
    payload = {
        "owner": owner,
        "started_at": datetime.now(timezone.utc).isoformat(),
    }
    try:
        meta_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


def _clear_owner_meta(lock_path: Path) -> None:
    try:
        _owner_meta_path(lock_path).unlink(missing_ok=True)
    except OSError:
        pass


class SyncLockError(Exception):
    """Exceção base para operações com lock de sincronização."""


class SyncLockTimeoutError(SyncLockError):
    """Lançada quando o lock de sincronização não pode ser adquirido dentro do timeout."""


def _get_default_lock_path() -> Path:
    db_env = os.environ.get("LONGEVIDADE_DB_PATH")
    if db_env:
        p = Path(db_env).parent / "sync.lock"
    else:
        hermes_home = os.environ.get("HERMES_HOME")
        if hermes_home:
            p = Path(hermes_home) / "data" / "sync.lock"
        else:
            p = Path(__file__).resolve().parent.parent.parent / "data" / "sync.lock"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


@contextlib.contextmanager
def file_sync_lock(
    lock_path: Path | str | None = None,
    timeout_seconds: float = 30.0,
    poll_interval: float = 0.5,
    *,
    owner: str | None = None,
) -> Generator[Path, None, None]:
    """Gerenciador de contexto que adquire uma trava exclusiva de arquivo no SO.

    Utiliza `msvcrt.locking` no Windows e `fcntl.flock` no Unix/POSIX.
    Se a trava não puder ser obtida antes de `timeout_seconds`, lança `SyncLockTimeoutError`.
    """
    path = Path(lock_path) if lock_path is not None else _get_default_lock_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    is_windows = os.name == "nt" or sys.platform == "win32"
    if is_windows:
        import msvcrt
    else:
        import fcntl

    fd = os.open(str(path), os.O_RDWR | os.O_CREAT)
    acquired = False
    start_time = time.monotonic()

    try:
        while True:
            try:
                if is_windows:
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                else:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                acquired = True
                break
            except (OSError, PermissionError, BlockingIOError):
                elapsed = time.monotonic() - start_time
                if elapsed >= timeout_seconds:
                    holder = read_sync_lock_owner(path)
                    holder_note = f" (operação ativa: {holder['label']})" if holder and holder.get("label") else ""
                    raise SyncLockTimeoutError(
                        f"Não foi possível obter o lock exclusivo de sincronização em '{path}' após {timeout_seconds:.1f}s. "
                        f"Outra operação de sincronização está em andamento neste momento{holder_note}."
                    )
                time.sleep(min(poll_interval, max(0.05, timeout_seconds - elapsed)))

        if owner:
            _write_owner_meta(path, owner)
        yield path

    finally:
        if acquired:
            if owner:
                _clear_owner_meta(path)
            try:
                if is_windows:
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(fd, fcntl.LOCK_UN)
            except OSError:
                pass
        try:
            os.close(fd)
        except OSError:
            pass
