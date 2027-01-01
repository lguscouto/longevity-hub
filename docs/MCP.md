# MCP.md — Servidor MCP Local (`stdio`) do Longevidade Hub (`v2.9.0`)

> Guia oficial de operação, superfície de tools/resources/prompts, segurança e configuração para conectar agentes de IA locais ao **Longevidade Hub** via **Model Context Protocol (MCP)**.

---

## 1. Visão Geral

O servidor MCP (`longevidade-hub`) roda localmente sobre **`stdio`** usando o **SDK oficial Python `mcp` v2 (`MCPServer`)** e acessa diretamente o banco SQLite (`data/longevity.sqlite3`) e os serviços determinísticos de `src/longevidade/` — **sem depender do servidor web FastAPI (`:8887`) estar em execução** e **sem expor nenhuma porta de rede**.

- **Entrada CLI:** `.venv\Scripts\python.exe -m longevidade.mcp` (ou `.venv\Scripts\longevidade-mcp.exe`).
- **Concorrência segura:** utiliza o modo SQLite `WAL` com `busy_timeout = 30000` e conexões fechadas imediatamente, operando em paralelo ao servidor web e à tarefa agendada `Longevidade_DailySync`.
- **Higiene `stdio`:** todos os logs saem exclusivamente em `stderr`; `stdout` é reservado ao protocolo JSON-RPC 2.0.
- **Liga/desliga em tempo real pela interface (`#integrations`):** em **Perfil → Integrações** (`http://127.0.0.1:8887/#integrations`), o proprietário pode **ligar/desligar o servidor MCP** e alternar o **modo somente leitura** a qualquer momento (`GET /api/mcp/status`, `PUT /api/mcp/settings`). O estado é gravado atomicamente em `data/mcp_settings.json` (ignorado pelo Git, sem alterar o esquema SQLite) e avaliado dinamicamente a cada chamada — desligar o MCP bloqueia imediatamente até sessões `stdio` já abertas (`ToolError` / `is_error=True`), sem precisar reiniciar o agente ou o servidor web.
- **Modo somente leitura opcional:** ative pela interface (`#integrations`) ou passe `--read-only` (ou `LONGEVIDADE_MCP_READ_ONLY=1`) para bloquear/omitir todas as tools de escrita.

---

## 2. Fronteira de Segurança

Mesmo em acesso clínico completo (incluindo perfil, ficha médica, notas e fotos corporais via `ImageContent`), o servidor MCP **nunca expõe**:

- Sessões web (`auth_sessions`) ou hashes de senha (`personal_trainer_accounts`).
- Chaves de API de IA (`ai_settings.*_api_key`), entradas do `keyring` do SO ou variáveis de `.env`.
- Tokens OAuth do Google Health, tokens Zepp ou chaves Hevy.
- Coordenadas GPS brutas de treinos (`workouts.raw_json` e `route` de `workout_detail` são removidos; apenas contagens e métricas fisiológicas permanecem).
- Operações destrutivas (exclusão de exames, avaliações, suplementos, alterações de credenciais ou ingestão em lote sem revisão/backup).

Todas as 38 tools de leitura têm `readOnlyHint=True` e **não executam nenhuma escrita ou migração no SQLite**.

---

## 3. Como Configurar nos Agentes de IA

Use o gerador embutido para obter o bloco já preenchido com o caminho exato da `.venv` local:

```powershell
# Antigravity / Claude Desktop / Claude Code / Hermes (JSON)
.venv\Scripts\python.exe -m longevidade.mcp --print-config antigravity

# Codex (TOML)
.venv\Scripts\python.exe -m longevidade.mcp --print-config codex

# Opcional: modo estritamente somente leitura
.venv\Scripts\python.exe -m longevidade.mcp --print-config antigravity --read-only
```

### Exemplo JSON (`mcpServers` — Antigravity, Claude Desktop, Claude Code, Hermes)

