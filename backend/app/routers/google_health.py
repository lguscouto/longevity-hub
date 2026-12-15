import html
import json
import logging
import os
import secrets
import threading
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("backend.app.routers.google_health")

from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request as UrlRequest, urlopen

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Header,
    HTTPException,
    Query,
    Request,
    Response,
    status,
)
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel

from backend.app.config import get_db_path
from longevidade.db.repository import LongevityRepository
from longevidade.db.schema import initialize_db
from longevidade.ingestion.google_health_client import (
    GOOGLE_HEALTH_SCOPES,
    GOOGLE_OAUTH_TOKEN_URL,
    GoogleHealthClient,
    GoogleHealthCredentials,
    get_default_token_path,
)
from longevidade.ingestion.google_importer import sync_google_health_api
from longevidade.integrations.google_health.auth import (
    DEFAULT_REDIRECT_URI,
    GOOGLE_AUTH_URL,
    OAuthStateManager,
    oauth_state_manager,
    safe_json_for_script,
)
from longevidade.integrations.google_health.registry import GoogleHealthDataTypeRegistry
from longevidade.integrations.google_health.webhooks import (
    extract_notification_events,
    iter_interval_dates,
    normalize_webhook_payloads,
)
from longevidade.integrations.google_health.webhooks_signature import signature_verifier

router = APIRouter(prefix="/api/google-health", tags=["GoogleHealth"])

ACTIVE_GOOGLE_HEALTH_SOURCES: Tuple[str, ...] = ("GoogleHealthAPI", "GoogleHealth")
_LOCAL_OAUTH_HOSTS = {"testserver", "127.0.0.1", "localhost", "[::1]", "::1"}


def _resolve_redirect_uri(
    request: Optional[Request] = None,
    explicit_redirect_uri: Optional[str] = None,
) -> str:
    """Resolve redirect_uri priorizando explícito -> env -> Host encaminhado -> DEFAULT_REDIRECT_URI."""
    if explicit_redirect_uri and explicit_redirect_uri.strip():
        return explicit_redirect_uri.strip()
    env_uri = os.environ.get("GOOGLE_HEALTH_REDIRECT_URI")
    if env_uri and env_uri.strip():
        return env_uri.strip()
    if request is not None:
        raw_host = request.headers.get("x-forwarded-host") or request.headers.get("host") or ""
        host_part = raw_host.split(",")[0].strip()
        hostname = host_part.split(":")[0].lower() if host_part else ""
        if host_part and hostname not in _LOCAL_OAUTH_HOSTS:
            proto = (request.headers.get("x-forwarded-proto") or request.url.scheme or "https").split(",")[0].strip()
            return f"{proto}://{host_part}/api/google-health/callback"
    return DEFAULT_REDIRECT_URI


def _render_oauth_error_page(
    *,
    page_title: str,
    heading: str,
    subtitle: str,
    detail_html: str,
    post_message_payload: Dict[str, Any],
    status_code: int = 400,
) -> HTMLResponse:
    """Renderiza página HTML segura de erro OAuth com postMessage restrito ao origin."""
    js_payload = safe_json_for_script(post_message_payload)
    html_resp = f"""
    <!DOCTYPE html>
    <html lang="pt-BR">
    <head>
        <meta charset="UTF-8">
        <title>{html.escape(page_title)}</title>
        <style>
            body {{ font-family: system-ui, sans-serif; background: #0f172a; color: #f8fafc; display: flex; align-items: center; justify-content: center; height: 100vh; margin: 0; }}
            .card {{ background: #1e293b; padding: 2rem; border-radius: 1rem; border: 1px solid #ef4444; text-align: center; max-width: 460px; }}
            h2 {{ color: #ef4444; margin-top: 0; }}
            a {{ color: #38bdf8; font-weight: 600; }}
            button {{ background: #ef4444; color: white; border: none; padding: 0.6rem 1.2rem; border-radius: 0.5rem; cursor: pointer; font-weight: bold; margin-top: 1rem; }}
        </style>
    </head>
    <body>
        <div class="card">
            <h2>{html.escape(heading)}</h2>
            <p>{html.escape(subtitle)}</p>
            {detail_html}
            <button onclick="window.close()">Fechar Janela</button>
        </div>
        <script>
            if (window.opener) {{
                try {{ window.opener.postMessage({js_payload}, window.location.origin); }} catch (e) {{}}
            }}
        </script>
    </body>
    </html>
    """
    return HTMLResponse(content=html_resp, status_code=status_code)


class GoogleHealthSyncRequest(BaseModel):
    days: Optional[int] = 30
    types: Optional[list[str]] = None
    dry_run: Optional[bool] = False


class GoogleHealthCredentialsInput(BaseModel):
    client_id: str
    client_secret: Optional[str] = None


