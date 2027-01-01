"""Persistência atômica das preferências operacionais do servidor MCP local.

Armazena exclusivamente flags operacionais (`enabled`, `read_only`, `updated_at`)
em `<data_dir>/mcp_settings.json` — nunca credenciais, chaves ou dados clínicos.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from uuid import uuid4

MCP_SETTINGS_FILENAME = "mcp_settings.json"


@dataclass(frozen=True)
class McpSettings:
    enabled: bool = True
    read_only: bool = False
    updated_at: str | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "enabled": self.enabled,
            "read_only": self.read_only,
            "updated_at": self.updated_at,
        }


def get_mcp_settings_path(data_dir: Path) -> Path:
    return Path(data_dir) / MCP_SETTINGS_FILENAME


def load_mcp_settings(data_dir: Path) -> McpSettings:
    """Lê o estado persistido do MCP (padrão: ligado, escrita operacional habilitada)."""
    path = get_mcp_settings_path(data_dir)
    if not path.is_file():
        return McpSettings()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return McpSettings()
        enabled = raw.get("enabled")
        read_only = raw.get("read_only")
        updated_at = raw.get("updated_at")
        return McpSettings(
            enabled=bool(enabled) if isinstance(enabled, bool) else True,
            read_only=bool(read_only) if isinstance(read_only, bool) else False,
            updated_at=str(updated_at) if isinstance(updated_at, str) and updated_at.strip() else None,
        )
    except (OSError, ValueError, TypeError):
        return McpSettings()


def save_mcp_settings(
    data_dir: Path,
    *,
    enabled: bool | None = None,
    read_only: bool | None = None,
) -> McpSettings:
    """Atualiza e grava atomicamente as preferências do MCP no diretório de dados."""
    current = load_mcp_settings(data_dir)
    next_settings = McpSettings(
        enabled=current.enabled if enabled is None else bool(enabled),
        read_only=current.read_only if read_only is None else bool(read_only),
        updated_at=datetime.now(timezone.utc).isoformat(),
    )
    target = get_mcp_settings_path(data_dir)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target.parent / f".{MCP_SETTINGS_FILENAME}.{uuid4().hex}.tmp"
    payload = json.dumps(next_settings.to_dict(), ensure_ascii=False, indent=2) + "\n"
    try:
        tmp_path.write_text(payload, encoding="utf-8")
        os.replace(tmp_path, target)
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
    return next_settings
