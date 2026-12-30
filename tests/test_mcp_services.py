"""Testes abrangentes dos serviços MCP, fronteira de segurança e invariantes de leitura/escrita."""

from __future__ import annotations

from contextlib import closing
import hashlib
import io
import json
from datetime import date, timedelta
from pathlib import Path
import sqlite3

from PIL import Image as PILImage
import pytest

from longevidade.assessments.service import PhysicalAssessmentService
from longevidade.db.repository import LongevityRepository
from longevidade.db.schema import initialize_db
from longevidade.mcp.config import McpRuntimeConfig
from longevidade.mcp.formatting import McpDomainError, to_json_text
from longevidade.mcp.server import create_mcp_server
from longevidade.mcp.services import (
    assessments as assessments_svc,
    context as context_svc,
    labs as labs_svc,
    overview as overview_svc,
    readiness as readiness_svc,
    routine as routine_svc,
    workouts as workouts_svc,
    writes as writes_svc,
)

CANARY_SECRETS = (
    "SECRET_AI_KEY_CANARY_999",
    "SECRET_SESSION_HASH_CANARY_888",
    "SECRET_TRAINER_HASH_CANARY_777",
    "-23.5505199",
    "-46.6333094",
)


def _make_jpeg_bytes(color: tuple[int, int, int] = (40, 120, 200), size: tuple[int, int] = (640, 480)) -> bytes:
    buf = io.BytesIO()
    PILImage.new("RGB", size, color=color).save(buf, format="JPEG", quality=90)
    return buf.getvalue()


