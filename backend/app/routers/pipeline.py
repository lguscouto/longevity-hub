"""Router para histórico de execuções e logs sanitizados do pipeline de importação."""

from fastapi import APIRouter, Query, Response
from typing import Dict, Any, List, Optional

from backend.app.config import get_db_path
from longevidade.db.repository import LongevityRepository
from longevidade.sync_logging import read_sync_log_entries

router = APIRouter(prefix="/api/pipeline-runs", tags=["Pipeline"])


@router.get("", response_model=List[Dict[str, Any]])
def list_pipeline_runs(limit: int = Query(20, ge=1, le=100)):
    """Retorna o histórico sanitizado de execuções do pipeline de importação."""
    db_path = get_db_path()
    try:
        repo = LongevityRepository(db_path)
        return repo.get_pipeline_runs(limit=limit)
    except FileNotFoundError:
        return []


@router.get("/logs", response_model=Dict[str, Any])
def list_sync_logs(
    response: Response,
    limit: int = Query(100, ge=1, le=500),
    level: Optional[str] = Query(None, pattern="^(INFO|WARNING|ERROR|CRITICAL|info|warning|error|critical)$"),
    source: Optional[str] = Query(None, max_length=40),
    origin: Optional[str] = Query(None, max_length=40),
    q: Optional[str] = Query(None, max_length=120),
):
    """Retorna entradas recentes, filtráveis e sanitizadas de sync.log."""
    response.headers["Cache-Control"] = "no-store"
    db_path = get_db_path()
    entries = read_sync_log_entries(
        db_path,
        limit=limit,
        level=level,
        source=source,
        origin=origin,
        query=q,
    )
    return {
        "entries": entries,
        "total_returned": len(entries),
        "available_levels": ["ERROR", "WARNING", "INFO"],
    }
