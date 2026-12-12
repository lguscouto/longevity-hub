"""Router do Copiloto de IA Longevidade Hub.

Arquitetura de Segurança Rota A (v2.4.6+):
O Copiloto utiliza injeção contextual fisiológica rica no prompt do sistema
(`Daily Guidance + Energy Bank`, histórico de recuperação, sono, VFC e biomarcadores),
permitindo diálogo conversacional fluido em pt-BR orientado por evidências clínicas,
sem bloqueios determinísticos estáticos pré-LLM.
"""

import json
import hashlib
from typing import Literal, Optional

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field

from backend.app.config import get_db_path
from longevidade.ai.context_builder import build_patient_clinical_context
from longevidade.ai.prompts import (
    DEFAULT_LONGEVITY_SYSTEM_PROMPT,
    build_structured_insights_prompt,
)
from longevidade.ai.provider_factory import generate_llm_response, validate_provider_connection
from longevidade.ai.review import ExternalAIRequest, REVIEW_TTL_SECONDS
from longevidade.ai.secrets_store import (
    AISecretsStore,
    KeyringSecretsStore,
    is_masked_or_blank_secret,
    mask_secret,
)
from longevidade.db.repository import LongevityRepository
from longevidade.context.associations import ContextExplanation
from longevidade.context.explanations import build_synthesis_prompts, format_deterministic_explanation
from longevidade.context.service import get_timeline_service

router = APIRouter(prefix="/api/ai", tags=["AI Copilot"])

_AI_SECRETS_STORE = KeyringSecretsStore()


def get_ai_secrets_store() -> AISecretsStore:
    return _AI_SECRETS_STORE


def _normalize_privacy_mode(value: Optional[str]) -> str:
    return "full" if value == "full" else "minimal"


class AISettingsInput(BaseModel):
    active_provider: Optional[str] = "openrouter"
    selected_model: Optional[str] = "deepseek/deepseek-v4-flash-0731"
    openai_api_key: Optional[str] = None
    anthropic_api_key: Optional[str] = None
    openrouter_api_key: Optional[str] = None
    privacy_mode: Optional[str] = "minimal"
    system_prompt_custom: Optional[str] = None


class TestConnectionInput(BaseModel):
    provider: str
    api_key: str
    model: Optional[str] = None


class ReviewedInput(BaseModel):
    review_hash: Optional[str] = Field(default=None, max_length=80)


class AIChatInput(ReviewedInput):
    prompt: str


class GenerateInsightsInput(ReviewedInput):
    time_window: Optional[str] = "30d"


class AnalyzeSupplementsInput(ReviewedInput):
    date_ref: Optional[str] = None


class SynthesizePayload(ReviewedInput):
    metric: str
    date_ref: str


class ContextPreviewInput(BaseModel):
    action: Literal["chat", "analysis", "supplements", "synthesis"]
    time_window: str = "30d"
    prompt: str = ""
    date_ref: Optional[str] = None
    metric: Optional[str] = None


_PROVIDER_MODELS = {
    "openai": "gpt-4o-mini",
    "anthropic": "claude-3-5-haiku-20241022",
    "openrouter": "deepseek/deepseek-v4-flash-0731",
}
_MINIMAL_REPORT_SUMMARY = "Conteúdo da análise omitido do histórico no modo mínimo."


def _chat_prompt(context_text: str, prompt: str) -> str:
    user_prompt = (
        f"--- PRONTUÁRIO CLÍNICO E DADOS DO PACIENTE (CONSULTA DE REFERÊNCIA) ---\n"
        f"{context_text}\n"
        f"--- FIM DO PRONTUÁRIO ---\n\n"
        f"MENSAGEM DO USUÁRIO NO CHAT:\n{prompt}\n\n"
        f"INSTRUÇÕES OBRIGATÓRIAS:\n"
        f"1. IDIOMA: Responda 100% em português do Brasil (pt-BR). É expressamente PROIBIDO usar espanhol ou misturar vocábulos em espanhol (como 'sueño', 'entrenamiento', 'días', 'debajo', 'recuperación', 'estás', 'mañana', 'después', '¿').\n"
        f"2. Se a mensagem do usuário for apenas um cumprimento ou saudação (ex: 'boa tarde', 'olá', 'bom dia', 'tudo bem?'), "
        f"responda de forma cordial, acolhedora, breve e natural em português (1 a 2 frases), cumprimentando pelo nome se disponível e colocando-se à disposição. "
        f"NÃO apresente relatórios, dados ou resumos em resposta a uma simples saudação.\n"
        f"3. Se houver uma dúvida ou solicitação específica, responda diretamente ao que foi perguntado, consultando os dados clínicos acima apenas no que for pertinente.\n"
        f"4. Somente apresente um resumo geral de todas as métricas se o usuário pedir expressamente um relatório ou panorama geral."
    )

    return user_prompt