@pytest.fixture
def mcp_env(tmp_path: Path) -> dict:
    """Cria um banco sintético completo com dados em todos os domínios do Hub."""
    db_path = tmp_path / "longevity-mcp-test.sqlite3"
    zepp_dir = tmp_path / "zepp_data"
    zepp_dir.mkdir(parents=True, exist_ok=True)
    initialize_db(db_path)

    repo = LongevityRepository(db_path)
    today = date.today()
    d_yesterday = (today - timedelta(days=1)).isoformat()
    d_two_days = (today - timedelta(days=2)).isoformat()
    d_ten_days = (today - timedelta(days=10)).isoformat()
    d_today = today.isoformat()

    # 1. Perfil completo
    repo.upsert_user_profile({
        "name": "Paciente Sintético",
        "email": "sintetico@example.test",
        "birthdate": "1990-05-15",
        "height_cm": 178.0,
        "current_weight_kg": 76.0,
        "target_weight_kg": 74.0,
        "gender": "Masculino",
        "biological_sex": "M",
        "timezone": "America/Sao_Paulo",
        "blood_type": "O+",
        "allergies": "Nenhuma conhecida",
        "primary_physician": "Dr. Teste",
        "longevity_goals": ["VO2 Max Top 10%", "ApoB < 60"],
        "protocol_start_date": (today - timedelta(days=60)).isoformat(),
        "fasting_window": "16:8",
        "chronotype": "Matutino",
        "daily_water_target_ml": 3000,
        "target_sleep_hours": 8.0,
        "target_body_fat_pct": 12.0,
        "onboarding_completed": 1,
    })

    # 2. Métricas diárias (14 dias) com peso diferente do perfil para testar invariante read-only
    for offset in range(14, 0, -1):
        day_iso = (today - timedelta(days=offset)).isoformat()
        repo.upsert_daily_metric(
            {
                "date_ref": day_iso,
                "steps": 9200 + offset * 50,
                "calories": 2400,
                "sleep_minutes": 450,
                "sleep_deep_min": 95,
                "sleep_light_min": 250,
                "sleep_rem_min": 105,
                "sleep_awake_min": 18,
                "sleep_start": f"{day_iso}T23:00:00-03:00",
                "sleep_end": f"{day_iso}T06:48:00-03:00",
                "rhr_bpm": 52.0 + (offset % 3),
                "hrv_ms": 68.0 + (offset % 5),
                "weight_kg": 75.2 if offset == 1 else 75.8,
                "body_fat_pct": 13.5,
                "waist_cm": 81.0,
                "systolic_bp": 116,
                "diastolic_bp": 74,
                "spo2_avg_pct": 97.5,
                "respiratory_rate_rpm": 14.2,
                "vo2_max": 49.0,
                "pai_score": 112.0,
                "source": "Zepp",
            },
            quality_items=[
                {
                    "date_ref": day_iso,
                    "metric_key": "sleep_minutes",
                    "source": "Zepp",
                    "method": "zepp_sleep_stage",
                    "observed_at": f"{day_iso}T07:00:00+00:00",
                    "sample_count": 1,
                    "coverage_pct": 100.0,
                    "quality_status": "high",
                    "warnings": [],
                },
                {
                    "date_ref": day_iso,
                    "metric_key": "hrv_ms",
                    "source": "Zepp",
                    "method": "nightly_rmssd",
                    "observed_at": f"{day_iso}T07:00:00+00:00",
                    "sample_count": 40,
                    "coverage_pct": 95.0,
                    "quality_status": "high",
                    "warnings": [],
                },
                {
                    "date_ref": day_iso,
                    "metric_key": "rhr_bpm",
                    "source": "Zepp",
                    "method": "awake_resting",
                    "observed_at": f"{day_iso}T07:00:00+00:00",
                    "sample_count": 1,
                    "coverage_pct": 100.0,
                    "quality_status": "high",
                    "warnings": [],
                },
                {
                    "date_ref": day_iso,
                    "metric_key": "steps",
                    "source": "Zepp",
                    "method": "zepp_band",
                    "observed_at": f"{day_iso}T23:55:00+00:00",
                    "sample_count": 24,
                    "coverage_pct": 100.0,
                    "quality_status": "high",
                    "warnings": [],
                },
                {
                    "date_ref": day_iso,
                    "metric_key": "systolic_bp",
                    "source": "Manual",
                    "method": "manual_entry",
                    "observed_at": f"{day_iso}T08:00:00+00:00",
                    "sample_count": 1,
                    "quality_status": "high",
                    "original_reference": f"manual-bp:{day_iso}",
                },
                {
                    "date_ref": day_iso,
                    "metric_key": "diastolic_bp",
                    "source": "Manual",
                    "method": "manual_entry",
                    "observed_at": f"{day_iso}T08:00:00+00:00",
                    "sample_count": 1,
                    "quality_status": "high",
                    "original_reference": f"manual-bp:{day_iso}",
                },
            ],
        )

    # 3. Exames laboratoriais + PhenoAge + KDM
    for key, name, val, unit, raw_val, raw_unit, cat in (
        ("glucose_mgdl", "Glicose em Jejum", 84.0, "mg/dL", "84", "mg/dL", "Metabólico"),
        ("creatinine_mgdl", "Creatinina", 0.92, "mg/dL", "0.92", "mg/dL", "Renal"),
        ("albumin_gdl", "Albumina", 4.6, "g/dL", "4.6", "g/dL", "Hepático"),
        ("hscrp_mgl", "PCR-us", 0.35, "mg/L", "0.35", "mg/L", "Inflamação"),
        ("lymphocyte_pct", "Linfócitos %", 34.0, "%", "34", "%", "Hematologia"),
        ("mcv_fl", "VCM", 88.0, "fL", "88", "fL", "Hematologia"),
        ("rdw_pct", "RDW", 12.1, "%", "12.1", "%", "Hematologia"),
        ("alk_phos_ul", "Fosfatase Alcalina", 58.0, "U/L", "58", "U/L", "Hepático"),
        ("wbc_1000ul", "Leucócitos", 5.4, "mil/µL", "5400", "/mm³", "Hematologia"),
        ("apob", "ApoB", 62.0, "mg/dL", "62", "mg/dL", "Lipídico"),
        ("hba1c", "HbA1c", 5.0, "%", "5.0", "%", "Metabólico"),
    ):
        repo.add_lab_result({
            "collected_at": d_ten_days,
            "metric_key": key,
            "metric_name": name,
            "value": val,
            "unit": unit,
            "raw_value": raw_val,
            "raw_unit": raw_unit,
            "category": cat,
            "record_origin": "patient_lab",
        })

    repo.add_phenoage_record({
        "calculated_at": d_ten_days,
        "chronological_age": 36.0,
        "pheno_age": 30.8,
        "age_delta": -5.2,
        "glucose_mgdl": 84.0,
        "creatinine_mgdl": 0.92,
        "albumin_gdl": 4.6,
        "hscrp_mgl": 0.35,
        "lymphocyte_pct": 34.0,
        "mcv_fl": 88.0,
        "rdw_pct": 12.1,
        "alk_phos_ul": 58.0,
        "wbc_1000ul": 5.4,
        "record_origin": "patient_lab",
    })
    repo.save_kdm_record({
        "calculated_at": d_ten_days,
        "chronological_age": 36.0,
        "kdm_age": 32.1,
        "kdm_delta": -3.9,
        "biomarkers_used": ["glucose_mgdl", "creatinine_mgdl", "albumin_gdl"],
    })

    # 4. Treinos: Hevy (força) + Zepp (corrida com GPS canário) + Zepp (força excluído pela política)
    repo.upsert_hevy_workouts([
        {
            "id": "hevy-1",
            "workout_date": d_yesterday,
            "workout_time": "07:30",
            "category": "Força",
            "activity_type": "Treino A Superior",
            "duration_min": 55.0,
            "volume_kg": 8400.0,
            "sets_count": 12,
            "reps_count": 100,
            "source": "Hevy",
            "exercises": [
                {
                    "title": "Bench Press (Barbell)",
                    "notes": "Boa técnica",
                    "sets": [
                        {"set_index": 0, "set_type": "normal", "weight_kg": 80.0, "reps": 8, "rpe": 8.0},
                    ],
                }
            ],
        }
    ])
    zepp_run_raw = {
        "te": 32,
        "anaerobic_te": 15,
        "exercise_load": 78,
        "elevationGain": 4500,
        "heart_range": "100,300,600,400,200,50",
        "longitude_latitude": f"{CANARY_SECRETS[3]},{CANARY_SECRETS[4]}",
    }
    repo.upsert_workouts([
        {
            "id": "zepp-run-1",
            "workout_date": d_two_days,
            "workout_time": "06:15",
            "category": "Corrida",
            "activity_type": "Corrida ao Ar Livre",
            "duration_min": 35.0,
            "calories": 410.0,
            "distance_km": 6.2,
            "avg_hr": 152.0,
            "max_hr": 171.0,
            "source": "Zepp",
            "raw_json": json.dumps(zepp_run_raw),
        },
        {
            "id": "zepp-strength-ignored",
            "workout_date": d_yesterday,
            "workout_time": "07:30",
            "category": "Força",
            "activity_type": "Musculação Zepp",
            "duration_min": 50.0,
            "source": "Zepp",
            "raw_json": json.dumps({"te": 20}),
        },
    ])
    # Evento workout_detail com rota GPS canária (deve ser removida no MCP)
    wd_event_id = hashlib.sha256(b"workout_detail|zepp-run-1").hexdigest()
    repo.upsert_zepp_events([
        {
            "id": wd_event_id,
            "event_type": "workout_detail",
            "device_id": "amazfit-1",
            "start_time": f"{d_two_days}T06:15:00-03:00",
            "end_time": f"{d_two_days}T06:50:00-03:00",
            "normalized_json": json.dumps({
                "status": "decoded",
                "decoded": {
                    "schema_version": 1,
                    "route": [{"lat": float(CANARY_SECRETS[3]), "lng": float(CANARY_SECRETS[4])}],
                    "laps": [{"lap": 1, "distance_m": 1000}],
                },
            }),
            "raw_hash": "hash-wd-1",
            "parser_version": "1",
        },
        {
            "id": "nut-1",
            "event_type": "nutrition",
            "device_id": "zepp-app",
            "start_time": f"{d_yesterday}T12:30:00-03:00",
            "end_time": f"{d_yesterday}T12:30:00-03:00",
            "normalized_json": json.dumps({
                "item": {"name": "Almoço", "calories_kcal": 650, "protein_g": 48, "carbs_g": 60, "fat_g": 22}
            }),
            "raw_hash": "hash-nut-1",
            "parser_version": "1",
        },
    ])
    repo.insert_health_data_points([
        {
            "id": "hp-zepp-1",
            "provider": "zepp",
            "data_type": "hrv_rmssd.value",
            "source": "Zepp",
            "start_time": f"{d_yesterday}T02:00:00-03:00",
            "end_time": f"{d_yesterday}T02:05:00-03:00",
            "value": 68.5,
            "unit": "ms",
        },
        {
            "id": "hp-zepp-2",
            "provider": "zepp",
            "data_type": "hrv_rmssd.value",
            "source": "Zepp",
            "start_time": f"{d_yesterday}T03:00:00-03:00",
            "end_time": f"{d_yesterday}T03:05:00-03:00",
            "value": 72.0,
            "unit": "ms",
        },
    ])

    # 5. Avaliações físicas + fotos + tríptico
    ass_svc = PhysicalAssessmentService(repo, tmp_path)
    ass1 = ass_svc.create_assessment({
        "assessment_date": (today - timedelta(days=30)).isoformat(),
        "title": "Avaliação Base",
        "weight_kg": 77.0,
        "body_fat_percentage": 15.0,
        "waist_cm": 83.0,
    })
    ass2 = ass_svc.create_assessment({
        "assessment_date": d_yesterday,
        "title": "Avaliação Atual",
        "weight_kg": 75.2,
        "body_fat_percentage": 13.2,
        "waist_cm": 80.5,
    })
    photo1 = ass_svc.save_photo(ass1["id"], _make_jpeg_bytes((100, 50, 50)), "front1.jpg", angle="front", body_state="relaxed")
    photo2 = ass_svc.save_photo(ass2["id"], _make_jpeg_bytes((50, 150, 80)), "front2.jpg", angle="front", body_state="relaxed")

    # 6. Suplementos (1 ativo + 1 pausado), Check-ins, Conformidade, Intervenções, N-of-1, CGM
    supp_active_id = repo.add_supplement({
        "name": "Creatina Monohidratada",
        "dosage": "5 g",
        "category": "Suplemento",
        "frequency": "Diário",
        "timing": "Manhã",
        "start_date": d_ten_days,
    })
    supp_paused_id = repo.add_supplement({
        "name": "Cafeína Anidra",
        "dosage": "200 mg",
        "category": "Suplemento",
        "frequency": "Diário",
        "timing": "Manhã",
        "start_date": d_ten_days,
    })
    repo.set_routine_pause(supp_paused_id, today, pause=True, resume_on=today + timedelta(days=5))
    repo.toggle_supplement_log(supp_active_id, d_today)

    repo.upsert_daily_checkin({
        "date_ref": d_yesterday,
        "energy_score": 4,
        "readiness_self_score": 4,
        "perceived_sleep_quality": 4,
        "mood_score": 5,
        "perceived_stress": 2,
        "notes": "Dia produtivo",
        "tags": ["treino", "sono_bom"],
        "_provided_fields": {
            "date_ref", "energy_score", "readiness_self_score",
            "perceived_sleep_quality", "mood_score", "perceived_stress", "notes", "tags",
        },
    })
    repo.save_daily_compliance({
        "date_ref": d_yesterday,
        "sleep_schedule_ok": True,
        "supplements_ok": True,
        "exercise_ok": True,
        "fasting_window_ok": False,
        "notes": "Jantar mais tarde",
    })
    intervention_id = repo.add_intervention({
        "name": "Magnésio Glicinato",
        "category": "Suplemento",
        "start_date": (today - timedelta(days=7)).isoformat(),
        "dosage": "400 mg",
        "target_metric": "hrv_ms",
        "is_active": 1,
    })
    exp_id = repo.add_n_of_1_experiment({
        "title": "Magnésio na HRV",
        "hypothesis": "Aumenta HRV noturna",
        "metric_key": "hrv_ms",
        "control_start": (today - timedelta(days=14)).isoformat(),
        "control_end": (today - timedelta(days=8)).isoformat(),
        "treatment_start": (today - timedelta(days=7)).isoformat(),
        "treatment_end": d_yesterday,
        "status": "em_andamento",
    })
    repo.batch_insert_cgm_readings([
        {"timestamp": f"{d_yesterday}T08:00:00", "glucose_mgdl": 88.0, "device_id": "libre-1"},
        {"timestamp": f"{d_yesterday}T12:00:00", "glucose_mgdl": 112.0, "device_id": "libre-1"},
        {"timestamp": f"{d_yesterday}T18:00:00", "glucose_mgdl": 96.0, "device_id": "libre-1"},
    ])
    repo.recalculate_cgm_summary_from_readings(d_yesterday)

    # 7. Histórico IA e segredos canário que NUNCA podem vazar
    repo.save_ai_insight({
        "provider_used": "openrouter",
        "model_used": "test-model",
        "category": "chat",
        "headline": "Insight de teste",
        "insight_text": "Tendência estável.",
        "user_prompt": "Como está meu sono?",
    })
    repo.save_ai_report({
        "provider_used": "openrouter",
        "model_used": "test-model",
        "privacy_mode": "full",
        "time_window": "30d",
        "report_json": json.dumps({"summary": "Relatório estruturado sintético"}),
        "guardrail_applied": False,
    })
    repo.log_pipeline_run("Zepp", 14, "success", "Sync sintético concluído")

    repo.create_auth_session(
        CANARY_SECRETS[1],
        "owner",
        "owner",
        "2099-01-01T00:00:00+00:00",
    )
    with closing(sqlite3.connect(db_path)) as conn:
        conn.execute(
            "UPDATE ai_settings SET openrouter_api_key = ?, openai_api_key = ? WHERE id = 1;",
            (CANARY_SECRETS[0], CANARY_SECRETS[0]),
        )
        conn.execute(
            """
            INSERT INTO personal_trainer_accounts (username, password_hash, name, role, is_active, must_change_password)
            VALUES ('personal_test', ?, 'Personal Teste', 'personal', 1, 0);
            """,
            (CANARY_SECRETS[2],),
        )
        conn.commit()
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")

    config = McpRuntimeConfig(
        repo_root=tmp_path,
        data_dir=tmp_path,
        db_path=db_path,
        zepp_data_dir=zepp_dir,
        read_only=False,
    )
    return {
        "config": config,
        "read_only_config": McpRuntimeConfig(
            repo_root=tmp_path,
            data_dir=tmp_path,
            db_path=db_path,
            zepp_data_dir=zepp_dir,
            read_only=True,
        ),
        "db_path": db_path,
        "today": d_today,
        "yesterday": d_yesterday,
        "two_days": d_two_days,
        "ten_days": d_ten_days,
        "ass1": ass1,
        "ass2": ass2,
        "photo1": photo1,
        "photo2": photo2,
        "supp_active_id": supp_active_id,
        "supp_paused_id": supp_paused_id,
        "intervention_id": intervention_id,
        "exp_id": exp_id,
    }