@router.get("/status")
def get_google_health_status(request: Request) -> Dict[str, Any]:
    """Retorna o status detalhado da conexão da Google Health API v4 conforme especificação técnica."""
    token_path = get_default_token_path()
    client = GoogleHealthClient(token_path=token_path)
    db_path = get_db_path()

    last_sync = None
    if db_path.exists():
        try:
            repo = LongevityRepository(db_path)
            runs = repo.get_pipeline_runs(limit=10)
            gh_run = next((r for r in runs if r.get("source") in ACTIVE_GOOGLE_HEALTH_SOURCES), None)
            if gh_run:
                last_sync = gh_run.get("run_time") or gh_run.get("run_at") or gh_run.get("created_at")
        except Exception:
            pass

    is_auth = client.is_authenticated()
    reauth_req = client.is_reauthentication_required()
    creds = client.credentials

    expiry_iso = None
    scopes: list[str] = []
    last_error = None
    has_client_id = bool(creds and creds.client_id and "test_id" not in creds.client_id)
    raw_client_id = creds.client_id if (creds and "test_id" not in (creds.client_id or "")) else None
    has_client_secret = bool(creds and creds.client_secret and "test_secret" not in creds.client_secret)
    masked_client_id = (raw_client_id[:8] + "..." + raw_client_id[-12:]) if (raw_client_id and len(raw_client_id) > 20) else raw_client_id

    scope_status = (
        creds.get_scope_status()
        if creds
        else {"activity": False, "health_metrics": False, "sleep": False, "nutrition": False}
    )
    token_valid = is_auth and not reauth_req
    has_any_scope = any(scope_status.values())

    if creds:
        if creds.expiry:
            expiry_iso = creds.expiry.isoformat()
        scopes = creds.scopes or []
        last_error = creds.last_error

    return {
        "connected": token_valid and has_any_scope,
        "authenticated": is_auth,
        "token_valid": token_valid,
        "reauthentication_required": reauth_req,
        "last_sync": last_sync,
        "scopes": scope_status,
        "authorized_scopes": scopes,
        "last_error": last_error,
        "has_client_id": has_client_id,
        "client_id": raw_client_id,
        "has_client_secret": has_client_secret,
        "masked_client_id": masked_client_id,
        "token_path": str(token_path),
        "has_token_file": bool(creds),
        "token_expiry": expiry_iso,
        "api_version": "v4",
        "service": "Google Health API",
        "redirect_uri": _resolve_redirect_uri(request),
        "health_user_id": creds.health_user_id if creds else None,
    }



@router.get("/auth-url")
def get_google_health_auth_url(
    request: Request,
    client_id: Optional[str] = None,
    client_secret: Optional[str] = None,
    redirect_uri: Optional[str] = None,
) -> Dict[str, Any]:
    """Gera a URL de consentimento OAuth 2.0 para abertura no navegador."""
    token_path = get_default_token_path()
    client = GoogleHealthClient(token_path=token_path)
    creds = client.credentials

    cid = client_id or (creds.client_id if creds else None) or os.environ.get("GOOGLE_HEALTH_CLIENT_ID")
    csecret = client_secret or (creds.client_secret if creds else None) or os.environ.get("GOOGLE_HEALTH_CLIENT_SECRET")

    # Salva temporariamente client_id e client_secret se informados
    if cid and csecret:
        if not creds:
            creds = GoogleHealthCredentials(client_id=cid, client_secret=csecret)
        else:
            creds.client_id = cid
            creds.client_secret = csecret
        creds.save_to_file(token_path)

    if not cid:
        return {
            "status": "error",
            "message": "Google Client ID não configurado.",
            "auth_url": None,
        }

    r_uri = _resolve_redirect_uri(request, redirect_uri)
    state = oauth_state_manager.generate_state(redirect_uri=r_uri)
    params = {
        "client_id": cid,
        "redirect_uri": r_uri,
        "response_type": "code",
        "scope": " ".join(GOOGLE_HEALTH_SCOPES),
        "access_type": "offline",
        "prompt": "consent",
        "include_granted_scopes": "true",
        "state": state,
    }
    auth_url = f"{GOOGLE_AUTH_URL}?{urlencode(params)}"
    return {
        "status": "ok",
        "auth_url": auth_url,
        "state": state,
        "redirect_uri": r_uri,
        "scopes": GOOGLE_HEALTH_SCOPES,
    }


