from datetime import datetime, timedelta, timezone
import importlib
from io import BytesIO
import re

import keyring
from PIL import Image
import pytest
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def nondefault_trainer_account(client: TestClient):
    auth = importlib.import_module("backend.app.routers.personal_auth")
    auth.create_trainer_account(
        "coach-test",
        "Coach Test",
        "test-trainer-password",
        must_change_password=False,
    )


def test_owner_and_trainer_permissions_are_separate(client: TestClient):
    access = importlib.import_module("backend.app.access")
    config = importlib.import_module("backend.app.config")
    from longevidade.db.repository import LongevityRepository

    keyring.set_password(access.SERVICE, access.OWNER_KEY, access.password_hash("temporary-test-password"))
    client.cookies.clear()
    assert client.get("/api/labs").status_code == 401
    assert client.get("/api/profile").status_code == 401
    assert client.get("/api/personal/accounts").status_code == 401
    assert client.get("/openapi.json").status_code == 401
    assert client.post("/api/sync/all").status_code == 401

    trainer = client.post("/api/personal/login", json={"username": "coach-test", "password": "test-trainer-password"})
    assert trainer.status_code == 200
    labs = client.get("/api/labs")
    assert labs.status_code == 200
    assert labs.headers["cache-control"] == "no-store"
    assert client.get("/api/physical-assessments").status_code == 200
    assert client.get("/api/profile").status_code == 401
    assert client.get("/api/personal/accounts").status_code == 401
    assert client.post("/api/personal/accounts", json={}).status_code == 401
    assert client.post("/api/physical-assessments", json={}).status_code == 401
    assert client.post("/api/sync/all").status_code == 401
    for path in ("/api/labs/export", "/api/reports/measurements-export", "/api/reports/doctor-briefing/pdf"):
        assert client.get(path).status_code == 401

    assert client.post("/api/owner/login", json={"username": "owner", "password": "wrong"}).status_code == 401
    assert client.post("/api/owner/login", json={"username": "owner", "password": "temporary-test-password"}).status_code == 200
    assert client.get("/api/profile").status_code == 200
    assert client.get("/api/personal/accounts").status_code == 200

    token = client.cookies.get(access.OWNER_COOKIE)
    assert token is not None
    repo = LongevityRepository(config.get_db_path())
    expired_iso = (datetime.now(timezone.utc) - timedelta(seconds=5)).isoformat()
    with repo._get_connection() as conn:
        conn.execute(
            "UPDATE auth_sessions SET expires_at = ? WHERE token_hash = ?;",
            (expired_iso, access.hash_session_token(token)),
        )
        conn.commit()
    assert client.get("/api/profile").status_code == 401
    assert client.get("/api/labs").status_code == 200
    client.post("/api/personal/logout")
    assert client.get("/api/labs").status_code == 401


def test_all_registered_api_routes_require_authentication_except_explicit_public_routes(client: TestClient):
    main = importlib.import_module("backend.app.main")
    public = {
        "/api/owner/login",
        "/api/owner/session",
        "/api/owner/logout",
        "/api/personal/login",
        "/api/personal/session",
        "/api/personal/logout",
        "/api/personal/change-password",
        "/api/google-health/callback",
        "/api/google-health/webhook",
    }
    client.cookies.clear()
    checked = 0
    routes = []
    for item in main.app.routes:
        original = getattr(item, "original_router", None)
        routes.extend(original.routes if original is not None else [item])
    for route in routes:
        path = getattr(route, "path", "")
        if not path.startswith("/api/") or path in public:
            continue
        concrete = re.sub(r"\{[^}]+\}", "test-id", path)
        for method in getattr(route, "methods", set()) - {"HEAD", "OPTIONS"}:
            assert client.request(method, concrete).status_code == 401, (method, concrete)
            checked += 1
    assert checked > 50


def test_sessions_persist_across_backend_module_reload(client: TestClient):
    access = importlib.import_module("backend.app.access")
    from tests.conftest import _drop_backend_app_modules

    keyring.set_password(access.SERVICE, access.OWNER_KEY, access.password_hash("temporary-test-password"))
    client.cookies.clear()
    owner_login = client.post("/api/owner/login", json={"username": "owner", "password": "temporary-test-password"})
    assert owner_login.status_code == 200
    owner_cookie = owner_login.cookies.get(access.OWNER_COOKIE)
    assert owner_cookie

    trainer_login = client.post("/api/personal/login", json={"username": "coach-test", "password": "test-trainer-password"})
    assert trainer_login.status_code == 200
    trainer_token = trainer_login.json()["token"]

    _drop_backend_app_modules()
    main = importlib.import_module("backend.app.main")
    with TestClient(main.app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000)) as restarted:
        restarted.cookies.set(access.OWNER_COOKIE, owner_cookie)
        assert restarted.get("/api/owner/session").status_code == 200
        assert restarted.get("/api/profile").status_code == 200
        assert restarted.get("/api/personal/session", headers={"X-Personal-Token": trainer_token}).status_code == 200

        restarted.post("/api/owner/logout")
        assert restarted.get("/api/owner/session").status_code == 401


