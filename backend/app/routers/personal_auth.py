"""Router FastAPI para Autenticação e Gestão de Contas do Portal do Personal Trainer."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import re
import secrets
import sqlite3
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Header, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, Field

from backend.app.access import (
    OWNER_COOKIE,
    TRAINER_COOKIE,
    _effective_scheme,
    _loopback,
    get_public_url,
    hash_session_token,
    owner_authenticated,
)
from backend.app.config import get_db_path
from longevidade.db.repository import LongevityRepository
from longevidade.db.schema import initialize_db

router = APIRouter(prefix="/api/personal", tags=["Personal Trainer Auth"])

PBKDF2_ITERATIONS = 600_000
LEGACY_PBKDF2_ITERATIONS = 100_000
SESSION_EXPIRATION_DAYS = 30
USERNAME_PATTERN = re.compile(r"^[a-z0-9._-]{3,64}$")


class PersonalLoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=100)
    password: str = Field(..., min_length=1, max_length=200)


class PersonalSessionResponse(BaseModel):
    authenticated: bool
    username: str
    name: str
    role: str = "personal_trainer"
    token: str
    expires_at: str
    requires_password_change: bool = False
    public_url: Optional[str] = None


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=12, max_length=200)


class CreateTrainerAccountRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    name: str = Field(..., min_length=1, max_length=120)
    password: str = Field(..., min_length=12, max_length=200)
    must_change_password: bool = True


class UpdateTrainerAccountRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    is_active: Optional[bool] = None
    must_change_password: Optional[bool] = None


class ResetTrainerPasswordRequest(BaseModel):
    new_password: str = Field(..., min_length=12, max_length=200)
    must_change_password: bool = True


def hash_password(password: str, iterations: int = PBKDF2_ITERATIONS) -> str:
    """Gera hash PBKDF2-HMAC-SHA256 com 600.000 iterações por padrão."""
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), iterations).hex()
    return f"pbkdf2_sha256${iterations}${salt}${dk}"


def needs_password_rehash(stored_hash: str) -> bool:
    """Indica se o hash armazenado usa formato ou custo inferior ao atual (600k)."""
    return not stored_hash.startswith(f"pbkdf2_sha256${PBKDF2_ITERATIONS}$")


def verify_password(password: str, stored_hash: str) -> bool:
    """Verifica senha contra formato pbkdf2_sha256$iters$salt$dk ou legado salt:dk (100k)."""
    try:
        if stored_hash.startswith("pbkdf2_sha256$"):
            _, iters_str, salt_hex, expected = stored_hash.split("$", 3)
            iters = int(iters_str)
            dk = hashlib.pbkdf2_hmac(
                "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), iters
            ).hex()
            return secrets.compare_digest(dk, expected)
        salt, expected = stored_hash.split(":", 1)
        dk = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt.encode("utf-8"), LEGACY_PBKDF2_ITERATIONS
        ).hex()
        return secrets.compare_digest(dk, expected)
    except Exception:
        return False


def normalize_trainer_username(raw: str) -> str:
    clean = (raw or "").strip().lower()
    if not USERNAME_PATTERN.fullmatch(clean):
        raise ValueError("Usuário deve ter de 3 a 64 caracteres (a-z, 0-9, '.', '_' ou '-').")
    return clean


def _get_connection() -> sqlite3.Connection:
    db_path = get_db_path()
    initialize_db(db_path)
    conn = sqlite3.connect(db_path, timeout=10.0)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.row_factory = sqlite3.Row
    return conn


def _ensure_trainer_accounts_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS personal_trainer_accounts (
            username TEXT PRIMARY KEY,
            password_hash TEXT NOT NULL,
            name TEXT,
            role TEXT DEFAULT 'personal_trainer',
            is_active INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_login TIMESTAMP,
            must_change_password INTEGER NOT NULL DEFAULT 0
        );
        """
    )
    cols = {row[1] for row in conn.execute("PRAGMA table_info(personal_trainer_accounts);").fetchall()}
    if "must_change_password" not in cols:
        conn.execute("ALTER TABLE personal_trainer_accounts ADD COLUMN must_change_password INTEGER NOT NULL DEFAULT 0;")
    conn.commit()


def _serialize_account(row: sqlite3.Row) -> Dict[str, Any]:
    return {
        "username": row["username"],
        "name": row["name"] or row["username"],
        "role": row["role"] or "personal_trainer",
        "is_active": bool(row["is_active"]),
        "must_change_password": bool(row["must_change_password"]) if "must_change_password" in row.keys() else False,
        "created_at": row["created_at"],
        "last_login": row["last_login"],
    }


