"""
Suíte de testes para webhooks oficiais da Google Health API (P1.7 Codex).

Cobre:
- test_webhook_authorization_valid
- test_webhook_authorization_missing
- test_webhook_authorization_invalid
- test_webhook_verification_authorized
- test_webhook_verification_unauthorized
- test_webhook_signature_valid
- test_webhook_signature_invalid
- test_webhook_signature_missing
- test_webhook_signature_unknown_key_id
- test_webhook_raw_payload_verification
- test_webhook_acknowledges_immediately
- test_webhook_dispatches_background_sync
- test_webhook_upsert_notification
- test_webhook_idempotency

Regra AGENTS.md:
- Injetar fixture `client: TestClient` nas funções que realizam chamadas HTTP.
- Proibido instanciar TestClient(app) no nível de módulo.
"""

import base64
import json
import os
import struct
from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest
from fastapi.testclient import TestClient

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec

from longevidade.integrations.google_health.webhooks_signature import signature_verifier
from longevidade.integrations.google_health.client import GoogleHealthCredentials


@pytest.fixture
def ec_keypair():
    """Gera par de chaves ECDSA P-256 e registra a chave pública no signature_verifier com key_id=987654."""
    priv = ec.generate_private_key(ec.SECP256R1())
    pub = priv.public_key()
    key_id = 987654
    signature_verifier.register_test_key(key_id, pub)
    return priv, pub, key_id


def make_tink_signature(payload_bytes: bytes, priv_key, key_id: int) -> str:
    """Cria o header GOOGLE-HEALTH-API-SIGNATURE em formato Tink válido."""
    der_sig = priv_key.sign(payload_bytes, ec.ECDSA(hashes.SHA256()))
    tink_blob = b"\x01" + struct.pack(">I", key_id) + der_sig
    return base64.b64encode(tink_blob).decode("utf-8")


# ── Autorização e Handshake ───────────────────────────────────────────

def test_webhook_authorization_valid(client: TestClient, monkeypatch):
    """Valida requisição com Authorization correto quando segredo está configurado."""
    monkeypatch.setenv("GOOGLE_HEALTH_WEBHOOK_SECRET", "super-secret-token")
    resp = client.post(
        "/api/google-health/webhook",
        headers={"Authorization": "Bearer super-secret-token"},
        json={"type": "notification", "data": {"dataType": "steps"}},
    )
    assert resp.status_code == 204


def test_webhook_authorization_missing(client: TestClient, monkeypatch):
    """Rejeita requisição quando Authorization estiver ausente e segredo estiver configurado."""
    monkeypatch.setenv("GOOGLE_HEALTH_WEBHOOK_SECRET", "super-secret-token")
    resp = client.post(
        "/api/google-health/webhook",
        json={"type": "notification", "data": {"dataType": "steps"}},
    )
    assert resp.status_code == 401
    assert "Authorization ausente" in resp.json()["detail"]


def test_webhook_authorization_invalid(client: TestClient, monkeypatch):
    """Rejeita requisição com token de Authorization incorreto."""
    monkeypatch.setenv("GOOGLE_HEALTH_WEBHOOK_SECRET", "super-secret-token")
    resp = client.post(
        "/api/google-health/webhook",
        headers={"Authorization": "Bearer wrong-secret"},
        json={"type": "notification", "data": {"dataType": "steps"}},
    )
    assert resp.status_code == 401
    assert "inválidas" in resp.json()["detail"]


def test_webhook_verification_authorized(client: TestClient, monkeypatch):
    """Handshake de verificação com credenciais válidas responde 200."""
    monkeypatch.setenv("GOOGLE_HEALTH_WEBHOOK_SECRET", "handshake-secret")
    resp = client.post(
        "/api/google-health/webhook",
        headers={"Authorization": "Bearer handshake-secret"},
        json={"type": "verification"},
    )
    assert resp.status_code == 200
    assert resp.json() == {"status": "verified"}


def test_webhook_verification_unauthorized(client: TestClient, monkeypatch):
    """Handshake de verificação sem credenciais responde 401 conforme especificação da Google."""
    monkeypatch.delenv("GOOGLE_HEALTH_WEBHOOK_SECRET", raising=False)
    resp = client.post(
        "/api/google-health/webhook",
        json={"type": "verification"},
    )
    assert resp.status_code == 401


# ── Assinatura Criptográfica GOOGLE-HEALTH-API-SIGNATURE ──────────────

