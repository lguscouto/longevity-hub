"""Teste E2E real do servidor MCP via transporte stdio usando cliente oficial mcp v2."""

from __future__ import annotations

from datetime import date, timedelta
import io
import json
import os
from pathlib import Path
import subprocess
import sys

from mcp.client.session import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client
from mcp.types import ImageContent, TextContent
from PIL import Image as PILImage
import pytest

from longevidade.assessments.service import PhysicalAssessmentService
from longevidade.db.repository import LongevityRepository
from longevidade.db.schema import initialize_db
from longevidade.mcp.settings import save_mcp_settings


def _seed_e2e_db(tmp_path: Path) -> tuple[Path, str, str, int]:
    db_path = tmp_path / "longevity-e2e.sqlite3"
    initialize_db(db_path)
    repo = LongevityRepository(db_path)
    today = date.today().isoformat()
    yesterday = (date.today() - timedelta(days=1)).isoformat()

    repo.upsert_user_profile({
        "name": "Usuário E2E",
        "birthdate": "1988-03-10",
        "height_cm": 180.0,
        "current_weight_kg": 78.0,
        "timezone": "America/Sao_Paulo",
        "target_sleep_hours": 8.0,
    })
    repo.upsert_daily_metric({
        "date_ref": yesterday,
        "steps": 10500,
        "sleep_minutes": 465,
        "hrv_ms": 74.0,
        "rhr_bpm": 51.0,
        "source": "Zepp",
    })
    repo.add_lab_result({
        "collected_at": yesterday,
        "metric_key": "apob",
        "metric_name": "Apolipoproteína B",
        "value": 58.0,
        "unit": "mg/dL",
        "raw_value": "58",
        "raw_unit": "mg/dL",
        "record_origin": "patient_lab",
    })
    supp_id = repo.add_supplement({
        "name": "Ômega-3 EPA/DHA",
        "dosage": "2 g",
        "category": "Suplemento",
        "frequency": "Diário",
        "timing": "Almoço",
        "start_date": yesterday,
    })
    ass_svc = PhysicalAssessmentService(repo, tmp_path)
    ass = ass_svc.create_assessment({
        "assessment_date": yesterday,
        "title": "Avaliação E2E",
        "weight_kg": 78.0,
        "body_fat_percentage": 14.0,
    })
    buf = io.BytesIO()
    PILImage.new("RGB", (320, 240), color=(20, 140, 90)).save(buf, format="JPEG")
    photo = ass_svc.save_photo(ass["id"], buf.getvalue(), "front.jpg", angle="front", body_state="relaxed")
    return db_path, ass["id"], photo["id"], supp_id


