# Changelog - Longevidade Hub

Todas as alterações notáveis deste projeto serão documentadas neste arquivo.

## [2.9.0] - 2026-12-19

- Google Health preserva revisões de registros, reconcilia exclusões rastreáveis e mantém pendências quando a identidade não pode ser confirmada.
- A projeção de sono seleciona observações por sessão e origem. A associação de VFC e respiração respeita a janela de sono quando disponível.
- A prontidão `health-scoring@2.1.1` conta cada data uma vez na referência e limita a confiança de resumos Zepp sem cobertura verificável.
- A reconciliação de VFC Zepp preserva os metadados anteriores para reversão.

- IA com prévia, confirmação do conteúdo e controles de privacidade. Registro manual no dia civil do perfil, com pressão em par e preservação das demais medições.
- Sincronização com estado persistido por fonte e restauração verificada. Novas medições preservam a origem por campo. O histórico foi avaliado em simulação.
- Experimentos N-of-1 mostram cobertura, lacunas e limites da comparação. A revisão semanal permite conferir cada destaque no dia de origem. O resumo para consulta respeita a seleção de exames.
- CI Windows com instalação pelos locks, exportação ZIP com menor uso de memória e verificação dos contadores de biomarcadores. Corrigida a localização do pacote Python pelo leitor de PDF no servidor de testes isolado.

O Hub 3.0 permanece opcional. [Evidências, implantação e reversão do ciclo anterior](docs/evolucao-fase-8.md).

## [2.5.0] - 2026-11-28

### Adicionado
- **Sessões persistentes e Gestão do Portal do Personal (`Migration 27` / `auth_sessions`)**:
  - Sessões do proprietário (`longevidade_owner`) e do Personal Trainer (`longevidade_trainer` / bearer token) persistidas em SQLite via hash `SHA-256` (`token_hash`), sobrevivendo a reinícios do servidor e com revogação imediata em logout, desativação, exclusão e troca/redefinição de senha.
  - Portal isolado do Personal Trainer (`#personal`, `PersonalTrainerView.tsx`) com leitura restrita a exames laboratoriais, avaliações físicas, fotos e downloads ZIP.
  - Endpoints administrativos em `/api/personal/accounts` (`GET`, `POST`, `PATCH`, `DELETE`, `POST /reset-password`), sub-aba **Perfil → Acessos** (`ProfileAccessSection.tsx`) e CLI local (`backend/app/personal_access.py`).
- **Motor Determinístico de Biomarcadores Derivados e Catálogo (`Migration 19`)**:
  - Avaliação determinística em `src/longevidade/metrics/engine.py` cobrindo 7 categorias clínicas e catálogo unificado de 67 métricas em `src/longevidade/metrics/derived_catalog.py` (Levine PhenoAge 2018 Gompertz, Light/GOLD BioAge, HOMA-IR, QUICKI, McAuley, TyG/METS-IR/SPISE, NLR/PLR/MLR/SII/SIRI/PIV/CAR/CALLY/HALP/CONUT/PNI, FLI/HSI/FIB-4/APRI, AIP/Non-HDL/Castelli/CKD-EPI 2021 eGFR, BMI/WHtR/BRI/WWI/RFM/VAI/LAP/CMI).
  - Bloqueio explícito contra imputação silenciosa (`missing_inputs`, `blocked_reference`) e normalização/conversão determinística de unidades (`unit_conversion.py`) com suporte a valores censurados e preservação de `raw_value`/`raw_unit`.
  - API REST (`backend/app/routers/biomarkers.py`) e painel dedicado (`DerivedBiomarkersPanel.tsx`, separado da listagem de exames em `BiomarkersView`).
- **Integração Google Health API v4 e Proveniência**:
  - Cliente, registry de DataTypes, filtros AIP-160, janelamento automático de `dailyRollUp` em até 90 dias, parsers de `DataPoint`, deduplicação diária e estado incremental em `src/longevidade/integrations/google_health/`.
  - Tratamento explícito de consentimento parcial, zero consent (`MISSING_PERMISSIONS`), vínculo de conta (`ACCOUNT_NOT_LINKED`), `redirect_uri` dinâmico, webhooks em lote (1–99 notificações) com assinatura ECDSA P-256 e verificação IAM de subscribers.
  - Exibição de proveniência real por métrica nos cards (`daily_metric_quality` / `SourceTag`) e tratamento de sono sem relógio como não registrado (`isValidSleepRecord`).