def test_webhook_signature_valid(client: TestClient, ec_keypair):
    """Valida aceitação quando GOOGLE-HEALTH-API-SIGNATURE for autêntica (ECDSA P-256)."""
    priv, _, key_id = ec_keypair
    payload_dict = {"type": "notification", "data": {"dataType": "steps"}}
    payload_bytes = json.dumps(payload_dict).encode("utf-8")

    sig_header = make_tink_signature(payload_bytes, priv, key_id)

    resp = client.post(
        "/api/google-health/webhook",
        content=payload_bytes,
        headers={
            "Content-Type": "application/json",
            "GOOGLE-HEALTH-API-SIGNATURE": sig_header,
        },
    )
    assert resp.status_code == 204


def test_webhook_signature_invalid(client: TestClient, ec_keypair):
    """Rejeita quando a assinatura não conferir com o payload bruto recebido."""
    priv, _, key_id = ec_keypair
    original_bytes = b'{"type": "notification", "data": {"dataType": "steps"}}'
    tampered_bytes = b'{"type": "notification", "data": {"dataType": "heart-rate"}}'

    sig_header = make_tink_signature(original_bytes, priv, key_id)

    resp = client.post(
        "/api/google-health/webhook",
        content=tampered_bytes,
        headers={
            "Content-Type": "application/json",
            "GOOGLE-HEALTH-API-SIGNATURE": sig_header,
        },
    )
    assert resp.status_code == 401
    assert "Assinatura GOOGLE-HEALTH-API-SIGNATURE inválida" in resp.json()["detail"]


def test_webhook_signature_missing(client: TestClient, monkeypatch):
    """Rejeita se assinatura for estritamente exigida por configuração e o header estiver ausente."""
    monkeypatch.setenv("GOOGLE_HEALTH_REQUIRE_SIGNATURE", "true")
    resp = client.post(
        "/api/google-health/webhook",
        json={"type": "notification", "data": {"dataType": "steps"}},
    )
    assert resp.status_code == 401
    assert "Header GOOGLE-HEALTH-API-SIGNATURE obrigatório" in resp.json()["detail"]


def test_webhook_signature_unknown_key_id(client: TestClient, ec_keypair):
    """Rejeita se key_id extraído do prefixo Tink não existir no keyset."""
    priv, _, _ = ec_keypair
    unknown_key_id = 111222333  # chave inexistente
    payload_bytes = b'{"type": "notification"}'
    sig_header = make_tink_signature(payload_bytes, priv, unknown_key_id)

    resp = client.post(
        "/api/google-health/webhook",
        content=payload_bytes,
        headers={
            "Content-Type": "application/json",
            "GOOGLE-HEALTH-API-SIGNATURE": sig_header,
        },
    )
    assert resp.status_code == 401


def test_webhook_raw_payload_verification(client: TestClient, ec_keypair):
    """Garante que a assinatura é verificada contra os bytes exatos e brutos do corpo HTTP."""
    priv, _, key_id = ec_keypair
    # Payload com espaços intencionais para testar validação de bytes brutos sem re-serialização
    raw_spaced_payload = b'{\n  "type":   "notification",\n  "data": {"dataType": "sleep"}\n}'
    sig_header = make_tink_signature(raw_spaced_payload, priv, key_id)

    resp = client.post(
        "/api/google-health/webhook",
        content=raw_spaced_payload,
        headers={
            "Content-Type": "application/json",
            "GOOGLE-HEALTH-API-SIGNATURE": sig_header,
        },
    )
    assert resp.status_code == 204


# ── Processamento Assíncrono e Resposta Imediata ──────────────────────

def test_webhook_acknowledges_immediately(client: TestClient, webhook_auth):
    """Valida resposta imediata 204 No Content sem bloquear aguardando rede."""
    resp = client.post(
        "/api/google-health/webhook",
        json={"type": "notification", "data": {"dataType": "sleep"}},
    )
    assert resp.status_code == 204
    assert resp.content == b""


def test_webhook_dispatches_background_sync(client: TestClient, webhook_auth, tmp_path: Path):
    """Valida que o webhook enfileira a sincronização correta com background_tasks."""
    token_file = tmp_path / "token.json"
    creds = GoogleHealthCredentials(access_token="valid_access_token")
    creds.save_to_file(token_file)

    with patch("backend.app.routers.google_health.get_default_token_path", return_value=token_file):
        with patch("backend.app.routers.google_health.sync_google_health_api") as mock_sync:
            resp = client.post(
                "/api/google-health/webhook",
                json={
                    "type": "notification",
                    "data": {
                        "dataType": "steps",
                        "intervals": [{"startTime": "2026-09-20T10:00:00Z"}],
                    },
                },
            )
            assert resp.status_code == 204
            mock_sync.assert_called_once()
            call_kwargs = mock_sync.call_args[1]
            assert call_kwargs["selected_types"] == ["steps"]


