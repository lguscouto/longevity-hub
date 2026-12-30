from __future__ import annotations

from datetime import date, datetime
from typing import Any

from backend.app.config import ZEPP_DATA_DIR
from longevidade.db.repository import LongevityRepository
from longevidade.metrics import dashboard_service
from longevidade.metrics.dashboard_service import (
    profile_timezone,
    provenance_for_day,
    readiness_for_day,
    rows_by_date,
)

__all__ = [
    "ZEPP_DATA_DIR",
    "attach_provenance",
    "load_readiness_rows",
    "profile_local_date",
    "profile_timezone",
    "provenance_for_day",
    "readiness_for_day",
    "rows_by_date",
]


def profile_local_date(profile: dict[str, Any]) -> tuple[date, str]:
    zone = profile_timezone(profile)
    return datetime.now(zone).date(), zone.key


def attach_provenance(
    repo: LongevityRepository,
    rows: list[dict[str, Any]],
    *,
    include_zepp_summaries: bool = True,
) -> list[dict[str, Any]]:
    return dashboard_service.attach_provenance(
        repo,
        rows,
        zepp_data_dir=ZEPP_DATA_DIR,
        include_zepp_summaries=include_zepp_summaries,
    )


def load_readiness_rows(
    repo: LongevityRepository,
    first_day: date,
    last_day: date,
    timezone_name: str,
    *,
    night_first_day: date | None = None,
) -> list[dict[str, Any]]:
    return dashboard_service.load_readiness_rows(
        repo,
        first_day,
        last_day,
        timezone_name,
        zepp_data_dir=ZEPP_DATA_DIR,
        night_first_day=night_first_day,
    )