def list_trainer_accounts() -> List[Dict[str, Any]]:
    conn = _get_connection()
    try:
        _ensure_trainer_accounts_table(conn)
        rows = conn.execute(
            """
            SELECT username, name, role, is_active, must_change_password, created_at, last_login
            FROM personal_trainer_accounts
            ORDER BY username ASC;
            """
        ).fetchall()
        return [_serialize_account(row) for row in rows]
    finally:
        conn.close()


def create_trainer_account(
    username: str,
    name: str,
    password: str,
    *,
    must_change_password: bool = True,
) -> Dict[str, Any]:
    clean_user = normalize_trainer_username(username)
    clean_name = (name or "").strip()
    if not clean_name:
        raise ValueError("Nome do personal é obrigatório.")
    if len(password or "") < 12:
        raise ValueError("A senha deve conter no mínimo 12 caracteres.")

    conn = _get_connection()
    try:
        _ensure_trainer_accounts_table(conn)
        existing = conn.execute(
            "SELECT username FROM personal_trainer_accounts WHERE lower(username) = ?;",
            (clean_user,),
        ).fetchone()
        if existing:
            raise FileExistsError(f"Usuário '{clean_user}' já existe.")
        conn.execute(
            """
            INSERT INTO personal_trainer_accounts (
                username, password_hash, name, role, is_active, must_change_password
            ) VALUES (?, ?, ?, 'personal_trainer', 1, ?);
            """,
            (clean_user, hash_password(password), clean_name, 1 if must_change_password else 0),
        )
        conn.commit()
        row = conn.execute(
            """
            SELECT username, name, role, is_active, must_change_password, created_at, last_login
            FROM personal_trainer_accounts WHERE username = ?;
            """,
            (clean_user,),
        ).fetchone()
        assert row is not None
        return _serialize_account(row)
    finally:
        conn.close()


def update_trainer_account(
    username: str,
    *,
    name: Optional[str] = None,
    is_active: Optional[bool] = None,
    must_change_password: Optional[bool] = None,
) -> Dict[str, Any]:
    clean_user = (username or "").strip().lower()
    conn = _get_connection()
    try:
        _ensure_trainer_accounts_table(conn)
        row = conn.execute(
            "SELECT username FROM personal_trainer_accounts WHERE lower(username) = ?;",
            (clean_user,),
        ).fetchone()
        if not row:
            raise KeyError("Conta não encontrada.")
        updates: List[str] = []
        params: List[Any] = []
        if name is not None:
            clean_name = name.strip()
            if not clean_name:
                raise ValueError("Nome não pode ficar vazio.")
            updates.append("name = ?")
            params.append(clean_name)
        if is_active is not None:
            updates.append("is_active = ?")
            params.append(1 if is_active else 0)
        if must_change_password is not None:
            updates.append("must_change_password = ?")
            params.append(1 if must_change_password else 0)
        if updates:
            params.append(clean_user)
            conn.execute(
                f"UPDATE personal_trainer_accounts SET {', '.join(updates)} WHERE lower(username) = ?;",
                params,
            )
            conn.commit()
        updated = conn.execute(
            """
            SELECT username, name, role, is_active, must_change_password, created_at, last_login
            FROM personal_trainer_accounts WHERE lower(username) = ?;
            """,
            (clean_user,),
        ).fetchone()
        assert updated is not None
        result = _serialize_account(updated)
    finally:
        conn.close()

    if is_active is False:
        LongevityRepository(get_db_path()).revoke_user_auth_sessions("personal", clean_user)
    return result


def reset_trainer_password(
    username: str,
    new_password: str,
    *,
    must_change_password: bool = True,
) -> Dict[str, Any]:
    clean_user = (username or "").strip().lower()
    if len(new_password or "") < 12:
        raise ValueError("A nova senha deve conter no mínimo 12 caracteres.")
    conn = _get_connection()
    try:
        _ensure_trainer_accounts_table(conn)
        row = conn.execute(
            "SELECT username FROM personal_trainer_accounts WHERE lower(username) = ?;",
            (clean_user,),
        ).fetchone()
        if not row:
            raise KeyError("Conta não encontrada.")
        conn.execute(
            """
            UPDATE personal_trainer_accounts
            SET password_hash = ?, must_change_password = ?
            WHERE lower(username) = ?;
            """,
            (hash_password(new_password), 1 if must_change_password else 0, clean_user),
        )
        conn.commit()
        updated = conn.execute(
            """
            SELECT username, name, role, is_active, must_change_password, created_at, last_login
            FROM personal_trainer_accounts WHERE lower(username) = ?;
            """,
            (clean_user,),
        ).fetchone()
        assert updated is not None
        result = _serialize_account(updated)
    finally:
        conn.close()

    LongevityRepository(get_db_path()).revoke_user_auth_sessions("personal", clean_user)
    return result


