"""
Gerador de explicações textuais e síntese para o Contextual Insight Engine.
Fornece formatação determinística offline e enriquecimento opcional subordinado a LLMs.
"""

from __future__ import annotations

import json

from longevidade.context.associations import ContextExplanation


def format_deterministic_explanation(exp: ContextExplanation) -> str:
    """Gera um resumo textual estruturado e seguro sem acionamento de IA."""
    lines = [
        f"### {exp.summary_headline}",
        "",
        f"**Medição:** {exp.observed_value} {exp.unit} (Baseline 30d: {exp.baseline_value} {exp.unit}, Z-Score: {exp.robust_z_score:+.2f})",
        f"**Confiança da Análise:** {exp.analysis_confidence.capitalize()} ({exp.data_coverage_days}/30 dias de dados considerados)",
        "",
    ]

    if exp.factors:
        lines.append("**Fatores Associados Identificados:**")
        for f in exp.factors:
            strength_badge = f"[{f.strength.upper()}]"
            lines.append(f"- **{f.factor_name}** {strength_badge}: {f.summary}")
        lines.append("")
    else:
        lines.append("Nenhum evento registrado (álcool, treino intenso ou sintomas) foi detectado na janela prévia a esta alteração.")
        lines.append("")

    lines.append(f"_{exp.disclaimer}_")
    return "\n".join(lines)


def build_synthesis_prompts(exp: ContextExplanation, privacy_mode: str) -> tuple[str, str, str]:
    """Prepara a síntese. O modo mínimo seleciona valores e fatores estruturados."""
    if privacy_mode == "full":
        payload = exp.model_dump()
    else:
        payload = exp.model_dump(include={
            "metric": True, "metric_name": True, "unit": True, "target_date": True,
            "observed_value": True, "baseline_value": True, "delta_absolute": True,
            "delta_percent": True, "robust_z_score": True, "significance": True,
            "analysis_confidence": True, "data_coverage_days": True, "total_baseline_days": True,
            "factors": {"__all__": {"factor_key", "factor_name", "strength", "window_hours"}},
            "disclaimer": True,
        })
    payload_json = json.dumps(payload, ensure_ascii=False, indent=2)
    system_prompt = (
        "Você é o copiloto analítico do Longevidade Hub. Sua função é explicar e resumir "
        "uma alteração fisiológica com base ESTRITAMENTE no JSON estruturado fornecido.\n\n"
        "REGRAS DE SEGURANÇA E CONFORMIDADE:\n"
        "1. PROIBIDO inventar métricas, exames, treinos ou fatores não descritos no JSON.\n"
        "2. NUNCA declare causalidade (ex: 'o álcool causou'). Use termos de associação temporal (ex: 'ocorreu no mesmo período', 'associado no seu histórico').\n"
        "3. NÃO prescreva medicamentos, tratamentos ou diagnósticos médicos.\n"
        "4. Seja objetivo, empático e claro (máximo 3 parágrafos curtos).\n"
        "5. Conclua sempre ressaltando que correlações temporais não provam relação de causa e efeito."
    )

    user_prompt = (
        f"Analise e resuma em linguagem natural a seguinte mudança de métrica baseando-se apenas neste JSON:\n\n"
        f"```json\n{payload_json}\n```\n\n"
        "Apresente: 1) O que mudou e sua magnitude; 2) Os principais fatores associados encontrados; 3) O nível de confiança da análise."
    )

    return payload_json, system_prompt, user_prompt
