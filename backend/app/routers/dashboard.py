from __future__ import annotations

from datetime import date
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Response

from backend.app.config import ZEPP_DATA_DIR, get_db_path
from backend.app.readiness_data import (
    attach_provenance,
    load_readiness_rows,
    profile_local_date as _local_date,
    provenance_for_day as _provenance_for_day,
    readiness_for_day as _readiness_for_day,
    rows_by_date as _rows_by_date,
)
from backend.app.routers.steps import _load_zepp_step_details, resolve_daily_step_goal
from longevidade.db.repository import LongevityRepository
from longevidade.metrics.dashboard_service import (
    METRIC_LABELS,
    SERIES_METRICS,
    build_dashboard_day,
    build_dashboard_insights,
    build_dashboard_series,
    build_dashboard_weekly,
)
from longevidade.metrics.scoring import score_indicator

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])

__all__ = [
    "METRIC_LABELS",
    "SERIES_METRICS",
    "get_dashboard_day",
    "get_dashboard_insights",
    "get_dashboard_series",
    "get_dashboard_weekly",
    "resolve_daily_step_goal",
    "router",
    "score_indicator",
]


@router.get("/day")
def get_dashboard_day(
    response: Response,
    date_ref: date | None = Query(None, description="Data civil da dashboard, no fuso do perfil"),
) -> dict[str, Any]:
    response.headers["Cache-Control"] = "no-store"
    repo = LongevityRepository(get_db_path())
    try:
        return build_dashboard_day(
            repo,
            date_ref=date_ref,
            zepp_data_dir=ZEPP_DATA_DIR,
            local_date_fn=_local_date,
            load_rows_fn=load_readiness_rows,
            step_details_fn=_load_zepp_step_details,
            readiness_for_day_fn=_readiness_for_day,
            score_indicator_fn=score_indicator,
            resolve_step_goal_fn=resolve_daily_step_goal,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/series")
def get_dashboard_series(
    response: Response,
    metric: str = Query(...),
    start_date: date = Query(...),
    end_date: date = Query(...),
) -> dict[str, Any]:
    response.headers["Cache-Control"] = "no-store"
    repo = LongevityRepository(get_db_path())
    try:
        return build_dashboard_series(
            repo,
            metric=metric,
            start_date=start_date,
            end_date=end_date,
            zepp_data_dir=ZEPP_DATA_DIR,
            local_date_fn=_local_date,
            load_rows_fn=load_readiness_rows,
            attach_provenance_fn=attach_provenance,
            step_details_fn=_load_zepp_step_details,
            readiness_for_day_fn=_readiness_for_day,
            score_indicator_fn=score_indicator,
            resolve_step_goal_fn=resolve_daily_step_goal,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/insights")
def get_dashboard_insights(
    response: Response,
    date_ref: date | None = Query(None),
    limit: int = Query(3, ge=1, le=10),
) -> dict[str, Any]:
    response.headers["Cache-Control"] = "no-store"
    repo = LongevityRepository(get_db_path())
    try:
        return build_dashboard_insights(
            repo,
            date_ref=date_ref,
            limit=limit,
            zepp_data_dir=ZEPP_DATA_DIR,
            local_date_fn=_local_date,
            load_rows_fn=load_readiness_rows,
            score_indicator_fn=score_indicator,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/weekly")
def get_dashboard_weekly(
    response: Response,
    week_of: date | None = Query(None),
) -> dict[str, Any]:
    response.headers["Cache-Control"] = "no-store"
    repo = LongevityRepository(get_db_path())
    try:
        return build_dashboard_weekly(
            repo,
            week_of=week_of,
            zepp_data_dir=ZEPP_DATA_DIR,
            local_date_fn=_local_date,
            load_rows_fn=load_readiness_rows,
            step_details_fn=_load_zepp_step_details,
            readiness_for_day_fn=_readiness_for_day,
            score_indicator_fn=score_indicator,
            resolve_step_goal_fn=resolve_daily_step_goal,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