def _db_fingerprint(db_path: Path) -> tuple[int, str]:
    with sqlite3.connect(db_path) as conn:
        total_changes = conn.execute("PRAGMA data_version;").fetchone()[0]
    return total_changes, hashlib.sha256(db_path.read_bytes()).hexdigest()


def test_all_read_services_cover_every_domain_without_mutating_db_or_leaking_secrets(mcp_env: dict):
    cfg = mcp_env["config"]
    db_path = mcp_env["db_path"]

    # Executa todas as leituras coletando o texto serializado para auditoria de segredos
    before_bytes = db_path.read_bytes()

    outputs: dict[str, object] = {}
    outputs["hub_status"] = overview_svc.get_hub_status(cfg)
    outputs["clinical_overview"] = overview_svc.get_clinical_overview(cfg, time_window="30d")
    outputs["profile"] = overview_svc.get_profile(cfg)
    outputs["sync_diagnostics"] = overview_svc.get_sync_diagnostics(cfg)

    outputs["dashboard_day"] = readiness_svc.get_dashboard_day(cfg, date_ref=mcp_env["yesterday"])
    outputs["dashboard_series"] = readiness_svc.get_dashboard_series(
        cfg, metric="hrv_ms", start_date=mcp_env["ten_days"], end_date=mcp_env["yesterday"]
    )
    outputs["dashboard_insights"] = readiness_svc.get_dashboard_insights(cfg, date_ref=mcp_env["yesterday"])
    outputs["dashboard_weekly"] = readiness_svc.get_dashboard_weekly(cfg, week_of=mcp_env["yesterday"])
    outputs["energy_circadian"] = readiness_svc.get_energy_circadian(cfg, date_ref=mcp_env["yesterday"])
    outputs["daily_metrics"] = readiness_svc.get_daily_metrics(cfg, days=14)
    outputs["daily_quality"] = readiness_svc.get_daily_quality(cfg, date_ref=mcp_env["yesterday"])
    outputs["steps_analytics"] = readiness_svc.get_steps_analytics(cfg, days=14)

    outputs["labs_all"] = labs_svc.get_labs(cfg, include_targets=True)
    outputs["labs_latest"] = labs_svc.get_labs(cfg, latest_only=True, metric_key="apob")
    outputs["derived_biomarkers"] = labs_svc.get_derived_biomarkers(
        cfg, target_date=mcp_env["ten_days"], include_catalog=True, include_persisted_history=True
    )
    outputs["biological_age"] = labs_svc.get_biological_age(cfg)

    outputs["workouts"] = workouts_svc.get_workouts(cfg, include_summary=True)
    outputs["workout_hevy"] = workouts_svc.get_workout_details(cfg, workout_id="hevy-1")
    outputs["workout_zepp"] = workouts_svc.get_workout_details(cfg, workout_id="zepp-run-1")
    outputs["athlete_sessions"] = workouts_svc.get_athlete_sessions(
        cfg, start_date=mcp_env["ten_days"], end_date=mcp_env["today"]
    )
    outputs["exercise_catalog"] = workouts_svc.search_exercise_catalog(
        cfg, query="bench", include_mappings=True
    )

    outputs["assessments_list"] = assessments_svc.get_physical_assessments(cfg)
    outputs["assessment_detail"] = assessments_svc.get_physical_assessments(
        cfg, assessment_id=mcp_env["ass2"]["id"]
    )
    outputs["assessment_scientific"] = assessments_svc.get_physical_assessments(
        cfg, scientific_report=True, scientific_report_count=2
    )
    outputs["body_comp"] = assessments_svc.get_body_composition_timeline(cfg)
    outputs["assessment_compare"] = assessments_svc.compare_physical_assessments(
        cfg, previous_id=mcp_env["ass1"]["id"], current_id=mcp_env["ass2"]["id"]
    )

    outputs["supplements"] = routine_svc.get_supplements_routine(
        cfg, date_ref=mcp_env["today"], include_audit=True, include_catalog=True
    )
    outputs["checkin_day"] = routine_svc.get_daily_checkins(cfg, date_ref=mcp_env["yesterday"])
    outputs["checkin_list"] = routine_svc.get_daily_checkins(cfg, days=14)
    outputs["compliance"] = routine_svc.get_compliance_history(cfg, days=14)
    outputs["interventions"] = routine_svc.get_interventions(
        cfg, intervention_id=mcp_env["intervention_id"]
    )
    outputs["n_of_1"] = routine_svc.get_n_of_1_experiments(cfg, experiment_id=mcp_env["exp_id"])
    outputs["cgm"] = routine_svc.get_cgm_data(
        cfg, start_date=mcp_env["yesterday"], end_date=mcp_env["yesterday"], include_readings=True
    )

    outputs["timeline_feed"] = context_svc.get_timeline(cfg, mode="feed")
    outputs["timeline_weekly"] = context_svc.get_timeline(cfg, mode="weekly")
    outputs["timeline_monthly"] = context_svc.get_timeline(cfg, mode="monthly")
    outputs["clinical_history"] = context_svc.get_clinical_history(
        cfg, metric_key="glucose_mgdl", start_date=mcp_env["ten_days"], end_date=mcp_env["today"]
    )
    outputs["context_insights"] = context_svc.get_context_insights(
        cfg, metric="hrv_ms", date_ref=mcp_env["yesterday"]
    )
    outputs["correlations"] = context_svc.get_correlations(cfg, target_metric="hrv_ms", days=30)
    outputs["zepp_daily"] = context_svc.get_zepp_daily(cfg, date_ref=mcp_env["yesterday"])
    outputs["zepp_types"] = context_svc.get_zepp_series(cfg, list_available_types=True)
    outputs["zepp_series"] = context_svc.get_zepp_series(
        cfg,
        data_type="hrv_rmssd.value",
        start_date=mcp_env["yesterday"],
        end_date=mcp_env["yesterday"],
        limit=1,
    )
    outputs["zepp_nutrition"] = context_svc.get_zepp_nutrition(
        cfg, start_date=mcp_env["yesterday"], end_date=mcp_env["yesterday"]
    )
    outputs["briefing_options"] = context_svc.get_doctor_briefing(cfg, list_options=True)
    outputs["briefing_md"] = context_svc.get_doctor_briefing(
        cfg, questions=["Devo repetir ApoB em 3 meses?"]
    )
    outputs["ai_history"] = context_svc.get_ai_history_and_reports(cfg)

    # Invariante 1: nenhuma tool de leitura mutou o banco SQLite (inclusive profile com peso novo)
    with closing(sqlite3.connect(db_path)) as conn:
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
    assert db_path.read_bytes() == before_bytes

    # Invariante 2: asserções de domínio críticas
    assert outputs["hub_status"]["status"] == "ok"
    assert outputs["hub_status"]["table_counts"]["lab_results"] == 11
    assert outputs["profile"]["current_weight_kg"] == 75.2
    assert outputs["labs_latest"]["items"]["apob"]["raw_unit"] == "mg/dL"
    assert outputs["derived_biomarkers"]["catalog"]["total_metrics"] >= 60
    assert outputs["biological_age"]["latest_phenoage"]["pheno_age"] == 30.8
    assert outputs["daily_metrics"]["items"][0]["blood_pressure_paired"] is True

    # Política de modalidade de treinos: força vem do Hevy, corrida do Zepp (zepp-strength-ignored filtrado)
    workout_ids = {w["id"] for w in outputs["workouts"]["items"]}
    assert "hevy-1" in workout_ids
    assert "zepp-run-1" in workout_ids
    assert "zepp-strength-ignored" not in workout_ids
    assert "raw_json" not in outputs["workout_zepp"]
    assert "route" not in (outputs["workout_zepp"].get("zepp_detail_decoded") or {})
    assert outputs["workout_zepp"]["zepp_detail_decoded"]["route_points_count"] == 1

    # Paginação por cursor Zepp
    assert outputs["zepp_series"]["count"] == 1
    assert outputs["zepp_series"]["next_cursor"] is not None
    page2 = context_svc.get_zepp_series(
        cfg,
        data_type="hrv_rmssd.value",
        start_date=mcp_env["yesterday"],
        end_date=mcp_env["yesterday"],
        limit=1,
        cursor=outputs["zepp_series"]["next_cursor"],
    )
    assert page2["count"] == 1
    assert page2["next_cursor"] is None

    # Nutrição Zepp
    assert outputs["zepp_nutrition"]["totals"]["calories_kcal"] == 650.0
    assert outputs["zepp_nutrition"]["totals"]["protein_g"] == 48.0

    # Doctor Briefing e CGM
    assert "Devo repetir ApoB em 3 meses?" in outputs["briefing_md"]["markdown"]
    assert outputs["cgm"]["readings"]["total_in_range"] == 3

    # Invariante 3: fronteira de segurança — NENHUM segredo ou GPS bruto vaza
    serialized_all = to_json_text(outputs)
    for canary in CANARY_SECRETS:
        assert canary not in serialized_all, f"Canário sensível vazou na saída MCP: {canary}"