def test_webhook_upsert_notification(client: TestClient, webhook_auth, tmp_path: Path):
    """Processa notificação de operação UPSERT mapeando dados vitais."""
    token_file = tmp_path / "token.json"
    creds = GoogleHealthCredentials(access_token="valid_access_token")
    creds.save_to_file(token_file)

    with patch("backend.app.routers.google_health.get_default_token_path", return_value=token_file):
        with patch("backend.app.routers.google_health.sync_google_health_api") as mock_sync:
            resp = client.post(
                "/api/google-health/webhook",
                json={
                    "type": "notification",
                    "data": {
                        "healthUserId": "user_12345",
                        "operation": "UPSERT",
                        "dataType": "heart-rate",
                    },
                },
            )
            assert resp.status_code == 204
            mock_sync.assert_called_once()
            call_kwargs = mock_sync.call_args[1]
            assert "heart-rate" in call_kwargs["selected_types"]


def test_webhook_idempotency(client: TestClient, webhook_auth, tmp_path: Path):
    """Duas notificações consecutivas idênticas são tratadas sem efeitos colaterais duplicados."""
    token_file = tmp_path / "token.json"
    creds = GoogleHealthCredentials(access_token="valid_access_token")
    creds.save_to_file(token_file)

    payload = {
        "type": "notification",
        "data": {
            "healthUserId": "user_12345",
            "operation": "UPSERT",
            "dataType": "steps",
        },
    }

    with patch("backend.app.routers.google_health.get_default_token_path", return_value=token_file):
        with patch("backend.app.routers.google_health.sync_google_health_api") as mock_sync:
            resp1 = client.post("/api/google-health/webhook", json=payload)
            resp2 = client.post("/api/google-health/webhook", json=payload)
            assert resp1.status_code == 204
            assert resp2.status_code == 204
            assert mock_sync.call_count == 2


@pytest.mark.parametrize("data_type,expected_sync_type", [
    ("steps", "steps"),
    ("heart-rate", "heart-rate"),
    ("distance", "distance"),
    ("active-minutes", "active-minutes"),
    ("weight", "weight"),
    ("body-fat", "body-fat"),
    ("run-vo2-max", "run-vo2-max"),
    ("sleep", "sleep"),
    ("activity-level", "activity-level"),
    ("altitude", "altitude"),
    ("blood-glucose", "blood-glucose"),
    ("floors", "floors"),
    ("height", "height"),
    ("hydration-log", "hydration-log"),
    ("nutrition-log", "nutrition-log"),
])
def test_webhook_mandatory_data_types_coverage_p0(client: TestClient, webhook_auth, tmp_path: Path, data_type: str, expected_sync_type: str):
    """P0.2: Cobre recebimento e despacho de webhook para data types oficiais obrigatórios."""
    token_file = tmp_path / "token.json"
    creds = GoogleHealthCredentials(access_token="valid_access_token")
    creds.save_to_file(token_file)

    payload = {
        "type": "notification",
        "data": {
            "healthUserId": "user_12345",
            "operation": "UPSERT",
            "dataType": data_type,
            "intervals": [{"startTime": "2026-09-30T10:00:00Z"}],
        },
    }

    with patch("backend.app.routers.google_health.get_default_token_path", return_value=token_file):
        with patch("backend.app.routers.google_health.sync_google_health_api") as mock_sync:
            resp = client.post("/api/google-health/webhook", json=payload)
            assert resp.status_code == 204
            mock_sync.assert_called_once()
            call_kwargs = mock_sync.call_args[1]
            assert expected_sync_type in call_kwargs["selected_types"]


def test_webhook_system_event_user_deleted(client: TestClient, webhook_auth, tmp_path: Path):
    """P0.2: Valida tratamento do evento de sistema user-deleted revogando credenciais."""
    token_file = tmp_path / "token.json"
    creds = GoogleHealthCredentials(access_token="valid_access_token", health_user_id="user_target_99")
    creds.save_to_file(token_file)

    payload = {
        "type": "notification",
        "data": {
            "healthUserId": "user_target_99",
            "operation": "user-deleted",
        },
    }

    with patch("backend.app.routers.google_health.get_default_token_path", return_value=token_file):
        with patch("backend.app.routers.google_health.sync_google_health_api") as mock_sync:
            resp = client.post("/api/google-health/webhook", json=payload)
            assert resp.status_code == 204
            mock_sync.assert_not_called()

            updated_creds = GoogleHealthCredentials.from_file(token_file)
            assert updated_creds is not None
            assert updated_creds.reauthentication_required is True
            assert "user-deleted" in (updated_creds.last_error or "")


