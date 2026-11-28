# ARCHITECTURE.md — Longevidade Hub (`v2.5.0`)

> Como o projeto está organizado, quais tecnologias usa de verdade e por onde passam os dados.

---

## 1. Visão Geral

```mermaid
flowchart LR
    UI["Frontend SPA<br/>React 19 + Vite 8 + TS + Tailwind 4"] -->|"REST /api/* (Cookies HttpOnly)"| API["Backend FastAPI (:8887)<br/>authorization_middleware + 27 routers"]
    API --> DOM["Core de Domínio<br/>src/longevidade/*"]
    DOM --> REPO["LongevityRepository<br/>(@contextmanager + SQLite WAL)"]
    REPO --> DB[("data/longevity.sqlite3<br/>user_version = 27 (41 tabelas)")]
    DOM --> KEY["Cofre do SO (keyring)<br/>+ .env / ambiente"]
    DOM --> INT["Integrações Internas<br/>Zepp | Google Health v4 | Hevy"]
    DOM --> LLM["Copiloto IA (BYOK)<br/>OpenRouter | OpenAI | Anthropic"]
    CRON["Agendador Windows<br/>Longevidade_DailySync (07h / 21h)"] -->|"file_sync_lock"| DOM
```

---

## 2. Tecnologias Reais

- **Frontend:** React 19, TypeScript (`strict: true`), Vite 8 (dev em `:8886` com proxy `/api` → `:8887`), Tailwind CSS 4, Recharts 3, Lucide Icons, Fontsource (`Plus Jakarta Sans Variable`, `JetBrains Mono Variable`).
- **Backend HTTP:** Python `>=3.10` (`.venv` local em `3.14.6`, CI em `3.11`), FastAPI (`0.165+`), Uvicorn (`--no-proxy-headers`), Pydantic v2.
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
│       └── routers/                               # 27 routers REST por domínio (/api/*)
├── src/longevidade/
│   ├── version.py                                 # Fonte única de verdade da versão (__version__ = "2.5.0")
│   ├── env.py / backup.py / sync_lock.py          # Carregamento .env, backup atômico ZIP e lock entre processos
│   ├── db/                                        # schema.py, migrations.py (v1..v27), repository.py
│   ├── algorithms/                                # phenoage, phenoage_panel, kdm/calculators, daily_guidance, n_of_1, cgm_metrics, personal_baseline
│   ├── calculators/                               # kdm_age, energy_and_stress, circadian, cardio_ratios, physiological_targets
│   ├── metrics/                                   # derived_catalog (67 métricas), engine, unit_conversion, catalog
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
2. Zepp é processado via snapshots com manifesto SHA-256 (`--fetch-only`); Google Health API v4 utiliza estado incremental em `google_health_sync_state` e `health_data_points`.
3. Gravações em `daily_metrics` preservam valores existentes quando novos campos vêm nulos e invalidam a proveniência prévia dos campos sobrescritos em `daily_metric_quality` na mesma transação.

---

## 6. Ambientes, Versionamento e Decisões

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

---

## 7. Limites Conhecidos

- **Limites conhecidos:** `run_app.bat` compara o fingerprint do build (`frontend/dist/.source-fingerprint`), mas chamadas diretas ao `uvicorn` não recompilam o frontend: após editar `frontend/src/`, execute `cd frontend && npm run build`.
- Sessões autenticadas persistem em `auth_sessions` no SQLite e sobrevivem a reinícios do servidor; sessões abertas via PIN de 4 dígitos continuam restritas a HTTP loopback direto.
- Consulte [operacao-backup-e-fontes.md](file:///e:/hermes/longevidade/docs/operacao-backup-e-fontes.md) e [integracao-zepp-implementacao.md](file:///e:/hermes/longevidade/docs/integracao-zepp-implementacao.md) para detalhes operacionais de proveniência e coleta.