def test_assessment_photo_and_triptych_and_path_traversal_blocked(mcp_env: dict):
    cfg = mcp_env["config"]

    meta, img_bytes, mime = assessments_svc.load_assessment_photo(
        cfg,
        assessment_id=mcp_env["ass2"]["id"],
        photo_id=mcp_env["photo2"]["id"],
        max_dimension=320,
    )
    assert meta["mode"] == "single_photo"
    assert mime == "image/jpeg"
    assert max(meta["width"], meta["height"]) <= 320
    with PILImage.open(io.BytesIO(img_bytes)) as opened:
        assert opened.width == meta["width"]

    tri_meta, tri_bytes, tri_mime = assessments_svc.load_assessment_photo(
        cfg,
        triptych_assessment_ids=[mcp_env["ass1"]["id"], mcp_env["ass2"]["id"]],
        angle="front",
        body_state="relaxed",
        max_dimension=800,
    )
    assert tri_meta["mode"] == "triptych"
    assert tri_mime == "image/jpeg"
    assert len(tri_bytes) > 100

    with pytest.raises(McpDomainError):
        assessments_svc.load_assessment_photo(
            cfg,
            assessment_id="../outside",
            photo_id=mcp_env["photo2"]["id"],
        )


def test_operational_write_tools_and_read_only_enforcement(mcp_env: dict):
    cfg = mcp_env["config"]
    ro_cfg = mcp_env["read_only_config"]

    # 1. upsert_daily_checkin preserva campos omitidos e valida 1..5
    updated = writes_svc.upsert_daily_checkin(
        cfg,
        date_ref=mcp_env["yesterday"],
        mood_score=3,
    )
    assert updated["checkin"]["mood_score"] == 3
    assert updated["checkin"]["energy_score"] == 4
    assert updated["checkin"]["notes"] == "Dia produtivo"

    with pytest.raises(McpDomainError):
        writes_svc.upsert_daily_checkin(cfg, date_ref=mcp_env["yesterday"], energy_score=9)

    # 2. toggle_supplement_log alterna item ativo e bloqueia item pausado (RoutinePauseConflict)
    toggled = writes_svc.toggle_supplement_log(
        cfg, supplement_id=mcp_env["supp_active_id"], date_ref=mcp_env["today"]
    )
    assert toggled["taken"] is False

    with pytest.raises(McpDomainError):
        writes_svc.toggle_supplement_log(
            cfg, supplement_id=mcp_env["supp_paused_id"], date_ref=mcp_env["today"]
        )

    # 3. create_timeline_event valida checkin_event e cria evento manual
    created = writes_svc.create_timeline_event(
        cfg,
        date_ref=mcp_env["today"],
        event_type="symptom",
        category="symptoms",
        title="Cefaleia leve pós-treino",
        significance="notável",
        metadata={
            "checkin_event": True,
            "severity": 2,
            "intervention_id": mcp_env["intervention_id"],
        },
    )
    assert created["status"] == "ok"
    assert created["event"]["title"] == "Cefaleia leve pós-treino"

    with pytest.raises(McpDomainError):
        writes_svc.create_timeline_event(
            cfg,
            date_ref=mcp_env["today"],
            event_type="symptom",
            category="symptoms",
            title="Severidade inválida",
            metadata={"checkin_event": True, "severity": 9},
        )

    # 4. save_daily_compliance grava 4 pilares
    comp = writes_svc.save_daily_compliance(
        cfg,
        date_ref=mcp_env["today"],
        sleep_schedule_ok=True,
        supplements_ok=True,
        exercise_ok=True,
        fasting_window_ok=True,
        notes="100% aderente",
    )
    assert comp["compliance_score"] == 100.0

    # 5. Modo --read-only bloqueia escritas na camada de serviço e omite tools no servidor
    with pytest.raises(McpDomainError):
        writes_svc.save_daily_compliance(
            ro_cfg,
            sleep_schedule_ok=True,
            supplements_ok=True,
            exercise_ok=True,
            fasting_window_ok=True,
        )


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.anyio
async def test_mcp_server_registration_counts_and_read_only_flag(mcp_env: dict):
    full_server = create_mcp_server(mcp_env["config"])
    ro_server = create_mcp_server(mcp_env["read_only_config"])

    full_tools = {t.name: t for t in await full_server.list_tools()}
    ro_tools = {t.name: t for t in await ro_server.list_tools()}

    write_names = {
        "upsert_daily_checkin",
        "toggle_supplement_log",
        "create_timeline_event",
        "save_daily_compliance",
    }
    assert len(full_tools) == 42
    assert write_names.issubset(full_tools.keys())
    assert len(ro_tools) == 38
    assert write_names.isdisjoint(ro_tools.keys())

    for name, tool in ro_tools.items():
        assert tool.annotations is not None
        assert tool.annotations.read_only_hint is True, f"Tool de leitura sem read_only_hint: {name}"

    resources = await full_server.list_resources()
    assert len(resources) == 5

    prompts = await full_server.list_prompts()
    assert len(prompts) == 4
