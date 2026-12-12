"""Autenticação do proprietário e autorização das rotas da aplicação."""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import getpass
import hashlib
import ipaddress
import os
import re
import secrets
import threading
import time
from urllib.parse import urlsplit

import keyring
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from backend.app.config import get_db_path
from longevidade.db.repository import LongevityRepository
from longevidade.db.schema import initialize_db

SERVICE = "longevidade-hub"
OWNER_KEY = "owner-password-hash"
OWNER_LOCAL_KEY = "owner-local-pin-hash"
OWNER_COOKIE = "longevidade_owner"
TRAINER_COOKIE = "longevidade_trainer"
SESSION_SECONDS = 12 * 60 * 60
_login_attempts: dict[tuple[str, str], list[float]] = {}
_attempts_lock = threading.Lock()
router = APIRouter(prefix="/api/owner", tags=["Owner authentication"])


def get_owner_username() -> str:
    """Retorna o nome de usuário do proprietário configurado via ambiente."""
    return (os.getenv("LONGEVIDADE_OWNER_USERNAME") or "owner").strip().casefold() or "owner"


def get_public_url() -> str | None:
    """Retorna a URL pública configurada para compartilhamento, sem barra final."""
    raw = (os.getenv("LONGEVIDADE_PUBLIC_URL") or "").strip()
    if not raw:
        return None
    parsed = urlsplit(raw)
    if parsed.scheme in ("http", "https") and parsed.netloc:
        return raw.rstrip("/")
    return None


