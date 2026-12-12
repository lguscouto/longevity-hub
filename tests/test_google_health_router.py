from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient

from longevidade.ingestion.google_health_client import GoogleHealthCredentials

def test_google_health_status_unauthenticated(client: TestClient, tmp_path: Path):
    with patch("backend.app.routers.google_health.get_default_token_path", return_value=tmp_path / "absent.json"):
        resp = client.get("/api/google-health/status")
        assert resp.status_code == 200
        data = resp.json()
        assert data["connected"] is False
        assert data["authenticated"] is False
        assert data["reauthentication_required"] is False
        assert "authorized_scopes" in data
        assert data["service"] == "Google Health API"
        assert data["api_version"] == "v4"


def test_google_health_sync_unauthenticated(client: TestClient, tmp_path: Path):
    with patch("backend.app.routers.google_health.get_default_token_path", return_value=tmp_path / "absent.json"):
        resp = client.post("/api/google-health/sync", json={"days": 7})
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "disconnected"
        assert data["outcome"] == "not_configured"
        assert data["records_inserted"] == 0
        assert "Conecte o Google Health" in data["summary"]
        detail = client.get("/api/sync/status?details=true").json()["sources"]["google_health"]
        assert detail["status"] == "not_configured"
        assert detail["recovery"] == "configure"


def test_google_health_sync_dry_run(client: TestClient, tmp_path: Path):
    with patch("backend.app.routers.google_health.get_default_token_path", return_value=tmp_path / "absent.json"):
        resp = client.post("/api/google-health/sync", json={"days": 7, "dry_run": True})
        assert resp.status_code == 200
        data = resp.json()
        assert data["dry_run"] is True
        assert data["records_inserted"] == 0