@router.get("/callback")
def google_health_oauth_callback(
    request: Request,
    code: Optional[str] = None,
    error: Optional[str] = None,
    state: Optional[str] = None,
):
    """Callback do fluxo OAuth 2.0 chamado pelo Google após o consentimento do usuário."""
    # 1. Validação estrita de state contra ataques CSRF (obrigatório, uso único e expiração)
    valid_state, state_msg, state_redirect_uri = oauth_state_manager.validate_and_consume_with_redirect(state)
    if not valid_state:
        safe_msg = html.escape(state_msg)
        return _render_oauth_error_page(
            page_title="Erro de Segurança OAuth",
            heading="Falha na Autorização",
            subtitle="Falha de validação CSRF (state):",
            detail_html=f"<p><strong>{safe_msg}</strong></p>",
            post_message_payload={"type": "GOOGLE_AUTH_ERROR", "error": state_msg},
            status_code=400,
        )

    # 2. Se o provedor retornou erro
    if error:
        safe_error = html.escape(str(error))
        return _render_oauth_error_page(
            page_title="Erro de Autenticação",
            heading="Falha na Autorização",
            subtitle="O Google retornou o seguinte erro:",
            detail_html=f"<p><strong>{safe_error}</strong></p>",
            post_message_payload={"type": "GOOGLE_AUTH_ERROR", "error": str(error)},
            status_code=400,
        )

    if not code:
        html_resp = """
        <!DOCTYPE html>
        <html><body><p>Código de autorização ausente.</p><script>window.close();</script></body></html>
        """
        return HTMLResponse(content=html_resp, status_code=400)

    token_path = get_default_token_path()
    client = GoogleHealthClient(token_path=token_path)
    creds = client.credentials

    cid = (creds.client_id if creds else None) or os.environ.get("GOOGLE_HEALTH_CLIENT_ID")
    csecret = (creds.client_secret if creds else None) or os.environ.get("GOOGLE_HEALTH_CLIENT_SECRET")

    if not cid or not csecret:
        html_resp = """
        <!DOCTYPE html>
        <html lang="pt-BR">
        <head><meta charset="UTF-8"><style>body{font-family:sans-serif;background:#0f172a;color:white;padding:2rem;text-align:center;}</style></head>
        <body>
            <h3>Erro: Client ID ou Client Secret ausentes no servidor.</h3>
            <p>Configure as credenciais antes de autorizar.</p>
            <button onclick="window.close()">Fechar</button>
        </body>
        </html>
        """
        return HTMLResponse(content=html_resp, status_code=400)

    redirect_uri_used = state_redirect_uri or _resolve_redirect_uri(request)
    token_data = {
        "client_id": cid,
        "client_secret": csecret,
        "code": code,
        "grant_type": "authorization_code",
        "redirect_uri": redirect_uri_used,
    }

    req = UrlRequest(
        GOOGLE_OAUTH_TOKEN_URL,
        data=urlencode(token_data).encode("utf-8"),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )

    try:
        with urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            access_token = data.get("access_token")
            refresh_token = data.get("refresh_token") or (creds.refresh_token if creds else None)
            expires_in = data.get("expires_in", 3600)
            token_type = data.get("token_type", "Bearer")

            if not access_token:
                raise ValueError("access_token ausente na resposta do Google.")

            # Suporte a consentimento parcial e bloqueio explícito de Zero Consent (MISSING_PERMISSIONS)
            if "scope" in data:
                raw_scope_str = str(data.get("scope") or "").strip()
                granted_scopes = [s for s in raw_scope_str.split() if s]
                has_health_scope = any(
                    s.startswith("https://www.googleapis.com/auth/googlehealth.")
                    for s in granted_scopes
                )
                if not has_health_scope:
                    missing_msg = (
                        "Nenhuma permissão do Google Health foi concedida (MISSING_PERMISSIONS). "
                        "Marque ao menos uma categoria de dados de saúde na tela de consentimento."
                    )
                    return _render_oauth_error_page(
                        page_title="Permissões Não Concedidas",
                        heading="Permissões Não Concedidas",
                        subtitle="O consentimento foi concluído sem autorizar dados de saúde:",
                        detail_html=f"<p><strong>{html.escape(missing_msg)}</strong></p>",
                        post_message_payload={
                            "type": "GOOGLE_AUTH_ERROR",
                            "code": "MISSING_PERMISSIONS",
                            "error": missing_msg,
                        },
                        status_code=400,
                    )
            else:
                granted_scopes = creds.scopes if (creds and creds.scopes) else list(GOOGLE_HEALTH_SCOPES)

            # P0.1: Obtém o healthUserId oficial via GetIdentity (GET /v4/users/me/identity)
            health_user_id = None
            try:
                id_data, id_err = client.get_identity(access_token)
                if id_err and (
                    "ACCOUNT_NOT_LINKED" in str(id_err)
                    or "não vinculada ao ecossistema Google Health" in str(id_err)
                ):
                    unlinked_msg = (
                        "Conta Google não vinculada ao Fitbit / Google Health (ACCOUNT_NOT_LINKED). "
                        "Conclua a vinculação em https://fitbit.google.com/auth/signup antes de conectar."
                    )
                    return _render_oauth_error_page(
                        page_title="Conta Não Vinculada ao Google Health",
                        heading="Conta Não Vinculada",
                        subtitle="Esta conta Google ainda não possui vínculo ativo no ecossistema Google Health / Fitbit:",
                        detail_html=(
                            f"<p><strong>{html.escape(unlinked_msg)}</strong></p>"
                            '<p><a href="https://fitbit.google.com/auth/signup" target="_blank" rel="noopener noreferrer">'
                            "Vincular conta em fitbit.google.com/auth/signup"
                            "</a></p>"
                        ),
                        post_message_payload={
                            "type": "GOOGLE_AUTH_ERROR",
                            "code": "ACCOUNT_NOT_LINKED",
                            "error": unlinked_msg,
                        },
                        status_code=400,
                    )
                if id_data:
                    health_user_id = id_data.get("healthUserId")
            except Exception as id_err:
                logger.warning("Falha ao obter identity durante OAuth callback: %s", id_err)

            new_creds = GoogleHealthCredentials(
                client_id=cid,
                client_secret=csecret,
                access_token=access_token,
                refresh_token=refresh_token,
                token_uri=GOOGLE_OAUTH_TOKEN_URL,
                token_type=token_type,
                expiry=datetime.now(timezone.utc) + timedelta(seconds=expires_in),
                scopes=granted_scopes,
                reauthentication_required=False,
                last_error=None,
                health_user_id=health_user_id,
            )
            new_creds.save_to_file(token_path)


            html_resp = """
            <!DOCTYPE html>
            <html lang="pt-BR">
            <head>
                <meta charset="UTF-8">
                <title>Conexão Realizada com Sucesso</title>
                <style>
                    body { font-family: system-ui, sans-serif; background: #0f172a; color: #f8fafc; display: flex; align-items: center; justify-content: center; height: 100vh; margin: 0; }
                    .card { background: #1e293b; padding: 2.5rem; border-radius: 1.25rem; border: 1px solid #10b981; text-align: center; max-width: 420px; box-shadow: 0 20px 25px -5px rgba(0,0,0,0.5); }
                    .icon { width: 56px; height: 56px; background: rgba(16,185,129,0.15); border-radius: 50%; display: flex; align-items: center; justify-content: center; margin: 0 auto 1.5rem; color: #10b981; font-size: 28px; }
                    h2 { color: #10b981; margin: 0 0 0.5rem 0; font-size: 1.5rem; }
                    p { color: #94a3b8; font-size: 0.95rem; line-height: 1.5; margin: 0 0 1.5rem 0; }
                    .badge { display: inline-block; padding: 0.35rem 0.8rem; background: #0f172a; border-radius: 9999px; font-size: 0.75rem; color: #38bdf8; border: 1px solid #38bdf8; margin-bottom: 1rem; }
                </style>
            </head>
            <body>
                <div class="card">
                    <div class="icon">✓</div>
                    <div class="badge">Google Health API v4</div>
                    <h2>Conectado com Sucesso!</h2>
                    <p>Sua conta Google foi vinculada ao Hub Longevidade. Esta janela será fechada automaticamente em instantes.</p>
                </div>
                <script>
                    if (window.opener) {
                        try {
                            window.opener.postMessage({ type: 'GOOGLE_AUTH_SUCCESS' }, window.location.origin);
                        } catch (e) {}
                    }
                    setTimeout(function() {
                        window.close();
                    }, 1200);
                </script>
            </body>
            </html>
            """
            return HTMLResponse(content=html_resp, status_code=200)
    except HTTPError as err:
        err_msg = err.read().decode("utf-8", errors="ignore")
        safe_msg = html.escape(err_msg)
        js_payload = safe_json_for_script({"type": "GOOGLE_AUTH_ERROR", "error": err_msg})
        html_resp = f"""
        <!DOCTYPE html>
        <html lang="pt-BR">
        <head><meta charset="UTF-8"><style>body{{font-family:sans-serif;background:#0f172a;color:white;padding:2rem;text-align:center;}}</style></head>
        <body>
            <h3 style="color:#ef4444;">Erro HTTP {err.code} ao trocar código por token</h3>
            <pre style="background:#1e293b;padding:1rem;border-radius:0.5rem;text-align:left;max-width:500px;margin:1rem auto;overflow:auto;">{safe_msg}</pre>
            <button onclick="window.close()">Fechar</button>
            <script>if (window.opener) {{ try {{ window.opener.postMessage({js_payload}, window.location.origin); }} catch(e) {{}} }}</script>
        </body>
        </html>
        """
        return HTMLResponse(content=html_resp, status_code=400)
    except Exception as exc:
        exc_str = str(exc)
        safe_exc = html.escape(exc_str)
        js_payload = safe_json_for_script({"type": "GOOGLE_AUTH_ERROR", "error": exc_str})
        html_resp = f"""
        <!DOCTYPE html>
        <html lang="pt-BR">
        <head><meta charset="UTF-8"><style>body{{font-family:sans-serif;background:#0f172a;color:white;padding:2rem;text-align:center;}}</style></head>
        <body>
            <h3 style="color:#ef4444;">Erro inesperado: {safe_exc}</h3>
            <button onclick="window.close()">Fechar</button>
            <script>if (window.opener) {{ try {{ window.opener.postMessage({js_payload}, window.location.origin); }} catch(e) {{}} }}</script>
        </body>
        </html>
        """
        return HTMLResponse(content=html_resp, status_code=500)


