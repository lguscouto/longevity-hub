"""Endpoints da API para o Catálogo e Avaliação de Biomarcadores Derivados (§12)."""

from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Query
from pydantic import BaseModel

from backend.app.config import get_db_path
from longevidade.db.repository import LongevityRepository
from longevidade.db.schema import initialize_db
from longevidade.lab_provenance import CLINICALLY_ELIGIBLE_LAB_ORIGINS
from longevidade.metrics.derived_catalog import (
    DERIVED_METRICS_CATALOG,
    get_derived_metrics_by_category,
)
from longevidade.metrics.engine import (
    build_biomarkers_catalog_payload,
    compute_derived_biomarkers_snapshot,
    evaluate_all_metrics,
)

router = APIRouter(prefix="/api/biomarkers", tags=["Biomarkers"])


class EvaluateBiomarkersPayload(BaseModel):
    raw_inputs: Dict[str, Any]
    measured_at: Optional[str] = None
    birthdate: Optional[str] = None
    cohort_variant: Optional[str] = "nhanes"


def _get_repo() -> LongevityRepository:
    db_path = get_db_path()
    initialize_db(db_path)
    return LongevityRepository(db_path)


@router.get("/catalog")
def get_biomarkers_catalog() -> Dict[str, Any]:
    """Retorna o catálogo completo de métricas com metadados agrupados nas 7 categorias da §12."""
    return build_biomarkers_catalog_payload()


def _compute_derived_biomarkers(
    target_date: Optional[str] = None,
    cohort_variant: Optional[str] = None,
    cohort: Optional[str] = None,
    persist: bool = False,
) -> Dict[str, Any]:
    repo = _get_repo()
    return compute_derived_biomarkers_snapshot(
        repo,
        target_date=target_date,
        cohort_variant=cohort_variant,
        cohort=cohort,
        persist=persist,
    )


@router.get("/derived")
def get_derived_biomarkers(
    target_date: Optional[str] = Query(None, alias="date"),
    cohort_variant: Optional[str] = Query(None, alias="cohort_variant"),
    cohort: Optional[str] = Query(None, alias="cohort"),
) -> Dict[str, Any]:
    """Retorna os indicadores derivados para a data solicitada sem mutações em disco (GET idempotente)."""
    return _compute_derived_biomarkers(
        target_date=target_date,
        cohort_variant=cohort_variant,
        cohort=cohort,
        persist=False,
    )


@router.post("/derived/recalculate")
def recalculate_derived_biomarkers(
    target_date: Optional[str] = Query(None, alias="date"),
    cohort_variant: Optional[str] = Query(None, alias="cohort_variant"),
    cohort: Optional[str] = Query(None, alias="cohort"),
) -> Dict[str, Any]:
    """Calcula e persiste indicadores derivados no banco de dados SQLite."""
    return _compute_derived_biomarkers(
        target_date=target_date,
        cohort_variant=cohort_variant,
        cohort=cohort,
        persist=True,
    )


@router.post("/evaluate")
def evaluate_biomarkers(payload: EvaluateBiomarkersPayload) -> Dict[str, Any]:
    """Endpoint síncrono para avaliar entradas fornecidas diretamente sem persistência."""
    results = evaluate_all_metrics(
        payload.raw_inputs,
        measured_at=payload.measured_at,
        cohort_variant=payload.cohort_variant or "nhanes",
        birthdate=payload.birthdate,
    )
    return {
        "status": "ok",
        "measured_at": payload.measured_at or date.today().isoformat(),
        "cohort_variant": payload.cohort_variant or "nhanes",
        "metrics": results,
    }