def delete_trainer_account(username: str) -> bool:
    clean_user = (username or "").strip().lower()
    conn = _get_connection()
    try:
        _ensure_trainer_accounts_table(conn)
        cur = conn.execute(
            "DELETE FROM personal_trainer_accounts WHERE lower(username) = ?;",
            (clean_user,),
        )
        conn.commit()
        deleted = (cur.rowcount or 0) > 0
    finally:
        conn.close()
    if deleted:
        LongevityRepository(get_db_path()).revoke_user_auth_sessions("personal", clean_user)
    return deleted


@router.post("/login", response_model=PersonalSessionResponse)
def login_personal_trainer(
    payload: PersonalLoginRequest,
    request: Request,
    response: Response,
) -> PersonalSessionResponse:
    username_clean = payload.username.strip().lower()
    password = payload.password

    try:
        conn = _get_connection()
        try:
            _ensure_trainer_accounts_table(conn)
            row = conn.execute(
                """
                SELECT username, password_hash, name, role, is_active, must_change_password
                FROM personal_trainer_accounts WHERE lower(username) = ?;
                """,
                (username_clean,),
            ).fetchone()
        finally:
            conn.close()
    except sqlite3.Error as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Não foi possível verificar as credenciais. Tente novamente mais tarde.",
        ) from exc

    is_valid = False
    user_name = username_clean
    user_role = "personal_trainer"
    must_change = False

    if row and row["is_active"] == 1 and verify_password(password, row["password_hash"]):
        is_valid = True
        user_name = row["name"] or username_clean
        user_role = row["role"] or "personal_trainer"
        row_must_change = bool(row["must_change_password"]) if "must_change_password" in row.keys() else False
        must_change = row_must_change or len(password) < 12

    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuário ou senha incorretos. Verifique suas credenciais de acesso ao Portal do Personal.",
        )

    assert row is not None
    now_utc = datetime.now(timezone.utc)
    expires_at = (now_utc + timedelta(days=SESSION_EXPIRATION_DAYS)).isoformat()
    token = secrets.token_hex(32)

    # Atualiza last_login e promove hashes legados (100k) para 600k transparentemente
    try:
        conn = _get_connection()
        try:
            if needs_password_rehash(row["password_hash"]):
                conn.execute(
                    "UPDATE personal_trainer_accounts SET password_hash = ?, last_login = ? WHERE lower(username) = ?;",
                    (hash_password(password), now_utc.isoformat(), username_clean),
                )
            else:
                conn.execute(
                    "UPDATE personal_trainer_accounts SET last_login = ? WHERE lower(username) = ?;",
                    (now_utc.isoformat(), username_clean),
                )
            conn.commit()
        finally:
            conn.close()
    except Exception:
        pass

    repo = LongevityRepository(get_db_path())
    repo.prune_expired_auth_sessions()
    repo.create_auth_session(
        hash_session_token(token),
        "personal",
        username_clean,
        expires_at,
        requires_password_change=must_change,
        created_at=now_utc.isoformat(),
    )

    response.set_cookie(
        TRAINER_COOKIE,
        token,
        httponly=True,
        secure=_effective_scheme(request) == "https",
        samesite="strict",
        max_age=SESSION_EXPIRATION_DAYS * 86400,
        path="/",
    )

    return PersonalSessionResponse(
        authenticated=True,
        username=username_clean,
        name=user_name,
        role=user_role,
        token=token,
        expires_at=expires_at,
        requires_password_change=must_change,
        public_url=get_public_url(),
    )


@router.get("/session", response_model=PersonalSessionResponse)
def verify_session(
    token: Optional[str] = Query(None),
    x_personal_token: Optional[str] = Header(None, alias="X-Personal-Token"),
    authorization: Optional[str] = Header(None),
    request: Request = None,
    response: Response = None,
) -> PersonalSessionResponse:
    effective_token = token or x_personal_token
    if not effective_token and authorization:
        parts = authorization.split()
        if len(parts) == 2 and parts[0].lower() == "bearer":
            effective_token = parts[1]
    if not effective_token and request is not None:
        effective_token = request.cookies.get(TRAINER_COOKIE)

    if not effective_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sessão não encontrada ou expirada. Faça login novamente.",
        )

    db_path = get_db_path()
    if not db_path.exists():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sessão não encontrada ou expirada. Faça login novamente.",
        )
    repo = LongevityRepository(db_path)
    session = repo.get_auth_session(hash_session_token(effective_token), role="personal")
    if not session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sessão não encontrada ou expirada. Faça login novamente.",
        )

    conn = _get_connection()
    try:
        _ensure_trainer_accounts_table(conn)
        account = conn.execute(
            "SELECT username, name, role, is_active FROM personal_trainer_accounts WHERE lower(username) = ?;",
            (session["username"],),
        ).fetchone()
    finally:
        conn.close()

    if not account or account["is_active"] != 1:
        repo.revoke_auth_session(hash_session_token(effective_token))
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Conta desativada ou removida.",
        )

    expires_at = datetime.fromisoformat(str(session["expires_at"]))
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if request is not None and response is not None:
        remaining = max(0, int((expires_at - datetime.now(timezone.utc)).total_seconds()))
        response.set_cookie(
            TRAINER_COOKIE,
            effective_token,
            httponly=True,
            secure=_effective_scheme(request) == "https",
            samesite="strict",
            max_age=remaining,
            path="/",
        )

    return PersonalSessionResponse(
        authenticated=True,
        username=account["username"],
        name=account["name"] or account["username"],
        role=account["role"] or "personal_trainer",
        token=effective_token,
        expires_at=str(session["expires_at"]),
        requires_password_change=bool(session.get("requires_password_change")),
        public_url=get_public_url(),
    )


