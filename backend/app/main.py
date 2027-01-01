from contextlib import asynccontextmanager
import logging
import os
from pathlib import Path
import threading
from typing import Tuple
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.app.config import get_db_path
from backend.app.access import router as owner_router, authorization_middleware
from longevidade import __version__
from longevidade.db.schema import initialize_db

from backend.app.routers import (
    ai,
    cgm,
    checkins,
    compliance,
    context_insights,
    correlations,
    dashboard,
    daily_guidance,
    energy_circadian,
    google_health,
    interventions,
    kdm,
    labs,
    mcp_settings,
    metrics,
    n_of_1,
    phenoage,
    physical_assessments,
    pipeline,
    profile,
    quality,
    reports,
    supplements,
    timeline,
    workouts,
    zepp,
    steps,
    biomarkers,
    personal_auth,
)



DEFAULT_LOCAL_ALLOWED_ORIGINS: Tuple[str, ...] = (
    "http://127.0.0.1:8886",
    "http://localhost:8886",
    "http://127.0.0.1:8887",
    "http://localhost:8887",
)


def _public_origin_from_env() -> str | None:
    raw = (os.environ.get("LONGEVIDADE_PUBLIC_URL") or "").strip()
    if not raw:
        return None
    parsed = urlsplit(raw)
    if parsed.scheme in ("http", "https") and parsed.netloc:
        return f"{parsed.scheme}://{parsed.netloc}"
    return None


def _parse_cors_origins() -> Tuple[str, ...]:
    raw = os.environ.get("LONGEVIDADE_CORS_ORIGINS")
    if not raw:
        base = list(DEFAULT_LOCAL_ALLOWED_ORIGINS)
    else:
        base = [
            origin.strip()
            for origin in raw.replace(";", ",").split(",")
            if origin.strip()
        ]
        if not base:
            base = list(DEFAULT_LOCAL_ALLOWED_ORIGINS)
        if any(origin == "*" for origin in base):
            raise ValueError("LONGEVIDADE_CORS_ORIGINS must not contain wildcard *")

    public_origin = _public_origin_from_env()
    if public_origin and public_origin not in base:
        base.append(public_origin)
    return tuple(base)


LOCAL_ALLOWED_ORIGINS = _parse_cors_origins()


def _get_cors_origin_regex() -> str:
    custom = os.environ.get("LONGEVIDADE_CORS_ORIGIN_REGEX")
    if custom:
        return custom
    if os.environ.get("LONGEVIDADE_ALLOW_LAN") == "1":
        return r"^https?://(localhost|127\.0\.0\.1|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+|172\.(?:1[6-9]|2\d|3[0-1])\.\d+\.\d+)(:\d+)?$"
    return r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$"


LOCAL_ALLOWED_ORIGIN_REGEX = _get_cors_origin_regex()


def _run_startup_reconcile(db_path: Path) -> None:
    import time
    from longevidade.context.safe_reconcile import needs_timeline_reconcile, reconcile_with_backup
    from longevidade.sync_lock import SyncLockTimeoutError, read_sync_lock_owner
    from longevidade.sync_logging import append_sync_log

    if not needs_timeline_reconcile(db_path):
        append_sync_log(
            db_path,
            "INFO",
            origin="startup",
            source="reconcile",
            event="startup_reconcile_skipped",
            status="skipped",
            message="Reconciliação inicial dispensada: linha do tempo já atualizada (sync.lock livre).",
        )
        return

    started = time.monotonic()
    append_sync_log(
        db_path,
        "INFO",
        origin="startup",
        source="reconcile",
        event="startup_reconcile_start",
        status="running",
        message="Iniciando backup e reconciliação da linha do tempo na inicialização do servidor.",
    )
    try:
        from longevidade.context.service import get_timeline_service
        service = get_timeline_service(db_path)
        reconcile_with_backup(service, db_path, lock_owner="startup_reconcile")
        append_sync_log(
            db_path,
            "INFO",
            origin="startup",
            source="reconcile",
            event="startup_reconcile_done",
            status="success",
            duration_s=time.monotonic() - started,
            message="Backup e reconciliação inicial da linha do tempo concluídos.",
        )
    except SyncLockTimeoutError:
        holder = read_sync_lock_owner(db_path.parent / "sync.lock")
        holder_msg = f" (operação ativa: {holder['label']})" if holder and holder.get("label") else ""
        append_sync_log(
            db_path,
            "WARNING",
            origin="startup",
            source="reconcile",
            event="lock_busy",
            status="lock_busy",
            message=f"Reconciliação inicial adiada: lock ocupado{holder_msg}.",
        )
    except Exception as exc:
        append_sync_log(
            db_path,
            "WARNING",
            origin="startup",
            source="reconcile",
            event="startup_reconcile_error",
            status="error",
            duration_s=time.monotonic() - started,
            error_type=type(exc).__name__,
            message="Reconciliação inicial não concluída; consulte o estado da linha do tempo.",
        )
        logging.getLogger(__name__).warning('Reconciliação inicial não concluída; consulte o estado da linha do tempo.')