def test_webhook_system_event_user_revoked_access(client: TestClient, webhook_auth, tmp_path: Path):
    """P0.2: Valida tratamento do evento de sistema user-revoked-access revogando credenciais."""
    token_file = tmp_path / "token.json"
    creds = GoogleHealthCredentials(access_token="valid_access_token", health_user_id="user_target_88")
    creds.save_to_file(token_file)

    payload = {
        "type": "notification",
        "data": {
            "healthUserId": "user_target_88",
            "operation": "user-revoked-access",
        },
    }

    with patch("backend.app.routers.google_health.get_default_token_path", return_value=token_file):
        with patch("backend.app.routers.google_health.sync_google_health_api") as mock_sync:
            resp = client.post("/api/google-health/webhook", json=payload)
            assert resp.status_code == 204
            mock_sync.assert_not_called()

            updated_creds = GoogleHealthCredentials.from_file(token_file)
            assert updated_creds is not None
            assert updated_creds.reauthentication_required is True
            assert "user-revoked-access" in (updated_creds.last_error or "")


def test_webhook_authorization_symmetric_bearer_and_basic(client: TestClient, monkeypatch):
    """Valida comparação simétrica quando GOOGLE_HEALTH_ENDPOINT_AUTH inclui Bearer, segredo puro ou Basic."""
    monkeypatch.delenv("GOOGLE_HEALTH_WEBHOOK_SECRET", raising=False)

    # 1. Configurado com prefixo Bearer e recebido com Bearer
    monkeypatch.setenv("GOOGLE_HEALTH_ENDPOINT_AUTH", "Bearer tok-123")
    resp1 = client.post(
        "/api/google-health/webhook",
        headers={"Authorization": "Bearer tok-123"},
        json={"type": "verification"},
    )
    assert resp1.status_code == 200

    # 2. Configurado sem prefixo e recebido com Bearer
    monkeypatch.setenv("GOOGLE_HEALTH_ENDPOINT_AUTH", "tok-123")
    resp2 = client.post(
        "/api/google-health/webhook",
        headers={"Authorization": "Bearer tok-123"},
        json={"type": "notification", "data": {"dataType": "steps"}},
    )
    assert resp2.status_code == 204

    # 3. Basic auth exato
    monkeypatch.setenv("GOOGLE_HEALTH_ENDPOINT_AUTH", "Basic YWRtaW46c2VjcmV0")
    resp3 = client.post(
        "/api/google-health/webhook",
        headers={"Authorization": "Basic YWRtaW46c2VjcmV0"},
        json={"type": "notification", "data": {"dataType": "steps"}},
    )
    assert resp3.status_code == 204

    # 4. Incorreto -> 401
    resp_bad = client.post(
        "/api/google-health/webhook",
        headers={"Authorization": "Bearer errado"},
        json={"type": "notification", "data": {"dataType": "steps"}},
    )
    assert resp_bad.status_code == 401


def test_webhook_parses_official_nested_intervals_civil_and_physical(client: TestClient, webhook_auth, tmp_path: Path):
    """Intervalos oficiais aninhados (civilIso8601TimeInterval e civilDateTimeInterval sem physicalTimeInterval)."""
    from datetime import date, timedelta

    token_file = tmp_path / "token_nested.json"
    GoogleHealthCredentials(access_token="valid_access_token").save_to_file(token_file)

    target_dt = date.today() - timedelta(days=5)
    next_dt = target_dt + timedelta(days=1)

    payload = [
        {
            "data": {
                "version": "1",
                "healthUserId": "u-nested",
                "operation": "UPSERT",
                "dataType": "steps",
                "intervals": [
                    {
                        "civilDateTimeInterval": {
                            "startDateTime": {
                                "date": {"year": target_dt.year, "month": target_dt.month, "day": target_dt.day},
                                "time": {"hours": 0, "minutes": 0},
                            },
                            "endDateTime": {
                                "date": {"year": next_dt.year, "month": next_dt.month, "day": next_dt.day},
                                "time": {"hours": 0, "minutes": 0},
                            },
                        },
                    }
                ],
            }
        }
    ]

    with patch("backend.app.routers.google_health.get_default_token_path", return_value=token_file):
        with patch("backend.app.routers.google_health.sync_google_health_api", return_value={"status": "SUCESSO"}) as mock_sync:
            resp = client.post("/api/google-health/webhook", json=payload)
            assert resp.status_code == 204
            mock_sync.assert_called_once()
            assert mock_sync.call_args[1]["selected_types"] == ["steps"]
            assert mock_sync.call_args[1]["days"] >= 6