@router.post("/credentials")
def save_google_health_credentials(input_data: GoogleHealthCredentialsInput) -> Dict[str, Any]:
    """Salva ou atualiza Client ID e Client Secret da Google Health API."""
    token_path = get_default_token_path()
    client = GoogleHealthClient(token_path=token_path)
    creds = client.credentials or GoogleHealthCredentials()

    if input_data.client_id:
        creds.client_id = input_data.client_id.strip()
    if input_data.client_secret and input_data.client_secret.strip():
        creds.client_secret = input_data.client_secret.strip()
    creds.save_to_file(token_path)

    return {
        "status": "ok",
        "message": "Credenciais da Google Health salvas com sucesso.",
        "has_client_id": True,
        "token_path": str(token_path),
    }


@router.post("/disconnect")
def disconnect_google_health() -> Dict[str, Any]:
    """Desvincula no cofre sem modificar arquivos legados."""
    token_path = get_default_token_path()
    creds = GoogleHealthCredentials.from_file(token_path) or GoogleHealthCredentials()
    creds.access_token = None
    creds.refresh_token = None
    creds.expiry = None
    creds.reauthentication_required = False
    creds.last_error = None
    creds.save_to_file(token_path)

    return {
        "status": "ok",
        "message": "Conta Google Health desconectada com sucesso.",
    }


