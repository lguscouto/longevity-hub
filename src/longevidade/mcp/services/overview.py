"""Serviços MCP de panorama do sistema, perfil clínico e diagnóstico de sincronização."""

from __future__ import annotations

from contextlib import closing
from datetime import date
import sqlite3
from typing import Any

from longevidade.ai.context_builder import build_patient_clinical_context
from longevidade.context.service import get_timeline_service
from longevidade.mcp.config import McpRuntimeConfig, get_repository
from longevidade.mcp.formatting import McpDomainError, sanitize_json_value
from longevidade.mcp.settings import load_mcp_settings
from longevidade.metrics.dashboard_service import profile_local_date
from longevidade.sync_logging import read_sync_log_entries
from longevidade.sync_status import get_sync_snapshot
from longevidade.version import __version__

# Somente tabelas de domínio clínico/saúde — jamais tabelas de auth/segredos.
_DOMAIN_COUNT_TABLES: tuple[str, ...] = (
    "daily_metrics",
    "daily_metric_quality",
    "daily_checkins",
    "lab_results",
    "phenoage_records",
    "kdm_records",
    "derived_metric_records",
    "workouts",
    "workout_exercises",
    "workout_sets",
    "exercise_catalog",
    "exercise_mappings",
    "physical_assessments",
    "physical_assessment_photos",
    "supplement_stack",
    "supplement_logs",
    "supplement_audit_logs",
    "protocol_compliance",
    "interventions",
    "n_of_1_experiments",
    "cgm_readings",
    "cgm_daily_summary",
    "health_events",
    "personal_associations",
    "metric_change_points",
    "health_data_points",
    "zepp_events",
    "ai_insights_history",
    "ai_reports",
    "pipeline_run",
)


def get_hub_status(config: McpRuntimeConfig) -> dict[str, Any]:
    """Retorna estado do banco, versão, data civil do perfil, contagens e sync."""
    persisted_mcp = load_mcp_settings(config.data_dir)
    effective_read_only = bool(config.read_only or persisted_mcp.read_only)
    db_exists = config.db_path.is_file()
    if not db_exists:
        return {
            "status": "database_not_found",
            "system": "Longevidade Hub",
            "version": __version__,
            "database_connected": False,
            "user_version": None,
            "mcp_enabled": persisted_mcp.enabled,
            "read_only_mode": effective_read_only,
            "timezone": "America/Sao_Paulo",
            "local_today": profile_local_date({})[0].isoformat(),
            "table_counts": {},
            "sync_status": None,
        }

    repo = get_repository(config)
    user_version = None
    table_counts: dict[str, int] = {}
    with closing(sqlite3.connect(config.db_path, timeout=10.0)) as conn:
        ver_row = conn.execute("PRAGMA user_version;").fetchone()
        if ver_row:
            user_version = int(ver_row[0])
        existing_tables = {
            str(r[0])
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table';"
            ).fetchall()
        }
        for table in _DOMAIN_COUNT_TABLES:
            if table in existing_tables:
                count_row = conn.execute(f"SELECT COUNT(*) FROM {table};").fetchone()
                table_counts[table] = int(count_row[0]) if count_row else 0

    profile = repo.get_user_profile()
    local_today, timezone_name = profile_local_date(profile)
    sync_snapshot = get_sync_snapshot(repo, live_details=True)

    return sanitize_json_value({
        "status": "ok",
        "system": "Longevidade Hub",
        "version": __version__,
        "database_connected": True,
        "user_version": user_version,
        "mcp_enabled": persisted_mcp.enabled,
        "read_only_mode": effective_read_only,
        "timezone": timezone_name,
        "local_today": local_today.isoformat(),
        "table_counts": table_counts,
        "sync_status": sync_snapshot,
    })


