"""Registro do servidor MCP local (stdio) do Longevidade Hub usando SDK oficial mcp v2."""

from __future__ import annotations

import base64
from collections.abc import Callable
from functools import wraps
from typing import Annotated, Any, TypeVar

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ResourceError, ToolError
from mcp.types import ImageContent, TextContent, ToolAnnotations
from pydantic import Field

from longevidade.mcp.config import McpRuntimeConfig, resolve_mcp_config
from longevidade.mcp.formatting import McpDomainError, to_json_text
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
from longevidade.mcp.settings import load_mcp_settings
from longevidade.metrics.engine import build_biomarkers_catalog_payload
from longevidade.ingestion.lab_parser import OPTIMAL_LONGEVITY_TARGETS
from longevidade.version import __version__

MCP_READ_TOOLS_COUNT = 38
MCP_WRITE_TOOLS_COUNT = 4
MCP_RESOURCES_COUNT = 5
MCP_PROMPTS_COUNT = 4

_FnT = TypeVar("_FnT", bound=Callable[..., Any])

READ_ONLY_ANNOTATIONS = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)

WRITE_IDEMPOTENT_ANNOTATIONS = ToolAnnotations(
    read_only_hint=False,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)

WRITE_NON_IDEMPOTENT_ANNOTATIONS = ToolAnnotations(
    read_only_hint=False,
    destructive_hint=False,
    idempotent_hint=False,
    open_world_hint=False,
)

_SERVER_INSTRUCTIONS = (
    "Servidor MCP local do Longevidade Hub. Fornece acesso estruturado a métricas diárias, "
    "prontidão noturna Hub 3.0 (health-scoring@2.1.1), exames laboratoriais (com raw_value/raw_unit), "
    "67 biomarcadores derivados, idade biológica (PhenoAge/KDM), treinos (Hevy=força, Zepp=cardio), "
    "avaliações físicas com fotos corporais, rotina de suplementos, intervenções, experimentos N-of-1, "
    "CGM, linha do tempo clínica, Context Insights, Doctor Briefing e escrita operacional (quando não "
    "estiver em modo --read-only). Distinga sempre dado observado, modelo matemático e inferência de IA; "
    "trate valores null como ausência de dado (nunca como zero); não faça diagnóstico nem prescrição médica."
)


def _require_mcp_enabled(cfg: McpRuntimeConfig) -> None:
    if not load_mcp_settings(cfg.data_dir).enabled:
        raise McpDomainError(
            "O servidor MCP está desligado no Longevidade Hub (Perfil → Integrações). Ative-o para retomar o acesso."
        )


