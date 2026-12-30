"""Serviços MCP para exames laboratoriais, 67 biomarcadores derivados e idade biológica."""

from __future__ import annotations

from datetime import date
import json
from typing import Any

from longevidade.calculators.kdm_age import (
    build_kdm_history_rows,
    calculate_kdm_biological_age,
    latest_kdm_biomarker_values,
)
from longevidade.ingestion.lab_parser import OPTIMAL_LONGEVITY_TARGETS
from longevidade.lab_provenance import CLINICALLY_ELIGIBLE_LAB_ORIGINS
from longevidade.mcp.config import McpRuntimeConfig, get_repository
from longevidade.mcp.formatting import McpDomainError, parse_iso_date, sanitize_json_value
from longevidade.metrics.dashboard_service import profile_local_date
from longevidade.metrics.engine import (
    build_biomarkers_catalog_payload,
    compute_derived_biomarkers_snapshot,
)
from longevidade.reports.lab_reference import lab_reference_status


def get_labs(
    config: McpRuntimeConfig,
    *,
    metric_key: str | None = None,
    category: str | None = None,
    collected_from: str | None = None,
    collected_until: str | None = None,
    query: str | None = None,
    latest_only: bool = False,
    include_non_eligible: bool = False,
    include_targets: bool = True,
    limit: int = 500,
) -> dict[str, Any]:
    """Consulta histórico ou últimos exames laboratoriais preservando raw_value/raw_unit."""
    if not 1 <= limit <= 5000:
        raise McpDomainError("limit deve estar entre 1 e 5000.")
    start_iso = parse_iso_date(collected_from, "collected_from").isoformat() if collected_from else None
    end_iso = parse_iso_date(collected_until, "collected_until").isoformat() if collected_until else None
    if start_iso and end_iso and start_iso > end_iso:
        raise McpDomainError("collected_from deve ser anterior ou igual a collected_until.")

    if not config.db_path.is_file():
        return {
            "count": 0,
            "latest_only": latest_only,
            "distinct_dates": [],
            "excluded_non_eligible_count": 0,
            "items": [] if not latest_only else {},
            **({"optimal_targets": OPTIMAL_LONGEVITY_TARGETS} if include_targets else {}),
        }

    repo = get_repository(config)
    origins = None if include_non_eligible else CLINICALLY_ELIGIBLE_LAB_ORIGINS
    distinct_dates = repo.get_distinct_lab_dates(record_origins=origins)
    excluded_count = repo.count_lab_results_excluded_from_clinical_use()

    key_filter = metric_key.strip().casefold() if metric_key else None
    cat_filter = category.strip().casefold() if category else None
    q_filter = query.strip().casefold() if query else None

    if latest_only:
        latest_raw = repo.get_latest_labs_by_key(record_origins=origins)
        filtered_map: dict[str, dict[str, Any]] = {}
        for k, row in latest_raw.items():
            if key_filter and k.casefold() != key_filter and key_filter not in k.casefold():
                continue
            if cat_filter and str(row.get("category") or "").casefold() != cat_filter:
                continue
            if q_filter and (
                q_filter not in k.casefold()
                and q_filter not in str(row.get("metric_name") or "").casefold()
            ):
                continue
            collected = str(row.get("collected_at") or "")[:10]
            if start_iso and collected < start_iso:
                continue
            if end_iso and collected > end_iso:
                continue
            filtered_map[k] = {**row, "reference_status": lab_reference_status(row)}
        payload: dict[str, Any] = {
            "count": len(filtered_map),
            "latest_only": True,
            "distinct_dates": distinct_dates,
            "excluded_non_eligible_count": excluded_count,
            "items": filtered_map,
        }
    else:
        rows = repo.get_lab_results(
            limit=limit,
            record_origins=origins,
            collected_from=start_iso,
            collected_until=end_iso,
            name_query=query.strip() if query else None,
        )
        items: list[dict[str, Any]] = []
        for row in rows:
            if key_filter:
                rk = str(row.get("metric_key") or "").casefold()
                if rk != key_filter and key_filter not in rk:
                    continue
            if cat_filter and str(row.get("category") or "").casefold() != cat_filter:
                continue
            items.append({**row, "reference_status": lab_reference_status(row)})
        payload = {
            "count": len(items),
            "latest_only": False,
            "distinct_dates": distinct_dates,
            "excluded_non_eligible_count": excluded_count,
            "items": items,
        }

    if include_targets:
        payload["optimal_targets"] = OPTIMAL_LONGEVITY_TARGETS
    return sanitize_json_value(payload)


