from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Query

from backend.app.config import ZEPP_DATA_DIR, get_db_path
from longevidade.db.repository import LongevityRepository
from longevidade.db.schema import initialize_db
from longevidade.metrics.steps_analytics import (
    APP_TIMEZONE,
    APP_TIMEZONE_NAME,
    MONTH_NAMES_PT,
    WEEKDAY_NAMES_PT,
    compute_steps_analytics,
    get_zepp_last_sync,
    load_zepp_step_details,
    parse_hourly_steps_payload as _parse_hourly_steps_payload,
    resolve_daily_step_goal,
)

router = APIRouter(prefix="/api/steps", tags=["Steps"])

__all__ = [
    "APP_TIMEZONE",
    "APP_TIMEZONE_NAME",
    "MONTH_NAMES_PT",
    "WEEKDAY_NAMES_PT",
    "ZEPP_DATA_DIR",
    "_get_zepp_last_sync",
    "_load_zepp_step_details",
    "_parse_hourly_steps_payload",
    "get_steps_analytics",
    "resolve_daily_step_goal",
    "router",
]


def _load_zepp_step_details() -> Tuple[Dict[str, Dict[str, Any]], List[Dict[str, Any]]]:
    return load_zepp_step_details(ZEPP_DATA_DIR)


def _get_zepp_last_sync() -> Optional[str]:
    return get_zepp_last_sync(ZEPP_DATA_DIR)


@router.get("/analytics")
def get_steps_analytics(days: Optional[int] = Query(None, ge=1)):
    """Retorna análise detalhada de passos: médias semanais, mensais, tendências,
    metas, distribuição horária e histórico enriquecido a partir do Zepp OS e daily_metrics.
    """
    db_path = get_db_path()
    initialize_db(db_path)
    repo = LongevityRepository(db_path)
    return compute_steps_analytics(
        repo,
        days=days,
        zepp_data_dir=ZEPP_DATA_DIR,
        app_timezone=APP_TIMEZONE,
    )