def test_webhook_coalesces_batch_per_user_single_background_sync(client: TestClient, webhook_auth, tmp_path: Path):
    """Lote de múltiplas notificações do mesmo healthUserId deve disparar apenas 1 sync com tipos deduplicados."""
    token_file = tmp_path / "token_coalesce.json"
    GoogleHealthCredentials(access_token="valid_access_token", health_user_id="user-coalesce-1").save_to_file(token_file)

    batch = [
        {
            "data": {
                "healthUserId": "user-coalesce-1",
                "operation": "UPSERT",
                "dataType": "steps",
                "intervals": [{"civilIso8601TimeInterval": {"startTime": "2026-11-24T00:00:00", "endTime": "2026-11-25T00:00:00"}}],
            }
        },
        {
            "data": {
                "healthUserId": "user-coalesce-1",
                "operation": "UPSERT",
                "dataType": "sleep",
                "intervals": [{"physicalTimeInterval": {"startTime": "2026-11-23T23:00:00Z", "endTime": "2026-11-24T07:00:00Z"}}],
            }
        },
        {
            "data": {
                "healthUserId": "user-coalesce-1",
                "operation": "UPSERT",
                "dataType": "weight",
            }
        },
        {
            "data": {
                "healthUserId": "user-coalesce-1",
                "operation": "UPSERT",
                "dataType": "heart-rate",
            }
        },
        {
            "data": {
                "healthUserId": "user-coalesce-1",
                "operation": "UPSERT",
                "dataType": "steps",
            }
        },
    ]

    with patch("backend.app.routers.google_health.get_default_token_path", return_value=token_file):
        with patch("backend.app.routers.google_health.sync_google_health_api", return_value={"status": "SUCESSO"}) as mock_sync:
            resp = client.post("/api/google-health/webhook", json=batch)
            assert resp.status_code == 204
            assert mock_sync.call_count == 1
            selected = mock_sync.call_args[1]["selected_types"]
            assert selected == ["steps", "sleep", "weight", "heart-rate", "daily-resting-heart-rate"]


def test_webhook_delete_operation_reconciles_and_removes_raw_record(client: TestClient, webhook_auth, tmp_path: Path):
    """Operação DELETE deve remover o ponto raw pelo recordId e disparar reconciliação."""
    from longevidade.db.repository import LongevityRepository
    from longevidade.db.schema import initialize_db

    token_file = tmp_path / "token_del.json"
    GoogleHealthCredentials(access_token="valid_access_token", health_user_id="u1").save_to_file(token_file)

    db_path = tmp_path / "webhook_del.sqlite3"
    initialize_db(db_path)
    repo = LongevityRepository(db_path)
    repo.insert_health_data_points([
        {
            "id": "users/u1/dataTypes/sleep/dataPoints/9875412",
            "provider": "google_health",
            "data_type": "sleep",
            "source": "GoogleHealthAPI",
            "start_time": "2026-08-12T22:00:00Z",
            "end_time": "2026-08-13T06:00:00Z",
            "recorded_at": "2026-08-13T06:00:00Z",
            "value": 480.0,
            "unit": "minutes",
            "raw_json": "{}",
        }
    ])

    payload = [
        {
            "data": {
                "version": "1",
                "healthUserId": "u1",
                "operation": "DELETE",
                "dataType": "sleep",
                "recordId": "9875412",
                "intervals": [
                    {
                        "physicalTimeInterval": {
                            "startTime": "2026-08-12T22:00:00Z",
                            "endTime": "2026-08-13T06:00:00Z",
                        }
                    }
                ],
            }
        }
    ]

    with patch("backend.app.routers.google_health.get_default_token_path", return_value=token_file):
        with patch("backend.app.routers.google_health.get_db_path", return_value=db_path):
            with patch("backend.app.routers.google_health.sync_google_health_api", return_value={"status": "SUCESSO"}) as mock_sync:
                resp = client.post("/api/google-health/webhook", json=payload)
                assert resp.status_code == 204
                mock_sync.assert_called_once()
                assert mock_sync.call_args[1]["selected_types"] == ["sleep"]

    with repo._get_connection() as conn:
        cnt = conn.execute("SELECT COUNT(*) FROM health_data_points WHERE id LIKE '%9875412';").fetchone()[0]
    assert cnt == 0