def get_clinical_overview(
    config: McpRuntimeConfig,
    *,
    time_window: str = "30d",
) -> dict[str, Any]:
    """Gera snapshot clínico executivo completo (privacy_mode='full', somente leitura)."""
    if time_window not in {"today", "7d", "30d"}:
        raise McpDomainError("time_window deve ser 'today', '7d' ou '30d'.")
    if not config.db_path.is_file():
        raise McpDomainError("Banco de dados do Longevidade Hub ainda não foi inicializado.")

    repo = get_repository(config)
    profile = repo.get_user_profile()
    local_today, timezone_name = profile_local_date(profile)
    overview_text = build_patient_clinical_context(
        config.db_path,
        privacy_mode="full",
        time_window=time_window,
    )
    return sanitize_json_value({
        "time_window": time_window,
        "privacy_mode": "full",
        "timezone": timezone_name,
        "local_today": local_today.isoformat(),
        "overview_text": overview_text,
    })


def get_profile(config: McpRuntimeConfig) -> dict[str, Any]:
    """Retorna perfil completo e métricas-ouro em modo estritamente somente leitura."""
    if not config.db_path.is_file():
        return {"configured": False, "profile": {}}

    repo = get_repository(config)
    profile = repo.get_user_profile()
    latest_meas = repo.get_latest_weight_measurement()
    bio_snapshot = repo.get_profile_biological_age_snapshot()
    golden = repo.get_profile_golden_metrics()
    active_supps = repo.get_active_supplements_count()

    local_today, timezone_name = profile_local_date(profile)

    current_weight = profile.get("current_weight_kg")
    weight_source = "profile"
    if latest_meas and latest_meas.get("weight_kg") is not None:
        current_weight = latest_meas["weight_kg"]
        weight_source = latest_meas.get("source") or "measurement"

    height_cm = profile.get("height_cm")
    bmi = None
    if current_weight and height_cm and height_cm > 0:
        height_m = float(height_cm) / 100.0
        bmi = round(float(current_weight) / (height_m * height_m), 1)

    birthdate_str = profile.get("birthdate")
    chrono_age = None
    if birthdate_str:
        try:
            bdate = date.fromisoformat(str(birthdate_str)[:10])
            chrono_age = float(
                local_today.year
                - bdate.year
                - ((local_today.month, local_today.day) < (bdate.month, bdate.day))
            )
        except ValueError:
            chrono_age = (
                float(profile["chronological_age"])
                if profile.get("chronological_age") is not None
                else None
            )
    elif profile.get("chronological_age") is not None:
        chrono_age = float(profile["chronological_age"])

    waist_cm = golden.get("waist_cm")
    whtr = round(float(waist_cm) / float(height_cm), 2) if waist_cm and height_cm and height_cm > 0 else None

    vo2 = golden.get("vo2_max")
    vo2_percentile = None
    if vo2 is not None:
        if vo2 >= 48:
            vo2_percentile = "Top 10%"
        elif vo2 >= 42:
            vo2_percentile = "Top 20%"
        elif vo2 >= 35:
            vo2_percentile = "Média Populacional"
        else:
            vo2_percentile = "Abaixo da Média"

    streak_days = None
    start_date_str = profile.get("protocol_start_date")
    if start_date_str:
        try:
            sdate = date.fromisoformat(str(start_date_str)[:10])
            streak_days = max(0, (local_today - sdate).days)
        except ValueError:
            streak_days = None

    emergency_name = profile.get("emergency_contact_name")
    emergency_phone = profile.get("emergency_contact_phone")
    emergency_contact = (
        {"name": emergency_name, "phone": emergency_phone}
        if (emergency_name or emergency_phone)
        else None
    )

    return sanitize_json_value({
        "name": profile.get("name"),
        "email": profile.get("email"),
        "birthdate": birthdate_str,
        "chronological_age": chrono_age,
        "gender": profile.get("gender"),
        "biological_sex": profile.get("biological_sex"),
        "timezone": timezone_name,
        "height_cm": height_cm,
        "current_weight_kg": current_weight,
        "current_weight_source": weight_source,
        "latest_weight_measurement": latest_meas,
        "target_weight_kg": profile.get("target_weight_kg"),
        "bmi": bmi,
        "onboarding_completed": bool(profile.get("onboarding_completed")),
        "biological_age": bio_snapshot,
        "golden_metrics": {
            "date_ref": golden.get("date_ref"),
            "vo2_max": golden.get("vo2_max"),
            "vo2_max_date": golden.get("vo2_max_date"),
            "vo2_max_percentile": vo2_percentile,
            "rhr_bpm": golden.get("rhr_bpm"),
            "hrv_ms": golden.get("hrv_ms"),
            "body_fat_pct": golden.get("body_fat_pct"),
            "body_fat_date": golden.get("body_fat_date"),
            "body_fat_source": golden.get("body_fat_source"),
            "target_body_fat_pct": profile.get("target_body_fat_pct"),
            "waist_cm": golden.get("waist_cm"),
            "waist_date": golden.get("waist_date"),
            "whtr": whtr,
            "grip_strength_kg": golden.get("grip_strength_kg"),
            "spo2_avg_pct": golden.get("spo2_avg_pct"),
        },
        "protocol": {
            "status": "Protocolo Ativo",
            "start_date": start_date_str,
            "streak_days": streak_days,
            "longevity_goals": profile.get("longevity_goals") or [],
        },
        "medical_id": {
            "blood_type": profile.get("blood_type"),
            "allergies": profile.get("allergies"),
            "family_history": profile.get("family_history"),
            "chronic_conditions": profile.get("chronic_conditions"),
            "emergency_contact": emergency_contact,
            "primary_physician": profile.get("primary_physician"),
        },
        "lifestyle": {
            "fasting_window": profile.get("fasting_window"),
            "chronotype": profile.get("chronotype"),
            "daily_water_target_ml": profile.get("daily_water_target_ml"),
            "target_sleep_hours": profile.get("target_sleep_hours"),
            "target_body_fat_pct": profile.get("target_body_fat_pct"),
            "active_supplements_count": active_supps,
        },
        "clinical_flags": {
            "diabetes": bool(profile.get("diabetes")),
            "hypertension": bool(profile.get("hypertension")),
            "current_smoker": bool(profile.get("current_smoker")),
            "antihypertensive_treatment": bool(profile.get("antihypertensive_treatment")),
            "lipid_lowering_treatment": bool(profile.get("lipid_lowering_treatment")),
            "prior_cvd": bool(profile.get("prior_cvd")),
        },
    })


