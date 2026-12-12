import importlib
import os
from pathlib import Path
import sys

os.environ.setdefault("LONGEVIDADE_ENV_FILE", "0")

import keyring
import pytest
from fastapi.testclient import TestClient


_APP_MODULE_PREFIXES = (
    "backend.app.main",
    "backend.app.routers",
    "backend.app.config",
    "backend.app.readiness_data",
)


def _drop_backend_app_modules() -> None:
    for module_name in list(sys.modules):
        if any(
            module_name == prefix or module_name.startswith(f"{prefix}.")
            for prefix in _APP_MODULE_PREFIXES
        ):
            sys.modules.pop(module_name, None)


@pytest.fixture(autouse=True)
def _isolate_runtime_secrets_and_dirs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Isola Keyring do Windows e diretórios de configuração em todos os testes."""
    memory_keyring: dict[tuple[str, str], str] = {}

    def _get_password(service: str, username: str) -> str | None:
        return memory_keyring.get((service, username))

    def _set_password(service: str, username: str, password: str) -> None:
        memory_keyring[(service, username)] = password

    def _delete_password(service: str, username: str) -> None:
        memory_keyring.pop((service, username), None)

    monkeypatch.setattr(keyring, "get_password", _get_password)
    monkeypatch.setattr(keyring, "set_password", _set_password)
    monkeypatch.setattr(keyring, "delete_password", _delete_password)
    monkeypatch.setenv("LONGEVIDADE_ENV_FILE", "0")
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    monkeypatch.setenv("LONGEVIDADE_OWNER_USERNAME", "owner")
    for env_var in (
        "LONGEVIDADE_PUBLIC_URL",
        "LONGEVIDADE_CORS_ORIGINS",
        "LONGEVIDADE_ALLOW_LAN",
        "LONGEVIDADE_TRUSTED_PROXIES",
        "ZEPP_APP_TOKEN",
        "ZEPP_USER_ID",
        "ZEPP_HOST",
        "ZEPP_APP_PLATFORM",
        "ZEPP_LANG",
        "ZEPP_COUNTRY",
        "ZEPP_CONFIG",
        "ZEPP_CONFIG_PATH",
        "HEVY_API_KEY",
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "OPENROUTER_API_KEY",
        "GOOGLE_HEALTH_CLIENT_ID",
        "GOOGLE_HEALTH_CLIENT_SECRET",
        "GOOGLE_HEALTH_WEBHOOK_SECRET",
        "GOOGLE_HEALTH_ENDPOINT_AUTH",
        "GOOGLE_HEALTH_CLOUD_TOKEN",
        "GOOGLE_HEALTH_PROJECT_NUMBER",
        "GOOGLE_HEALTH_PROJECT_ID",
        "GOOGLE_HEALTH_SERVICE_ACCOUNT_FILE",
    ):
        monkeypatch.delenv(env_var, raising=False)


@pytest.fixture
def connector_snapshots(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    from backend.app import config

    zepp = tmp_path / "snapshots" / "zepp"
    google = tmp_path / "snapshots" / "google"
    for path in (zepp, google):
        path.mkdir(parents=True)
    monkeypatch.setattr(config, "ZEPP_DATA_DIR", zepp)
    monkeypatch.setattr(config, "GOOGLE_DATA_DIR", google)
    monkeypatch.setattr(config, "GOOGLE_HEALTH_DATA_DIR", google)


@pytest.fixture
def isolated_app_config():
    _drop_backend_app_modules()
    yield
    _drop_backend_app_modules()


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, isolated_app_config, connector_snapshots):
    from datetime import datetime, timedelta, timezone
    from longevidade.db.repository import LongevityRepository
    from longevidade.db.schema import initialize_db

    db_path = tmp_path / "longevity-test.sqlite3"
    initialize_db(db_path)
    monkeypatch.setenv("LONGEVIDADE_DB_PATH", str(db_path))
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    main = importlib.import_module("backend.app.main")
    try:
        with TestClient(main.app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000)) as test_client:
            access = importlib.import_module("backend.app.access")
            access._login_attempts.clear()
            expires_at = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
            LongevityRepository(db_path).create_auth_session(
                access.hash_session_token("test-owner-session"),
                "owner",
                access.get_owner_username(),
                expires_at,
            )
            test_client.cookies.set(access.OWNER_COOKIE, "test-owner-session")
            yield test_client
    finally:
        _drop_backend_app_modules()


@pytest.fixture
def webhook_auth(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("GOOGLE_HEALTH_WEBHOOK_SECRET", "simulated-webhook-secret")
    client.headers["Authorization"] = "Bearer simulated-webhook-secret"