@router.post("/sync")
def sync_google_health(req: GoogleHealthSyncRequest = GoogleHealthSyncRequest()) -> Dict[str, Any]:
    """Aciona a sincronização dos dados da Google Health API para o banco SQLite."""
    days = max(1, min(req.days or 90, 365))  # Padrão 90 dias, até 365 dias

    token_path = get_default_token_path()
    client = GoogleHealthClient(token_path=token_path)

    if req.dry_run:
        records, errors = client.fetch_daily_metrics_summary(days=days, selected_types=req.types)
        return {
            "status": "ok",
            "dry_run": True,
            "records_read": len(records),
            "records_inserted": 0,
            "summary": f"[DRY-RUN] {len(records)} registros lidos da Google Health API (sem gravação no banco)",
            "message": f"[DRY-RUN] {len(records)} registros lidos.",
            "data": records,
            "errors": errors,
        }

    db_path = get_db_path()
    from longevidade.sync_lock import file_sync_lock, read_sync_lock_owner, SyncLockTimeoutError
    from longevidade.sync_logging import append_sync_log
    from longevidade.sync_status import record_sync_contention, track_sync
    import time

    lock_file = db_path.parent / "sync.lock"
    started = time.monotonic()
    try:
        with file_sync_lock(lock_path=lock_file, timeout_seconds=0.1, owner="http_google"):
            initialize_db(db_path)
            repo = LongevityRepository(db_path)
            with track_sync(repo, "http-google") as run:
                run.start("google_health")
                result = sync_google_health_api(repo=repo, days=days, client=client, selected_types=req.types)
                outcome = run.finish("google_health", result)
    except SyncLockTimeoutError:
        record_sync_contention(db_path, "http-google")
        holder = read_sync_lock_owner(lock_file)
        holder_note = f" ({holder['label']})" if holder and holder.get("label") else ""
        append_sync_log(
            db_path,
            "WARNING",
            origin="http-google",
            source="lock",
            event="lock_busy",
            status="lock_busy",
            message=f"Sincronização Google Health recusada (HTTP 409): lock ocupado{holder_note}.",
        )
        raise HTTPException(
            status_code=409,
            detail=f"Outra operação de sincronização está em andamento no sistema operacional{holder_note} (lock de arquivo ocupado).",
        )
    status = {"success": "ok", "no_new_data": "ok", "partial": "partial", "not_configured": "disconnected"}.get(outcome, "error")
    append_sync_log(
        db_path,
        "ERROR" if status == "error" else ("WARNING" if status == "partial" else "INFO"),
        origin="http-google",
        source="google_health",
        event="source_failed" if status == "error" else "source_done",
        status=outcome,
        duration_s=time.monotonic() - started,
        message=f"Sincronização manual Google Health finalizada: outcome={outcome}, inseridos={result.get('records_inserted', 0)}.",
    )
    summary = {
        "ok": "Sincronização do Google Health concluída.",
        "partial": "Parte dos dados do Google Health não pôde ser sincronizada.",
        "disconnected": "Conecte o Google Health para sincronizar.",
        "error": "Não foi possível sincronizar o Google Health.",
    }[status]
    return {
        "status": status,
        "outcome": outcome,
        "records_read": result["records_read"],
        "records_inserted": result["records_inserted"],
        "google_health_records_imported": result["records_inserted"],
        "summary": summary,
        "message": summary,
        "exception_message": summary if status in {"partial", "error"} else None,
    }