@asynccontextmanager
async def lifespan(app: FastAPI):
    db_path = get_db_path()
    initialize_db(db_path)
    if os.getenv("PYTEST_CURRENT_TEST"):
        _run_startup_reconcile(db_path)
    else:
        threading.Thread(
            target=_run_startup_reconcile,
            args=(db_path,),
            name="longevidade-startup-reconcile",
            daemon=True,
        ).start()
    yield


app = FastAPI(
    title="Longevidade Hub API",
    version=__version__,
    description="API local e auditável para inteligência e monitoramento de longevidade com Copiloto IA.",
    lifespan=lifespan,
)

app.middleware("http")(authorization_middleware)


@app.middleware("http")
async def prevent_stale_frontend_entrypoint(request: Request, call_next):
    response = await call_next(request)
    if request.url.path in {"/", "/index.html"}:
        response.headers["Cache-Control"] = "no-store"
    return response

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(LOCAL_ALLOWED_ORIGINS),
    allow_origin_regex=LOCAL_ALLOWED_ORIGIN_REGEX,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(timeline.router)
app.include_router(context_insights.router)
app.include_router(metrics.router)
app.include_router(labs.router)
app.include_router(phenoage.router)
app.include_router(kdm.router)
app.include_router(n_of_1.router)
app.include_router(cgm.router)
app.include_router(reports.router)
app.include_router(profile.router)
app.include_router(google_health.router)
app.include_router(ai.router)
app.include_router(supplements.router)
app.include_router(compliance.router)
app.include_router(interventions.router)
app.include_router(pipeline.router)
app.include_router(physical_assessments.router)
app.include_router(personal_auth.router)
app.include_router(owner_router)
app.include_router(quality.router)
app.include_router(checkins.router)
app.include_router(daily_guidance.router)
app.include_router(dashboard.router)
app.include_router(energy_circadian.router)
app.include_router(correlations.router)
app.include_router(workouts.router)
app.include_router(zepp.router)
app.include_router(steps.router)
app.include_router(biomarkers.router)
app.include_router(mcp_settings.router)

# Aliases para integrações externas e scripts legados
app.add_api_route("/api/sync/all", metrics.sync_all_sources, methods=["POST"], tags=["Sync"])
app.add_api_route("/api/v1/sync/zepp", metrics.sync_zepp_data, methods=["POST"], tags=["Sync"])
app.add_api_route("/api/sync/status", metrics.get_sync_status, methods=["GET"], tags=["Sync"])
app.add_api_route("/api/metrics/steps/analytics", steps.get_steps_analytics, methods=["GET"], tags=["Steps"])


@app.get("/api/health")
def health_check():
    db_path = get_db_path()
    db_connected = False
    user_version = None
    db_error = None
    if db_path.exists():
        try:
            import sqlite3
            with sqlite3.connect(db_path, timeout=5.0) as conn:
                row = conn.execute("SELECT 1;").fetchone()
                if row and row[0] == 1:
                    db_connected = True
                ver_row = conn.execute("PRAGMA user_version;").fetchone()
                if ver_row:
                    user_version = ver_row[0]
        except Exception as exc:
            db_error = str(exc)

    return {
        "status": "ok" if db_connected else "degraded",
        "system": "Longevidade Hub",
        "database_connected": db_connected,
        "user_version": user_version,
        "version": app.version,
        **({"database_error": db_error} if db_error else {}),
    }


@app.get("/api/version")
def get_version():
    return {
        "version": app.version,
        "system": "Longevidade Hub",
    }


# Serve arquivos estáticos do frontend se compilado em dist
frontend_dist = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if frontend_dist.exists():
    app.mount("/", StaticFiles(directory=str(frontend_dist), html=True), name="frontend")
