# ARCHITECTURE.md — Longevidade Hub (`v2.5.0`)

> Como o projeto está organizado, quais tecnologias usa de verdade e por onde passam os dados.

---

## 1. Visão Geral

```mermaid
flowchart LR
    UI["Frontend SPA<br/>React 19 + Vite 8 + TS + Tailwind 4"] -->|"REST /api/* (Cookies HttpOnly)"| API["Backend FastAPI (:8887)<br/>authorization_middleware + 28 routers"]
    API --> DOM["Core de Domínio<br/>src/longevidade/*"]
    DOM --> REPO["LongevityRepository<br/>(@contextmanager + SQLite WAL)"]
    REPO --> DB[("data/longevity.sqlite3<br/>user_version = 29 (41 tabelas)")]
    DOM --> KEY["Cofre do SO (keyring)<br/>+ .env / ambiente"]
    DOM --> INT["Integrações Internas<br/>Zepp | Google Health v4 | Hevy"]
    DOM --> LLM["Copiloto IA (BYOK)<br/>OpenRouter | OpenAI | Anthropic"]
    CRON["Agendador Windows<br/>Longevidade_DailySync (07h / 21h)"] -->|"file_sync_lock"| DOM
    MCP["Agentes IA Locais<br/>MCP stdio (longevidade.mcp)"] --> DOM
    UI -->|"dashboard/day · series · insights · weekly"| API
```

---

## 2. Tecnologias Reais

