from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from backend.app.routers.google_health import OAuthStateManager, oauth_state_manager
from longevidade.ingestion.google_health_client import GoogleHealthCredentials


def test_oauth_state_generation(client: TestClient):
    auth_resp = client.get("/api/google-health/auth-url?client_id=test_id")
    assert auth_resp.status_code == 200
    data = auth_resp.json()
    state = data.get("state")
    assert state is not None
    assert len(state) >= 32
    assert f"state={state}" in data["auth_url"]


def test_oauth_state_validation_and_single_use(client: TestClient):
    auth_resp = client.get("/api/google-health/auth-url?client_id=test_id")
    state = auth_resp.json()["state"]

    # 1. Primeira chamada com state válido (retorna 400 por código ausente, mas state é validado e consumido)
    resp1 = client.get(f"/api/google-health/callback?state={state}")
    assert resp1.status_code == 400
    assert "Código de autorização ausente" in resp1.text

    # 2. Reutilização do mesmo state (deve ser rejeitado por uso único)
    resp2 = client.get(f"/api/google-health/callback?state={state}&error=replayed")
    assert resp2.status_code == 400
    assert "Falha de validação CSRF (state)" in resp2.text
    assert "já utilizado" in resp2.text or "inválido" in resp2.text


def test_oauth_state_missing_rejected(client: TestClient):
    resp = client.get("/api/google-health/callback?error=some_error")
    assert resp.status_code == 400
    assert "Falha de validação CSRF (state)" in resp.text
    assert "Parâmetro state ausente" in resp.text


def test_oauth_state_invalid_rejected(client: TestClient):
    resp = client.get("/api/google-health/callback?state=fake_state_12345&error=test")
    assert resp.status_code == 400
    assert "Falha de validação CSRF (state)" in resp.text
    assert "inválido" in resp.text


def test_oauth_state_expiration(client: TestClient):
    manager = OAuthStateManager(ttl_seconds=1)
    st = manager.generate_state()

    # Simula passagem de tempo acima do TTL
    with manager._lock:
        manager._states[st] = datetime.now(timezone.utc) - timedelta(seconds=5)

    valid, reason = manager.validate_and_consume(st)
    assert valid is False
    assert "expirado" in reason or "inválido" in reason


def test_callback_xss_sanitization(client: TestClient):
    auth_resp = client.get("/api/google-health/auth-url?client_id=test_id")
    state = auth_resp.json()["state"]

    xss_payload = "<script>alert('pwned')</script>\"'\\<img src=x onerror=alert(1)>"
    resp = client.get("/api/google-health/callback", params={"state": state, "error": xss_payload})

    assert resp.status_code == 400
    # O script malicioso não deve existir literal e desescapado no HTML
    assert "<script>alert('pwned')</script>" not in resp.text
    assert "&lt;script&gt;alert(&#x27;pwned&#x27;)&lt;/script&gt;" in resp.text or "&lt;script&gt;" in resp.text
    # O postMessage deve conter JSON seguro com escapes de caracteres de script
    from backend.app.routers.google_health import safe_json_for_script
    assert safe_json_for_script(xss_payload) in resp.text


def test_post_message_origin_restricted(client: TestClient, tmp_path: Path):
    auth_resp = client.get("/api/google-health/auth-url?client_id=test_cid&client_secret=test_sec")
    state = auth_resp.json()["state"]

    token_file = tmp_path / "token_sec.json"
    initial_creds = GoogleHealthCredentials(client_id="test_cid", client_secret="test_sec")
    initial_creds.save_to_file(token_file)

    mock_resp = MagicMock()
    mock_resp.read.return_value = json.dumps({"access_token": "ya29.valid", "expires_in": 3600}).encode("utf-8")
    mock_resp.__enter__.return_value = mock_resp
    mock_resp.__exit__.return_value = False

    with patch("backend.app.routers.google_health.get_default_token_path", return_value=token_file):
        with patch("backend.app.routers.google_health.urlopen", return_value=mock_resp):
            resp = client.get(f"/api/google-health/callback?code=mock_code&state={state}")
            assert resp.status_code == 200
            # Verifica que o postMessage restringe a origem usando window.location.origin
            assert "window.location.origin" in resp.text
            assert "postMessage({ type: 'GOOGLE_AUTH_SUCCESS' }, window.location.origin)" in resp.text


