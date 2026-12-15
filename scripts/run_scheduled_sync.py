#!/usr/bin/env python3
"""
Longevidade Hub — Script Autônomo de Sincronização Agendada
Executa a sincronização completa de métricas (Zepp, Google Health, Hevy, KDM)
diretamente no banco SQLite do Longevidade Hub.

Pode ser disparado via Agendador de Tarefas do Windows, Hermes Cron ou linha de comando.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import traceback
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

# Garante que a raiz do projeto e 'src' estejam no sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from backend.app.config import (
    GOOGLE_DATA_DIR,
    ZEPP_DATA_DIR,
    get_db_path,
)
from longevidade.calculators.kdm_age import (
    build_kdm_history_rows,
    calculate_kdm_biological_age,
    latest_kdm_biomarker_values,
    recalculate_kdm_silently,
)
from longevidade.db.repository import LongevityRepository
from longevidade.db.schema import initialize_db
from longevidade.ingestion.google_health_client import GoogleHealthClient
from longevidade.ingestion.google_retry import claim_google_retry
from longevidade.ingestion.google_importer import (
    import_google_health_data,
    sync_google_health_api,
)
from longevidade.ingestion.hevy_client import (
    HevyClient,
    HevyCredentials,
    sync_hevy_workouts,
)
from longevidade.ingestion.zepp_importer import import_zepp_data
from longevidade.lab_provenance import CLINICALLY_ELIGIBLE_LAB_ORIGINS
from longevidade.sync_status import SyncRun, aggregate_sync, record_sync_contention, sync_outcome, track_sync


def setup_logger(log_file: Optional[Path] = None) -> logging.Logger:
    """Configura o logger com saída tanto para console quanto para arquivo."""
    logger = logging.getLogger("longevidade.sync_runner")
    logger.setLevel(logging.INFO)
    for existing in list(logger.handlers):
        try:
            existing.close()
        except Exception:
            pass
    logger.handlers.clear()

    formatter = logging.Formatter(
        "[%(asctime)s] [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    if log_file:
        try:
            log_file.parent.mkdir(parents=True, exist_ok=True)
            file_handler = logging.FileHandler(log_file, encoding="utf-8")
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)
        except Exception as exc:
            logger.warning(f"Não foi possível criar o arquivo de log em {log_file}: {exc}")

    return logger


def run_sync(
    repo: Optional[LongevityRepository] = None,
    db_path: Optional[Path] = None,
    skip_zepp: bool = False,
    skip_google: bool = False,
    skip_hevy: bool = False,
    skip_kdm: bool = False,
    logger: Optional[logging.Logger] = None,
    days: Optional[int] = None,
) -> Dict[str, Any]:
    """Executa o pipeline consolidado de sincronização."""
    resolved_db = db_path or get_db_path()
    if logger is None:
        from longevidade.sync_logging import resolve_sync_log_path

        log_path = resolve_sync_log_path(resolved_db)
        logger = setup_logger(log_path)

    start_time = datetime.now(timezone.utc)
    logger.info("=" * 60)
    logger.info(f"Iniciando Sincronização Agendada Longevidade Hub ({resolved_db})")
    logger.info(f"Horário UTC: {start_time.isoformat()}")

    from longevidade.sync_lock import file_sync_lock, read_sync_lock_owner, SyncLockTimeoutError

    lock_file = (resolved_db.parent / "sync.lock") if resolved_db else None
    try:
        with file_sync_lock(lock_path=lock_file, timeout_seconds=5.0, owner="scheduled_sync"):
            return _run_sync_locked(
                repo=repo,
                resolved_db=resolved_db,
                skip_zepp=skip_zepp,
                skip_google=skip_google,
                skip_hevy=skip_hevy,
                skip_kdm=skip_kdm,
                logger=logger,
                days=days,
                start_time=start_time,
            )
    except SyncLockTimeoutError:
        record_sync_contention(resolved_db, "scheduled")
        holder = read_sync_lock_owner(lock_file)
        holder_note = f" (operação ativa: {holder['label']})" if holder and holder.get("label") else ""
        logger.warning(
            f"Sincronização abortada: outra operação de sincronização está em andamento (lock de arquivo ocupado{holder_note})."
        )
        return {
            "timestamp": start_time.isoformat(),
            "zepp": None,
            "google_health": None,
            "hevy": None,
            "kdm": None,
            "success": False,
            "status": "lock_busy",
            "errors": ["Lock de sincronização ocupado por outro processo."],
            "skipped": True,
        }


def _run_sync_locked(
    repo: Optional[LongevityRepository],
    resolved_db: Path,
    skip_zepp: bool,
    skip_google: bool,
    skip_hevy: bool,
    skip_kdm: bool,
    logger: logging.Logger,
    days: Optional[int],
    start_time: datetime,
) -> Dict[str, Any]:
    if repo is None:
        initialize_db(resolved_db)
        repo = LongevityRepository(resolved_db)

    with track_sync(repo, "scheduled") as run:
        return _run_tracked(run, resolved_db, skip_zepp, skip_google, skip_hevy, skip_kdm, logger, days, start_time)


def _run_tracked(
    run: SyncRun,
    resolved_db: Path,
    skip_zepp: bool,
    skip_google: bool,
    skip_hevy: bool,
    skip_kdm: bool,
    logger: logging.Logger,
    days: int | None,
    start_time: datetime,
) -> dict[str, Any]:
    repo = run.repo
    results: Dict[str, Any] = {
        "timestamp": start_time.isoformat(),
        "zepp": None,
        "google_health": None,
        "hevy": None,
        "kdm": None,
        "success": True,
        "errors": [],
    }

    # 1. Zepp Ingestion
    if not skip_zepp:
        logger.info("[1/4] Sincronizando Zepp/Amazfit...")
        run.start("zepp")
        try:
            zepp_res = import_zepp_data(ZEPP_DATA_DIR, repo, days=days)
            results["zepp"] = zepp_res
            outcome = run.finish("zepp", zepp_res)
            status = zepp_res.get("status", "DESCONHECIDO")
            inserted = zepp_res.get("records_inserted", 0)
            logger.info(f"Zepp finalizado: status={status}, inseridos={inserted}.")
            if outcome in {"error", "partial"}:
                results["success"] = False
                results["errors"].append("Zepp falhou durante a sincronização.")
                exception_type = zepp_res.get("exception_type")
                if exception_type in {"ZeppCloudFetchError", "ZeppAuthError"}:
                    # Estas exceções contêm diagnósticos sanitizados pelo importador.
                    # Não registrar respostas do provedor nem mensagens arbitrárias do parser.
                    safe_message = zepp_res.get("exception_message")
                    if safe_message:
                        logger.error("Zepp diagnóstico (%s): %s", exception_type, safe_message)
                    else:
                        logger.error("Zepp diagnóstico (%s).", exception_type)
                else:
                    logger.error("Zepp falhou durante a sincronização (tipo=%s).", exception_type or "não informado")
        except Exception:
            run.finish("zepp", {"status": "error"})
            results["success"] = False
            err_msg = "Zepp falhou durante a sincronização."
            results["errors"].append(err_msg)
            logger.error(err_msg)
    else:
        logger.info("[1/4] Zepp ignorado por configuração (--skip-zepp).")

    # 2. Google Health Ingestion
    if not skip_google:
        logger.info("[2/4] Sincronizando Google Health API...")
        run.start("google_health")
        google_summary = []
        try:
            # 2a. Reconciliação de dados locais (arquivos gerados por scripts/exportações)
            local_res = import_google_health_data(GOOGLE_DATA_DIR, repo)
            google_summary.append(f"Local: {local_res.get('status')} ({local_res.get('records_inserted', 0)} ins)")

            # 2b. API v4 direta se autenticada
            gh_client = GoogleHealthClient()
            if gh_client.is_authenticated() and not gh_client.is_reauthentication_required():
                pending_retry = claim_google_retry(resolved_db)
                api_res = sync_google_health_api(repo=repo, days=30, client=gh_client)
                if sync_outcome(api_res) in {"success", "no_new_data"}:
                    pending_retry.unlink(missing_ok=True)
                google_summary.append(f"API v4: {api_res.get('status')} ({api_res.get('records_inserted', 0)} ins)")
                results["google_health"] = {"local": local_res, "api": api_res}
            else:
                google_summary.append("API v4: não autenticada (ignorado)")
                results["google_health"] = {"local": local_res, "api": None}

            outcome = aggregate_sync([sync_outcome(local_res), sync_outcome(results["google_health"]["api"])])
            run.finish("google_health", {"outcome": outcome})
            if outcome in {"error", "partial"}:
                results["errors"].append("A coleta do Google Health não foi concluída.")
            logger.info(f"Google Health finalizado: {'; '.join(google_summary)}")
        except Exception:
            run.finish("google_health", {"status": "error"})
            err_msg = "Google Health falhou durante a sincronização."
            results["errors"].append(err_msg)
            logger.warning(err_msg)
    else:
        logger.info("[2/4] Google Health ignorado por configuração (--skip-google).")

    # 3. Hevy Workouts Ingestion
    if not skip_hevy:
        logger.info("[3/4] Sincronizando Hevy Workouts...")
        run.start("hevy")
        try:
            if HevyCredentials.get_api_key():
                hevy_client = HevyClient()
                hevy_res = sync_hevy_workouts(repo=repo, client=hevy_client, max_pages=100)
                results["hevy"] = hevy_res
                if run.finish("hevy", hevy_res) in {"error", "partial"}:
                    results["errors"].append("Hevy falhou durante a sincronização.")
                logger.info(f"Hevy finalizado: {hevy_res.get('status')} ({hevy_res.get('records_inserted', 0)} treinos novos/atualizados)")
            else:
                logger.info("Chave do Hevy não configurada. Pulei etapa.")
                results["hevy"] = {"status": "skipped", "reason": "No API key"}
                run.finish("hevy", None)
        except Exception:
            run.finish("hevy", {"status": "error"})
            err_msg = "Hevy falhou durante a sincronização."
            results["errors"].append(err_msg)
            logger.warning(err_msg)
    else:
        logger.info("[3/4] Hevy ignorado por configuração (--skip-hevy).")

    # 4. KDM Recalculation
    if not skip_kdm:
        logger.info("[4/4] Recalculando idade biológica KDM...")
        kdm_res = recalculate_kdm_silently(repo, logger)
        results["kdm"] = kdm_res
    else:
        logger.info("[4/4] Recálculo KDM ignorado por configuração (--skip-kdm).")

    # Registrar execução do pipeline geral
    elapsed = (datetime.now(timezone.utc) - start_time).total_seconds()
    results["status"] = run.outcome
    results["success"] = not results["errors"]
    overall_status = {"partial": "AVISO", "error": "ERRO"}.get(run.outcome, "SUCESSO")
    consolidated_summary = (
        f"Sincronização agendada concluída em {elapsed:.1f}s. Status: {overall_status}. "
        f"Erros/Avisos: {len(results['errors'])}."
    )
    repo.log_pipeline_run(
        source="ScheduledSync",
        records_inserted=0,
        status=overall_status,
        logs=consolidated_summary + (" | " + "; ".join(results["errors"]) if results["errors"] else ""),
    )

    logger.info(consolidated_summary)
    logger.info("=" * 60)
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Runner de sincronização agendada do Longevidade Hub")
    parser.add_argument("--db-path", type=str, default=None, help="Caminho do banco SQLite longevity.sqlite3")
    parser.add_argument("--log-file", type=str, default=None, help="Caminho do arquivo de log")
    parser.add_argument("--skip-zepp", action="store_true", help="Pula a sincronização Zepp/Amazfit")
    parser.add_argument("--skip-google", action="store_true", help="Pula a sincronização Google Health")
    parser.add_argument("--skip-hevy", action="store_true", help="Pula a sincronização Hevy")
    parser.add_argument("--skip-kdm", action="store_true", help="Pula o recálculo do KDM")
    parser.add_argument("--days", type=int, default=None, help="Número de dias para sincronização Zepp (padrão: todo o ano)")
    args = parser.parse_args()

    from longevidade.sync_logging import resolve_sync_log_path

    db_path = Path(args.db_path) if args.db_path else None
    log_file = Path(args.log_file) if args.log_file else resolve_sync_log_path(db_path)
    logger = setup_logger(log_file)

    try:
        res = run_sync(
            db_path=db_path,
            skip_zepp=args.skip_zepp,
            skip_google=args.skip_google,
            skip_hevy=args.skip_hevy,
            skip_kdm=args.skip_kdm,
            logger=logger,
            days=args.days,
        )
        return 0 if res.get("success") else 1
    except Exception:
        logger.critical("Falha crítica na execução da sincronização.")
        return 2


if __name__ == "__main__":
    sys.exit(main())