def test_transport_allows_remote_http_with_password_and_pin(client: TestClient):
    access = importlib.import_module("backend.app.access")
    keyring.set_password(access.SERVICE, access.OWNER_KEY, access.password_hash("temporary-test-password"))
    keyring.set_password(access.SERVICE, access.OWNER_LOCAL_KEY, access.password_hash("9271"))

    main = importlib.import_module("backend.app.main")
    with TestClient(main.app, base_url="http://example.invalid", client=("203.0.113.12", 5000)) as remote:
        assert remote.get("/api/profile").status_code == 401
        assert remote.post("/api/owner/login", json={"username": "owner", "password": "wrong"}).status_code == 401
        assert remote.post("/api/owner/login", json={"username": "owner", "password": "0000"}).status_code == 401

        pin_ok = remote.post("/api/owner/login", json={"username": "owner", "password": "9271"})
        assert pin_ok.status_code == 200
        pin_cookie = pin_ok.headers["set-cookie"].lower()
        assert "httponly" in pin_cookie and "samesite=strict" in pin_cookie
        assert "secure" not in pin_cookie
        assert remote.get("/api/owner/session").status_code == 200
        assert remote.get("/api/profile").status_code == 200
        assert remote.get("/api/workouts/athlete", params={"start_date": "2026-01-01", "end_date": "2026-01-07"}).status_code == 200
        assert remote.post("/api/owner/logout").status_code == 200
        assert remote.get("/api/profile").status_code == 401

        pin_forwarded = remote.post(
            "/api/owner/login",
            headers={"X-Forwarded-Proto": "https"},
            json={"username": "owner", "password": "9271"},
        )
        assert pin_forwarded.status_code == 200
        assert "secure" not in pin_forwarded.headers["set-cookie"].lower()
        assert remote.post("/api/owner/logout").status_code == 200

        ok = remote.post("/api/owner/login", json={"username": "owner", "password": "temporary-test-password"})
        assert ok.status_code == 200
        cookie_header = ok.headers["set-cookie"].lower()
        assert "httponly" in cookie_header and "samesite=strict" in cookie_header
        assert "secure" not in cookie_header
        assert remote.get("/api/profile").status_code == 200


def test_explicitly_trusted_proxy_sets_https_cookie_flag(client: TestClient, monkeypatch):
    monkeypatch.setenv("LONGEVIDADE_TRUSTED_PROXIES", "192.0.2.10")
    access = importlib.import_module("backend.app.access")
    keyring.set_password(access.SERVICE, access.OWNER_KEY, access.password_hash("temporary-test-password"))
    main = importlib.import_module("backend.app.main")
    with TestClient(main.app, base_url="http://service.invalid", client=("192.0.2.10", 5000)) as proxy:
        res = proxy.post(
            "/api/owner/login",
            headers={"X-Forwarded-Proto": "https"},
            json={"username": "owner", "password": "temporary-test-password"},
        )
        assert res.status_code == 200
        assert "secure" in res.headers["set-cookie"].lower()


def test_owner_login_is_rate_limited(client: TestClient):
    access = importlib.import_module("backend.app.access")
    keyring.set_password(access.SERVICE, access.OWNER_KEY, access.password_hash("temporary-test-password"))
    client.cookies.clear()
    for _ in range(8):
        assert client.post("/api/owner/login", json={"username": "owner", "password": "wrong"}).status_code == 401
    assert client.post("/api/owner/login", json={"username": "owner", "password": "wrong"}).status_code == 429


def test_owner_cookie_logout_and_https_flags(client: TestClient):
    access = importlib.import_module("backend.app.access")
    keyring.set_password(access.SERVICE, access.OWNER_KEY, access.password_hash("temporary-test-password"))
    main = importlib.import_module("backend.app.main")
    with TestClient(main.app, base_url="https://service.invalid", client=("203.0.113.12", 5000)) as remote:
        result = remote.post("/api/owner/login", json={"username": "owner", "password": "temporary-test-password"})
        assert result.status_code == 200
        cookie = result.headers["set-cookie"].lower()
        assert "secure" in cookie and "httponly" in cookie and "samesite=strict" in cookie
        assert remote.get("/api/profile").status_code == 200
        assert remote.post("/api/owner/logout").status_code == 200
        assert remote.get("/api/profile").status_code == 401


def test_cross_origin_mutation_and_unconfigured_webhook_are_rejected(client: TestClient, monkeypatch):
    client.cookies.clear()
    monkeypatch.delenv("GOOGLE_HEALTH_WEBHOOK_SECRET", raising=False)
    monkeypatch.delenv("GOOGLE_HEALTH_ENDPOINT_AUTH", raising=False)
    assert client.post("/api/owner/login", headers={"Origin": "http://evil.invalid"}, json={"username": "owner", "password": "x"}).status_code == 403
    assert client.post("/api/google-health/webhook", json={"type": "notification"}).status_code == 401
    assert client.post("/api/google-health/webhook", headers={"Authorization": "anything"}, json={"type": "verification"}).status_code == 401


