from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Response

from backend.app.config import get_db_path
from backend.app.readiness_data import load_readiness_rows, profile_local_date, readiness_for_day, rows_by_date
from longevidade.db.repository import LongevityRepository

router = APIRouter(prefix="/api/daily-guidance", tags=["Daily Guidance"])


@router.get("")
def get_daily_guidance(
    response: Response,
    date_ref: date = Query(..., description="Data civil selecionada na dashboard"),
) -> dict[str, Any]:
    """Return the same versioned readiness calculation used by the Hub dashboard."""
    response.headers["Cache-Control"] = "no-store"
    try:
        repo = LongevityRepository(get_db_path())
        profile = repo.get_user_profile()
        local_today, timezone_name = profile_local_date(profile)
        if date_ref > local_today:
            raise HTTPException(status_code=422, detail="A data da orientação não pode estar no futuro.")
        start_date = date_ref - timedelta(days=60)
        enriched_rows = load_readiness_rows(
            repo, start_date, date_ref, timezone_name,
            night_first_day=date_ref - timedelta(days=30),
        )
        checkins = {
            item["date_ref"]: item
            for item in repo.get_daily_checkins_between(start_date.isoformat(), date_ref.isoformat())
        }
    except FileNotFoundError:
        profile = {}
        enriched_rows = []
        checkins = {}
        local_today, timezone_name = profile_local_date(profile)
        if date_ref > local_today:
            raise HTTPException(status_code=422, detail="A data da orientação não pode estar no futuro.")
    readiness = readiness_for_day(date_ref, rows_by_date(enriched_rows), profile, checkins)
    readiness["data_as_of"] = date_ref.isoformat()
    readiness["timezone"] = timezone_name
    return readiness