def test_google_health_save_credentials(client: TestClient, tmp_path: Path):
    with patch("backend.app.routers.google_health.get_default_token_path", return_value=tmp_path / "token.json"):
        resp = client.post(
            "/api/google-health/credentials",
            json={"client_id": "test_id_123.apps.googleusercontent.com", "client_secret": "test_secret_456"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["has_client_id"] is True

        # Testa geração da Auth URL
        url_resp = client.get("/api/google-health/auth-url")
        assert url_resp.status_code == 200
        url_data = url_resp.json()
        assert url_data["status"] == "ok"
        assert "accounts.google.com" in url_data["auth_url"]
        assert "test_id_123" in url_data["auth_url"]
        assert "googlehealth.sleep.readonly" in url_data["auth_url"]


def test_google_health_callback_error(client: TestClient):
    auth_resp = client.get("/api/google-health/auth-url?client_id=test_id")
    state = auth_resp.json().get("state")
    resp = client.get(f"/api/google-health/callback?error=access_denied&state={state}")
    assert resp.status_code == 400
    assert "Falha na Autorização" in resp.text
    assert "access_denied" in resp.text


def test_google_health_disconnect(client: TestClient, tmp_path: Path):
    token_file = tmp_path / "token.json"
    creds = GoogleHealthCredentials(access_token="tok_123", client_id="cid")
    creds.save_to_file(token_file)

    with patch("backend.app.routers.google_health.get_default_token_path", return_value=token_file):
        resp = client.post("/api/google-health/disconnect")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"

        # Confirma que token foi removido
        status_resp = client.get("/api/google-health/status")
        assert status_resp.json()["connected"] is False


def test_google_health_status_partial_consent(client: TestClient, tmp_path: Path):
    from longevidade.ingestion.google_health_registry import SCOPE_ACTIVITY, SCOPE_SLEEP

    token_file = tmp_path / "partial_token.json"
    creds = GoogleHealthCredentials(
        client_id="cid_123",
        access_token="tok_valid",
        scopes=[SCOPE_ACTIVITY, SCOPE_SLEEP],
    )
    creds.save_to_file(token_file)

    with patch("backend.app.routers.google_health.get_default_token_path", return_value=token_file):
        resp = client.get("/api/google-health/status")
        assert resp.status_code == 200
        data = resp.json()
        assert data["connected"] is True
        assert data["authenticated"] is True
        assert data["token_valid"] is True
        assert data["scopes"] == {
            "activity": True,
            "health_metrics": False,
            "sleep": True,
            "nutrition": False,
        }


def test_google_health_auth_url_incremental_scopes(client: TestClient, tmp_path: Path):
    with patch("backend.app.routers.google_health.get_default_token_path", return_value=tmp_path / "token.json"):
        url_resp = client.get("/api/google-health/auth-url?client_id=test_cid.apps.googleusercontent.com")
        assert url_resp.status_code == 200
        url_data = url_resp.json()
        assert url_data["status"] == "ok"
        assert "include_granted_scopes=true" in url_data["auth_url"]
        assert "prompt=consent" in url_data["auth_url"]
        assert "access_type=offline" in url_data["auth_url"]


def test_google_health_callback_partial_consent_success(client: TestClient, tmp_path: Path):
    import json
    from unittest.mock import MagicMock
    from longevidade.ingestion.google_health_registry import SCOPE_ACTIVITY

    token_file = tmp_path / "token.json"
    initial_creds = GoogleHealthCredentials(client_id="cid", client_secret="secret")
    initial_creds.save_to_file(token_file)

    token_response = {
        "access_token": "ya29.partial_token",
        "refresh_token": "1//refresh_token_xyz",
        "expires_in": 3600,
        "token_type": "Bearer",
        "scope": SCOPE_ACTIVITY,
    }

    mock_resp = MagicMock()
    mock_resp.read.return_value = json.dumps(token_response).encode("utf-8")
    mock_resp.__enter__.return_value = mock_resp
    mock_resp.__exit__.return_value = False

    auth_resp = client.get("/api/google-health/auth-url?client_id=cid&client_secret=secret")
    state = auth_resp.json().get("state")

    with patch("backend.app.routers.google_health.get_default_token_path", return_value=token_file):
        with patch("backend.app.routers.google_health.urlopen", return_value=mock_resp):
            resp = client.get(f"/api/google-health/callback?code=mock_code_123&state={state}")
            assert resp.status_code == 200
            assert "Conectado com Sucesso" in resp.text

            saved_creds = GoogleHealthCredentials.from_file(token_file)
            assert saved_creds is not None
            assert saved_creds.access_token == "ya29.partial_token"
            assert saved_creds.token_type == "Bearer"
            assert saved_creds.scopes == [SCOPE_ACTIVITY]
            assert saved_creds.has_scope("activity") is True
            assert saved_creds.has_scope("sleep") is False


def test_google_health_webhook_unauthenticated(client: TestClient, tmp_path: Path):
    with patch("backend.app.routers.google_health.get_default_token_path", return_value=tmp_path / "nonexistent.json"):
        with patch("backend.app.routers.google_health.sync_google_health_api") as mock_sync:
            resp = client.post("/api/google-health/webhook", json={"collectionType": "activity", "date": "2026-03-24"})
            assert resp.status_code == 401
            mock_sync.assert_not_called()


def test_google_health_webhook_authenticated_triggers_sync(client: TestClient, webhook_auth, tmp_path: Path):
    token_file = tmp_path / "token.json"
    creds = GoogleHealthCredentials(access_token="valid_access_token")
    creds.save_to_file(token_file)

    mock_sync_result = {
        "records_read": 10,
        "records_inserted": 5,
        "records_rejected": 5,
        "status": "SUCESSO",
        "summary": "Sincronizados 5 registros",
        "source_path": str(token_file),
    }

    with patch("backend.app.routers.google_health.get_default_token_path", return_value=token_file):
        with patch("backend.app.routers.google_health.sync_google_health_api", return_value=mock_sync_result) as mock_sync:
            resp = client.post(
                "/api/google-health/webhook",
                json={"collectionType": "sleep", "date": "2026-03-24"},
            )
            assert resp.status_code == 204
            mock_sync.assert_called_once()
            call_kwargs = mock_sync.call_args[1]
            assert call_kwargs["selected_types"] == ["sleep"]



def test_google_health_sync_response_naming(client: TestClient, tmp_path: Path):
    token_file = tmp_path / "token.json"
    creds = GoogleHealthCredentials(access_token="valid_access_token")
    creds.save_to_file(token_file)

    mock_sync_result = {
        "records_read": 2,
        "records_inserted": 2,
        "records_rejected": 0,
        "status": "SUCESSO",
        "summary": "Sincronizados 2 registros",
        "source_path": str(token_file),
    }

    with patch("backend.app.routers.google_health.get_default_token_path", return_value=token_file):
        with patch("backend.app.routers.google_health.sync_google_health_api", return_value=mock_sync_result):
            resp = client.post("/api/google-health/sync", json={"days": 7})
            assert resp.status_code == 200
            data = resp.json()
            assert "google_health_records_imported" in data
            assert data["google_health_records_imported"] == 2
            assert "google_fit_records_imported" not in data


def test_google_health_status_ignores_legacy_google_fit_run(client: TestClient, tmp_path: Path):
    """P0.3: Valida que runs legados com source GoogleFit não são considerados como última sincronização ativa."""
    from backend.app.routers.google_health import ACTIVE_GOOGLE_HEALTH_SOURCES
    from longevidade.db.repository import LongevityRepository
    from longevidade.db.schema import initialize_db

    db_path = tmp_path / "test.db"
    initialize_db(db_path)
    repo = LongevityRepository(db_path)

    # Registra run histórico com source legado
    repo.log_pipeline_run(
        source="GoogleFit",
        records_inserted=5,
        status="SUCESSO",
    )

    with patch("backend.app.routers.google_health.get_db_path", return_value=db_path):
        with patch("backend.app.routers.google_health.get_default_token_path", return_value=tmp_path / "nonexistent.json"):
            resp = client.get("/api/google-health/status")
            assert resp.status_code == 200
            data = resp.json()
            # GoogleFit não é fonte ativa, então last_sync deve permanecer None
            assert data["last_sync"] is None

    # Registra run legítimo do GoogleHealthAPI
    repo.log_pipeline_run(
        source="GoogleHealthAPI",
        records_inserted=10,
        status="SUCESSO",
    )

    with patch("backend.app.routers.google_health.get_db_path", return_value=db_path):
        with patch("backend.app.routers.google_health.get_default_token_path", return_value=tmp_path / "nonexistent.json"):
            resp = client.get("/api/google-health/status")
            assert resp.status_code == 200
            data = resp.json()
            assert data["last_sync"] is not None
            assert "GoogleFit" not in ACTIVE_GOOGLE_HEALTH_SOURCES


def test_profile_google_connected_respects_reauth_and_scopes(client: TestClient, tmp_path: Path):
    """/api/profile google_connected deve refletir token válido, reauthentication_required e escopos."""
    from longevidade.ingestion.google_health_registry import SCOPE_ACTIVITY

    token_file = tmp_path / "profile_token.json"

    # 1. Conectado válido com escopo
    GoogleHealthCredentials(
        access_token="valid_tok",
        refresh_token="ref_tok",
        scopes=[SCOPE_ACTIVITY],
        reauthentication_required=False,
    ).save_to_file(token_file)
    with patch("backend.app.routers.profile.get_default_token_path", return_value=token_file):
        resp_ok = client.get("/api/profile")
        assert resp_ok.status_code == 200
        assert resp_ok.json()["google_connected"] is True

    # 2. Reautenticação requerida -> False
    GoogleHealthCredentials(
        access_token="valid_tok",
        refresh_token="ref_tok",
        scopes=[SCOPE_ACTIVITY],
        reauthentication_required=True,
    ).save_to_file(token_file)
    with patch("backend.app.routers.profile.get_default_token_path", return_value=token_file):
        resp_reauth = client.get("/api/profile")
        assert resp_reauth.status_code == 200
        assert resp_reauth.json()["google_connected"] is False

    # 3. Sem escopos autorizados -> False
    tok_empty_scopes = tmp_path / "profile_empty_scopes.json"
    GoogleHealthCredentials(
        access_token="valid_tok",
        refresh_token="ref_tok",
        scopes=[],
        reauthentication_required=False,
    ).save_to_file(tok_empty_scopes)
    # GoogleHealthCredentials.from_file usa fallback para GOOGLE_HEALTH_SCOPES quando scopes=[];
    # simula payload explícito com escopo apenas OIDC sem googlehealth.*
    creds_oidc = GoogleHealthCredentials(
        access_token="valid_tok",
        refresh_token="ref_tok",
        scopes=["openid"],
        reauthentication_required=False,
    )
    creds_oidc.save_to_file(tok_empty_scopes)
    with patch("backend.app.routers.profile.get_default_token_path", return_value=tok_empty_scopes):
        resp_no_scope = client.get("/api/profile")
        assert resp_no_scope.status_code == 200
        assert resp_no_scope.json()["google_connected"] is False