def _supplement_prompt(context_text: str, date_ref: Optional[str]) -> str:
    ref_note = f"\nData de referência ativa: {date_ref}" if date_ref else ""
    user_prompt = (
        f"DADOS DO PACIENTE:{ref_note}\n{context_text}\n\n"
        "TAREFA:\n"
        "Faça uma análise profunda e detalhada da pilha de suplementação ativa do paciente. "
        "Avalie a cronobiologia dos horários de tomada (Manhã, Almoço, Jantar, Noite), sinergias entre os compostos, "
        "potenciais concorrências de absorção e o impacto previsto sobre os biomarcadores laboratoriais e HRV. "
        "Responda em formato Markdown estruturado com tabela se conveniente."
    )

    return user_prompt


def _prepare_external_request(
    repo: LongevityRepository,
    action: str,
    *,
    time_window: Optional[str] = "30d",
    prompt: str = "",
    date_ref: Optional[str] = None,
    explanation: Optional[ContextExplanation] = None,
) -> ExternalAIRequest:
    settings = repo.get_ai_settings()
    provider = (settings.get("active_provider") or "openrouter").strip().lower()
    if provider not in _PROVIDER_MODELS:
        raise HTTPException(422, "Provedor de IA inválido.")
    model = settings.get("selected_model") or _PROVIDER_MODELS[provider]
    privacy = _normalize_privacy_mode(settings.get("privacy_mode"))
    window = time_window if action == "analysis" and time_window in ("today", "7d", "30d") else "30d"

    if explanation is not None:
        context, system_prompt, user_prompt = build_synthesis_prompts(explanation, privacy)
    else:
        context = build_patient_clinical_context(get_db_path(), privacy_mode=privacy, time_window=window)
        system_prompt = settings.get("system_prompt_custom") or DEFAULT_LONGEVITY_SYSTEM_PROMPT
        if action == "chat":
            user_prompt = _chat_prompt(context, prompt)
        elif action == "supplements":
            user_prompt = _supplement_prompt(context, date_ref)
        else:
            user_prompt = f"{context}\n\n{build_structured_insights_prompt(time_window=window)}"

    return ExternalAIRequest(action, provider, model, privacy, window, context, system_prompt, user_prompt)


def _explain_change(metric: Optional[str], date_ref: Optional[str]) -> ContextExplanation:
    if not metric or not date_ref:
        raise HTTPException(422, "Informe a métrica e a data da síntese.")
    try:
        return get_timeline_service(get_db_path()).explain_change(metric, date_ref)
    except ValueError as exc:
        raise HTTPException(400, "Métrica ou data inválida para a síntese.") from exc


@router.post("/context-preview")
def preview_ai_context(input_data: ContextPreviewInput, response: Response):
    response.headers["Cache-Control"] = "no-store"
    try:
        explanation = (
            _explain_change(input_data.metric, input_data.date_ref)
            if input_data.action == "synthesis" else None
        )
        repo = _repo_for_current_db()
        prepared = _prepare_external_request(
            repo, input_data.action, time_window=input_data.time_window,
            prompt=input_data.prompt, date_ref=input_data.date_ref, explanation=explanation,
        )
        if explanation is not None and not repo.get_ai_secret(prepared.provider):
            return {"local_result": _local_synthesis(explanation, prepared)}
    except FileNotFoundError as exc:
        raise HTTPException(503, "Banco de dados indisponível para prévia.") from exc

    return {
        "provider": prepared.provider, "model": prepared.model, "privacy_mode": prepared.privacy_mode,
        "time_window": prepared.time_window, "context": prepared.context,
        "system_prompt": prepared.system_prompt, "user_prompt": prepared.user_prompt,
        "review_hash": prepared.issue_review(), "review_expires_in": REVIEW_TTL_SECONDS,
    }


def _send_external_request(
    repo: LongevityRepository,
    prepared: ExternalAIRequest,
    review_hash: Optional[str],
    api_key: Optional[str] = None,
) -> str:
    if not prepared.matches_review(review_hash):
        raise HTTPException(409, "A revisão está ausente, venceu ou os dados mudaram. Abra a prévia novamente.")
    key = api_key or _require_provider_secret(repo, prepared.provider, "Revise as configurações de IA.")
    reply, error = generate_llm_response(
        provider=prepared.provider, api_key=key, model=prepared.model,
        system_prompt=prepared.system_prompt, user_prompt=prepared.user_prompt,
    )
    if error or not reply:
        raise HTTPException(502, "O provedor de IA não concluiu a solicitação.")
    return reply


def _repo_for_current_db() -> LongevityRepository:
    db_path = get_db_path()
    return LongevityRepository(db_path, secrets_store=get_ai_secrets_store())