```json
{
  "mcpServers": {
    "longevidade-hub": {
      "command": "E:\\hermes\\longevidade\\.venv\\Scripts\\python.exe",
      "args": ["-m", "longevidade.mcp"],
      "cwd": "E:\\hermes\\longevidade",
      "env": {
        "PYTHONPATH": "E:\\hermes\\longevidade;E:\\hermes\\longevidade\\src"
      }
    }
  }
}
```

### Exemplo TOML (Codex)

```toml
[mcp_servers.longevidade-hub]
command = "E:\\hermes\\longevidade\\.venv\\Scripts\\python.exe"
args = ["-m", "longevidade.mcp"]
cwd = "E:\\hermes\\longevidade"

[mcp_servers.longevidade-hub.env]
PYTHONPATH = "E:\\hermes\\longevidade;E:\\hermes\\longevidade\\src"
```

---

## 4. Catálogo de Tools, Resources e Prompts

### 4.1 Tools de Leitura (38 Tools — `readOnlyHint=True`)

| Grupo | Tools |
|---|---|
| **Panorama, Perfil & Diagnóstico (4)** | `get_hub_status`, `get_clinical_overview`, `get_profile`, `get_sync_diagnostics` |
| **Prontidão Hub 3.0 & Energia (5)** | `get_dashboard_day`, `get_dashboard_series`, `get_dashboard_insights`, `get_dashboard_weekly`, `get_energy_circadian` |
| **Métricas Diárias, Qualidade, Passos & Zepp (6)** | `get_daily_metrics`, `get_daily_quality`, `get_steps_analytics`, `get_zepp_daily`, `get_zepp_series`, `get_zepp_nutrition` |
| **Exames, 67 Biomarcadores & Idade Biológica (3)** | `get_labs`, `get_derived_biomarkers`, `get_biological_age` |
| **Treinos & Catálogo de Exercícios (4)** | `get_workouts`, `get_workout_details`, `get_athlete_sessions`, `search_exercise_catalog` |
| **Avaliações Físicas, Composição & Fotos (4)** | `get_physical_assessments`, `get_body_composition_timeline`, `compare_physical_assessments`, `get_assessment_photo` *(retorna `ImageContent` visual para foto única ou tríptico)* |
| **Rotina, Intervenções, N-of-1 & CGM (6)** | `get_supplements_routine`, `get_daily_checkins`, `get_compliance_history`, `get_interventions`, `get_n_of_1_experiments`, `get_cgm_data` |
| **Timeline, Contexto, Relatórios & IA (6)** | `get_timeline`, `get_clinical_history`, `get_context_insights`, `get_correlations`, `get_doctor_briefing`, `get_ai_history_and_reports` |

### 4.2 Tools de Escrita Operacional (4 Tools — omitidas com `--read-only`)

| Tool | Validações e Regras Aplicadas |
|---|---|
| `upsert_daily_checkin` | Escalas 1–5 validadas, bloqueio de data futura no fuso do perfil e preservação integral de campos omitidos (`_provided_fields`). |
| `toggle_supplement_log` | Alterna tomada diária na data (padrão hoje local) e recusa itens pausados (`RoutinePauseConflict`). |
| `create_timeline_event` | Validação completa `HealthEventCreate`, severidade 1–5 para `checkin_event` e checagem de existência de `intervention_id`. |
| `save_daily_compliance` | Registra os 4 pilares diários (`sleep_schedule_ok`, `supplements_ok`, `exercise_ok`, `fasting_window_ok`) e notas. |

### 4.3 Resources (5)

- `longevidade://status` (`application/json`)
- `longevidade://profile` (`application/json`)
- `longevidade://overview` (`text/plain`)
- `longevidade://labs/targets` (`application/json`)
- `longevidade://biomarkers/catalog` (`application/json`)

### 4.4 Prompts Guiados (4)

- `morning_readiness_briefing`
- `weekly_health_review`
- `labs_longevity_review`
- `body_composition_review`
