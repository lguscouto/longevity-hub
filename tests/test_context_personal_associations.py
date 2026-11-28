"""
Testes unitários e de integração para a Fase 3: Associações Pessoais & Shrinkage Bayesiano.
Garante o cálculo correto de tamanho amostral, Cohen's d, correlações, calibração por feedback
e conformidade com as diretrizes do AGENTS.md (fixture client: TestClient).
"""

import os
import json
import sqlite3
from datetime import datetime, timezone
import pytest
from fastapi.testclient import TestClient

from longevidade.context.associations import compute_context_attribution
from longevidade.context.personal_associations import (
    compute_personal_association,
    get_calibrated_prior_and_evidence,
    get_user_feedback_counts,
    recompute_all_personal_associations,
    save_personal_association,
    load_personal_associations,
)
from longevidade.context.service import get_timeline_service
from longevidade.db.schema import initialize_db


@pytest.fixture
def test_db(tmp_path):
    db_file = tmp_path / "test_personal_assoc.sqlite3"
    initialize_db(db_file)
    conn = sqlite3.connect(db_file)
    conn.row_factory = sqlite3.Row

    # Popula histórico prévio em agosto para garantir baseline estável de >= 7 dias
    for day in range(20, 32):
        date_str = f"2026-08-{day:02d}"
        conn.execute(
            """
            INSERT INTO daily_metrics (date_ref, hrv_ms, rhr_bpm, sleep_minutes, weight_kg)
            VALUES (?, 60.0, 56.0, 450.0, 75.0);
            """,
            (date_str,),
        )

    # Popula 25 dias de daily_metrics em setembro
    # Dias normais: HRV ~60ms
    # Dias após álcool: HRV ~42ms (queda ~30%)
    alcohol_dates = ["2026-09-05", "2026-09-12", "2026-09-19", "2026-09-24"]
    for day in range(1, 26):
        date_str = f"2026-09-{day:02d}"
        hrv = 42.0 if date_str in alcohol_dates else 60.0
        rhr = 64.0 if date_str in alcohol_dates else 56.0
        conn.execute(
            """
            INSERT INTO daily_metrics (date_ref, hrv_ms, rhr_bpm, sleep_minutes, weight_kg)
            VALUES (?, ?, ?, ?, ?);
            """,
            (date_str, hrv, rhr, 450.0, 75.0),
        )

    # Insere eventos de álcool na noite anterior a cada data de impacto
    alcohol_eve_dates = [
        ("2026-09-04", 2),
        ("2026-09-11", 3),
        ("2026-09-18", 2),
        ("2026-09-23", 4),
    ]
    for d, servings in alcohol_eve_dates:
        meta_json = json.dumps({"servings": servings})
        conn.execute(
            """
            INSERT INTO health_events (
                id, timestamp, date_ref, time_ref, event_type, category,
                title, description, source, source_type, source_key,
                confidence, significance, metadata_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                f"ev-alc-{d}",
                f"{d}T22:00:00Z",
                d,
                "22:00",
                "alcohol",
                "lifestyle",
                f"Consumo de álcool: {servings} doses",
                f"Cerveja/Vinho • {servings} doses",
                "manual",
                "manual_entry",
                f"manual:alc:{d}",
                "high",
                "notável",
                meta_json,
            ),
        )
    conn.commit()
    yield conn, db_file
    conn.close()


def test_compute_personal_association_with_exposure_pairs(test_db):
    conn, _ = test_db
    assoc = compute_personal_association(conn, "hrv_ms", "alcohol", window_hours=24)

    assert assoc is not None
    assert assoc.target_metric == "hrv_ms"
    assert assoc.factor == "alcohol"
    # Deve encontrar 4 datas expostas
    assert assoc.sample_size == 4
    assert assoc.mean_delta_pct is not None
    # Como o HRV caiu de 60 para 42, a variação média é de aprox -30%
    assert assoc.mean_delta_pct < -20.0
    assert assoc.shrinkage_factor > 0.0
    assert "Consumo de Álcool" in assoc.headline
    assert "n=4" in assoc.evidence_text


def test_user_feedback_calibrates_shrinkage_factor(test_db):
    conn, _ = test_db
    # Associação inicial
    assoc_before = compute_personal_association(conn, "hrv_ms", "alcohol", window_hours=24)
    assert assoc_before is not None
    shrink_before = assoc_before.shrinkage_factor

    # Insere feedback positivo: usuário confirma que o insight é relevante
    conn.execute(
        """
        INSERT INTO insight_feedback (
            id, target_metric, date_ref, factor_key, is_helpful, user_rating
        ) VALUES ('fb-1', 'hrv_ms', '2026-09-24', 'alcohol', 1, 'relevant');
        """
    )
    conn.commit()

    assoc_after_pos = compute_personal_association(conn, "hrv_ms", "alcohol", window_hours=24)
    assert assoc_after_pos.user_feedback_balance == 1
    # Shrinkage factor deve ter aumentado pela multiplicação positiva
    assert assoc_after_pos.shrinkage_factor >= shrink_before

    # Agora insere múltiplos feedbacks negativos (usuário discorda)
    conn.execute(
        """
        INSERT INTO insight_feedback (
            id, target_metric, date_ref, factor_key, is_helpful, user_rating
        ) VALUES
            ('fb-2', 'hrv_ms', '2026-09-24', 'alcohol', 0, 'irrelevant'),
            ('fb-3', 'hrv_ms', '2026-09-24', 'alcohol', 0, 'irrelevant'),
            ('fb-4', 'hrv_ms', '2026-09-24', 'alcohol', 0, 'irrelevant');
        """
    )
    conn.commit()

    assoc_after_neg = compute_personal_association(conn, "hrv_ms", "alcohol", window_hours=24)
    assert assoc_after_neg.user_feedback_balance < 0
    # Deve amortecer o shrinkage factor
    assert assoc_after_neg.shrinkage_factor < shrink_before
    assert "Atenuado" in assoc_after_neg.evidence_text


def test_context_attribution_uses_calibrated_prior_and_evidence(test_db):
    conn, _ = test_db
    # Recalcula e persiste as associações
    recompute_all_personal_associations(conn, "hrv_ms")

    # Executa a atribuição contextual em uma data onde houve álcool
    res = compute_context_attribution(conn, "hrv_ms", "2026-09-24")

    assert res.target_date == "2026-09-24"
    assert len(res.factors) >= 1
    alcohol_factor = next((f for f in res.factors if f.factor_key == "alcohol"), None)
    assert alcohol_factor is not None
    assert alcohol_factor.personal_evidence is not None
    assert "Histórico pessoal" in alcohol_factor.personal_evidence
    assert alcohol_factor.details.get("personal_calibration") is True


def test_personal_associations_endpoints(client: TestClient):
    """Testa endpoints da API injetando client: TestClient conforme AGENTS.md."""
    test_db_path = os.environ["LONGEVIDADE_DB_PATH"]

    # Popula dados mínimos
    conn = sqlite3.connect(test_db_path)
    for d in range(1, 25):
        date_str = f"2026-09-{d:02d}"
        hrv = 40.0 if d in (10, 15, 20) else 58.0
        conn.execute(
            "INSERT INTO daily_metrics (date_ref, hrv_ms) VALUES (?, ?);",
            (date_str, hrv),
        )
    for d in (9, 14, 19):
        conn.execute(
            """
            INSERT INTO health_events (
                id, timestamp, date_ref, event_type, category, title, source, source_type, confidence, significance
            ) VALUES (?, ?, ?, 'alcohol', 'lifestyle', 'Vinho', 'manual', 'manual_entry', 'high', 'notável');
            """,
            (f"alc-{d}", f"2026-09-{d:02d}T21:00:00Z", f"2026-09-{d:02d}"),
        )
    conn.commit()
    conn.close()

    # 1. POST /api/context/associations/recompute
    recompute_resp = client.post("/api/context/associations/recompute")
    assert recompute_resp.status_code == 200
    data = recompute_resp.json()
    assert data["status"] == "ok"
    assert data["computed_count"] >= 1

    # 2. GET /api/context/associations
    get_resp = client.get("/api/context/associations?metric=hrv_ms")
    assert get_resp.status_code == 200
    assoc_data = get_resp.json()
    assert assoc_data["total"] >= 1
    alcohol_items = [it for it in assoc_data["items"] if it["factor"] == "alcohol"]
    assert len(alcohol_items) >= 1
    alcohol_24h = next((it for it in alcohol_items if it["window_hours"] == 24), None)
    assert alcohol_24h is not None
    assert alcohol_24h["sample_size"] == 3
    assert alcohol_24h["target_metric_name"] == "HRV (VFC)"
    assert alcohol_24h["unit"] == "ms"
    assert alcohol_24h["impact_type"] == "negative"
    assert alcohol_24h["exposed_mean"] is not None
    assert alcohol_24h["unexposed_mean"] is not None
    assert alcohol_24h["mean_delta_abs"] is not None
    assert alcohol_24h["practical_takeaway"]

    # 3. POST /api/context/feedback recalibra dinamicamente
    fb_resp = client.post(
        "/api/context/feedback",
        json={
            "metric": "hrv_ms",
            "date_ref": "2026-09-20",
            "is_helpful": True,
            "factor_key": "alcohol",
            "user_rating": "relevant",
        },
    )
    assert fb_resp.status_code == 201
    assert "feedback_id" in fb_resp.json()


def test_excludes_zero_sleep_and_detects_new_routine_factors(tmp_path):
    """Valida filtragem de sleep_minutes == 0, novos fatores automáticos e classificação de impacto."""
    from longevidade.context.personal_associations import extract_paired_factor_data

    db_file = tmp_path / "test_new_factors.sqlite3"
    initialize_db(db_file)
    conn = sqlite3.connect(db_file)
    conn.row_factory = sqlite3.Row

    # 30 dias em outubro: noites normais ~440 min, mas alguns dias sem relógio (sleep_minutes = 0)
    # Noites com dormir tarde (01:30) têm sono reduzido (~350 min)
    # Dias anteriores a 10, 15, 20, 25 tiveram estresse alto (avgStress=55) e treino noturno (20:00)
    # Dias anteriores a 11, 16, 21, 26 tiveram >= 12000 passos e melhora de HRV
    late_bed_days = {8, 13, 18, 23, 28}
    stress_days = {9, 14, 19, 24, 29}
    active_days = {10, 15, 20, 25}
    zero_sleep_days = {7, 17, 27}

    for day in range(1, 31):
        d = f"2026-10-{day:02d}"
        if day in zero_sleep_days:
            sleep_min = 0
            sleep_start = None
        elif day in late_bed_days:
            sleep_min = 350
            sleep_start = f"{d}T01:45:00-03:00"
        else:
            sleep_min = 440
            sleep_start = f"{d}T23:00:00-03:00"

        # Impacto na manhã seguinte ao estresse -> queda de HRV e aumento de RHR
        prev_day = day - 1
        hrv = 45.0 if prev_day in stress_days else (66.0 if prev_day in active_days else 58.0)
        rhr = 64.0 if prev_day in stress_days else 56.0
        steps = 12500 if day in active_days else 6000
        avg_stress = 55 if day in stress_days else 24
        stress_json = json.dumps({"avgStress": avg_stress})

        conn.execute(
            """
            INSERT INTO daily_metrics (
                date_ref, sleep_minutes, sleep_start, hrv_ms, rhr_bpm, steps, all_day_stress_summary_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?);
            """,
            (d, sleep_min, sleep_start, hrv, rhr, steps, stress_json),
        )

        # Caminhada leve de 15 min todos os dias (não deve contar como carga aguda)
        conn.execute(
            """
            INSERT INTO health_events (
                id, timestamp, date_ref, time_ref, event_type, category, title, source, source_type, metadata_json
            ) VALUES (?, ?, ?, '10:00', 'workout', 'exercise', 'Caminhada', 'zepp', 'workout', ?);
            """,
            (
                f"walk-{day}",
                f"{d}T13:00:00Z",
                d,
                json.dumps({"category": "Caminhada", "duration_min": 15, "calories": 80}),
            ),
        )

        # Treino noturno nos dias de stress_days (20:00 local)
        if day in stress_days:
            conn.execute(
                """
                INSERT INTO health_events (
                    id, timestamp, date_ref, time_ref, event_type, category, title, source, source_type, metadata_json
                ) VALUES (?, ?, ?, '20:00', 'workout', 'exercise', 'Musculação', 'hevy', 'workout', ?);
                """,
                (
                    f"lw-{day}",
                    f"{d}T23:00:00Z",
                    d,
                    json.dumps({"category": "Treino Força", "duration_min": 55, "volume_kg": 4200, "calories": 420}),
                ),
            )

    conn.commit()

    # 1. Dias com sleep_minutes == 0 não podem entrar nem em expostos nem em não expostos
    exp_lb, unexp_lb = extract_paired_factor_data(conn, "sleep_minutes", "late_bedtime", window_hours=24)
    all_sleep_dates = {item["date_ref"] for item in exp_lb + unexp_lb}
    for zd in zero_sleep_days:
        assert f"2026-10-{zd:02d}" not in all_sleep_dates
    assert all(item["observed_value"] >= 120 for item in exp_lb + unexp_lb)

    # 2. Caminhada leve de 15 min não contamina carga aguda
    exp_tl, _ = extract_paired_factor_data(conn, "hrv_ms", "acute_training_load", window_hours=24)
    assert len(exp_tl) == len(stress_days)

    # 3. Recalcula tudo e verifica fatores automáticos e campos comparativos
    all_assocs = recompute_all_personal_associations(conn)
    assert len(all_assocs) > 0

    late_bed_sleep = next(
        (a for a in all_assocs if a.factor == "late_bedtime" and a.target_metric == "sleep_minutes"),
        None,
    )
    assert late_bed_sleep is not None
    assert late_bed_sleep.impact_type == "negative"
    assert late_bed_sleep.mean_delta_abs is not None and late_bed_sleep.mean_delta_abs < -40.0
    assert late_bed_sleep.exposed_mean is not None and late_bed_sleep.unexposed_mean is not None
    assert round(late_bed_sleep.exposed_mean - late_bed_sleep.unexposed_mean, 1) == late_bed_sleep.mean_delta_abs
    assert "sono cai" in (late_bed_sleep.practical_takeaway or "").lower()

    stress_hrv = next(
        (a for a in all_assocs if a.factor == "stress" and a.target_metric == "hrv_ms"),
        None,
    )
    assert stress_hrv is not None
    assert stress_hrv.impact_type == "negative"
    assert stress_hrv.mean_delta_pct is not None and stress_hrv.mean_delta_pct < -10.0

    steps_hrv = next(
        (a for a in all_assocs if a.factor == "high_activity_steps" and a.target_metric == "hrv_ms"),
        None,
    )
    assert steps_hrv is not None
    assert steps_hrv.impact_type == "positive"

    late_w_hrv = next(
        (a for a in all_assocs if a.factor == "late_workout" and a.target_metric == "hrv_ms"),
        None,
    )
    assert late_w_hrv is not None
    assert late_w_hrv.sample_size == len(stress_days)

    conn.close()


def test_sorting_prioritizes_high_impact_and_cleans_obsolete(tmp_path):
    """Garante ordenação por impacto prático (não neutro antes de neutro) e limpeza ao recalcular."""
    db_file = tmp_path / "test_sort_clean.sqlite3"
    initialize_db(db_file)
    conn = sqlite3.connect(db_file)
    conn.row_factory = sqlite3.Row

    # Insere associação obsoleta pré-existente
    conn.execute(
        """
        INSERT INTO personal_associations (
            id, target_metric, factor, window_hours, sample_size,
            effect_size, correlation, shrinkage_factor, confidence,
            data_coverage_pct, mean_delta_pct, metadata_json
        ) VALUES ('obs-1', 'hrv_ms', 'obsolete_factor', 24, 50, 0.0, 0.0, 1.0, 'high', 50.0, 0.0, '{}');
        """
    )

    # Popula 25 dias:
    # - 15 dias com 10500 passos -> HRV igual ao normal (58ms -> neutro, n grande!)
    # - 5 dias após estresse -> HRV cai para 40ms (impacto negativo relevante, n menor!)
    for day in range(1, 26):
        d = f"2026-11-{day:02d}"
        is_stress_prev = (day - 1) in {10, 13, 16, 19, 22}
        is_stress_today = day in {10, 13, 16, 19, 22}
        hrv = 40.0 if is_stress_prev else 58.0
        steps = 10500 if day <= 20 else 5000
        stress_json = json.dumps({"avgStress": 55 if is_stress_today else 20})
        conn.execute(
            """
            INSERT INTO daily_metrics (date_ref, hrv_ms, steps, all_day_stress_summary_json)
            VALUES (?, ?, ?, ?);
            """,
            (d, hrv, steps, stress_json),
        )
    conn.commit()

    recompute_all_personal_associations(conn, target_metric="hrv_ms")
    loaded = load_personal_associations(conn, target_metric="hrv_ms")

    # Associação obsoleta deve ter sido removida
    assert all(a.factor != "obsolete_factor" for a in loaded)

    # Embora high_activity_steps tenha n maior (~15) e impacto neutro,
    # stress (negativo forte, n=5) deve aparecer antes!
    factors_order = [a.factor for a in loaded]
    assert "stress" in factors_order
    assert "high_activity_steps" in factors_order
    assert factors_order.index("stress") < factors_order.index("high_activity_steps")
    assert loaded[0].impact_type == "negative"

    conn.close()


def test_service_auto_upgrades_legacy_personal_associations(test_db):
    """Garante que get_personal_associations recalcula automaticamente registros legados sem exposed_mean."""
    conn, db_file = test_db
    # Insere um registro legado sem exposed_mean no metadata_json
    conn.execute(
        """
        INSERT INTO personal_associations (
            id, target_metric, factor, window_hours, sample_size,
            effect_size, correlation, shrinkage_factor, confidence,
            data_coverage_pct, mean_delta_pct, metadata_json
        ) VALUES ('legacy-1', 'hrv_ms', 'alcohol', 24, 4, -1.0, -0.5, 0.26, 'low', 10.0, -30.0, '{}');
        """
    )
    conn.commit()

    service = get_timeline_service(db_file)
    upgraded = service.get_personal_associations(metric="hrv_ms")
    assert len(upgraded) >= 1
    assert all(it.exposed_mean is not None for it in upgraded)
    assert all(it.unexposed_mean is not None for it in upgraded)
    assert all(it.practical_takeaway for it in upgraded)


def test_sleep_stages_and_body_battery_associations(tmp_path):
    """Valida cálculo e auto-cálculo sob demanda para Sono Profundo, Sono REM e Bateria Corporal."""
    db_file = tmp_path / "test_sleep_stages_bb.sqlite3"
    initialize_db(db_file)
    conn = sqlite3.connect(db_file)
    conn.row_factory = sqlite3.Row

    # Popula 25 dias em dezembro com sleep_deep_min, sleep_rem_min e body_battery_start
    late_bed_days = {10, 14, 18, 22}
    stress_days = {9, 13, 17, 21}

    for day in range(1, 26):
        d = f"2026-12-{day:02d}"
        is_late = day in late_bed_days
        prev_stress = (day - 1) in stress_days
        sleep_start = f"{d}T01:45:00-03:00" if is_late else f"{d}T23:00:00-03:00"
        sleep_min = 360 if is_late else 450
        deep_min = 42 if is_late else 75
        rem_min = 45 if prev_stress else 85
        bb_start = 24.0 if prev_stress else 52.0
        stress_json = json.dumps({"avgStress": 55 if day in stress_days else 22})

        conn.execute(
            """
            INSERT INTO daily_metrics (
                date_ref, sleep_minutes, sleep_deep_min, sleep_rem_min,
                body_battery_start, sleep_start, all_day_stress_summary_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?);
            """,
            (d, sleep_min, deep_min, rem_min, bb_start, sleep_start, stress_json),
        )
    conn.commit()

    # 1. Cálculo direto das 3 novas métricas
    deep_assoc = compute_personal_association(conn, "sleep_deep_min", "late_bedtime", window_hours=24)
    assert deep_assoc is not None
    assert deep_assoc.target_metric_name == "Sono Profundo"
    assert deep_assoc.impact_type == "negative"
    assert deep_assoc.mean_delta_abs is not None and deep_assoc.mean_delta_abs < -15.0
    assert "sono profundo cai" in (deep_assoc.practical_takeaway or "").lower()

    rem_assoc = compute_personal_association(conn, "sleep_rem_min", "stress", window_hours=24)
    assert rem_assoc is not None
    assert rem_assoc.target_metric_name == "Sono REM"
    assert rem_assoc.impact_type == "negative"
    assert rem_assoc.mean_delta_abs is not None and rem_assoc.mean_delta_abs < -20.0
    assert "sono rem cai" in (rem_assoc.practical_takeaway or "").lower()

    bb_assoc = compute_personal_association(conn, "body_battery_start", "stress", window_hours=24)
    assert bb_assoc is not None
    assert bb_assoc.target_metric_name == "Bateria Corporal"
    assert bb_assoc.unit == "pts"
    assert bb_assoc.impact_type == "negative"
    assert bb_assoc.mean_delta_abs is not None and bb_assoc.mean_delta_abs < -15.0
    assert "bateria corporal" in (bb_assoc.practical_takeaway or "").lower()
    conn.close()

    # 2. Auto-cálculo sob demanda via serviço quando a tabela ainda não possui a métrica
    service = get_timeline_service(db_file)
    loaded_bb = service.get_personal_associations(metric="body_battery_start")
    assert len(loaded_bb) >= 1
    assert any(a.factor == "stress" and a.target_metric == "body_battery_start" for a in loaded_bb)