def hash_session_token(token: str) -> str:
    """Gera o hash SHA-256 armazenado na tabela auth_sessions."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _get_session_repo(*, create_if_missing: bool = False) -> LongevityRepository | None:
    db_path = get_db_path()
    if not db_path.exists():
        if not create_if_missing:
            return None
        initialize_db(db_path)
    else:
        initialize_db(db_path)
    return LongevityRepository(db_path)


def password_hash(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 600_000).hex()
    return f"{salt}:{digest}"


def check_password(password: str, stored: str) -> bool:
    try:
        salt, expected = stored.split(":", 1)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 600_000).hex()
        return secrets.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def _loopback(value: str | None) -> bool:
    try:
        return ipaddress.ip_address(value or "").is_loopback
    except ValueError:
        return (value or "").lower() == "localhost"


def _effective_scheme(request: Request) -> str:
    peer = request.client.host if request.client else ""
    trusted = {v.strip() for v in os.getenv("LONGEVIDADE_TRUSTED_PROXIES", "").split(",") if v.strip()}
    scheme = request.url.scheme
    if peer in trusted:
        forwarded = request.headers.get("x-forwarded-proto", "").strip().lower()
        if forwarded in ("http", "https"):
            scheme = forwarded
    return scheme


def secure_transport(request: Request) -> bool:
    """Aceita HTTP e HTTPS; restrições de PIN local continuam em _local_owner_request."""
    _ = request
    return True


def _local_owner_request(request: Request) -> bool:
    return (
        request.client is not None
        and _loopback(request.client.host)
        and _loopback(request.url.hostname)
        and request.url.scheme == "http"
        and not any(
            name in request.headers
            for name in ("forwarded", "x-forwarded-proto", "x-forwarded-for", "x-forwarded-host")
        )
    )


def owner_authenticated(token: str | None, *, allow_local: bool = False) -> bool:
    if not token:
        return False
    repo = _get_session_repo(create_if_missing=False)
    if repo is None:
        return False
    session = repo.get_auth_session(hash_session_token(token), role="owner")
    if not session:
        return False
    return allow_local or not bool(session.get("is_local_pin"))


class OwnerLogin(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=1024)


@router.post("/login")
def owner_login(payload: OwnerLogin, request: Request, response: Response):
    owner_username = get_owner_username()
    if payload.username.strip().casefold() != owner_username:
        raise HTTPException(401, "Usuário ou senha incorretos.")
    local_pin = re.fullmatch(r"[0-9]{4}", payload.password) is not None
    local_request = _local_owner_request(request)
    if local_pin and not local_request:
        raise HTTPException(
            401,
            "O PIN de 4 dígitos só funciona no computador servidor. Neste endereço, use a senha de acesso remoto.",
        )
    try:
        stored = keyring.get_password(SERVICE, OWNER_LOCAL_KEY if local_pin else OWNER_KEY)
        has_local_pin = local_request and not local_pin and not stored and keyring.get_password(SERVICE, OWNER_LOCAL_KEY)
    except Exception as exc:
        raise HTTPException(503, "Cofre de credenciais indisponível.") from exc
    if has_local_pin:
        raise HTTPException(401, "Neste computador, digite o PIN de 4 dígitos no campo Senha.")
    if not stored and not local_pin:
        raise HTTPException(503, "Senha de acesso remoto ainda não configurada no computador servidor.")
    if not stored or not check_password(payload.password, stored):
        raise HTTPException(401, "Usuário ou senha incorretos.")

    repo = _get_session_repo(create_if_missing=True)
    assert repo is not None
    repo.prune_expired_auth_sessions()
    token = secrets.token_urlsafe(32)
    expires_at = (datetime.now(timezone.utc) + timedelta(seconds=SESSION_SECONDS)).isoformat()
    repo.create_auth_session(
        hash_session_token(token),
        "owner",
        owner_username,
        expires_at,
        is_local_pin=local_pin,
    )
    response.set_cookie(
        OWNER_COOKIE,
        token,
        httponly=True,
        secure=_effective_scheme(request) == "https",
        samesite="strict",
        max_age=SESSION_SECONDS,
        path="/",
    )
    return {
        "authenticated": True,
        "username": owner_username,
        "public_url": get_public_url(),
    }


@router.get("/session")
def owner_session(request: Request):
    if not owner_authenticated(request.cookies.get(OWNER_COOKIE), allow_local=_local_owner_request(request)):
        raise HTTPException(401, "Sessão não encontrada ou expirada.")
    return {
        "authenticated": True,
        "username": get_owner_username(),
        "public_url": get_public_url(),
    }


@router.post("/logout")
def owner_logout(request: Request, response: Response):
    token = request.cookies.get(OWNER_COOKIE, "")
    if token:
        repo = _get_session_repo(create_if_missing=False)
        if repo is not None:
            repo.revoke_auth_session(hash_session_token(token))
    response.delete_cookie(OWNER_COOKIE, path="/")
    return {"authenticated": False}


_TRAINER_GET = (
    re.compile(r"^/api/labs/?$"),
    re.compile(r"^/api/physical-assessments/?$"),
    re.compile(r"^/api/physical-assessments/(?:compare|timeline|athlete-profile|scientific-report|triptych)$"),
    re.compile(r"^/api/physical-assessments/[^/]+/photos/(?:download|[^/]+/content)$"),
)


def _trainer_allowed(request: Request) -> bool:
    if request.method != "GET" or not any(p.fullmatch(request.url.path) for p in _TRAINER_GET):
        return False
    token = request.cookies.get(TRAINER_COOKIE) or request.headers.get("x-personal-token")
    if not token:
        return False
    from backend.app.routers.personal_auth import verify_session

    try:
        session = verify_session(token=None, x_personal_token=token, authorization=None, request=request)
        return not session.requires_password_change
    except HTTPException:
        return False


async def authorization_middleware(request: Request, call_next):
    path = request.url.path
    api = path.startswith("/api/") or path in ("/docs", "/redoc", "/openapi.json")
    if not api or request.method == "OPTIONS":
        return await call_next(request)
    public_callback = request.method == "GET" and path == "/api/google-health/callback"
    public_webhook = request.method == "POST" and path == "/api/google-health/webhook"
    if request.method not in ("GET", "HEAD", "OPTIONS") and not public_webhook:
        origin = request.headers.get("origin")
        if origin:
            parsed = urlsplit(origin)
            if parsed.scheme != _effective_scheme(request) or parsed.netloc != request.headers.get("host"):
                return JSONResponse({"detail": "Origem não permitida."}, status_code=403)
    if public_callback or public_webhook or path in {
        "/api/owner/login",
        "/api/owner/session",
        "/api/owner/logout",
        "/api/personal/login",
        "/api/personal/session",
        "/api/personal/logout",
        "/api/personal/change-password",
    }:
        if request.method == "POST" and path in {"/api/owner/login", "/api/personal/login"}:
            now = time.monotonic()
            peer_key = (request.client.host if request.client else "", path)
            with _attempts_lock:
                if len(_login_attempts) > 4096:
                    _login_attempts.clear()
                attempts = [t for t in _login_attempts.get(peer_key, []) if now - t < 60]
                if len(attempts) >= 8:
                    return JSONResponse({"detail": "Muitas tentativas. Aguarde um minuto."}, status_code=429)
                _login_attempts[peer_key] = attempts + [now]
            result = await call_next(request)
            if result.status_code < 400:
                with _attempts_lock:
                    _login_attempts.pop(peer_key, None)
            return result
        return await call_next(request)
    local_request = _local_owner_request(request)
    is_owner = await run_in_threadpool(
        owner_authenticated,
        request.cookies.get(OWNER_COOKIE),
        allow_local=local_request,
    )
    if is_owner or await run_in_threadpool(_trainer_allowed, request):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response
    return JSONResponse({"detail": "Autenticação necessária."}, status_code=401)


def main() -> None:
    parser = argparse.ArgumentParser(description="Configura a credencial do proprietário no cofre do sistema.")
    parser.add_argument(
        "--local-pin",
        action="store_true",
        help="Configura um PIN de quatro dígitos para acesso HTTP em loopback.",
    )
    parser.add_argument(
        "--show-user",
        action="store_true",
        help="Exibe o usuário proprietário ativo (LONGEVIDADE_OWNER_USERNAME).",
    )
    args = parser.parse_args()
    owner_user = get_owner_username()
    if args.show_user:
        print(f"Usuário proprietário ativo: {owner_user}")
        return
    if args.local_pin:
        pin = getpass.getpass(f"Novo PIN local (4 dígitos) para '{owner_user}': ")
        if not re.fullmatch(r"[0-9]{4}", pin) or pin != getpass.getpass("Confirme o PIN: "):
            raise SystemExit("PIN inválido ou confirmação diferente; nenhuma alteração realizada.")
        keyring.set_password(SERVICE, OWNER_LOCAL_KEY, password_hash(pin))
        print(f"PIN local configurado no cofre do sistema para '{owner_user}'.")
        return
    password = getpass.getpass(f"Nova senha do proprietário '{owner_user}' (mínimo 12 caracteres): ")
    if len(password) < 12 or password != getpass.getpass("Confirme a senha: "):
        raise SystemExit("Senha curta ou confirmação diferente; nenhuma alteração realizada.")
    keyring.set_password(SERVICE, OWNER_KEY, password_hash(password))
    print(f"Senha do proprietário configurada no cofre do sistema para '{owner_user}'.")


if __name__ == "__main__":
    main()