def _require_provider_secret(repo: LongevityRepository, provider: str, detail_hint: str) -> str:
    api_key = repo.get_ai_secret(provider)
    if not api_key:
        raise HTTPException(
            status_code=400,
            detail=f"Nenhuma chave de API configurada para o provedor '{provider}'. {detail_hint}",
        )
    return api_key


@router.get("/settings")
def get_ai_settings():
    repo = _repo_for_current_db()
    try:
        settings = repo.get_ai_settings()
    except FileNotFoundError:
        settings = {}

    return {
        "active_provider": settings.get("active_provider", "openrouter"),
        "selected_model": settings.get("selected_model", "deepseek/deepseek-v4-flash-0731"),
        "privacy_mode": _normalize_privacy_mode(settings.get("privacy_mode")),
        "has_openai_key": bool(settings.get("has_openai_key")),
        "has_anthropic_key": bool(settings.get("has_anthropic_key")),
        "has_openrouter_key": bool(settings.get("has_openrouter_key")),
        "openai_api_key_masked": mask_secret(repo.get_ai_secret("openai")),
        "anthropic_api_key_masked": mask_secret(repo.get_ai_secret("anthropic")),
        "openrouter_api_key_masked": mask_secret(repo.get_ai_secret("openrouter")),
        "system_prompt_custom": settings.get("system_prompt_custom"),
    }


@router.post("/settings")
def update_ai_settings(input_data: AISettingsInput):
    repo = _repo_for_current_db()
    data = input_data.model_dump(exclude_unset=True)
    if "privacy_mode" in data:
        data["privacy_mode"] = _normalize_privacy_mode(data.get("privacy_mode"))

    try:
        repo.upsert_ai_settings(data)
    except Exception as exc:
        raise HTTPException(400, "Não foi possível salvar as configurações de IA.") from exc

    return {"status": "ok", "message": "Configurações de IA salvas com sucesso"}


@router.post("/test-connection")
def test_connection(input_data: TestConnectionInput):
    repo = _repo_for_current_db()
    api_key = input_data.api_key
    if is_masked_or_blank_secret(api_key):
        api_key = repo.get_ai_secret(input_data.provider) or ""
    if not api_key:
        raise HTTPException(
            status_code=400,
            detail=f"Nenhuma chave de API informada ou salva no cofre para o provedor '{input_data.provider}'.",
        )
    success, msg = validate_provider_connection(
        provider=input_data.provider,
        api_key=api_key,
        model=input_data.model,
    )
    if not success:
        raise HTTPException(400, "Não foi possível validar a conexão com o provedor.")
    return {"status": "ok", "message": msg}


@router.post("/generate-insights")
def generate_insights(input_data: Optional[GenerateInsightsInput] = None):
    repo = _repo_for_current_db()
    payload = input_data or GenerateInsightsInput()
    prepared = _prepare_external_request(repo, "analysis", time_window=payload.time_window)
    raw_response = _send_external_request(repo, prepared, payload.review_hash)
    provider, model, privacy_mode, time_window = (
        prepared.provider, prepared.model, prepared.privacy_mode, prepared.time_window
    )

    parsed_json = None
    try:
        clean_text = raw_response.strip()
        if clean_text.startswith("```json"):
            clean_text = clean_text.split("```json")[1].split("```")[0].strip()
        elif clean_text.startswith("```"):
            clean_text = clean_text.split("```")[1].split("```")[0].strip()
        parsed_json = json.loads(clean_text)
        if not isinstance(parsed_json, dict):
            raise ValueError("O relatório deve ser um objeto.")
    except (IndexError, ValueError):
        parsed_json = {
            "summary": f"Análise ({time_window}) gerada pelo Copiloto de IA",
            "insights": [
                {
                    "category": "geral",
                    "headline": "Análise de Saúde Integrada",
                    "insight_text": raw_response,
                    "actionable_steps": "Revise seus biomarcadores e mantenha a rotina de sono e exercícios.",
                }
            ],
        }

    full_history = privacy_mode == "full"
    saved_report = parsed_json if full_history else {"summary": _MINIMAL_REPORT_SUMMARY, "insights": []}
    report_id = repo.save_ai_report(
        {
            "provider": provider,
            "model": model,
            "privacy_mode": privacy_mode,
            "time_window": time_window,
            "summary": saved_report.get("summary", ""),
            "report_json": saved_report,
            "guardrail_applied": False,
            "safety_reason": None,
        }
    )

    audit_prompt = f"Análise automatizada ({time_window}) (privacy_mode={privacy_mode})"
    insights = saved_report.get("insights")
    for item in insights if isinstance(insights, list) else []:
        if not isinstance(item, dict):
            continue
        repo.save_ai_insight(
            {
                "provider_used": provider,
                "model_used": model,
                "category": item.get("category", "geral"),
                "headline": item.get("headline", "Insight de Longevidade"),
                "insight_text": item.get("insight_text", ""),
                "actionable_steps": item.get("actionable_steps", ""),
                "user_prompt": audit_prompt,
            }
        )

    return {
        "status": "ok",
        "id": report_id,
        "provider": provider,
        "model": model,
        "privacy_mode": privacy_mode,
        "time_window": time_window,
        "guardrail_applied": False,
        "safety_reason": None,
        "result": parsed_json,
    }