def _verify_webhook_authorization(authorization_header: Optional[str], expected_secret: str) -> bool:
    """Valida header Authorization em tempo constante (match exato ou normalizado para Bearer)."""
    if not authorization_header:
        return False
    raw_auth = authorization_header.strip()
    raw_expected = expected_secret.strip()
    if not raw_auth or not raw_expected:
        return False
    if secrets.compare_digest(raw_auth, raw_expected):
        return True
    norm_auth = raw_auth[7:].strip() if raw_auth.lower().startswith("bearer ") else raw_auth
    norm_expected = raw_expected[7:].strip() if raw_expected.lower().startswith("bearer ") else raw_expected
    return bool(norm_auth and norm_expected and secrets.compare_digest(norm_auth, norm_expected))


def _process_webhook_sync(
    data_type: Optional[str] = None,
    date_str: Optional[str] = None,
    health_user_id: Optional[str] = None,
    data_types: Optional[List[str]] = None,
    earliest_date_str: Optional[str] = None,
    deleted_events: Optional[List[Dict[str, Any]]] = None,
) -> None:
    """Tarefa em background para executar sincronização coalescida e reconciliação de deleções."""
    token_path = get_default_token_path()
    client = GoogleHealthClient(token_path=token_path)
    if not client.is_authenticated():
        return

    # P1.4: Lookup e validação defensiva de healthUserId
    if health_user_id:
        if client.credentials and client.credentials.health_user_id:
            if client.credentials.health_user_id != health_user_id:
                logger.warning('Google Health webhook: usuário recebido não corresponde ao usuário local; sincronização ignorada.')
                return
        elif client.credentials and not client.credentials.health_user_id:
            # Associa se ainda não persistido
            client.credentials.health_user_id = health_user_id
            client.credentials.save_to_file(token_path)
            logger.info('Identificador de usuário associado à credencial local.')

    COLLECTION_MAP: Dict[str, List[str]] = {
        "activity": ["steps", "distance"],
        "steps": ["steps"],
        "distance": ["distance"],
        "body": ["weight", "body-fat"],
        "weight": ["weight"],
        "body-fat": ["body-fat"],
        "sleep": ["sleep"],
        "heart_rate": ["heart-rate", "daily-resting-heart-rate"],
        "heart-rate": ["heart-rate", "daily-resting-heart-rate"],
        "daily-resting-heart-rate": ["daily-resting-heart-rate"],
        "oxygen_saturation": ["daily-oxygen-saturation", "oxygen-saturation"],
        "oxygen-saturation": ["oxygen-saturation"],
        "daily-oxygen-saturation": ["daily-oxygen-saturation"],
        "heart_rate_variability": ["daily-heart-rate-variability", "heart-rate-variability"],
        "heart-rate-variability": ["heart-rate-variability"],
        "daily-heart-rate-variability": ["daily-heart-rate-variability"],
        "respiratory-rate": ["daily-respiratory-rate", "respiratory-rate-sleep-summary"],
        "daily-respiratory-rate": ["daily-respiratory-rate"],
        "daily-heart-rate-zones": ["daily-heart-rate-zones"],
        "daily-sleep-temperature-derivations": ["daily-sleep-temperature-derivations"],
        "daily-vo2-max": ["daily-vo2-max"],
        "run-vo2-max": ["run-vo2-max"],
        "active-minutes": ["active-minutes"],
        "active-zone-minutes": ["active-zone-minutes"],
        "calories-in-heart-rate-zone": ["calories-in-heart-rate-zone"],
        "sedentary-period": ["sedentary-period"],
        "time-in-heart-rate-zone": ["time-in-heart-rate-zone"],
        "respiratory-rate-sleep-summary": ["respiratory-rate-sleep-summary"],
        "activity-level": ["activity-level"],
        "altitude": ["altitude"],
        "floors": ["floors"],
        "blood-glucose": ["blood-glucose"],
        "height": ["height"],
        "hydration-log": ["hydration-log"],
        "nutrition-log": ["nutrition-log"],
        "hydration": ["hydration-log"],
        "nutrition": ["nutrition-log"],
    }

    raw_types: List[str] = []
    if data_types:
        for dt in data_types:
            if dt and dt not in raw_types:
                raw_types.append(dt)
    elif data_type:
        raw_types.append(data_type)

    types_to_sync: Optional[List[str]] = None
    if raw_types:
        mapped_types: List[str] = []
        for dt in raw_types:
            for resolved_dt in COLLECTION_MAP.get(dt, [dt]):
                if resolved_dt not in mapped_types:
                    mapped_types.append(resolved_dt)
        types_to_sync = mapped_types

    target_date_str = earliest_date_str or date_str
    days = 3
    if target_date_str:
        try:
            target_date = date.fromisoformat(target_date_str[:10])
            diff = (date.today() - target_date).days
            days = max(1, min(diff + 2, 30))
        except Exception:
            days = 7

    db_path = get_db_path()
    from longevidade.ingestion.google_retry import mark_google_retry
    from longevidade.sync_lock import file_sync_lock, read_sync_lock_owner, SyncLockTimeoutError
    from longevidade.sync_logging import append_sync_log
    from longevidade.sync_status import record_sync_contention, track_sync
    lock_file = db_path.parent / 'sync.lock'
    try:
        with file_sync_lock(lock_path=lock_file, timeout_seconds=0.1, owner='webhook_google'):
            initialize_db(db_path)
            repo = LongevityRepository(db_path)
            if deleted_events:
                with repo._get_connection() as conn:
                    for del_ev in deleted_events:
                        rec_id = del_ev.get("recordId")
                        del_dt = del_ev.get("dataType")
                        st_iso = del_ev.get("startTime")
                        et_iso = del_ev.get("endTime")
                        if rec_id:
                            conn.execute(
                                "DELETE FROM health_data_points WHERE provider = 'google_health' AND (id = ? OR id LIKE ?);",
                                (str(rec_id), f"%/{rec_id}"),
                            )
                        elif del_dt and st_iso and et_iso:
                            conn.execute(
                                "DELETE FROM health_data_points WHERE provider = 'google_health' AND data_type = ? AND start_time >= ? AND start_time < ?;",
                                (str(del_dt), str(st_iso), str(et_iso)),
                            )
                    conn.commit()
            with track_sync(repo, "webhook") as run:
                run.start("google_health")
                result = sync_google_health_api(repo=repo, days=days, client=client, selected_types=types_to_sync)
                outcome = run.finish("google_health", result)
                append_sync_log(
                    db_path,
                    "INFO" if outcome in {"success", "no_new_data"} else "WARNING",
                    origin="webhook",
                    source="google_health",
                    event="webhook_sync_done",
                    status=outcome,
                    message=f"Sincronização de webhook Google Health finalizada: outcome={outcome}.",
                )
                if outcome in {"success", "no_new_data"}:
                    return
    except SyncLockTimeoutError:
        record_sync_contention(db_path, "webhook")
        holder = read_sync_lock_owner(lock_file)
        holder_note = f" ({holder['label']})" if holder and holder.get("label") else ""
        append_sync_log(
            db_path,
            "WARNING",
            origin="webhook",
            source="lock",
            event="lock_busy",
            status="lock_busy",
            message=f"Webhook Google Health adiado: lock ocupado{holder_note}.",
        )
        logger.warning('Sincronização de webhook não iniciada: outra sincronização está em andamento.')
    except Exception as exc:
        append_sync_log(
            db_path,
            "ERROR",
            origin="webhook",
            source="google_health",
            event="webhook_sync_error",
            status="error",
            error_type=type(exc).__name__,
            message="Falha na sincronização de webhook do Google Health.",
        )
        logger.error('Falha na sincronização de webhook do Google Health.')

    try:
        mark_google_retry(db_path)
    except OSError:
        logger.error('Não foi possível registrar a repetição da sincronização do Google Health.')