@router.post("/logout")
def logout_personal_trainer(
    request: Request,
    response: Response,
    token: Optional[str] = Query(None),
    x_personal_token: Optional[str] = Header(None, alias="X-Personal-Token"),
) -> Dict[str, Any]:
    effective_token = token or x_personal_token or request.cookies.get(TRAINER_COOKIE)
    if effective_token:
        db_path = get_db_path()
        if db_path.exists():
            LongevityRepository(db_path).revoke_auth_session(hash_session_token(effective_token))
    response.delete_cookie(TRAINER_COOKIE, path="/")
    return {"status": "ok", "message": "Desconectado do Portal do Personal Trainer com sucesso."}


@router.post("/change-password")
def change_trainer_password(
    payload: ChangePasswordRequest,
    request: Request,
    x_personal_token: Optional[str] = Header(None, alias="X-Personal-Token"),
) -> Dict[str, Any]:
    session = verify_session(token=None, x_personal_token=x_personal_token, authorization=None, request=request)
    username = session.username
    if session.requires_password_change:
        peer = request.client.host if request.client else ""
        local_request = (
            _loopback(peer)
            and _loopback(request.url.hostname)
            and not request.headers.get("x-forwarded-proto")
        )
        if not local_request and not owner_authenticated(request.cookies.get(OWNER_COOKIE)):
            raise HTTPException(
                status_code=403,
                detail="A senha inicial deve ser alterada localmente ou pelo proprietário autenticado.",
            )

    conn = _get_connection()
    try:
        _ensure_trainer_accounts_table(conn)
        row = conn.execute(
            "SELECT password_hash FROM personal_trainer_accounts WHERE lower(username) = ?;",
            (username,),
        ).fetchone()

        if not row or not verify_password(payload.current_password, row["password_hash"]):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Senha atual incorreta.",
            )

        new_hash = hash_password(payload.new_password)
        conn.execute(
            "UPDATE personal_trainer_accounts SET password_hash = ?, must_change_password = 0 WHERE lower(username) = ?;",
            (new_hash, username),
        )
        conn.commit()
    finally:
        conn.close()

    token_hash = hash_session_token(session.token)
    repo = LongevityRepository(get_db_path())
    repo.clear_auth_session_password_change(token_hash)
    repo.revoke_user_auth_sessions("personal", username, keep_token_hash=token_hash)

    return {"status": "ok", "message": "Senha alterada com sucesso."}


# ---------------------------------------------------------------------------
# Gestão de Contas de Personal Trainer (Exclusivo do Proprietário)
# ---------------------------------------------------------------------------


@router.get("/accounts", response_model=List[Dict[str, Any]])
def get_trainer_accounts():
    return list_trainer_accounts()


@router.post("/accounts", status_code=status.HTTP_201_CREATED, response_model=Dict[str, Any])
def post_trainer_account(payload: CreateTrainerAccountRequest):
    try:
        return create_trainer_account(
            payload.username,
            payload.name,
            payload.password,
            must_change_password=payload.must_change_password,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except FileExistsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.patch("/accounts/{username}", response_model=Dict[str, Any])
def patch_trainer_account(username: str, payload: UpdateTrainerAccountRequest):
    try:
        return update_trainer_account(
            username,
            name=payload.name,
            is_active=payload.is_active,
            must_change_password=payload.must_change_password,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/accounts/{username}/reset-password", response_model=Dict[str, Any])
def post_reset_trainer_password(username: str, payload: ResetTrainerPasswordRequest):
    try:
        return reset_trainer_password(
            username,
            payload.new_password,
            must_change_password=payload.must_change_password,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete("/accounts/{username}", response_model=Dict[str, Any])
def remove_trainer_account(username: str):
    deleted = delete_trainer_account(username)
    if not deleted:
        raise HTTPException(status_code=404, detail="Conta não encontrada.")
    return {"status": "ok", "username": username.strip().lower()}