def get_derived_biomarkers(
    config: McpRuntimeConfig,
    *,
    target_date: str | None = None,
    cohort_variant: str = "nhanes",
    include_catalog: bool = False,
    include_persisted_history: bool = False,
) -> dict[str, Any]:
    """Avalia as 67 métricas derivadas sem mutar o banco de dados."""
    if target_date:
        parse_iso_date(target_date, "target_date")

    if not config.db_path.is_file():
        result: dict[str, Any] = {
            "status": "database_not_found",
            "metrics": [],
            "by_category": {},
            "available_dates": [],
        }
        if include_catalog:
            result["catalog"] = build_biomarkers_catalog_payload()
        return sanitize_json_value(result)

    repo = get_repository(config)
    snapshot = compute_derived_biomarkers_snapshot(
        repo,
        target_date=target_date,
        cohort_variant=cohort_variant,
        persist=False,
    )
    if include_catalog:
        snapshot["catalog"] = build_biomarkers_catalog_payload()
    if include_persisted_history:
        snapshot["persisted_history"] = repo.get_derived_metric_records(
            measured_at=target_date,
            cohort_variant=cohort_variant,
        )
    return sanitize_json_value(snapshot)


def _parse_biomarkers_used(raw_value: Any) -> list[str]:
    if isinstance(raw_value, list):
        return [str(x) for x in raw_value if str(x).strip()]
    if isinstance(raw_value, str):
        try:
            parsed = json.loads(raw_value)
            if isinstance(parsed, list):
                return [str(x) for x in parsed if str(x).strip()]
        except json.JSONDecodeError:
            pass
        return [item.strip() for item in raw_value.split(",") if item.strip()]
    return []


def get_biological_age(
    config: McpRuntimeConfig,
    *,
    limit: int = 20,
) -> dict[str, Any]:
    """Retorna histórico de PhenoAge, histórico KDM salvo e estimativa KDM ao vivo."""
    if not 1 <= limit <= 200:
        raise McpDomainError("limit deve estar entre 1 e 200.")

    if not config.db_path.is_file():
        return {
            "phenoage_history": [],
            "latest_phenoage": None,
            "kdm_history": [],
            "latest_saved_kdm": None,
            "live_kdm": None,
            "profile_snapshot": None,
        }

    repo = get_repository(config)
    pheno_history = repo.get_phenoage_history(
        limit=limit,
        record_origins=CLINICALLY_ELIGIBLE_LAB_ORIGINS,
    )
    kdm_history = repo.get_kdm_history(limit=limit)
    for rec in kdm_history:
        rec["biomarkers_used"] = _parse_biomarkers_used(rec.get("biomarkers_used"))

    latest_saved_kdm = repo.get_latest_kdm_record()
    if latest_saved_kdm:
        latest_saved_kdm["biomarkers_used"] = _parse_biomarkers_used(
            latest_saved_kdm.get("biomarkers_used")
        )
        latest_saved_kdm["status"] = "complete"
        latest_saved_kdm.setdefault("missing_biomarkers", [])

    profile = repo.get_user_profile()
    local_today, _ = profile_local_date(profile)
    chrono_val = profile.get("chronological_age")
    if chrono_val is None and profile.get("birthdate"):
        try:
            b_dt = date.fromisoformat(str(profile["birthdate"])[:10])
            chrono_val = float(
                local_today.year
                - b_dt.year
                - ((local_today.month, local_today.day) < (b_dt.month, b_dt.day))
            )
        except ValueError:
            chrono_val = None

    if chrono_val is not None:
        all_labs = repo.get_lab_results(limit=1000, record_origins=CLINICALLY_ELIGIBLE_LAB_ORIGINS)
        all_metrics = repo.get_daily_metrics(days=365)
        latest_values = latest_kdm_biomarker_values(all_labs, all_metrics)
        historical_rows = build_kdm_history_rows(all_labs, all_metrics, float(chrono_val))
        live_kdm = calculate_kdm_biological_age(
            float(chrono_val), latest_values, historical_data=historical_rows
        )
    else:
        live_kdm = {
            "status": "incomplete",
            "reason": "missing_chronological_age",
            "kdm_age": None,
            "kdm_delta": None,
            "missing_biomarkers": ["chronological_age"],
        }

    return sanitize_json_value({
        "phenoage_history": pheno_history,
        "latest_phenoage": pheno_history[0] if pheno_history else None,
        "phenoage_excluded_count": repo.count_phenoage_records_excluded_from_clinical_use(),
        "kdm_history": kdm_history,
        "latest_saved_kdm": latest_saved_kdm,
        "live_kdm": live_kdm,
        "profile_snapshot": repo.get_profile_biological_age_snapshot(),
    })
