from datetime import datetime, timedelta, timezone
import hashlib
import importlib
import secrets
import sqlite3

from fastapi.testclient import TestClient
import pytest


@pytest.fixture(autouse=True)
def synthetic_trainer_account(client: TestClient):
    auth = importlib.import_module("backend.app.routers.personal_auth")
    auth.create_trainer_account(
        "coach-test",
        "Coach Test",
        "test-trainer-password",
        must_change_password=False,
    )


def test_personal_login_success(client: TestClient):
    response = client.post(
        "/api/personal/login",
        json={"username": "coach-test", "password": "test-trainer-password"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["authenticated"] is True
    assert data["username"] == "coach-test"
    assert data["role"] == "personal_trainer"
    assert len(data["token"]) >= 32


def test_personal_login_case_insensitive_username(client: TestClient):
    response = client.post(
        "/api/personal/login",
        json={"username": "Coach-Test", "password": "test-trainer-password"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["authenticated"] is True
    assert data["username"] == "coach-test"


def test_personal_login_invalid_password(client: TestClient):
    response = client.post(
        "/api/personal/login",
        json={"username": "coach-test", "password": "wrong_password"},
    )
    assert response.status_code == 401
    assert "incorretos" in response.json()["detail"]


def test_personal_login_unknown_user(client: TestClient):
    response = client.post(
        "/api/personal/login",
        json={"username": "outro_usuario", "password": "test-trainer-password"},
    )
    assert response.status_code == 401


def test_personal_login_fails_closed_when_database_unavailable(client: TestClient, monkeypatch):
    personal_auth = importlib.import_module("backend.app.routers.personal_auth")

    def fail_database():
        raise sqlite3.OperationalError("database unavailable")

    monkeypatch.setattr(personal_auth, "_get_connection", fail_database)
    response = client.post("/api/personal/login", json={"username": "coach-test", "password": "test-trainer-password"})
    assert response.status_code == 503
    assert "token" not in response.json()


def test_legacy_100k_hash_upgrades_transparently_to_600k_on_login(client: TestClient):
    personal_auth = importlib.import_module("backend.app.routers.personal_auth")
    salt = secrets.token_hex(16)
    legacy_dk = hashlib.pbkdf2_hmac("sha256", b"legacy-pass-1234", salt.encode("utf-8"), 100_000).hex()
    legacy_hash = f"{salt}:{legacy_dk}"

    conn = personal_auth._get_connection()
    try:
        conn.execute(
            "INSERT INTO personal_trainer_accounts (username, password_hash, name, is_active) VALUES (?, ?, ?, 1);",
            ("legacy-coach", legacy_hash, "Legacy Coach"),
        )
        conn.commit()
    finally:
        conn.close()

    resp = client.post("/api/personal/login", json={"username": "legacy-coach", "password": "legacy-pass-1234"})
    assert resp.status_code == 200

    conn = personal_auth._get_connection()
    try:
        stored = conn.execute(
            "SELECT password_hash FROM personal_trainer_accounts WHERE username = 'legacy-coach';"
        ).fetchone()[0]
    finally:
        conn.close()
    assert stored.startswith("pbkdf2_sha256$600000$")
    assert personal_auth.verify_password("legacy-pass-1234", stored)


def test_expired_session_cannot_change_password(client: TestClient):
    access = importlib.import_module("backend.app.access")
    config = importlib.import_module("backend.app.config")
    from longevidade.db.repository import LongevityRepository

    login = client.post("/api/personal/login", json={"username": "coach-test", "password": "test-trainer-password"})
    assert login.status_code == 200
    token = login.json()["token"]

    repo = LongevityRepository(config.get_db_path())
    expired = (datetime.now(timezone.utc) - timedelta(seconds=5)).isoformat()
    with repo._get_connection() as conn:
        conn.execute(
            "UPDATE auth_sessions SET expires_at = ? WHERE token_hash = ?;",
            (expired, access.hash_session_token(token)),
        )
        conn.commit()

    response = client.post(
        "/api/personal/change-password",
        headers={"X-Personal-Token": token},
        json={"current_password": "test-trainer-password", "new_password": "different-password"},
    )
    assert response.status_code == 401
    assert repo.get_auth_session(access.hash_session_token(token), role="personal") is None
    assert client.post("/api/personal/login", json={"username": "coach-test", "password": "test-trainer-password"}).status_code == 200


def test_password_change_revokes_other_sessions(client: TestClient):
    credentials = {"username": "coach-test", "password": "test-trainer-password"}
    current = client.post("/api/personal/login", json=credentials).json()["token"]
    other = client.post("/api/personal/login", json=credentials).json()["token"]
    response = client.post(
        "/api/personal/change-password",
        headers={"X-Personal-Token": current},
        json={"current_password": "test-trainer-password", "new_password": "new-test-password"},
    )
    assert response.status_code == 200
    assert client.get("/api/personal/session", headers={"X-Personal-Token": other}).status_code == 401
    assert client.get("/api/personal/session", headers={"X-Personal-Token": current}).status_code == 200
    assert client.post("/api/personal/login", json=credentials).status_code == 401


def test_personal_session_verification_and_logout(client: TestClient):
    login_resp = client.post(
        "/api/personal/login",
        json={"username": "coach-test", "password": "test-trainer-password"},
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["token"]

    sess_resp = client.get("/api/personal/session", headers={"X-Personal-Token": token})
    assert sess_resp.status_code == 200
    assert sess_resp.json()["authenticated"] is True
    assert sess_resp.json()["username"] == "coach-test"

    bearer_resp = client.get("/api/personal/session", headers={"Authorization": f"Bearer {token}"})
    assert bearer_resp.status_code == 200

    logout_resp = client.post("/api/personal/logout", headers={"X-Personal-Token": token})
    assert logout_resp.status_code == 200

    after_logout = client.get("/api/personal/session", headers={"X-Personal-Token": token})
    assert after_logout.status_code == 401


def test_owner_can_manage_trainer_accounts_and_revocations(client: TestClient):
    created = client.post(
        "/api/personal/accounts",
        json={
            "username": "trainer.two",
            "name": "Trainer Two",
            "password": "strong-trainer-password-1",
            "must_change_password": False,
        },
    )
    assert created.status_code == 201
    assert created.json()["username"] == "trainer.two"
    assert "password_hash" not in created.json()

    listed = client.get("/api/personal/accounts")
    assert listed.status_code == 200
    usernames = {item["username"] for item in listed.json()}
    assert {"coach-test", "trainer.two"} <= usernames

    login_res = client.post(
        "/api/personal/login",
        json={"username": "trainer.two", "password": "strong-trainer-password-1"},
    )
    assert login_res.status_code == 200
    token = login_res.json()["token"]
    assert client.get("/api/personal/session", headers={"X-Personal-Token": token}).status_code == 200

    # Desativar deve revogar sessão ativa imediatamente
    disabled = client.patch("/api/personal/accounts/trainer.two", json={"is_active": False})
    assert disabled.status_code == 200
    assert disabled.json()["is_active"] is False
    assert client.get("/api/personal/session", headers={"X-Personal-Token": token}).status_code == 401
    assert client.post(
        "/api/personal/login",
        json={"username": "trainer.two", "password": "strong-trainer-password-1"},
    ).status_code == 401

    # Reativar e redefinir senha com troca obrigatória
    assert client.patch("/api/personal/accounts/trainer.two", json={"is_active": True}).status_code == 200
    reset = client.post(
        "/api/personal/accounts/trainer.two/reset-password",
        json={"new_password": "reset-trainer-password-2", "must_change_password": True},
    )
    assert reset.status_code == 200
    assert reset.json()["must_change_password"] is True
    relogin = client.post(
        "/api/personal/login",
        json={"username": "trainer.two", "password": "reset-trainer-password-2"},
    )
    assert relogin.status_code == 200
    assert relogin.json()["requires_password_change"] is True

    # Remover conta revoga sessão e impede novo acesso
    removed = client.delete("/api/personal/accounts/trainer.two")
    assert removed.status_code == 200
    assert client.get("/api/personal/session", headers={"X-Personal-Token": relogin.json()["token"]}).status_code == 401