@router.post("/chat")
def chat_copilot(input_data: AIChatInput):
    repo = _repo_for_current_db()
    prepared = _prepare_external_request(repo, "chat", prompt=input_data.prompt)
    reply = _send_external_request(repo, prepared, input_data.review_hash)
    provider, model, privacy_mode = prepared.provider, prepared.model, prepared.privacy_mode
    full_history = privacy_mode == "full"
    repo.save_ai_insight(
        {
            "provider_used": provider,
            "model_used": model,
            "category": "chat",
            "headline": "Conversa com o Copiloto",
            "insight_text": reply if full_history else "",
            "actionable_steps": None,
            "user_prompt": input_data.prompt if full_history else None,
        }
    )

    return {
        "status": "ok",
        "provider": provider,
        "model": model,
        "privacy_mode": privacy_mode,
        "guardrail_applied": False,
        "safety_reason": None,
        "reply": reply,
    }


@router.get("/history")
def get_ai_history():
    try:
        repo = _repo_for_current_db()
        return repo.get_ai_insights_history(limit=30)
    except FileNotFoundError:
        return []


@router.get("/reports/latest")
def get_latest_report():
    try:
        repo = _repo_for_current_db()
        report = repo.get_latest_ai_report()
        return report or {"status": "empty", "result": None}
    except Exception:
        return {"status": "empty", "result": None}


@router.get("/reports")
def list_reports(limit: int = 20):
    try:
        repo = _repo_for_current_db()
        return repo.get_ai_reports(limit=limit)
    except Exception:
        return []


@router.get("/reports/{report_id}")
def get_report(report_id: int):
    repo = _repo_for_current_db()
    report = repo.get_ai_report_by_id(report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Relatório não encontrado")
    return report


@router.post("/analyze-supplements")
def analyze_supplements(payload: Optional[AnalyzeSupplementsInput] = None):
    repo = _repo_for_current_db()
    payload = payload or AnalyzeSupplementsInput()
    prepared = _prepare_external_request(repo, "supplements", date_ref=payload.date_ref)
    reply = _send_external_request(repo, prepared, payload.review_hash)

    repo.save_ai_insight({
        "provider_used": prepared.provider,
        "model_used": prepared.model,
        "category": "suplementos",
        "headline": "Análise de suplementos com IA",
        "insight_text": reply if prepared.privacy_mode == "full" else "",
        "user_prompt": None,
    })
    return {
        "status": "ok", "provider": prepared.provider, "model": prepared.model,
        "privacy_mode": prepared.privacy_mode, "analysis": reply,
    }


def _local_synthesis(explanation: ContextExplanation, prepared: ExternalAIRequest, *, failed: bool = False):
    reason = "O provedor não concluiu a síntese." if failed else "Chave de API não configurada."
    return {
        "text": format_deterministic_explanation(explanation), "is_ai_generated": False,
        "provider": prepared.provider, "model": prepared.model,
        "note": f"{reason} Exibindo síntese determinística.",
    }


def synthesize_reviewed_explanation(payload: SynthesizePayload):
    explanation = _explain_change(payload.metric, payload.date_ref)
    repo = _repo_for_current_db()
    prepared = _prepare_external_request(repo, "synthesis", explanation=explanation)
    api_key = repo.get_ai_secret(prepared.provider)
    result = {"provider": prepared.provider, "model": prepared.model}

    if not api_key:
        return _local_synthesis(explanation, prepared)

    try:
        reply = _send_external_request(repo, prepared, payload.review_hash, api_key=api_key)
    except HTTPException as exc:
        if exc.status_code != 502:
            raise
        return _local_synthesis(explanation, prepared, failed=True)

    payload_hash = hashlib.sha256(prepared.context.encode("utf-8")).hexdigest()[:12]
    full_history = prepared.privacy_mode == "full"
    repo.save_ai_insight({
        "provider_used": prepared.provider,
        "model_used": prepared.model,
        "category": "context_insight",
        "headline": "Síntese contextual com IA",
        "insight_text": reply if full_history else "",
        "user_prompt": f"payload_hash:{payload_hash}" if full_history else None,
    })
    return {
        **result, "text": reply.strip(), "is_ai_generated": True, "payload_hash": payload_hash,
    }