def get_sync_diagnostics(
    config: McpRuntimeConfig,
    *,
    pipeline_limit: int = 20,
    logs_limit: int = 50,
    log_level: str | None = None,
    log_source: str | None = None,
    log_origin: str | None = None,
    log_query: str | None = None,
) -> dict[str, Any]:
    """Retorna diagnósticos sanitizados de sincronização sem expor credenciais/tokens."""
    if not 1 <= pipeline_limit <= 100:
        raise McpDomainError("pipeline_limit deve estar entre 1 e 100.")
    if not 1 <= logs_limit <= 500:
        raise McpDomainError("logs_limit deve estar entre 1 e 500.")
    if log_level and log_level.upper() not in {"INFO", "WARNING", "ERROR", "CRITICAL"}:
        raise McpDomainError("log_level deve ser INFO, WARNING, ERROR ou CRITICAL.")

    if not config.db_path.is_file():
        return {
            "sync_snapshot": None,
            "pipeline_runs": [],
            "sync_logs": [],
            "zepp_streams": [],
            "google_health_sync_state": [],
            "timeline_reconcile_status": [],
        }

    repo = get_repository(config)
    sync_snapshot = get_sync_snapshot(repo, live_details=True)
    pipeline_runs = repo.get_pipeline_runs(limit=pipeline_limit)
    sync_logs = read_sync_log_entries(
        config.db_path,
        limit=logs_limit,
        level=log_level,
        source=log_source,
        origin=log_origin,
        query=log_query,
    )
    zepp_streams = repo.get_zepp_sync_state()
    google_state = repo.get_google_health_sync_state()
    timeline_reconcile = get_timeline_service(config.db_path).get_reconcile_status()

    return sanitize_json_value({
        "sync_snapshot": sync_snapshot,
        "pipeline_runs": pipeline_runs,
        "sync_logs": sync_logs,
        "zepp_streams": zepp_streams,
        "google_health_sync_state": google_state,
        "timeline_reconcile_status": timeline_reconcile,
    })