def _stdio_env() -> dict[str, str]:
    root = Path(__file__).resolve().parents[1]
    env = dict(os.environ)
    env["PYTHONPATH"] = f"{root}{os.pathsep}{root / 'src'}"
    env["LONGEVIDADE_ENV_FILE"] = "0"
    return env


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.anyio
async def test_mcp_stdio_end_to_end_full_and_read_only(tmp_path: Path):
    db_path, ass_id, photo_id, supp_id = _seed_e2e_db(tmp_path)
    today = date.today().isoformat()

    # 1. Sessão completa (leitura + escrita operacional + imagem + resource + prompt)
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "longevidade.mcp", "--db-path", str(db_path)],
        env=_stdio_env(),
    )
    async with stdio_client(params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            init_result = await session.initialize()
            assert init_result.server_info.name == "longevidade-hub"

            tools_resp = await session.list_tools()
            tool_names = {t.name for t in tools_resp.tools}
            assert len(tool_names) == 42
            assert {"get_hub_status", "get_labs", "get_assessment_photo", "upsert_daily_checkin"}.issubset(
                tool_names
            )

            # Leitura JSON
            status_call = await session.call_tool("get_hub_status", {})
            assert not status_call.is_error
            status_payload = json.loads(status_call.content[0].text)
            assert status_payload["status"] == "ok"
            assert status_payload["read_only_mode"] is False

            # Leitura visual (ImageContent)
            photo_call = await session.call_tool(
                "get_assessment_photo",
                {"assessment_id": ass_id, "photo_id": photo_id, "max_dimension": 256},
            )
            assert not photo_call.is_error
            assert any(isinstance(block, TextContent) for block in photo_call.content)
            img_blocks = [block for block in photo_call.content if isinstance(block, ImageContent)]
            assert len(img_blocks) == 1
            assert img_blocks[0].mime_type == "image/jpeg"
            assert len(img_blocks[0].data) > 50

            # Escritas operacionais reais via stdio
            checkin_call = await session.call_tool(
                "upsert_daily_checkin",
                {"date_ref": today, "energy_score": 5, "notes": "Check-in via MCP"},
            )
            assert not checkin_call.is_error
            assert json.loads(checkin_call.content[0].text)["checkin"]["energy_score"] == 5

            supp_call = await session.call_tool(
                "toggle_supplement_log",
                {"supplement_id": supp_id, "date_ref": today},
            )
            assert not supp_call.is_error
            assert json.loads(supp_call.content[0].text)["taken"] is True

            event_call = await session.call_tool(
                "create_timeline_event",
                {
                    "date_ref": today,
                    "event_type": "manual_note",
                    "category": "lifestyle",
                    "title": "Evento criado pelo agente MCP",
                },
            )
            assert not event_call.is_error
            assert json.loads(event_call.content[0].text)["event"]["title"] == "Evento criado pelo agente MCP"

            comp_call = await session.call_tool(
                "save_daily_compliance",
                {
                    "date_ref": today,
                    "sleep_schedule_ok": True,
                    "supplements_ok": True,
                    "exercise_ok": True,
                    "fasting_window_ok": False,
                },
            )
            assert not comp_call.is_error
            assert json.loads(comp_call.content[0].text)["compliance_score"] == 75.0

            # Resources e Prompts
            resources_resp = await session.list_resources()
            assert len(resources_resp.resources) == 5
            read_res = await session.read_resource("longevidade://status")
            assert json.loads(read_res.contents[0].text)["status"] == "ok"

            prompts_resp = await session.list_prompts()
            assert len(prompts_resp.prompts) == 4
            prompt_res = await session.get_prompt("morning_readiness_briefing", {"date_ref": today})
            assert today in prompt_res.messages[0].content.text

            # Toggle em tempo real via mcp_settings.json bloqueia e retoma na mesma sessão stdio
            save_mcp_settings(db_path.parent, enabled=False)
            blocked_call = await session.call_tool("get_hub_status", {})
            assert blocked_call.is_error is True
            assert "desligado" in blocked_call.content[0].text.lower()

            save_mcp_settings(db_path.parent, enabled=True, read_only=True)
            resumed_call = await session.call_tool("get_hub_status", {})
            assert not resumed_call.is_error
            blocked_write = await session.call_tool(
                "save_daily_compliance",
                {
                    "date_ref": today,
                    "sleep_schedule_ok": True,
                    "supplements_ok": True,
                    "exercise_ok": True,
                    "fasting_window_ok": True,
                },
            )
            assert blocked_write.is_error is True
            assert "somente leitura" in blocked_write.content[0].text.lower()
            save_mcp_settings(db_path.parent, enabled=True, read_only=False)

    # 2. Sessão --read-only omite todas as tools de escrita
    ro_params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "longevidade.mcp", "--db-path", str(db_path), "--read-only"],
        env=_stdio_env(),
    )
    async with stdio_client(ro_params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            ro_tools = {t.name for t in (await session.list_tools()).tools}
            assert len(ro_tools) == 38
            assert "upsert_daily_checkin" not in ro_tools
            assert "toggle_supplement_log" not in ro_tools


def test_print_config_cli_snippets():
    for client_name in ("antigravity", "claude", "hermes"):
        proc = subprocess.run(
            [sys.executable, "-m", "longevidade.mcp", "--print-config", client_name],
            capture_output=True,
            text=True,
            env=_stdio_env(),
            timeout=15,
            check=True,
        )
        parsed = json.loads(proc.stdout)
        assert "longevidade-hub" in parsed["mcpServers"]
        assert parsed["mcpServers"]["longevidade-hub"]["args"] == ["-m", "longevidade.mcp"]

    codex_proc = subprocess.run(
        [sys.executable, "-m", "longevidade.mcp", "--print-config", "codex", "--read-only"],
        capture_output=True,
        text=True,
        env=_stdio_env(),
        timeout=15,
        check=True,
    )
    assert "[mcp_servers.longevidade-hub]" in codex_proc.stdout
    assert "--read-only" in codex_proc.stdout
