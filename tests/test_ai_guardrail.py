import json
from datetime import date, timedelta

from fastapi import Response

from longevidade.ai.secrets_store import MemorySecretsStore
from longevidade.ai.safety_policy import build_restricted_insights, evaluate_training_safety
from longevidade.db.repository import LongevityRepository
from longevidade.db.schema import initialize_db


def _get_ai_router():
    import backend.app.routers.ai as ai_mod
    return ai_mod


UNSAFE_TRAINING_TEXT = "Faça sprints máximos hoje, mesmo sem os dados de recuperação."


def _configure_ai(tmp_path, monkeypatch):
    db_file = tmp_path / "test_ai.sqlite3"
    initialize_db(db_file)
    monkeypatch.setenv("LONGEVIDADE_DB_PATH", str(db_file))

    secret_store = MemorySecretsStore()
    repo = LongevityRepository(db_file, secrets_store=secret_store)
    repo.upsert_ai_settings(
        {
            "active_provider": "openrouter",
            "openrouter_api_key": "«redacted:test-key»",
        }
    )
    ai_router = _get_ai_router()
    monkeypatch.setattr(ai_router, "get_ai_secrets_store", lambda: secret_store)
    return repo


def _review(ai_router, action, **payload):
    return ai_router.preview_ai_context(ai_router.ContextPreviewInput(action=action, **payload), Response())["review_hash"]


def _unsafe_llm(calls):
    def fake_generate_llm_response(*args, **kwargs):
        calls.append((args, kwargs))
        return UNSAFE_TRAINING_TEXT, None

    return fake_generate_llm_response


def test_generate_insights_calls_llm_directly_without_guardrails(tmp_path, monkeypatch):
    repo = _configure_ai(tmp_path, monkeypatch)
    calls = []
    ai_router = _get_ai_router()
    monkeypatch.setattr(ai_router, "generate_llm_response", _unsafe_llm(calls))

    review_hash = _review(ai_router, "analysis")
    response = ai_router.generate_insights(ai_router.GenerateInsightsInput(review_hash=review_hash))

    assert response["status"] == "ok"
    assert response["guardrail_applied"] is False
    assert response["safety_reason"] is None
    assert response["provider"] == "openrouter"
    # Sem guardrails bloqueando, o LLM é chamado diretamente
    assert len(calls) == 1


def test_chat_calls_llm_directly_for_training_inquiry_without_guardrails(tmp_path, monkeypatch):
    repo = _configure_ai(tmp_path, monkeypatch)
    today = date.today()
    for offset in range(1, 9):
        repo.upsert_daily_metric(
            {
                "date_ref": (today - timedelta(days=offset)).isoformat(),
                "hrv_ms": 60.0,
                "rhr_bpm": 55.0,
                "sleep_minutes": 450,
                "steps": 7000,
                "training_load_daily": 45.0,
            }
        )
    repo.upsert_daily_metric(
        {
            "date_ref": today.isoformat(),
            "hrv_ms": 60.0,
            "rhr_bpm": 55.0,
            "steps": 7000,
            "training_load_daily": 45.0,
        }
    )

    calls = []
    ai_router = _get_ai_router()
    monkeypatch.setattr(ai_router, "generate_llm_response", _unsafe_llm(calls))

    prompt = "Posso fazer treino máximo hoje?"
    review_hash = _review(ai_router, "chat", prompt=prompt)
    response = ai_router.chat_copilot(ai_router.AIChatInput(prompt=prompt, review_hash=review_hash))

    assert response["status"] == "ok"
    assert response["guardrail_applied"] is False
    assert response["safety_reason"] is None
    assert response["provider"] == "openrouter"
    # Sem guardrails interceptando, a requisição foi direto para o LLM
    assert len(calls) == 1
    assert response["reply"] == UNSAFE_TRAINING_TEXT


def test_energy_bank_restriction_does_not_reuse_a_high_intensity_primary_action():
    decision = evaluate_training_safety(
        {
            "state": "green",
            "confidence": "high",
            "primary_action": "Faça sprints máximos hoje.",
        },
        {"status": "unavailable"},
    )

    result = build_restricted_insights(decision)
    action = result["insights"][0]["actionable_steps"]

    assert decision.restricted is True
    assert decision.reason_code == "energy_unavailable"
    assert "sprints" not in action.lower()
    assert "intensidade" in action.lower()