@router.post("/webhook")
async def google_health_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    authorization: Optional[str] = Header(None, alias="Authorization"),
    signature: Optional[str] = Header(None, alias="GOOGLE-HEALTH-API-SIGNATURE"),
) -> Response:
    """
    Endpoint de notificação e webhook da Google Health API (P1.3, P1.4, P1.7).
    - Validação de endpointAuthorization (Header Authorization).
    - Handshake de verificação ({"type": "verification"}).
    - Verificação criptográfica de GOOGLE-HEALTH-API-SIGNATURE (ECDSA P-256 / SHA-256).
    - Suporte a lotes/batches (1..99) com coalescência por healthUserId e intervalos civis/físicos.
    - Tratamento de operações UPSERT, DELETE, user-deleted e user-revoked-access.
    - Resposta imediata HTTP 204 No Content para eventos.
    """
    raw_body = await request.body()

    try:
        body_json = json.loads(raw_body.decode("utf-8")) if raw_body else {}
    except Exception:
        raise HTTPException(status_code=400, detail="Corpo da requisição deve ser JSON válido.")

    is_verification = isinstance(body_json, dict) and body_json.get("type") == "verification"

    # 1. Validação de Autorização (endpointAuthorization)
    expected_secret = os.environ.get("GOOGLE_HEALTH_WEBHOOK_SECRET") or os.environ.get("GOOGLE_HEALTH_ENDPOINT_AUTH")
    if expected_secret:
        if not authorization:
            raise HTTPException(status_code=401, detail="Header Authorization ausente.")
        if not _verify_webhook_authorization(authorization, expected_secret):
            raise HTTPException(status_code=401, detail="Credenciais de Authorization inválidas.")
    elif is_verification:
        raise HTTPException(status_code=401, detail="Segredo de verificação do webhook não configurado.")

    # 2. Handshake de verificação
    if is_verification:
        return JSONResponse(status_code=200, content={"status": "verified"})

    # 3. Verificação da assinatura GOOGLE-HEALTH-API-SIGNATURE
    if signature:
        sig_valid = signature_verifier.verify(raw_body, signature)
        if not sig_valid:
            raise HTTPException(status_code=401, detail="Assinatura GOOGLE-HEALTH-API-SIGNATURE inválida.")
    elif os.environ.get("GOOGLE_HEALTH_REQUIRE_SIGNATURE", "").lower() in ("true", "1"):
        raise HTTPException(status_code=401, detail="Header GOOGLE-HEALTH-API-SIGNATURE obrigatório.")
    elif not expected_secret:
        raise HTTPException(status_code=401, detail="Webhook sem autenticação configurada ou assinatura válida.")

    # 4. Normalização de batches e extração de eventos (P1.3)
    payloads = normalize_webhook_payloads(body_json)
    events = extract_notification_events(payloads)

    # 5. Processamento coalescido por healthUserId no lote HTTP
    token_path = get_default_token_path()
    batched_by_user: Dict[str, Dict[str, Any]] = {}

    for ev in events:
        try:
            op = (ev.operation or "UPSERT").lower()
            dt = (ev.dataType or "").lower()
            is_system = (
                op in ("user-deleted", "user-revoked-access", "revoked")
                or GoogleHealthDataTypeRegistry.is_system_event(op)
                or dt in ("user-deleted", "user-revoked-access")
                or GoogleHealthDataTypeRegistry.is_system_event(dt)
            )
            if is_system:
                sys_event_name = (
                    ev.operation
                    if (op in ("user-deleted", "user-revoked-access", "revoked") or GoogleHealthDataTypeRegistry.is_system_event(op))
                    else ev.dataType
                )
                logger.warning('Google Health webhook: evento de ciclo de vida recebido.')
                cl = GoogleHealthClient(token_path=token_path)
                if cl.credentials:
                    if not ev.healthUserId or cl.credentials.health_user_id == ev.healthUserId:
                        cl.credentials.reauthentication_required = True
                        cl.credentials.last_error = f"Acesso revogado/deletado (evento webhook: {sys_event_name})."
                        cl.credentials.save_to_file(token_path)
                continue

            user_key = ev.healthUserId or "__default__"
            bucket = batched_by_user.setdefault(
                user_key,
                {
                    "health_user_id": ev.healthUserId,
                    "data_types": [],
                    "dates": [],
                    "deleted_events": [],
                },
            )
            if ev.dataType and ev.dataType not in bucket["data_types"]:
                bucket["data_types"].append(ev.dataType)

            for d_str in iter_interval_dates(ev.intervals):
                if d_str not in bucket["dates"]:
                    bucket["dates"].append(d_str)

            if op == "delete":
                logger.info('Google Health webhook: notificação DELETE recebida; agendando reconciliação.')
                first_iv = ev.intervals[0] if (ev.intervals and len(ev.intervals) > 0) else None
                bucket["deleted_events"].append({
                    "dataType": ev.dataType,
                    "recordId": ev.recordId,
                    "startTime": first_iv.startTime if first_iv else None,
                    "endTime": first_iv.endTime if first_iv else None,
                })
        except Exception:
            logger.error('Erro isolado ao processar evento de webhook.')

    for bucket in batched_by_user.values():
        unique_types = bucket["data_types"]
        single_type = unique_types[0] if len(unique_types) == 1 else None
        earliest_date = min(bucket["dates"]) if bucket["dates"] else None
        background_tasks.add_task(
            _process_webhook_sync,
            data_type=single_type,
            date_str=earliest_date,
            health_user_id=bucket["health_user_id"],
            data_types=unique_types or None,
            earliest_date_str=earliest_date,
            deleted_events=bucket["deleted_events"] or None,
        )

    # 6. Resposta imediata 204 No Content
    return Response(status_code=status.HTTP_204_NO_CONTENT)