- **Integração Zepp / Amazfit Avançada (`Migrations 21–24`, `26`)**:
  - Séries granulares (`health_data_points`), eventos estruturados (`zepp_events`), estado incremental por fluxo (`zepp_sync_state`) e log de reconciliação (`zepp_reconciliation_log`).
  - Aba dedicada de passos diários e horários (`DailyStepsView.tsx`, `/api/steps/analytics`), sono avançado (latência, eficiência, tempo na cama, cochilos, `ZeppRecoveryPanel.tsx`), VO₂ Max separado por modalidade (`run`/`walking`) e decodificador avançado de treinos (`zepp_workout_decoder.py`, zonas de FC, séries de musculação em `WorkoutSessionCard.tsx`).
  - Utilitários offline com lock compartilhado e backup prévio (`scripts/reprocess_zepp_snapshots.py`, `scripts/reconcile_zepp_history.py`).
- **Laudos Laboratoriais, Avaliações Físicas, Suplementos, Dashboards e Relatórios**:
  - Fluxo auditado de importação de laudos PDF/imagem (`preview → validate-preview → confirm`) com `pypdfium2` + OCR Tesseract opcional (`lab_preview_worker.py`), comparação entre coletas (`LabCompareModal`) e linha do tempo clínica (`ClinicalHistory`).
  - Avaliações físicas com comparador lado a lado/slider e aba de Relatório Científico (`AssessmentScientificReport.tsx`), além de melhorias em insights contextuais (`PersonalAssociationsCard.tsx`).
  - Catálogo curado e customizável de suplementos, hormônios e peptídeos (`Migration 25`, `CompoundCombobox.tsx`, `catalogData.ts`) e dashboards personalizáveis (`DashboardEditor` / `CustomDashboard`).
  - **Doctor Briefing 2.0** (Markdown e PDF em memória com seleção de exames, eventos e perguntas) e exportação portátil ZIP (`measurements-export`).
- **Operação, Segurança e Qualidade Contínua**:
  - Suporte 12-Factor a `.env` na raiz (`src/longevidade/env.py` + `.env.example`), lock compartilhado entre processos (`src/longevidade/sync_lock.py`) e backup/restauração atômica verificada (`src/longevidade/backup.py`).
  - Pipeline de qualidade contínua com `ruff`, `eslint`, `tsc --noEmit`, `audit-design-system` e Playwright (matriz de viewports e regressão visual `win32`/`linux`) em `.github/workflows/ci.yml`.
  - Documentação canônica consolidada em `docs/` (`PRD.md`, `DESIGN_SYSTEM.md`, `ARCHITECTURE.md`, `DATABASE.md`, `API.md`, `SECURITY.md`, `CODE_STYLE.md`).

### Modificado
- **Redesign UI/UX e Design System**: navegação móvel compacta com barra inferior, fontes variáveis locais (`Plus Jakarta Sans` e `JetBrains Mono`), `tabular-nums`, unificação de superfícies `dark`/`light`, semântica clínica padronizada, datas pt-BR e migração dos primitivos e Portal do Personal para tokens canônicos.
- **Hardening de acesso e criptografia**:
  - Usuário do proprietário parametrizado por `LONGEVIDADE_OWNER_USERNAME` (padrão `owner`), remoção do seed automático `willian:1234` e eliminação de domínio/IP pessoais hardcoded.
  - Hashing de senhas do Personal elevado de `100_000` para `600_000` iterações `PBKDF2-HMAC-SHA256` com upgrade transparente no login de contas legadas.
  - Geração do link compartilhável `#personal` via `LONGEVIDADE_PUBLIC_URL` sem downgrade `https: -> http:`, mantendo PIN local de 4 dígitos estritamente limitado a HTTP direto em loopback (`127.0.0.1` / `localhost`).
- **Equação PhenoAge e escala Zepp Training Effect**:
  - Substituição da aproximação linear anterior do PhenoAge pela equação Gompertz oficial (Levine et al., 2018) com rejeição de domínio inválido (`<= 0`).
  - Correção da escala `10x` de `te` (Training Effect aeróbico) e inclusão de `anaerobic_te` na ingestão Zepp.
- **Versão unificada atualizada para `2.5.0`** em `src/longevidade/version.py`, `pyproject.toml`, `frontend/package.json`, `frontend/package-lock.json`, interface (`App.tsx`, `OwnerAccess.tsx`) e documentação canônica.

### Removido
- Removido o componente morto `PersonalTrainerUnlockModal.tsx` (PIN padrão client-side em `localStorage`).
- Removidos documentos legados substituídos pela documentação canônica (`docs/api-reference.md`, `docs/architecture.md`, `docs/data-model-and-security.md`, `AGENTS.ms`).
