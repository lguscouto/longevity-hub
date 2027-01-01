"""Endpoints REST do proprietário para controle do servidor MCP local (Perfil -> Integrações)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel

from backend.app.config import DATA_DIR, DEFAULT_DB_PATH, get_db_path
from longevidade.mcp.__main__ import build_client_config_snippet
from longevidade.mcp.server import (
    MCP_PROMPTS_COUNT,
    MCP_READ_TOOLS_COUNT,
    MCP_RESOURCES_COUNT,
    MCP_WRITE_TOOLS_COUNT,
)
from longevidade.mcp.settings import load_mcp_settings, save_mcp_settings
from longevidade.version import __version__

router = APIRouter(prefix="/api/mcp", tags=["MCP"])


class McpSettingsUpdate(BaseModel):
    enabled: bool | None = None
    read_only: bool | None = None


def _resolve_mcp_data_dir() -> Path:
    db_path = get_db_path()
    return db_path.parent if db_path != DEFAULT_DB_PATH else DATA_DIR


def _build_status_payload() -> dict[str, Any]:
    db_path = get_db_path()
    data_dir = _resolve_mcp_data_dir()
    settings = load_mcp_settings(data_dir)
    write_tools = 0 if settings.read_only else MCP_WRITE_TOOLS_COUNT
    return {
        "enabled": settings.enabled,
        "read_only": settings.read_only,
        "updated_at": settings.updated_at,
        "server_name": "longevidade-hub",
        "transport": "stdio",
        "version": __version__,
        "database_ready": db_path.is_file(),
        "read_tools_count": MCP_READ_TOOLS_COUNT,
        "write_tools_count": write_tools,
        "total_tools_count": MCP_READ_TOOLS_COUNT + write_tools,
        "resources_count": MCP_RESOURCES_COUNT,
        "prompts_count": MCP_PROMPTS_COUNT,
        "snippets": {
            "antigravity": build_client_config_snippet("antigravity", read_only=settings.read_only),
            "claude": build_client_config_snippet("claude", read_only=settings.read_only),
            "codex": build_client_config_snippet("codex", read_only=settings.read_only),
            "hermes": build_client_config_snippet("hermes", read_only=settings.read_only),
        },
    }


@router.get("/status")
def get_mcp_status(response: Response) -> dict[str, Any]:
    """Retorna estado atual (ligado/desligado), modo e snippets de conexão do servidor MCP local."""
    response.headers["Cache-Control"] = "no-store"
    return _build_status_payload()


@router.put("/settings")
def update_mcp_settings(payload: McpSettingsUpdate, response: Response) -> dict[str, Any]:
    """Liga/desliga o servidor MCP local ou alterna o modo somente leitura."""
    response.headers["Cache-Control"] = "no-store"
    if payload.enabled is None and payload.read_only is None:
        raise HTTPException(status_code=422, detail="Informe ao menos 'enabled' ou 'read_only'.")
    save_mcp_settings(
        _resolve_mcp_data_dir(),
        enabled=payload.enabled,
        read_only=payload.read_only,
    )
    return _build_status_payload()
