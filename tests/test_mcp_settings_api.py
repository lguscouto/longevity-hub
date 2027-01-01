"""Testes da API /api/mcp/*, fronteira de autorização e bloqueio dinâmico do servidor MCP."""

from __future__ import annotations

import asyncio
import os
from pathlib import Path

from fastapi.testclient import TestClient
from mcp.server.mcpserver.exceptions import ToolError, UnexpectedToolError
import pytest

from longevidade.mcp.config import resolve_mcp_config
from longevidade.mcp.server import create_mcp_server


def test_mcp_status_and_toggle_controls_live_server(client: TestClient):
    # 1. Estado inicial: ligado, escrita operacional habilitada
    resp = client.get("/api/mcp/status")
    assert resp.status_code == 200
    assert resp.headers.get("cache-control") == "no-store"
    data = resp.json()
    assert data["enabled"] is True
    assert data["read_only"] is False
    assert data["read_tools_count"] == 38
    assert data["write_tools_count"] == 4
    assert data["total_tools_count"] == 42
    assert set(data["snippets"].keys()) == {"antigravity", "claude", "codex", "hermes"}

    db_path = Path(os.environ["LONGEVIDADE_DB_PATH"])
    server = create_mcp_server(resolve_mcp_config(db_path=db_path))

    # Chamada MCP funciona enquanto ligado
    ok_res = asyncio.run(server.call_tool("get_hub_status", {}))
    assert not ok_res.is_error

    # 2. Desligar via API bloqueia chamadas imediatamente no servidor já instanciado
    off_resp = client.put("/api/mcp/settings", json={"enabled": False})
    assert off_resp.status_code == 200
    assert off_resp.json()["enabled"] is False
    assert off_resp.json()["updated_at"] is not None

    with pytest.raises(ToolError) as off_exc:
        asyncio.run(server.call_tool("get_hub_status", {}))
    assert not isinstance(off_exc.value, UnexpectedToolError)
    assert "desligado" in str(off_exc.value).lower()

    # 3. Religar e ativar somente leitura
    ro_resp = client.put("/api/mcp/settings", json={"enabled": True, "read_only": True})
    assert ro_resp.status_code == 200
    ro_body = ro_resp.json()
    assert ro_body["enabled"] is True
    assert ro_body["read_only"] is True
    assert ro_body["write_tools_count"] == 0
    assert ro_body["total_tools_count"] == 38
    assert "--read-only" in ro_body["snippets"]["antigravity"]
    assert "--read-only" in ro_body["snippets"]["codex"]

    # Leitura volta a funcionar imediatamente, mas escrita permanece bloqueada
    resumed_read = asyncio.run(server.call_tool("get_hub_status", {}))
    assert not resumed_read.is_error

    with pytest.raises(ToolError) as ro_exc:
        asyncio.run(
            server.call_tool(
                "save_daily_compliance",
                {
                    "sleep_schedule_ok": True,
                    "supplements_ok": True,
                    "exercise_ok": True,
                    "fasting_window_ok": True,
                },
            )
        )
    assert not isinstance(ro_exc.value, UnexpectedToolError)
    assert "somente leitura" in str(ro_exc.value).lower()


def test_mcp_settings_rejects_empty_payload_and_requires_owner_auth(client: TestClient):
    empty_resp = client.put("/api/mcp/settings", json={})
    assert empty_resp.status_code == 422

    # Sem sessão do proprietário: 401
    client.cookies.clear()
    assert client.get("/api/mcp/status").status_code == 401
    assert client.put("/api/mcp/settings", json={"enabled": False}).status_code == 401