- **Frontend:** React 19, TypeScript (`strict: true`), Vite 8 (dev em `:8886` com proxy `/api` → `:8887`), Tailwind CSS 4, Recharts 3, Lucide Icons, Fontsource (`Plus Jakarta Sans Variable`, `JetBrains Mono Variable`).
- **Backend HTTP & MCP:** Python `>=3.11` (`.venv` local em `3.14.6`, CI em `3.11` e `3.14`), FastAPI (`0.165+`), Uvicorn (`--no-proxy-headers`), Pydantic v2, SDK oficial MCP Python v2 (`mcp>=2.0.0,<3`).
- **Domínio & Ciência de Dados:** `numpy`, `pandas`, `scipy`, `pypdfium2` + `Pillow` (+ Tesseract CLI opcional para OCR), `reportlab`, `cryptography`, `keyring`, `requests`.
- **Persistência:** SQLite local em modo WAL (`data/longevity.sqlite3`), sem ORM; SQL explícito e migrações versionadas via `PRAGMA user_version`.
- **Qualidade & Testes:** `pytest` + `TestClient` + `ruff` (backend), `eslint` + `tsc --noEmit` + `vitest` + `audit-design-system.mjs` + `playwright` (frontend), GitHub Actions ([ci.yml](file:///e:/hermes/longevidade/.github/workflows/ci.yml)).

---

## 3. Estrutura de Pastas

```text
longevidade/
├── AGENTS.md / CLAUDE.md / GEMINI.md / HERMES.md  # Governança e operação para agentes e mantenedores
├── run_app.bat / run_app.ps1                      # Inicializador local (venv, locks, build-freshness, uvicorn)
├── pyproject.toml                                 # Metadados do pacote Python e pytest
├── .env.example                                   # Modelo 12-Factor de variáveis (sem segredos reais)
├── backend/
│   ├── requirements.txt / requirements-lock.txt   # Dependências fixadas para instalação reprodutível
│   └── app/
│       ├── main.py                                # App FastAPI, lifespan, CORS, middleware e montagem de frontend/dist
│       ├── access.py                              # Auth do proprietário, middleware de autorização, rate limit, CLI de senha/PIN
│       ├── personal_access.py                     # CLI administrativa para contas de Personal Trainer
│       ├── config.py                              # Resolução de diretórios e get_db_path() (LONGEVIDADE_DB_PATH)
│       └── routers/                               # 28 routers REST por domínio (/api/*), incluindo dashboard.py
├── src/longevidade/
│   ├── version.py                                 # Fonte única de verdade da versão (__version__ = "2.5.0")
│   ├── env.py / backup.py / sync_lock.py          # Carregamento .env, backup atômico ZIP e lock entre processos
│   ├── db/                                        # schema.py, migrations.py (v1..v29), repository.py
│   ├── algorithms/                                # phenoage, phenoage_panel, kdm/calculators, daily_guidance, n_of_1, cgm_metrics, personal_baseline
│   ├── calculators/                               # kdm_age, energy_and_stress, circadian, cardio_ratios, physiological_targets
│   ├── metrics/                                   # derived_catalog (67 métricas), engine, dashboard_service, steps_analytics, scoring.py Hub 3.0, unit_conversion, catalog
│   ├── mcp/                                       # Servidor MCP local stdio (server.py, __main__.py, config.py, services/*)
│   ├── ingestion/                                 # zepp_importer, zepp_workout_decoder, zepp_strength_catalog, google_importer, google_health_client, hevy_client, lab_parser, lab_normalization, lab_preview_worker
│   ├── integrations/google_health/                # Cliente v4, OAuth state, registry de DataTypes, webhooks e assinatura ECDSA
│   ├── context/                                   # Timeline, eventos, backfill, baselines, change_detection, confounders, personal_associations, safe_reconcile
│   ├── assessments/                               # Armazenamento de fotos corporais, remoção EXIF, SHA-256 e comparação
│   ├── exercises/                                 # Catálogo de 1.300+ exercícios e matcher semântico
│   ├── analytics/                                 # Correlações longitudinais
│   ├── ai/                                        # context_builder, prompts, provider_factory, safety_policy, secrets_store
│   └── reports/                                   # doctor_briefing (MD), doctor_briefing_pdf, portable_export (ZIP), lab_reference, lab_selection
├── frontend/
│   ├── scripts/                                   # build-freshness.mjs e audit-design-system.mjs
│   ├── e2e/                                       # Testes funcionais e regressão visual Playwright (baselines win32/linux)
│   └── src/
│       ├── App.tsx / main.tsx / index.css         # Shell, roteamento por hash e 6 áreas primárias
│       ├── lib/                                   # api.ts (requestJson), dataSemantics.ts, formatters.ts
│       ├── context/                               # ThemeContext.tsx (dark/light)
│       └── components/                            # ui/ (primitives) + módulos de domínio (labs, workouts, sleep, steps, timeline, physicalAssessments, supplements, ai, profile, personalTrainer, dashboard)
├── integrations/                                  # Conectores internos autônomos (zepp/ e google/)
├── scripts/                                       # run_scheduled_sync.py, setup_scheduled_tasks.ps1, utilitários de reconciliação e migração
├── tests/                                         # Suíte Pytest isolada (conftest.py + fixtures sintéticas)
├── data/                                          # Runtime local ignorado pelo Git (longevity.sqlite3, physical_assessments/, backups/, sync.log)
└── docs/                                          # Os 7 docs canônicos + guias operacionais e registros históricos
```

---

## 4. Quem Pode Falar com Quem

1. **Frontend → Backend:** componentes não fazem SQL nem acessam arquivos locais; toda comunicação usa `requestJson` em [api.ts](file:///e:/hermes/longevidade/frontend/src/lib/api.ts) com envio de cookies na mesma origem.
2. **Routers → Domínio/Repositório:** `backend/app/routers/*` faz validação de payload (Pydantic), checagem de limites HTTP e delega regras clínicas e persistência a `src/longevidade/`.
3. **Domínio → Banco:** todo acesso ao SQLite passa por `LongevityRepository` (`_get_connection()` com `@contextmanager`) ou funções explícitas de migração/backfill em `src/longevidade/`.
4. **Isolamento 100% interno:** é proibido importar ou depender de caminhos fora da pasta raiz do repositório (Zepp e Google Health foram internalizados em `integrations/` e `src/longevidade/integrations/`).

---

## 5. Fluxos Principais (Ponta a Ponta)

### 5.1 Importação auditada de laudos laboratoriais (`preview → confirm`)
1. Usuário envia PDF/PNG/JPEG (`≤ 16 MB`) para `POST /api/labs/preview`.
2. O backend dispara o worker isolado [lab_preview_worker.py](file:///e:/hermes/longevidade/src/longevidade/ingestion/lab_preview_worker.py) (`pypdfium2` + Tesseract `por` opcional) com timeout de 60s e **sem gravar no banco**.
3. Usuário revisa e corrige valores na UI; `POST /api/labs/validate-preview` checa datas, unidades incompatíveis via `unit_conversion` e possíveis duplicatas.
4. `POST /api/labs/confirm` (`confirmed: true`) cria e verifica backup atômico via `src.longevidade.backup`, normaliza `value`/`unit` preservando `raw_value`/`raw_unit`, grava em transação única e recalcula PhenoAge quando elegível.

### 5.2 Sincronização concorrente (`HTTP` / `Agendada` / `Webhook`)
1. `scripts/run_scheduled_sync.py` (07:00 e 21:00), `POST /api/metrics/sync/*` ou `POST /api/google-health/webhook` adquirem `file_sync_lock` (`src/longevidade/sync_lock.py`).
2. Zepp, Google Health API v4 e Hevy são executados em sequência no endpoint combinado. O estado em memória expõe `current_source` e `source_statuses` por `GET /api/sync/status`; a requisição principal continua síncrona e não informa percentual nem progresso por registro.

Na sincronização exclusiva, combinada ou agendada do Hevy, o repositório grava treinos, exercícios, séries e novos vínculos na mesma transação. A cada lote consultado, inclusive vazio, revisa os títulos distintos do histórico do Hevy sem vínculo. O pareamento exige um nome completo e único no catálogo, uma equivalência explícita ou uma tradução com os mesmos termos. Títulos ambíguos permanecem disponíveis para associação manual. Os vínculos existentes têm precedência.

A [regra de origem](../src/longevidade/db/workout_policy.py) seleciona força do Hevy e corrida, caminhada e cardio do relógio via Zepp. A modalidade explícita de cardio prevalece quando o Zepp registra HIIT na categoria de força. As demais modalidades seguem a classificação original. O filtro antecede a paginação e a agregação em Treinos, Neofuturista, resumos, linha do tempo e análises. A ingestão, a reconciliação e o detalhe por ID preservam os registros originais.
3. Zepp é processado via snapshots com manifesto SHA-256 (`--fetch-only`); Google Health API v4 utiliza estado incremental em `google_health_sync_state` e `health_data_points`.
4. `LongevityRepository.project_daily_import` insere evidências e seleciona as novas observações de Google Health e Zepp na mesma transação que atualiza valor e proveniência. A [política de seleção](evolucao-fase-4.md) ordena observações sem depender da ordem de ingestão. O registro manual mantém o contrato de atualização parcial. Falhas de inicialização/importação da API não são mascaradas como sucesso do importador legado por arquivo.

As revisões Google usam versões de conteúdo em `health_data_points` e um registro interno da versão ativa. Ao substituir ou excluir uma versão, a projeção diária remove sua contribuição rastreável e procura uma alternativa válida entre as observações arquivadas. A exclusão também remove as versões e projeções vinculadas ao registro, mantendo uma marca de exclusão para impedir replay. O processamento de notificações pendentes usa o lock compartilhado. Não há alteração do esquema SQLite.

O sono importado é projetado como uma sessão única, com duração, estágios e horários vinculados à mesma observação. A coleta Google aplica fallback por data e associa amostras noturnas à janela da sessão quando disponível. A importação Zepp seleciona uma única série RMSSD por dispositivo antes de calcular a média.

### 5.3 Dashboard Hub 3.0 (rollout opcional)

1. `frontend/src/components/dashboard/ReadinessPanel.tsx`, `HealthPillars.tsx` e `HubFollowup.tsx` chamam os endpoints `/api/dashboard/*` por `requestJson`; o modelo clássico continua selecionável e padrão. `/api/daily-guidance` também usa `build_daily_readiness`, mantendo a orientação do modelo clássico no mesmo score, baseline e critérios de proveniência.
2. `backend/app/routers/dashboard.py` resolve a data pelo fuso salvo no perfil, carrega projeções diárias e check-ins por intervalo e proveniência em lote via `LongevityRepository`. Para `/day`, conserva 90 dias de métricas civis e limita a leitura granular noturna ao período necessário para as comparações de prontidão. O resumo semanal compara apenas métodos compatíveis, inclui sono com qualidade elegível, atribui registros à origem e oferece Markdown para download manual; o histórico anterior cobre a janela de baseline da semana comparada. Séries não leem o arquivo operacional de banco diretamente no componente.
3. `backend/app/readiness_data.py` é a leitura compartilhada pela dashboard, orientação, séries noturnas e prontidão semanal. Ela limita RMSSD e frequência cardíaca às janelas reais dos episódios de sono; `LongevityRepository.get_zepp_series()` executa buscas temporais indexadas por `idx_zepp_series_window`, garantido pela migração v29. O módulo `src/longevidade/metrics/nightly_observations.py` agrupa episódios de sono e amostras das tabelas existentes. `nightly_scoring.py` aplica `health-scoring@2.1.1`, incluindo curva experimental para sono muito curto e débito decrescente das duas noites anteriores. `scoring.py` mantém os indicadores civis e as regras anteriores para reprodução. Insights mantêm regras determinísticas versionadas no router.
4. Valores sem qualidade verificável permanecem visíveis sem nota. Referências incompatíveis impedem a comparação de prontidão. Respostas são `no-store` e não gravam pontuações, cache, insights ou histórico derivados.
5. Exames, pressão, SpO₂, VO₂ e composição corporal são organizados nos pilares sem escore agregado. O painel de longevidade reaproveita os componentes existentes de PhenoAge/KDM e os apresenta de forma independente.
6. O Doctor Briefing usa a data civil do fuso salvo no perfil. Timestamps sem offset das trilhas de auditoria SQLite são interpretados como UTC e convertidos para esse fuso antes de selecionar eventos no período.

O calendário mantém o período visível no componente e envia a data aos indicadores somente quando o usuário seleciona um dia. A revisão semanal usa as mesmas janelas e critérios da API. O atalho de evidência muda a data dos indicadores e leva o foco ao controle correspondente. A busca de exames do Doctor Briefing aplica os filtros a registros clinicamente elegíveis no SQLite. O cálculo do documento, a cobertura e as referências selecionadas alimentam os dois formatos de exportação.

Em Hoje, o seletor de data, o calendário de saúde e o registro manual compartilham a data civil do perfil. O formulário parte do dia consultado. Após a gravação, o painel relê a data registrada. Os dois modelos de painel usam a mesma regra de apresentação dos componentes de pressão, com o vínculo definido pela API e a origem lida por métrica. O último horário de sincronização vem do status retornado pelo servidor e é exibido no fuso do perfil.

O [estado de sincronização](../src/longevidade/sync_status.py) classifica os resultados no HTTP, no agendador e na coleta do webhook. O pipeline conserva o estado inicial e final por fonte e a ordem das tentativas. O lock compartilhado distingue um trabalho ativo de uma execução sem encerramento registrado. Perfil → Integrações consulta o estado por fonte e apresenta o horário de tentativa, de sucesso e a data do dado mais recente separadamente.
7. Favoritos de indicadores elegíveis ficam nas preferências do navegador; cards favoritados aparecem primeiro. A análise de intervenções mantém a resposta legada e acrescenta resumo descritivo por fase, sem inferir causalidade.

### 5.4 Revisão de envios para IA

O diálogo compartilhado pede a prévia local para chat, insights, suplementos e síntese contextual. O servidor usa o mesmo construtor no momento da prévia e do envio. Antes de acessar o provedor, confere o `review_hash` temporário contra a ação, o destino, o modo de privacidade, a janela e as mensagens exatas. A chave de assinatura existe no processo, sem tabela de revisões. A síntese determinística permanece disponível localmente.

O resultado é entregue na resposta imediata. No modo mínimo, os registros de histórico e relatórios armazenam metadados e textos fixos. Erros do provedor saem por mensagens genéricas. [API](API.md#37-timeline-context-insights-copiloto-ia-e-relatórios) · [Segurança](SECURITY.md#4-validação-dados-de-saúde-e-ia)

### 5.5 Comparação de períodos em experimentos pessoais

`context/experiments.py` lê valores diários e qualidade por métrica no mesmo snapshot SQLite para cada experimento. A API e o resumo para consulta (Markdown e PDF) compartilham essa leitura e o cálculo de `algorithms/n_of_1.py`. A camada descritiva produz séries e cobertura. A estimativa Welch/d de Cohen segue os critérios de disponibilidade documentados. O endpoint de fatores de influência descreve diferenças nos registros contextuais dos dias decorridos, sem ajustar a estimativa. [Método e limites](importacao-laudos-e-exportacao.md#histórico-e-experimentos)

---

### 5.6 Neofuturista

O seletor de modelos de Hoje abre `#neofuturista` em módulo independente. A rota preserva o último modelo de Hoje para o retorno pelo botão Hub. O painel consulta o intervalo anual em `/api/workouts/athlete` e filtra em memória os períodos menores. O calendário consulta apenas as datas visíveis. A consulta usa duas leituras SQLite em uma transação com `query_only`, sem alterar o catálogo. Three.js é carregado sob demanda para o mapa muscular e a esfera. A esfera usa Canvas 2D quando falta WebGL 2. [Regras dos gráficos e procedência](neofuturista.md)

## 6. Ambientes, Versionamento e Decisões

Hoje libera a leitura do dia após obter métricas e perfil. A área aberta e os widgets do painel determinam os carregamentos de exames, glicemia, idade biológica e experimentos. Uma resposta tardia de outra data ou área é descartada. A exportação portátil usa uma transação de leitura SQLite para contagens e conteúdo, finaliza o ZIP temporário e entrega o arquivo em blocos.

- **Ambientes separados:**
  - *Local operacional:* usa `data/longevity.sqlite3` e cofre real do Windows (`keyring`), executando via `run_app.bat` (`:8887` integrado ou `:8886` + `:8887` em `--dev`).
  - *Testes (`pytest`):* [conftest.py](file:///e:/hermes/longevidade/tests/conftest.py) isola `LONGEVIDADE_DB_PATH` em diretório temporário, `HERMES_HOME` e `keyring` em memória; o banco real nunca é tocado.
  - *CI (GitHub Actions):* job `frontend` em container Linux Playwright (`build`, `test:run`, `audit:design-system`, viewport matrix e regressão visual) e job `backend` em Python 3.11 (`pytest -v`).
- **Versionamento único:** `src/longevidade/version.py` (`2.5.0`) alimenta `backend/app/main.py` (`/api/health` e `/api/version`) e deve permanecer sincronizado com `pyproject.toml`, `frontend/package.json` e a interface (`OwnerAccess.tsx`, `App.tsx`).

| Data | Decisão arquitetural | Motivo |
|---|---|---|
| 2026-08/10 | SQLite local em modo WAL sem ORM + migrações `PRAGMA user_version` | Soberania local dos dados de saúde e zero dependência de servidor externo de banco |
| 2026-10/11 | Internalização de Zepp e Google Health API v4 no próprio repositório | Eliminar acoplamento frágil com pastas irmãs (`../zepp`, `../google health`) |
| 2026-11 | Navegação em 6 áreas canônicas com hash routing e frontend estático servido pelo FastAPI | Execução em 1 clique via `run_app.bat` na porta `8887` |
| 2026-11 | `file_sync_lock` + backup atômico antes de lotes e reconciliações | Evitar corrupção e corrida entre servidor web, webhook e tarefa agendada |
| 2026-11 | Hub 3.0 como modelo opcional, com pontuação determinística calculada sob demanda e sem migração de banco | Validar cobertura, proveniência e compreensão antes de promover o layout ou persistir resultados derivados |
| 2026-11-28 | Migração SQLite aditiva v28 para disposição e qualidade de sono percebida no check-in | Separar percepção matinal de energia e contexto subjetivo do sono, preservar clientes legados e deixar ausentes como `NULL` |
| 2026-11-29 | Migração v29 garante índice composto de séries Zepp; leituras de prontidão consultam somente janelas noturnas necessárias | Reduzir leituras históricas sem alterar a resposta da dashboard; custo medido do índice no banco copiado: ~170,2 MiB |

---

## 7. Limites Conhecidos

- **Limites conhecidos:** `run_app.bat` compara o fingerprint do build (`frontend/dist/.source-fingerprint`), mas chamadas diretas ao `uvicorn` não recompilam o frontend: após editar `frontend/src/`, execute `cd frontend && npm run build`.
- Sessões autenticadas persistem em `auth_sessions` no SQLite e sobrevivem a reinícios do servidor; sessões abertas via PIN de 4 dígitos (`is_local_pin = 1`) são aceitas em acesso local e remoto (ver risco assumido em [SECURITY.md](SECURITY.md)).
- Consulte [operacao-backup-e-fontes.md](file:///e:/hermes/longevidade/docs/operacao-backup-e-fontes.md) e [integracao-zepp-implementacao.md](file:///e:/hermes/longevidade/docs/integracao-zepp-implementacao.md) para detalhes operacionais de proveniência e coleta.