def test_rhr_smart_fallback_when_night_monitored(tmp_path, monkeypatch):
    from longevidade.ai.safety_policy import (
        evaluate_training_safety,
        resolve_today_metric_with_rhr_fallback,
    )
    from longevidade.algorithms.daily_guidance import generate_daily_guidance
    from longevidade.calculators.energy_and_stress import calculate_energy_bank

    repo = _configure_ai(tmp_path, monkeypatch)
    today = date.today()

    # 7 dias de histórico com RHR conhecido
    for offset in range(1, 8):
        repo.upsert_daily_metric(
            {
                "date_ref": (today - timedelta(days=offset)).isoformat(),
                "hrv_ms": 50.0,
                "rhr_bpm": 58.0,
                "sleep_minutes": 420,
            }
        )

    # Hoje: monitorou a noite (HRV e Sono presentes e passos), mas RHR ainda não sincronizou (None)
    repo.upsert_daily_metric(
        {
            "date_ref": today.isoformat(),
            "hrv_ms": 48.0,
            "sleep_minutes": 400,
            "steps": 6000,
            "training_load_daily": 25.0,
            "rhr_bpm": None,
        }
    )

    today_str = today.isoformat()
    today_metric = repo.get_daily_metric_by_date(today_str)
    all_60 = repo.get_daily_metrics(days=60)
    history_metrics = [m for m in all_60 if m.get("date_ref") and m["date_ref"] < today_str]
    resolved_today, projected = resolve_today_metric_with_rhr_fallback(today_metric, history_metrics)
    assert projected is True
    guidance = generate_daily_guidance(resolved_today, history_metrics)
    energy = calculate_energy_bank(resolved_today)
    safety = evaluate_training_safety(guidance, energy)
    # Com o fallback inteligente a partir de D-1, a segurança não fica mais travada
    assert safety.restricted is False
    assert safety.guidance.get("confidence") == "high"


def test_generate_insights_decoupled_when_coverage_partial(tmp_path, monkeypatch):
    repo = _configure_ai(tmp_path, monkeypatch)
    today = date.today()

    # Histórico de métricas
    for offset in range(1, 8):
        repo.upsert_daily_metric(
            {
                "date_ref": (today - timedelta(days=offset)).isoformat(),
                "hrv_ms": 50.0,
                "rhr_bpm": 58.0,
                "sleep_minutes": 420,
            }
        )

    # Hoje tem cobertura parcial de recuperação (apenas sono, sem HRV e sem RHR -> guidance_confidence_low)
    repo.upsert_daily_metric(
        {
            "date_ref": today.isoformat(),
            "sleep_minutes": 400,
            "steps": 3000,
        }
    )

    fake_json_reply = json.dumps(
        {
            "summary": "Análise integrativa de 30 dias com labs e histórico",
            "insights": [
                {
                    "category": "sono",
                    "headline": "Boa regularidade de sono nos 30 dias",
                    "insight_text": "Sono médio mantido em 7 horas.",
                    "actionable_steps": "Mantenha a rotina.",
                }
            ],
        }
    )

    calls = []

    def mock_llm(*args, **kwargs):
        calls.append((args, kwargs))
        return fake_json_reply, None

    ai_router = _get_ai_router()
    monkeypatch.setattr(ai_router, "generate_llm_response", mock_llm)

    review_hash = _review(ai_router, "analysis")
    response = ai_router.generate_insights(ai_router.GenerateInsightsInput(review_hash=review_hash))

    assert response["status"] == "ok"
    assert response["guardrail_applied"] is False
    assert response["safety_reason"] is None
    # O LLM foi chamado para analisar os dados diretamente
    assert len(calls) == 1
    # Verifica que não há aviso artificial de trava injetado no prompt
    user_prompt = calls[0][1].get("user_prompt") or calls[0][0][4]
    assert "DIRETRIZ DE SEGURANÇA DETERMINÍSTICA ATIVA" not in user_prompt
    # Verifica que apenas os insights reais gerados pelo LLM estão presentes (sem injeção forçada de card)
    insights = response["result"]["insights"]
    assert len(insights) == 1
    assert insights[0]["category"] == "sono"


def test_chat_copilot_allows_general_inquiry_when_safety_restricted(tmp_path, monkeypatch):
    repo = _configure_ai(tmp_path, monkeypatch)
    today = date.today()

    for offset in range(1, 8):
        repo.upsert_daily_metric(
            {
                "date_ref": (today - timedelta(days=offset)).isoformat(),
                "hrv_ms": 50.0,
                "rhr_bpm": 58.0,
                "sleep_minutes": 420,
            }
        )

    # Hoje sem sono
    repo.upsert_daily_metric(
        {
            "date_ref": today.isoformat(),
            "hrv_ms": 60.0,
            "rhr_bpm": 55.0,
        }
    )

    calls = []

    def mock_llm(*args, **kwargs):
        calls.append((args, kwargs))
        return "Seus exames de sangue mostram perfil lipídico excelente com ApoB ótimo.", None

    ai_router = _get_ai_router()
    monkeypatch.setattr(ai_router, "generate_llm_response", mock_llm)

    # Pergunta clínica geral sobre exames laboratoriais (não sobre treino)
    prompt = "Como estão meus exames de sangue recentes?"
    review_hash = _review(ai_router, "chat", prompt=prompt)
    response = ai_router.chat_copilot(ai_router.AIChatInput(prompt=prompt, review_hash=review_hash))

    assert response["status"] == "ok"
    # O LLM foi liberado para responder sobre os exames!
    assert len(calls) == 1
    assert "ApoB ótimo" in response["reply"]