def test_oauth_state_preserves_dynamic_redirect_uri_in_callback(client: TestClient, tmp_path: Path):
    """Callback deve enviar ao /token o mesmo redirect_uri salvo no state (explicit e proxy X-Forwarded-*)."""
    token_file = tmp_path / "token_dyn.json"
    GoogleHealthCredentials(client_id="cid_dyn", client_secret="sec_dyn").save_to_file(token_file)

    captured_bodies = []

    def fake_urlopen(req, timeout=20):
        if getattr(req, "data", None):
            captured_bodies.append(req.data.decode("utf-8"))
        resp = MagicMock()
        resp.read.return_value = json.dumps({
            "access_token": "ya29.dyn",
            "expires_in": 3600,
            "scope": "https://www.googleapis.com/auth/googlehealth.activity_and_fitness.readonly",
        }).encode("utf-8")
        resp.__enter__.return_value = resp
        resp.__exit__.return_value = False
        return resp

    explicit_uri = "https://whitexp.ddns.net/api/google-health/callback"
    with patch("backend.app.routers.google_health.get_default_token_path", return_value=token_file):
        with patch("backend.app.routers.google_health.urlopen", side_effect=fake_urlopen):
            auth_resp = client.get(f"/api/google-health/auth-url?redirect_uri={explicit_uri}")
            assert auth_resp.status_code == 200
            state1 = auth_resp.json()["state"]
            assert auth_resp.json()["redirect_uri"] == explicit_uri

            cb1 = client.get(f"/api/google-health/callback?code=code_1&state={state1}")
            assert cb1.status_code == 200
            assert "redirect_uri=https%3A%2F%2Fwhitexp.ddns.net%2Fapi%2Fgoogle-health%2Fcallback" in captured_bodies[-1]

            # Fluxo via headers encaminhados de proxy reverso (X-Forwarded-Host / X-Forwarded-Proto)
            fwd_headers = {"X-Forwarded-Host": "whitexp.ddns.net", "X-Forwarded-Proto": "https"}
            status_resp = client.get("/api/google-health/status", headers=fwd_headers)
            assert status_resp.json()["redirect_uri"] == explicit_uri

            auth_resp2 = client.get("/api/google-health/auth-url", headers=fwd_headers)
            state2 = auth_resp2.json()["state"]
            assert auth_resp2.json()["redirect_uri"] == explicit_uri

            cb2 = client.get(f"/api/google-health/callback?code=code_2&state={state2}")
            assert cb2.status_code == 200
            assert "redirect_uri=https%3A%2F%2Fwhitexp.ddns.net%2Fapi%2Fgoogle-health%2Fcallback" in captured_bodies[-1]


def test_callback_rejects_zero_consent_missing_permissions(client: TestClient, tmp_path: Path):
    """Zero consent (scope sem googlehealth.*) deve retornar 400 MISSING_PERMISSIONS sem gravar access_token."""
    for empty_scope in ("openid email", ""):
        token_file = tmp_path / f"token_zero_{len(empty_scope)}.json"
        GoogleHealthCredentials(client_id="cid_z", client_secret="sec_z").save_to_file(token_file)

        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps({
            "access_token": "ya29.zero",
            "expires_in": 3600,
            "scope": empty_scope,
        }).encode("utf-8")
        mock_resp.__enter__.return_value = mock_resp
        mock_resp.__exit__.return_value = False

        with patch("backend.app.routers.google_health.get_default_token_path", return_value=token_file):
            auth_resp = client.get("/api/google-health/auth-url?client_id=cid_z&client_secret=sec_z")
            state = auth_resp.json()["state"]

            with patch("backend.app.routers.google_health.urlopen", return_value=mock_resp):
                cb = client.get(f"/api/google-health/callback?code=code_z&state={state}")
                assert cb.status_code == 400
                assert "MISSING_PERMISSIONS" in cb.text

                reloaded = GoogleHealthCredentials.from_file(token_file)
                assert reloaded is not None
                assert reloaded.access_token is None


def test_callback_rejects_account_not_linked(client: TestClient, tmp_path: Path):
    """get_identity com ACCOUNT_NOT_LINKED deve retornar 400 com link de vínculo Fitbit/Google sem salvar token ativo."""
    token_file = tmp_path / "token_unlinked.json"
    GoogleHealthCredentials(client_id="cid_u", client_secret="sec_u").save_to_file(token_file)

    mock_resp = MagicMock()
    mock_resp.read.return_value = json.dumps({
        "access_token": "ya29.unlinked",
        "expires_in": 3600,
        "scope": "https://www.googleapis.com/auth/googlehealth.activity_and_fitness.readonly",
    }).encode("utf-8")
    mock_resp.__enter__.return_value = mock_resp
    mock_resp.__exit__.return_value = False

    with patch("backend.app.routers.google_health.get_default_token_path", return_value=token_file):
        auth_resp = client.get("/api/google-health/auth-url?client_id=cid_u&client_secret=sec_u")
        state = auth_resp.json()["state"]

        with patch("backend.app.routers.google_health.urlopen", return_value=mock_resp):
            with patch(
                "longevidade.integrations.google_health.client.GoogleHealthClient.get_identity",
                return_value=(None, 'HTTP 400: {"error": {"message": "ACCOUNT_NOT_LINKED"}}'),
            ):
                cb = client.get(f"/api/google-health/callback?code=code_u&state={state}")
                assert cb.status_code == 400
                assert "ACCOUNT_NOT_LINKED" in cb.text
                assert "https://fitbit.google.com/auth/signup" in cb.text

                reloaded = GoogleHealthCredentials.from_file(token_file)
                assert reloaded is not None
                assert reloaded.access_token is None
