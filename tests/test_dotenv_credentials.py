from __future__ import annotations

import json
import os
import sqlite3
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.config import get_db_path
from longevidade.ai.secrets_store import mask_secret
from longevidade.env import load_project_dotenv, parse_dotenv
from longevidade.ingestion.hevy_client import HevyCredentials

ROOT = Path(__file__).resolve().parent.parent
ZEPP_SCRIPTS = ROOT / "integrations" / "zepp" / "scripts"
if str(ZEPP_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(ZEPP_SCRIPTS))

import fetch_zepp_data


def test_parse_dotenv_handles_quotes_comments_export_and_special_tokens():
    content = (
        "\ufeff# Comentário inicial\n"
        "\n"
        "PLAIN_KEY=valor_simples-123\n"
        "TOKEN_COM_HASH=abc#123  # comentário inline após espaços\n"
        'DOUBLE_QUOTED="linha1\\ncom # interno e \\"aspas\\" e \\\\barra\\\\" # comentário externo\n'
        "SINGLE_QUOTED='literal # interno \\n sem escape' # comentário externo\n"
        "export EXPORTED_VAR=valor_exportado\n"
        "EMPTY_PLACEHOLDER=\n"
        "LINHA_SEM_IGUAL\n"
        "123INVALIDA=ignorar\n"
    )

    parsed = parse_dotenv(content)

    assert parsed["PLAIN_KEY"] == "valor_simples-123"
    assert parsed["TOKEN_COM_HASH"] == "abc#123"
    assert parsed["DOUBLE_QUOTED"] == 'linha1\ncom # interno e "aspas" e \\barra\\'
    assert parsed["SINGLE_QUOTED"] == "literal # interno \\n sem escape"
    assert parsed["EXPORTED_VAR"] == "valor_exportado"
    assert parsed["EMPTY_PLACEHOLDER"] == ""
    assert "LINHA_SEM_IGUAL" not in parsed
    assert "123INVALIDA" not in parsed


def test_load_project_dotenv_respects_override_and_disable_flag(tmp_path: Path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "TEST_DOTENV_A=from_file\n"
        "TEST_DOTENV_B=from_file_b\n"
        "TEST_DOTENV_EMPTY=\n",
        encoding="utf-8-sig",
    )

    monkeypatch.setenv("TEST_DOTENV_A", "already_set")
    monkeypatch.delenv("TEST_DOTENV_B", raising=False)
    monkeypatch.delenv("TEST_DOTENV_EMPTY", raising=False)
    monkeypatch.setenv("LONGEVIDADE_ENV_FILE", str(env_file))

    loaded_no_override = load_project_dotenv()
    assert os.environ["TEST_DOTENV_A"] == "already_set"
    assert os.environ["TEST_DOTENV_B"] == "from_file_b"
    assert "TEST_DOTENV_EMPTY" not in os.environ
    assert loaded_no_override == {"TEST_DOTENV_B": "from_file_b"}

    loaded_override = load_project_dotenv(override=True)
    assert os.environ["TEST_DOTENV_A"] == "from_file"
    assert loaded_override["TEST_DOTENV_A"] == "from_file"

    monkeypatch.delenv("TEST_DOTENV_B", raising=False)
    monkeypatch.setenv("LONGEVIDADE_ENV_FILE", "0")
    assert load_project_dotenv() == {}
    assert "TEST_DOTENV_B" not in os.environ


def test_zepp_status_and_collector_prefer_dotenv_over_legacy_file(
    client: TestClient, tmp_path: Path, monkeypatch
):
    legacy_file = tmp_path / "legacy_zepp.json"
    legacy_file.write_text(
        json.dumps(
            {
                "app_token": "old_legacy_token_0000",
                "user_id": "111000",
                "host": "api-mifit-us2.zepp.com",
            }
        ),
        encoding="utf-8",
    )
    zepp_cli_dir = tmp_path / "zepp-cli"
    zepp_cli_dir.mkdir()
    (zepp_cli_dir / "config.json").write_text(
        legacy_file.read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    env_file = tmp_path / ".env"
    env_file.write_text(
        'ZEPP_APP_TOKEN="new_dotenv_token_9999"\n'
        'ZEPP_USER_ID="222333"\n',
        encoding="utf-8",
    )

    monkeypatch.setenv("ZEPP_CONFIG_PATH", str(legacy_file))
    monkeypatch.setattr(fetch_zepp_data, "ZEPP_CLI_DIR", zepp_cli_dir)
    monkeypatch.setenv("LONGEVIDADE_ENV_FILE", str(env_file))
    load_project_dotenv()

    status_res = client.get("/api/zepp/status")
    assert status_res.status_code == 200
    status_data = status_res.json()
    assert status_data["configured"] is True
    assert status_data["user_id"] == "222333"
    assert status_data["masked_app_token"] == "new_do...9999"

    collector_cfg = fetch_zepp_data.load_config()
    assert collector_cfg["user_id"] == "222333"
    assert collector_cfg["app_token"] == "new_dotenv_token_9999"
    assert collector_cfg["host"] == "api-mifit-us2.zepp.com"


def test_ai_keyring_store_reads_dotenv_and_masks_in_api(
    client: TestClient, tmp_path: Path, monkeypatch
):
    env_file = tmp_path / ".env"
    secret = "sk-or-v1-testdotenvsecret99"
    env_file.write_text(f'OPENROUTER_API_KEY="{secret}"\n', encoding="utf-8")

    monkeypatch.setenv("LONGEVIDADE_ENV_FILE", str(env_file))
    load_project_dotenv()

    res = client.get("/api/ai/settings")
    assert res.status_code == 200
    payload = res.json()
    assert payload["has_openrouter_key"] is True
    assert payload["openrouter_api_key_masked"] == mask_secret(secret)
    assert secret not in res.text

    with sqlite3.connect(get_db_path()) as conn:
        row = conn.execute("SELECT openrouter_api_key FROM ai_settings WHERE id = 1;").fetchone()
        assert row is not None
        assert row[0] is None


def test_hevy_credentials_reads_from_dotenv(tmp_path: Path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text('HEVY_API_KEY="hevy-dotenv-test-key-123"\n', encoding="utf-8")

    monkeypatch.setenv("LONGEVIDADE_ENV_FILE", str(env_file))
    load_project_dotenv()

    retrieved = HevyCredentials.get_api_key(token_path=tmp_path / "missing_hevy.json")
    assert retrieved == "hevy-dotenv-test-key-123"