def create_mcp_server(config: McpRuntimeConfig | None = None) -> MCPServer:
    """Constrói e registra todas as tools, resources e prompts do Longevidade Hub MCP."""
    cfg = config or resolve_mcp_config()

    mcp = MCPServer(
        "longevidade-hub",
        title="Longevidade Hub MCP",
        description="Acesso local completo aos dados clínicos, wearables, treinos, exames, avaliações físicas e rotina do Longevidade Hub.",
        instructions=_SERVER_INSTRUCTIONS,
        version=__version__,
    )

    def register_tool(*args: Any, **kwargs: Any) -> Callable[[_FnT], _FnT]:
        def decorator(fn: _FnT) -> _FnT:
            @wraps(fn)
            def guarded(*f_args: Any, **f_kwargs: Any) -> Any:
                try:
                    _require_mcp_enabled(cfg)
                    return fn(*f_args, **f_kwargs)
                except McpDomainError as exc:
                    raise ToolError(str(exc)) from exc

            mcp.tool(*args, **kwargs)(guarded)
            return fn

        return decorator

    def register_resource(*args: Any, **kwargs: Any) -> Callable[[_FnT], _FnT]:
        def decorator(fn: _FnT) -> _FnT:
            @wraps(fn)
            def guarded(*f_args: Any, **f_kwargs: Any) -> Any:
                try:
                    _require_mcp_enabled(cfg)
                    return fn(*f_args, **f_kwargs)
                except McpDomainError as exc:
                    raise ResourceError(str(exc)) from exc

            mcp.resource(*args, **kwargs)(guarded)
            return fn

        return decorator

    # =========================================================================
    # 1. PANORAMA, PERFIL E DIAGNÓSTICOS
    # =========================================================================

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_hub_status() -> dict[str, Any]:
        """Retorna saúde do banco SQLite, versão do app/esquema, fuso/data local do perfil, contagens de registros e resumo de sincronização."""
        return overview_svc.get_hub_status(cfg)

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_clinical_overview(
        time_window: Annotated[
            str,
            Field(description="Janela prioritária do resumo executivo: 'today', '7d' ou '30d'."),
        ] = "30d",
    ) -> dict[str, Any]:
        """Retorna um panorama clínico executivo completo (perfil, prontidão, PhenoAge/KDM, wearables, exames, suplementos, treinos e CGM) em texto estruturado."""
        return overview_svc.get_clinical_overview(cfg, time_window=time_window)

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_profile() -> dict[str, Any]:
        """Retorna o perfil completo do proprietário: dados demográficos, IMC, WHtR, ficha médica, metas, estilo de vida, flags clínicas, idade biológica e métricas-ouro."""
        return overview_svc.get_profile(cfg)

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_sync_diagnostics(
        pipeline_limit: Annotated[int, Field(description="Limite de execuções de pipeline (1 a 100).")] = 20,
        logs_limit: Annotated[int, Field(description="Limite de entradas sanitizadas de sync.log (1 a 500).")] = 50,
        log_level: Annotated[str | None, Field(description="Filtro de nível: INFO, WARNING, ERROR ou CRITICAL.")] = None,
        log_source: Annotated[str | None, Field(description="Filtro de fonte nos logs (zepp, google_health, hevy, reconcile).")] = None,
        log_origin: Annotated[str | None, Field(description="Filtro de origem (http, scheduler, webhook, startup).")] = None,
        log_query: Annotated[str | None, Field(description="Busca textual nos logs sanitizados.")] = None,
    ) -> dict[str, Any]:
        """Retorna estado detalhado de sincronização por fonte (Zepp, Google Health, Hevy), execuções de pipeline, sync.log sanitizado e status de reconciliação da timeline."""
        return overview_svc.get_sync_diagnostics(
            cfg,
            pipeline_limit=pipeline_limit,
            logs_limit=logs_limit,
            log_level=log_level,
            log_source=log_source,
            log_origin=log_origin,
            log_query=log_query,
        )

    # =========================================================================
    # 2. PRONTIDÃO HUB 3.0, DASHBOARD E ENERGIA
    # =========================================================================

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_dashboard_day(
        date_ref: Annotated[str | None, Field(description="Data civil AAAA-MM-DD (padrão: hoje no fuso do perfil).")] = None,
    ) -> dict[str, Any]:
        """Retorna prontidão noturna Hub 3.0 (health-scoring@2.1.1), componentes, baselines, confiança, cobertura, histórico de sono, orientação diária e comparações."""
        return readiness_svc.get_dashboard_day(cfg, date_ref=date_ref)

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_dashboard_series(
        metric: Annotated[
            str,
            Field(
                description="Indicador: readiness, sleep_composite, hrv_nightly, readiness_heart_rate, sleep_minutes, hrv_ms, rhr_bpm, steps ou respiratory_rate_rpm."
            ),
        ],
        start_date: Annotated[str, Field(description="Data inicial AAAA-MM-DD.")],
        end_date: Annotated[str, Field(description="Data final AAAA-MM-DD (intervalo de 1 a 366 dias).")],
    ) -> dict[str, Any]:
        """Retorna série temporal diária pontuada e observada de um indicador da dashboard (1 a 366 dias)."""
        return readiness_svc.get_dashboard_series(
            cfg, metric=metric, start_date=start_date, end_date=end_date
        )

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_dashboard_insights(
        date_ref: Annotated[str | None, Field(description="Data de referência AAAA-MM-DD (padrão: hoje no fuso do perfil).")] = None,
        limit: Annotated[int, Field(description="Número máximo de insights (1 a 10).")] = 3,
    ) -> dict[str, Any]:
        """Retorna insights determinísticos de recuperação (desvios sustentados de HRV/RHR) e déficit de sono de 7/14/30 dias."""
        return readiness_svc.get_dashboard_insights(cfg, date_ref=date_ref, limit=limit)

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_dashboard_weekly(
        week_of: Annotated[str | None, Field(description="Qualquer data AAAA-MM-DD da semana ISO desejada (padrão: semana atual).")] = None,
    ) -> dict[str, Any]:
        """Retorna resumo da semana ISO (prontidão média comparável, semana anterior, sono elegível, aderência de passos, treinos e report_markdown)."""
        return readiness_svc.get_dashboard_weekly(cfg, week_of=week_of)

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_energy_circadian(
        date_ref: Annotated[str | None, Field(description="Data civil AAAA-MM-DD (padrão: hoje no fuso do perfil).")] = None,
        wake_time: Annotated[str | None, Field(description="Horário de despertar opcional HH:MM para janelas circadianas.")] = None,
        target_bedtime: Annotated[str | None, Field(description="Horário alvo de dormir opcional HH:MM.")] = None,
    ) -> dict[str, Any]:
        """Retorna Bateria Corporal (Energy Bank) e janelas circadianas recomendadas para a data."""
        return readiness_svc.get_energy_circadian(
            cfg, date_ref=date_ref, wake_time=wake_time, target_bedtime=target_bedtime
        )

    # =========================================================================
    # 3. MÉTRICAS DIÁRIAS, QUALIDADE, PASSOS E ZEPP GRANULAR
    # =========================================================================

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_daily_metrics(
        days: Annotated[int | None, Field(description="Últimos N dias (1 a 3650); ignorado se start_date/end_date forem usados.")] = 30,
        start_date: Annotated[str | None, Field(description="Data inicial AAAA-MM-DD (usar junto com end_date, até 366 dias).")] = None,
        end_date: Annotated[str | None, Field(description="Data final AAAA-MM-DD (usar junto com start_date).")] = None,
    ) -> dict[str, Any]:
        """Retorna métricas diárias consolidadas (sono, HRV, RHR, passos, SpO2, VO2, PA, peso, carga) com proveniência por campo, pareamento de PA e sessões de treino."""
        return readiness_svc.get_daily_metrics(
            cfg, days=days, start_date=start_date, end_date=end_date
        )

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_daily_quality(
        date_ref: Annotated[str | None, Field(description="Data civil AAAA-MM-DD (padrão: hoje no fuso do perfil).")] = None,
    ) -> dict[str, Any]:
        """Retorna diagnóstico de qualidade, cobertura observacional, fontes e avisos dos 7 indicadores esperados na data."""
        return readiness_svc.get_daily_quality(cfg, date_ref=date_ref)

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_steps_analytics(
        days: Annotated[int | None, Field(description="Número de dias para a análise (omitir para histórico completo).")] = None,
    ) -> dict[str, Any]:
        """Retorna analítica detalhada de passos: médias semanais/mensais, streaks, metas, distribuição horária 24h, distância e faixa de longevidade."""
        return readiness_svc.get_steps_analytics(cfg, days=days)

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_zepp_daily(
        date_ref: Annotated[str | None, Field(description="Data civil AAAA-MM-DD (padrão: hoje no fuso do perfil).")] = None,
    ) -> dict[str, Any]:
        """Retorna detalhe diário do Zepp: métricas com JSONs decodificados, qualidade, episódios de sono, eventos SpO2 (ODI/OSA), limiar de lactato e Charge insights."""
        return context_svc.get_zepp_daily(cfg, date_ref=date_ref)

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_zepp_series(
        data_type: Annotated[str | None, Field(description="Tipo da série em health_data_points (ex.: hrv_rmssd.value, heart_rate_band.value).")] = None,
        start_date: Annotated[str | None, Field(description="Data inicial AAAA-MM-DD (máx. 90 dias).")] = None,
        end_date: Annotated[str | None, Field(description="Data final AAAA-MM-DD.")] = None,
        resolution: Annotated[str, Field(description="Resolução: 'raw', 'hour' ou 'day'.")] = "raw",
        limit: Annotated[int, Field(description="Máximo de pontos por página (1 a 2000).")] = 500,
        cursor: Annotated[str | None, Field(description="Cursor opaco retornado na página anterior (next_cursor).")] = None,
        list_available_types: Annotated[bool, Field(description="Se True, lista todos os data_types granulares disponíveis no banco.")] = False,
    ) -> dict[str, Any]:
        """Consulta séries granulares intradia/horárias/diárias de health_data_points com paginação por cursor, ou descobre data_types disponíveis."""
        return context_svc.get_zepp_series(
            cfg,
            data_type=data_type,
            start_date=start_date,
            end_date=end_date,
            resolution=resolution,
            limit=limit,
            cursor=cursor,
            list_available_types=list_available_types,
        )

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_zepp_nutrition(
        start_date: Annotated[str, Field(description="Data inicial AAAA-MM-DD (máx. 90 dias).")],
        end_date: Annotated[str, Field(description="Data final AAAA-MM-DD.")],
        limit: Annotated[int, Field(description="Limite de itens (1 a 2000).")] = 500,
    ) -> dict[str, Any]:
        """Retorna refeições registradas no Zepp e totais de calorias, proteína, carboidratos e gorduras no período."""
        return context_svc.get_zepp_nutrition(
            cfg, start_date=start_date, end_date=end_date, limit=limit
        )

    # =========================================================================
    # 4. EXAMES LABORATORIAIS, BIOMARCADORES DERIVADOS E IDADE BIOLÓGICA
    # =========================================================================

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_labs(
        metric_key: Annotated[str | None, Field(description="Filtro por chave canônica do marcador (ex.: apob, hba1c, hscrp_mgl, glucose_mgdl).")] = None,
        category: Annotated[str | None, Field(description="Filtro por categoria laboratorial.")] = None,
        collected_from: Annotated[str | None, Field(description="Data inicial de coleta inclusiva AAAA-MM-DD.")] = None,
        collected_until: Annotated[str | None, Field(description="Data final de coleta inclusiva AAAA-MM-DD.")] = None,
        query: Annotated[str | None, Field(description="Busca textual pelo nome do marcador.")] = None,
        latest_only: Annotated[bool, Field(description="Se True, retorna apenas o resultado mais recente por marcador.")] = False,
        include_non_eligible: Annotated[bool, Field(description="Se True, inclui registros fora das origens clinicamente elegíveis.")] = False,
        include_targets: Annotated[bool, Field(description="Se True, inclui o catálogo de alvos ótimos de longevidade.")] = True,
        limit: Annotated[int, Field(description="Máximo de registros históricos (1 a 5000).")] = 500,
    ) -> dict[str, Any]:
        """Consulta exames laboratoriais (histórico ou últimos valores), preservando raw_value/raw_unit, status de referência e alvos ótimos de longevidade."""
        return labs_svc.get_labs(
            cfg,
            metric_key=metric_key,
            category=category,
            collected_from=collected_from,
            collected_until=collected_until,
            query=query,
            latest_only=latest_only,
            include_non_eligible=include_non_eligible,
            include_targets=include_targets,
            limit=limit,
        )

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_derived_biomarkers(
        target_date: Annotated[str | None, Field(description="Data da coleta AAAA-MM-DD (padrão: coleta mais recente).")] = None,
        cohort_variant: Annotated[str, Field(description="Coorte para modelos BioAge: 'nhanes', 'ukb' ou 'charls'.")] = "nhanes",
        include_catalog: Annotated[bool, Field(description="Se True, inclui metadados completos das 67 métricas do catálogo.")] = False,
        include_persisted_history: Annotated[bool, Field(description="Se True, inclui registros históricos persistidos em derived_metric_records.")] = False,
    ) -> dict[str, Any]:
        """Avalia as 67 métricas derivadas em 7 categorias (PhenoAge, Light/GOLD BioAge, HOMA-IR, TyG, FIB-4, CKD-EPI, etc.) e séries diretas longitudinais."""
        return labs_svc.get_derived_biomarkers(
            cfg,
            target_date=target_date,
            cohort_variant=cohort_variant,
            include_catalog=include_catalog,
            include_persisted_history=include_persisted_history,
        )

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_biological_age(
        limit: Annotated[int, Field(description="Limite de registros de histórico (1 a 200).")] = 20,
    ) -> dict[str, Any]:
        """Retorna histórico de PhenoAge (Morgan Levine 2018), histórico e último registro de KDM Age e estimativa KDM ao vivo."""
        return labs_svc.get_biological_age(cfg, limit=limit)

    # =========================================================================
    # 5. TREINOS E CATÁLOGO DE EXERCÍCIOS
    # =========================================================================

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_workouts(
        limit: Annotated[int, Field(description="Máximo de sessões (1 a 2000).")] = 100,
        category: Annotated[str | None, Field(description="Filtro por categoria (ex.: Força, Corrida, Caminhada, Cardio).")] = None,
        start_date: Annotated[str | None, Field(description="Data inicial AAAA-MM-DD.")] = None,
        end_date: Annotated[str | None, Field(description="Data final AAAA-MM-DD.")] = None,
        days: Annotated[int | None, Field(description="Últimos N dias (usado quando start_date é omitido).")] = None,
        source: Annotated[str | None, Field(description="Filtro por origem: 'Hevy' ou 'Zepp'.")] = None,
        search: Annotated[str | None, Field(description="Busca textual no título/exercícios.")] = None,
        include_summary: Annotated[bool, Field(description="Se True, inclui KPIs agregados de volume, duração, calorias e frequência.")] = True,
    ) -> dict[str, Any]:
        """Lista sessões de treino (política Hevy=força, Zepp=corrida/caminhada/cardio) e KPIs agregados sem coordenadas GPS brutas."""
        return workouts_svc.get_workouts(
            cfg,
            limit=limit,
            category=category,
            start_date=start_date,
            end_date=end_date,
            days=days,
            source=source,
            search=search,
            include_summary=include_summary,
        )

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_workout_details(
        workout_id: Annotated[str, Field(description="ID da sessão de treino retornado por get_workouts.")],
    ) -> dict[str, Any]:
        """Retorna detalhe completo de uma sessão: exercícios, séries, carga, reps, RPE, zonas cardíacas e métricas Zepp decodificadas (sem GPS bruto)."""
        return workouts_svc.get_workout_details(cfg, workout_id=workout_id)

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_athlete_sessions(
        start_date: Annotated[str, Field(description="Data inicial AAAA-MM-DD.")],
        end_date: Annotated[str, Field(description="Data final AAAA-MM-DD (até 366 dias).")],
    ) -> dict[str, Any]:
        """Retorna sessões esportivas completas (modelo Neofuturista) com exercícios, séries, músculos mapeados em pt-BR e zonas cardíacas Zepp."""
        return workouts_svc.get_athlete_sessions(cfg, start_date=start_date, end_date=end_date)

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def search_exercise_catalog(
        query: Annotated[str | None, Field(description="Termo de busca no nome do exercício.")] = None,
        muscle_group: Annotated[str | None, Field(description="Filtro por grupo muscular alvo.")] = None,
        equipment: Annotated[str | None, Field(description="Filtro por equipamento.")] = None,
        body_part: Annotated[str | None, Field(description="Filtro por região corporal.")] = None,
        catalog_id: Annotated[str | None, Field(description="ID específico do catálogo para detalhe individual.")] = None,
        include_mappings: Annotated[bool, Field(description="Se True, inclui os vínculos atuais entre títulos de treino e o catálogo.")] = False,
        limit: Annotated[int, Field(description="Limite de resultados (1 a 200).")] = 50,
        offset: Annotated[int, Field(description="Deslocamento de paginação (>= 0).")] = 0,
    ) -> dict[str, Any]:
        """Busca no catálogo integrado de 1.300+ exercícios, retorna detalhe por catalog_id ou lista mapeamentos de exercícios."""
        return workouts_svc.search_exercise_catalog(
            cfg,
            query=query,
            muscle_group=muscle_group,
            equipment=equipment,
            body_part=body_part,
            catalog_id=catalog_id,
            include_mappings=include_mappings,
            limit=limit,
            offset=offset,
        )

    # =========================================================================
    # 6. AVALIAÇÕES FÍSICAS, COMPOSIÇÃO CORPORAL E FOTOS
    # =========================================================================

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_physical_assessments(
        assessment_id: Annotated[str | None, Field(description="ID específico para retornar detalhe completo com fotos e medidas.")] = None,
        limit: Annotated[int, Field(description="Limite de listagem (1 a 200).")] = 50,
        offset: Annotated[int, Field(description="Deslocamento de paginação (>= 0).")] = 0,
        start_date: Annotated[str | None, Field(description="Data inicial AAAA-MM-DD.")] = None,
        end_date: Annotated[str | None, Field(description="Data final AAAA-MM-DD.")] = None,
        scientific_report: Annotated[bool, Field(description="Se True, gera o relatório científico comparativo multi-avaliação.")] = False,
        scientific_report_ids: Annotated[list[str] | None, Field(description="IDs opcionais para o relatório científico (2 a 4).")] = None,
        scientific_report_count: Annotated[int, Field(description="Quantidade de avaliações mais recentes se IDs forem omitidos (2 a 4).")] = 3,
    ) -> dict[str, Any]:
        """Lista avaliações físicas (bioimpedância, medidas e metadados de fotos), consulta uma avaliação por ID ou gera relatório científico."""
        return assessments_svc.get_physical_assessments(
            cfg,
            assessment_id=assessment_id,
            limit=limit,
            offset=offset,
            start_date=start_date,
            end_date=end_date,
            scientific_report=scientific_report,
            scientific_report_ids=scientific_report_ids,
            scientific_report_count=scientific_report_count,
        )

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_body_composition_timeline(
        days: Annotated[int | None, Field(description="Últimos N dias (omitir para histórico completo).")] = None,
    ) -> dict[str, Any]:
        """Retorna linha do tempo consolidada de composição corporal (avaliações físicas + wearables), massa magra/gorda e deltas acumulados."""
        return assessments_svc.get_body_composition_timeline(cfg, days=days)

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def compare_physical_assessments(
        previous_id: Annotated[str, Field(description="ID da avaliação física anterior.")],
        current_id: Annotated[str, Field(description="ID da avaliação física atual.")],
    ) -> dict[str, Any]:
        """Compara duas avaliações físicas por ID retornando deltas antropométricos e fotos pareadas por ângulo/estado."""
        return assessments_svc.compare_physical_assessments(
            cfg, previous_id=previous_id, current_id=current_id
        )

    @register_tool(annotations=READ_ONLY_ANNOTATIONS, structured_output=False)
    def get_assessment_photo(
        assessment_id: Annotated[str | None, Field(description="ID da avaliação física (para foto individual).")] = None,
        photo_id: Annotated[str | None, Field(description="ID da foto dentro da avaliação (para foto individual).")] = None,
        triptych_assessment_ids: Annotated[
            list[str] | None,
            Field(description="Lista de 2 a 4 IDs de avaliação para gerar painel comparativo lado a lado (tríptico)."),
        ] = None,
        angle: Annotated[str, Field(description="Ângulo para tríptico: front, back, left_side, right_side.")] = "front",
        body_state: Annotated[str, Field(description="Estado corporal para tríptico: relaxed, flexed, unspecified.")] = "relaxed",
        max_dimension: Annotated[int, Field(description="Dimensão máxima em pixels para redimensionamento seguro (256 a 4096).")] = 1280,
    ) -> list[TextContent | ImageContent]:
        """Retorna uma foto corporal individual ou um tríptico comparativo como ImageContent visual junto com seus metadados."""
        metadata, img_bytes, mime_type = assessments_svc.load_assessment_photo(
            cfg,
            assessment_id=assessment_id,
            photo_id=photo_id,
            triptych_assessment_ids=triptych_assessment_ids,
            angle=angle,
            body_state=body_state,
            max_dimension=max_dimension,
        )
        return [
            TextContent(type="text", text=to_json_text(metadata)),
            ImageContent(
                type="image",
                data=base64.b64encode(img_bytes).decode("ascii"),
                mime_type=mime_type,
            ),
        ]

    # =========================================================================
    # 7. SUPLEMENTOS, CHECK-INS, CONFORMIDADE, INTERVENÇÕES, N-OF-1 E CGM
    # =========================================================================

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_supplements_routine(
        date_ref: Annotated[str | None, Field(description="Data AAAA-MM-DD para consultar pausas e tomadas (padrão: hoje no fuso do perfil).")] = None,
        only_active: Annotated[bool, Field(description="Se True, retorna a rotina ativa para a data (incluindo routine_pause).")] = True,
        include_audit: Annotated[bool, Field(description="Se True, inclui trilha de auditoria de alterações/pausas.")] = False,
        audit_limit: Annotated[int, Field(description="Máximo de registros de auditoria (1 a 200).")] = 50,
        include_catalog: Annotated[bool, Field(description="Se True, inclui itens personalizados do catálogo de suplementos.")] = False,
    ) -> dict[str, Any]:
        """Retorna pilha de suplementos/hormônios, pausas de rotina, registros tomados na data, auditoria e catálogo customizado."""
        return routine_svc.get_supplements_routine(
            cfg,
            date_ref=date_ref,
            only_active=only_active,
            include_audit=include_audit,
            audit_limit=audit_limit,
            include_catalog=include_catalog,
        )

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_daily_checkins(
        date_ref: Annotated[str | None, Field(description="Data específica AAAA-MM-DD (se omitida, retorna histórico dos últimos days).")] = None,
        days: Annotated[int, Field(description="Quantidade de dias para histórico (1 a 3650).")] = 30,
    ) -> dict[str, Any]:
        """Retorna check-in subjetivo de uma data específica ou o histórico recente de check-ins diários."""
        return routine_svc.get_daily_checkins(cfg, date_ref=date_ref, days=days)

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_compliance_history(
        days: Annotated[int, Field(description="Últimos N dias (1 a 3650).")] = 30,
    ) -> dict[str, Any]:
        """Retorna histórico e pontuação média de conformidade dos 4 pilares diários do protocolo."""
        return routine_svc.get_compliance_history(cfg, days=days)

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_interventions(
        only_active: Annotated[bool, Field(description="Se True, lista apenas intervenções ativas.")] = False,
        intervention_id: Annotated[int | None, Field(description="Se informado, executa também análise descritiva antes/durante/após da intervenção.")] = None,
        days_before: Annotated[int, Field(description="Janela pré-intervenção (7 a 180 dias).")] = 30,
        days_during: Annotated[int, Field(description="Janela durante a intervenção (7 a 180 dias).")] = 30,
        days_after: Annotated[int, Field(description="Janela pós-intervenção (7 a 180 dias).")] = 30,
    ) -> dict[str, Any]:
        """Lista intervenções longitudinais e opcionalmente calcula comparação descritiva antes/durante/após para uma intervenção."""
        return routine_svc.get_interventions(
            cfg,
            only_active=only_active,
            intervention_id=intervention_id,
            days_before=days_before,
            days_during=days_during,
            days_after=days_after,
        )

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_n_of_1_experiments(
        experiment_id: Annotated[int | None, Field(description="ID opcional para filtrar um experimento e incluir análise de fatores confundidores.")] = None,
    ) -> dict[str, Any]:
        """Lista experimentos pessoais N-of-1 recalculados ao vivo (séries, cobertura, médias, Welch e d de Cohen) e confundidores opcionais."""
        return routine_svc.get_n_of_1_experiments(cfg, experiment_id=experiment_id)

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_cgm_data(
        summary_limit: Annotated[int, Field(description="Limite de resumos diários CGM (1 a 365).")] = 30,
        start_date: Annotated[str | None, Field(description="Data inicial AAAA-MM-DD (obrigatória se include_readings=True).")] = None,
        end_date: Annotated[str | None, Field(description="Data final AAAA-MM-DD (máx. 32 dias para leituras brutas).")] = None,
        include_readings: Annotated[bool, Field(description="Se True, inclui leituras brutas de glicemia no intervalo.")] = False,
        readings_limit: Annotated[int, Field(description="Limite máximo de leituras brutas retornadas (1 a 5000).")] = 2000,
    ) -> dict[str, Any]:
        """Retorna resumos diários de glicemia contínua (CGM: média, CV%, Time-in-Range) e leituras brutas opcionais."""
        return routine_svc.get_cgm_data(
            cfg,
            summary_limit=summary_limit,
            start_date=start_date,
            end_date=end_date,
            include_readings=include_readings,
            readings_limit=readings_limit,
        )

    # =========================================================================
    # 8. TIMELINE, CONTEXT INSIGHTS, CORRELAÇÕES, RELATÓRIOS E HISTÓRICO IA
    # =========================================================================

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_timeline(
        mode: Annotated[str, Field(description="Modo: 'feed' (eventos agrupados), 'weekly' ou 'monthly'.")] = "feed",
        start_date: Annotated[str | None, Field(description="Data inicial AAAA-MM-DD.")] = None,
        end_date: Annotated[str | None, Field(description="Data final AAAA-MM-DD.")] = None,
        category: Annotated[str | None, Field(description="Filtro por categoria de evento.")] = None,
        event_type: Annotated[str | None, Field(description="Filtro por tipo de evento.")] = None,
        source: Annotated[str | None, Field(description="Filtro por origem (manual, zepp, google_health, etc.).")] = None,
        significance: Annotated[str | None, Field(description="Filtro por significância (normal, notável, significativa).")] = None,
        limit: Annotated[int, Field(description="Limite de eventos no feed (1 a 500).")] = 100,
        offset: Annotated[int, Field(description="Offset de paginação (>= 0).")] = 0,
        limit_weeks: Annotated[int, Field(description="Limite de semanas no modo weekly (1 a 52).")] = 8,
        limit_months: Annotated[int, Field(description="Limite de meses no modo monthly (1 a 24).")] = 6,
    ) -> dict[str, Any]:
        """Consulta a Linha do Tempo unificada de saúde (feed cronológico ou sínteses semanais/mensais)."""
        return context_svc.get_timeline(
            cfg,
            mode=mode,
            start_date=start_date,
            end_date=end_date,
            category=category,
            event_type=event_type,
            source=source,
            significance=significance,
            limit=limit,
            offset=offset,
            limit_weeks=limit_weeks,
            limit_months=limit_months,
        )

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_clinical_history(
        metric_key: Annotated[str, Field(description="Chave do marcador clínico ou métrica (ex.: hrv_ms, apob, glucose_mgdl).")],
        start_date: Annotated[str, Field(description="Data inicial AAAA-MM-DD.")],
        end_date: Annotated[str, Field(description="Data final AAAA-MM-DD.")],
    ) -> dict[str, Any]:
        """Retorna histórico clínico integrado de um marcador no período (exames, intervenções, sintomas e mudanças)."""
        return context_svc.get_clinical_history(
            cfg, metric_key=metric_key, start_date=start_date, end_date=end_date
        )

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_context_insights(
        metric: Annotated[str | None, Field(description="Métrica alvo (ex.: hrv_ms, rhr_bpm, sleep_minutes).")] = None,
        date_ref: Annotated[str | None, Field(description="Data AAAA-MM-DD para gerar explicação determinística contextual da mudança.")] = None,
        include_changes: Annotated[bool, Field(description="Se True (e metric informado), inclui mudanças recentes detectadas.")] = True,
        include_associations: Annotated[bool, Field(description="Se True, inclui associações pessoais aprendidas (shrinkage bayesiano).")] = True,
        include_change_points: Annotated[bool, Field(description="Se True, inclui quebras de patamar persistentes (CUSUM).")] = True,
        min_confidence: Annotated[str | None, Field(description="Confiança mínima das associações: 'low', 'moderate' ou 'high'.")] = None,
        min_samples: Annotated[int, Field(description="Mínimo de amostras pareadas para associações (>= 1).")] = 1,
        limit: Annotated[int, Field(description="Limite de itens retornados (1 a 200).")] = 30,
    ) -> dict[str, Any]:
        """Retorna inteligência contextual determinística: explicação de alterações por data, mudanças recentes, associações pessoais e change points CUSUM."""
        return context_svc.get_context_insights(
            cfg,
            metric=metric,
            date_ref=date_ref,
            include_changes=include_changes,
            include_associations=include_associations,
            include_change_points=include_change_points,
            min_confidence=min_confidence,
            min_samples=min_samples,
            limit=limit,
        )

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_correlations(
        target_metric: Annotated[str, Field(description="Métrica alvo para correlações com lag (ex.: hrv_ms, rhr_bpm, sleep_minutes).")] = "hrv_ms",
        max_lag_days: Annotated[int, Field(description="Defasagem máxima em dias (0 a 14).")] = 2,
        days: Annotated[int, Field(description="Janela histórica em dias (7 a 1095).")] = 90,
    ) -> dict[str, Any]:
        """Calcula correlações longitudinais com lag entre métricas fisiológicas diárias e check-ins subjetivos."""
        return context_svc.get_correlations(
            cfg, target_metric=target_metric, max_lag_days=max_lag_days, days=days
        )

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_doctor_briefing(
        patient_name: Annotated[str | None, Field(description="Nome opcional para cabeçalho do relatório.")] = None,
        patient_age: Annotated[float | None, Field(description="Idade opcional para cabeçalho.")] = None,
        questions: Annotated[list[str] | None, Field(description="Até 10 perguntas para a consulta médica (máx. 300 chars cada).")] = None,
        selected_lab_ids: Annotated[list[int] | None, Field(description="IDs de exames selecionados (omitir para seleção automática).")] = None,
        selected_event_ids: Annotated[list[str] | None, Field(description="IDs de eventos selecionados da timeline.")] = None,
        list_options: Annotated[bool, Field(description="Se True, lista apenas exames elegíveis e eventos selecionáveis sem gerar o Markdown.")] = False,
        options_query: Annotated[str | None, Field(description="Filtro de busca para exames quando list_options=True.")] = None,
        collected_from: Annotated[str | None, Field(description="Data inicial de coleta quando list_options=True.")] = None,
        collected_until: Annotated[str | None, Field(description="Data final de coleta quando list_options=True.")] = None,
    ) -> dict[str, Any]:
        """Gera o relatório clínico Doctor Briefing completo em Markdown ou lista exames/eventos elegíveis para seleção."""
        return context_svc.get_doctor_briefing(
            cfg,
            patient_name=patient_name,
            patient_age=patient_age,
            questions=questions,
            selected_lab_ids=selected_lab_ids,
            selected_event_ids=selected_event_ids,
            list_options=list_options,
            options_query=options_query,
            collected_from=collected_from,
            collected_until=collected_until,
        )

    @register_tool(annotations=READ_ONLY_ANNOTATIONS)
    def get_ai_history_and_reports(
        history_limit: Annotated[int, Field(description="Limite de interações no histórico de IA (1 a 200).")] = 30,
        reports_limit: Annotated[int, Field(description="Limite de relatórios estruturados de IA (1 a 100).")] = 20,
        report_id: Annotated[int | None, Field(description="ID de um relatório específico de IA.")] = None,
        latest_report_only: Annotated[bool, Field(description="Se True, retorna apenas o relatório estruturado mais recente.")] = False,
    ) -> dict[str, Any]:
        """Retorna histórico de interações e relatórios estruturados gerados pelo Copiloto de IA (nunca retorna chaves de API)."""
        return context_svc.get_ai_history_and_reports(
            cfg,
            history_limit=history_limit,
            reports_limit=reports_limit,
            report_id=report_id,
            latest_report_only=latest_report_only,
        )

    # =========================================================================
    # 9. TOOLS DE ESCRITA OPERACIONAL (OMITIDAS EM MODO --read-only)
    # =========================================================================

    if not cfg.read_only:

        @register_tool(annotations=WRITE_IDEMPOTENT_ANNOTATIONS)
        def upsert_daily_checkin(
            date_ref: Annotated[str | None, Field(description="Data civil AAAA-MM-DD (padrão: hoje no fuso do perfil).")] = None,
            energy_score: Annotated[int | None, Field(description="Energia percebida (1 a 5).")] = None,
            readiness_self_score: Annotated[int | None, Field(description="Disposição percebida para hoje (1 a 5).")] = None,
            perceived_sleep_quality: Annotated[int | None, Field(description="Qualidade percebida do sono (1 a 5).")] = None,
            mood_score: Annotated[int | None, Field(description="Humor (1 a 5).")] = None,
            perceived_stress: Annotated[int | None, Field(description="Estresse percebido (1 a 5).")] = None,
            soreness_score: Annotated[int | None, Field(description="Dor muscular/DOMS (1 a 5).")] = None,
            pain_score: Annotated[int | None, Field(description="Dor articular/geral (1 a 5).")] = None,
            symptom_severity: Annotated[int | None, Field(description="Intensidade de sintomas (1 a 5).")] = None,
            illness: Annotated[int | None, Field(description="Indicador de doença/infecção: 0 ou 1.")] = None,
            alcohol_units: Annotated[float | None, Field(description="Doses de álcool consumidas (>= 0).")] = None,
            caffeine_last_at: Annotated[str | None, Field(description="Horário da última cafeína (ex.: '14:30').")] = None,
            bedtime_target_met: Annotated[int | None, Field(description="Meta de horário de dormir atingida: 0 ou 1.")] = None,
            notes: Annotated[str | None, Field(description="Observações livres do dia.")] = None,
            tags: Annotated[list[str] | None, Field(description="Lista de tags contextuais do dia.")] = None,
        ) -> dict[str, Any]:
            """Grava ou atualiza o check-in diário preservando campos omitidos."""
            return writes_svc.upsert_daily_checkin(
                cfg,
                date_ref=date_ref,
                energy_score=energy_score,
                readiness_self_score=readiness_self_score,
                perceived_sleep_quality=perceived_sleep_quality,
                mood_score=mood_score,
                perceived_stress=perceived_stress,
                soreness_score=soreness_score,
                pain_score=pain_score,
                symptom_severity=symptom_severity,
                illness=illness,
                alcohol_units=alcohol_units,
                caffeine_last_at=caffeine_last_at,
                bedtime_target_met=bedtime_target_met,
                notes=notes,
                tags=tags,
            )

        @register_tool(annotations=WRITE_NON_IDEMPOTENT_ANNOTATIONS)
        def toggle_supplement_log(
            supplement_id: Annotated[int, Field(description="ID do suplemento em supplement_stack (obtido via get_supplements_routine).")],
            date_ref: Annotated[str | None, Field(description="Data civil AAAA-MM-DD (padrão: hoje no fuso do perfil).")] = None,
        ) -> dict[str, Any]:
            """Marca ou desmarca um suplemento como tomado na data informada (recusa se o item estiver pausado nessa data)."""
            return writes_svc.toggle_supplement_log(
                cfg, supplement_id=supplement_id, date_ref=date_ref
            )

        @register_tool(annotations=WRITE_NON_IDEMPOTENT_ANNOTATIONS)
        def create_timeline_event(
            date_ref: Annotated[str, Field(description="Data civil AAAA-MM-DD do evento.")],
            event_type: Annotated[str, Field(description="Tipo do evento (ex.: symptom, life_event, travel, protocol_note, manual_note).")],
            category: Annotated[str, Field(description="Categoria (ex.: symptoms, lifestyle, interventions, labs, workouts, recovery).")],
            title: Annotated[str, Field(description="Título claro e conciso do evento.")],
            description: Annotated[str | None, Field(description="Descrição detalhada opcional.")] = None,
            significance: Annotated[str, Field(description="Significância: 'normal', 'notável' ou 'significativa'.")] = "normal",
            is_pinned: Annotated[bool, Field(description="Se True, fixa o evento na linha do tempo.")] = False,
            metadata: Annotated[dict[str, Any] | None, Field(description="Metadados opcionais (ex.: checkin_event, severity 1-5, intervention_id).")] = None,
        ) -> dict[str, Any]:
            """Cria um novo evento manual na Linha do Tempo de Saúde com validação de integridade."""
            return writes_svc.create_timeline_event(
                cfg,
                date_ref=date_ref,
                event_type=event_type,
                category=category,
                title=title,
                description=description,
                significance=significance,
                is_pinned=is_pinned,
                metadata=metadata,
            )

        @register_tool(annotations=WRITE_IDEMPOTENT_ANNOTATIONS)
        def save_daily_compliance(
            sleep_schedule_ok: Annotated[bool, Field(description="Horário regular de sono cumprido.")],
            supplements_ok: Annotated[bool, Field(description="Pilha de suplementação cumprida.")],
            exercise_ok: Annotated[bool, Field(description="Treino/movimento do dia cumprido.")],
            fasting_window_ok: Annotated[bool, Field(description="Janela de jejum/alimentação cumprida.")],
            date_ref: Annotated[str | None, Field(description="Data civil AAAA-MM-DD (padrão: hoje no fuso do perfil).")] = None,
            notes: Annotated[str | None, Field(description="Notas opcionais sobre a conformidade do dia.")] = None,
        ) -> dict[str, Any]:
            """Registra a conformidade diária dos 4 pilares do protocolo."""
            return writes_svc.save_daily_compliance(
                cfg,
                sleep_schedule_ok=sleep_schedule_ok,
                supplements_ok=supplements_ok,
                exercise_ok=exercise_ok,
                fasting_window_ok=fasting_window_ok,
                date_ref=date_ref,
                notes=notes,
            )

    # =========================================================================
    # 10. RESOURCES MCP (5 RESOURCES)
    # =========================================================================

    @register_resource(
        "longevidade://status",
        name="hub_status",
        title="Status do Longevidade Hub",
        description="Estado do banco SQLite, versão, contagens de domínio e resumo da última sincronização.",
        mime_type="application/json",
    )
    def resource_status() -> str:
        return to_json_text(overview_svc.get_hub_status(cfg))

    @register_resource(
        "longevidade://profile",
        name="user_profile",
        title="Perfil Clínico e Metas",
        description="Perfil completo, ficha médica, métricas-ouro, estilo de vida e flags clínicas.",
        mime_type="application/json",
    )
    def resource_profile() -> str:
        return to_json_text(overview_svc.get_profile(cfg))

    @register_resource(
        "longevidade://overview",
        name="clinical_overview",
        title="Panorama Clínico 30d",
        description="Resumo textual executivo dos últimos 30 dias em modo completo.",
        mime_type="text/plain",
    )
    def resource_overview() -> str:
        return str(overview_svc.get_clinical_overview(cfg, time_window="30d").get("overview_text", ""))

    @register_resource(
        "longevidade://labs/targets",
        name="lab_optimal_targets",
        title="Alvos Ótimos de Longevidade",
        description="Catálogo de alvos ótimos de longevidade para marcadores laboratoriais.",
        mime_type="application/json",
    )
    def resource_lab_targets() -> str:
        return to_json_text(OPTIMAL_LONGEVITY_TARGETS)

    @register_resource(
        "longevidade://biomarkers/catalog",
        name="derived_biomarkers_catalog",
        title="Catálogo de 67 Biomarcadores Derivados",
        description="Metadados, equações, unidades, referências e limitações das 67 métricas derivadas.",
        mime_type="application/json",
    )
    def resource_biomarkers_catalog() -> str:
        return to_json_text(build_biomarkers_catalog_payload())

    # =========================================================================
    # 11. PROMPTS MCP (4 PROMPTS GUIADOS)
    # =========================================================================

    @mcp.prompt(
        name="morning_readiness_briefing",
        title="Briefing Matinal de Prontidão",
        description="Analisa prontidão noturna, sono, HRV/RHR, Energy Bank, check-in e rotina de suplementos do dia.",
    )
    def prompt_morning_readiness(date_ref: str = "") -> str:
        target_clause = f"para a data {date_ref}" if date_ref.strip() else "para hoje"
        return (
            f"Gere um briefing matinal objetivo em português do Brasil (pt-BR) {target_clause} usando o Longevidade Hub:\n"
            "1. Chame `get_dashboard_day`, `get_energy_circadian`, `get_daily_checkins` e `get_supplements_routine`.\n"
            "2. Separe claramente Dados Observados (sono, HRV, RHR, passos, check-in) de Modelos Matemáticos "
            "(prontidão experimental health-scoring@2.1.1 e Energy Bank) e de sua síntese interpretativa.\n"
            "3. Sinalize lacunas ou indicadores sem elegibilidade sem substituir ausência por zero.\n"
            "4. Liste os suplementos pendentes na rotina do dia (respeitando itens pausados).\n"
            "5. Não faça diagnóstico nem prescrição médica."
        )

    @mcp.prompt(
        name="weekly_health_review",
        title="Revisão Semanal de Saúde e Treino",
        description="Consolida prontidão semanal ISO, insights determinísticos, treinos e conformidade.",
    )
    def prompt_weekly_review(week_of: str = "") -> str:
        week_clause = f"referente à semana de {week_of}" if week_of.strip() else "da semana atual"
        return (
            f"Faça uma revisão semanal completa em pt-BR {week_clause} usando o Longevidade Hub:\n"
            "1. Chame `get_dashboard_weekly`, `get_dashboard_insights`, `get_workouts` (com summary) e `get_compliance_history`.\n"
            "2. Destaque tendências comparáveis de prontidão, déficit de sono 7/14/30d, carga de treino "
            "(Hevy=força, Zepp=cardio/corrida) e aderência aos 4 pilares.\n"
            "3. Cite datas e números exatos observados; nunca atribua causalidade sem evidência."
        )

    @mcp.prompt(
        name="labs_longevity_review",
        title="Revisão de Exames, Biomarcadores e Idade Biológica",
        description="Cruza exames laboratoriais recentes, 67 biomarcadores derivados, PhenoAge/KDM e intervenções.",
    )
    def prompt_labs_review(target_date: str = "") -> str:
        date_clause = f"na coleta de {target_date}" if target_date.strip() else "na coleta mais recente"
        return (
            f"Realize uma revisão estruturada em pt-BR dos exames laboratoriais {date_clause}:\n"
            "1. Chame `get_labs` (latest_only=True e histórico relevante), `get_derived_biomarkers`, "
            "`get_biological_age` e `get_interventions`.\n"
            "2. Compare resultados contra faixas de referência e alvos ótimos de longevidade, preservando "
            "unidades originais (`raw_value`/`raw_unit`) e limitações de pareamento.\n"
            "3. Apresente PhenoAge, KDM Age e indicadores derivados de forma independente (sem nota única agregada).\n"
            "4. Sugira perguntas objetivas para discussão com o médico, sem prescrever tratamentos."
        )

    @mcp.prompt(
        name="body_composition_review",
        title="Revisão de Composição Corporal e Avaliações Físicas",
        description="Analisa evolução corporal, comparações entre avaliações físicas e fotos/trípticos sob demanda.",
    )
    def prompt_body_composition() -> str:
        return (
            "Analise a evolução de composição corporal em pt-BR usando o Longevidade Hub:\n"
            "1. Chame `get_body_composition_timeline` e `get_physical_assessments`.\n"
            "2. Se houver pelo menos duas avaliações físicas, chame `compare_physical_assessments` entre a mais recente e a anterior.\n"
            "3. Se o usuário pedir avaliação visual das fotos ou trípticos, use `get_assessment_photo`.\n"
            "4. Diferencie medições de avaliações físicas (padrão-ouro) das séries de wearables."
        )

    return mcp