def test_trainer_can_view_photos_and_download_but_not_mutate(client: TestClient):
    created = client.post("/api/physical-assessments", json={"assessment_date": "2026-01-01", "title": "Teste"})
    assert created.status_code == 201
    assessment = created.json()["id"]
    image = BytesIO()
    Image.new("RGB", (20, 20), "blue").save(image, format="JPEG")
    uploaded = client.post(
        f"/api/physical-assessments/{assessment}/photos",
        files={"files": ("test.jpg", image.getvalue(), "image/jpeg")},
        data={"angle": "front", "body_state": "relaxed"},
    )
    assert uploaded.status_code == 201
    content_url = uploaded.json()[0]["content_url"]
    download_url = f"/api/physical-assessments/{assessment}/photos/download"
    client.cookies.clear()
    assert client.get(content_url).status_code == 401
    assert client.get(download_url).status_code == 401
    assert client.post("/api/personal/login", json={"username": "coach-test", "password": "test-trainer-password"}).status_code == 200
    assert client.get(content_url).headers["content-type"] == "image/jpeg"
    assert client.get(download_url).headers["content-type"] == "application/zip"
    assert client.delete(f"/api/physical-assessments/{assessment}").status_code == 401


def test_forced_trainer_password_requires_change_before_data_access(client: TestClient):
    auth = importlib.import_module("backend.app.routers.personal_auth")
    auth.create_trainer_account("coach-new", "Coach New", "initial-trainer-pass-1", must_change_password=True)
    client.cookies.clear()
    result = client.post("/api/personal/login", json={"username": "coach-new", "password": "initial-trainer-pass-1"})
    assert result.status_code == 200
    assert result.json()["requires_password_change"] is True
    assert client.get("/api/labs").status_code == 401
    token = result.json()["token"]
    changed = client.post(
        "/api/personal/change-password",
        headers={"X-Personal-Token": token},
        json={"current_password": "initial-trainer-pass-1", "new_password": "updated-trainer-pass-2"},
    )
    assert changed.status_code == 200
    assert client.get("/api/labs").status_code == 200


def test_remote_user_cannot_replace_initial_forced_trainer_password_without_owner(client: TestClient):
    auth = importlib.import_module("backend.app.routers.personal_auth")
    access = importlib.import_module("backend.app.access")
    keyring.set_password(access.SERVICE, access.OWNER_KEY, access.password_hash("temporary-test-password"))
    auth.create_trainer_account("coach-remote", "Coach Remote", "initial-trainer-pass-1", must_change_password=True)
    main = importlib.import_module("backend.app.main")
    with TestClient(main.app, base_url="https://service.invalid", client=("203.0.113.12", 5000)) as remote:
        login = remote.post("/api/personal/login", json={"username": "coach-remote", "password": "initial-trainer-pass-1"})
        token = login.json()["token"]
        payload = {"current_password": "initial-trainer-pass-1", "new_password": "updated-trainer-pass-2"}
        assert remote.post("/api/personal/change-password", headers={"X-Personal-Token": token}, json=payload).status_code == 403
        assert remote.get("/api/labs").status_code == 401
        assert remote.post("/api/owner/login", json={"username": "owner", "password": "temporary-test-password"}).status_code == 200
        assert remote.post("/api/personal/change-password", headers={"X-Personal-Token": token}, json=payload).status_code == 200


def test_owner_pin_rejects_wrong_username_and_works_remotely(client: TestClient):
    access = importlib.import_module("backend.app.access")
    keyring.set_password(access.SERVICE, access.OWNER_LOCAL_KEY, access.password_hash("9271"))
    client.cookies.clear()
    credentials = {"username": "owner", "password": "9271"}
    assert client.post("/api/owner/login", json={**credentials, "username": "outra-pessoa"}).status_code == 401
    malformed_pin = client.post("/api/owner/login", json={**credentials, "password": "92711"})
    assert malformed_pin.status_code == 401
    assert "PIN de 4 dígitos" in malformed_pin.json()["detail"]
    assert client.post("/api/owner/login", json=credentials).status_code == 200
    assert client.get("/api/profile").status_code == 200
    token = client.cookies.get(access.OWNER_COOKIE)

    main = importlib.import_module("backend.app.main")
    with TestClient(main.app, base_url="https://service.invalid", client=("203.0.113.12", 5000)) as remote:
        assert remote.post("/api/owner/login", json={**credentials, "username": "outra-pessoa"}).status_code == 401
        assert token is not None
        remote.cookies.set(access.OWNER_COOKIE, token)
        assert remote.get("/api/owner/session").status_code == 200
        assert remote.get("/api/profile").status_code == 200
        remote.cookies.clear()

        remote_login = remote.post("/api/owner/login", json=credentials)
        assert remote_login.status_code == 200
        remote_cookie = remote_login.headers["set-cookie"].lower()
        assert "secure" in remote_cookie and "httponly" in remote_cookie and "samesite=strict" in remote_cookie
        assert remote.get("/api/owner/session").status_code == 200
        assert remote.get("/api/profile").status_code == 200
        assert remote.post("/api/owner/logout").status_code == 200
        assert remote.get("/api/owner/session").status_code == 401

    assert client.post("/api/owner/logout").status_code == 200
    assert client.get("/api/profile").status_code == 401
