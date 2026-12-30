# DATABASE.md — Longevidade Hub (`v2.5.0`)

> Estrutura real do banco SQLite, garantias de integridade, migrações e rotina de backups.

---

## 1. Motor e Configuração

- **Motor:** SQLite local em `data/longevity.sqlite3` (sobrescrita via `LONGEVIDADE_DB_PATH` em testes/ambientes isolados).
- **Versionamento:** `PRAGMA user_version = 29` gerenciado por `apply_migrations()` em [migrations.py](file:///e:/hermes/longevidade/src/longevidade/db/migrations.py) e inicializado por `initialize_db()` em [schema.py](file:///e:/hermes/longevidade/src/longevidade/db/schema.py).
- **Trava de versão futura:** se o arquivo SQLite possuir `user_version > max(MIGRATIONS)`, `apply_migrations()` lança `RuntimeError` e recusa abrir sem fazer downgrade.
- **PRAGMAs aplicados em conexão:**
  - `schema.py` (`_run_full_initialization`): `foreign_keys = ON`, `busy_timeout = 30000`, `journal_mode = WAL`, `synchronous = NORMAL`.
  - `LongevityRepository._get_connection()` ([repository.py](file:///e:/hermes/longevidade/src/longevidade/db/repository.py#L79-L89)): `foreign_keys = ON`, `busy_timeout = 30000`, fechamento garantido via `@contextmanager`.

---

## 2. Catálogo Completo das 41 Tabelas (`user_version = 29`)

### 2.1 Perfil e Controle de Acesso
| Tabela | Chave | Conteúdo e relações principais |
|---|---|---|
| `user_profile` | `id` (PK `1`) | 33 colunas: identificação, nascimento, altura, peso/meta, `timezone` (`America/Sao_Paulo`), dados clínicos (`blood_type`, alergias, histórico), metas de estilo de vida, `onboarding_completed` e flags booleanas clínicas para escores (`diabetes`, `hypertension`, `current_smoker`, `antihypertensive_treatment`, `lipid_lowering_treatment`, `prior_cvd`). |
| `personal_trainer_accounts` | `username` (PK) | Contas do Portal do Personal (`password_hash` PBKDF2 600k, `name`, `role`, `is_active`, `must_change_password`, `created_at`, `last_login`). |
| `auth_sessions` | `token_hash` (PK) | Sessões persistentes do proprietário e do personal (`role`, `username`, `is_local_pin`, `requires_password_change`, `created_at`, `expires_at`, `revoked_at`). Índices `idx_auth_sessions_lookup` e `idx_auth_sessions_expires`. |

### 2.2 Métricas Diárias, Wearables e Sincronização
| Tabela | Chave | Conteúdo e relações principais |
|---|---|---|
| `daily_metrics` | `date_ref` (PK) | 65 colunas: passos, calorias, sono total/estágios/eficiência/latência/sonecas, RHR, HR média, HRV (`hrv_method`, `hrv_source`), prontidão/BioCharge, peso/IMC/cintura/gordura, PA, força de preensão, SpO₂/ODI/OSA, temperatura (`skin_temp_c`, `skin_temp_delta_c`), VO₂ máx, PAI, carga de treino, estresse e `source`. |
| `daily_metric_quality` | `date_ref, metric_key` (PK) | Proveniência por métrica do dia: `source`, `observed_at`, `sample_count`, `coverage_pct`, `quality_status`, `warnings_json`, `method`, `device_id`, `original_reference`, `parser_version`. |
| `health_data_points` | `id` (PK) | Séries granulares numéricas (`provider`, `data_type`, `source`, `start_time`, `end_time`, `recorded_at`, `value`, `unit`, `raw_json`). O provedor interno `daily_projection` identifica observações candidatas à projeção diária e mantém o valor e as referências aos pontos ou ao snapshot de origem. Índices em `(provider, data_type)`, `start_time`, `recorded_at` e `idx_zepp_series_window`. |
| `zepp_events` | `id` (PK) | Episódios estruturados Zepp (sono, refeições, eventos de oxigênio, lactato, Charge) com `normalized_json`, `raw_hash` e `parser_version`. |
| `zepp_sync_state` | `stream` (PK) | Estado incremental por fluxo Zepp (`window_start`, `window_end`, `cursor`, `status`, contadores `received`/`accepted`/`rejected`/`duplicate`, `error_code`, `last_success_at`). |
| `zepp_reconciliation_log` | `id` (PK) | Auditoria antes/depois e reversão condicional (`reverted_at`) de reconciliações históricas de HRV. |
| `google_health_sync_state` | `data_type` (PK) | Cursor/estado incremental, contadores e política de retry (`last_successful_sync`, `last_error`, `next_retry`) da Google Health API v4. |
| `pipeline_run` | `id` (PK) | Histórico sanitizado das execuções de sincronização (`run_at`, `source`, `records_inserted`, `status`, `logs`). Entradas internas `SyncState:` persistem início, resultado e contenção, em ordem de gravação, e alimentam o estado por fonte. |
| `daily_checkins` | `date_ref` (PK) | Check-in subjetivo diário (energia, disposição para hoje `readiness_self_score`, qualidade percebida do sono `perceived_sleep_quality`, humor, estresse, dor, sintomas, doença, álcool, cafeína, horário de dormir, `tags_json`, `notes`). As duas notas novas aceitam nulo ou inteiros de 1 a 5; registros anteriores permanecem nulos. |
| `manual_entries` | `id` (PK) | Estrutura tabular de entradas manuais (`entry_date`, `metric_key`, `value`, `unit`, `notes`). |

### 2.3 Exames Laboratoriais, Biomarcadores e Idade Biológica
| Tabela | Chave | Conteúdo e relações principais |
|---|---|---|
| `lab_results` | `id` (PK) | Biomarcadores normalizados (`collected_at`, `metric_key`, `metric_name`, `value`, `unit`, `ref_min`, `ref_max`, `optimal_target`, `category`, `notes`, `record_origin`) + medição original obrigatória (`raw_value`, `raw_unit`). |
| `phenoage_records` | `id` (PK) | Idade fenotípica Morgan Levine (2018), delta, os 9 insumos, `notes` e `record_origin`. |
| `kdm_records` | `id` (PK) | Registros Klemera-Doubal (`kdm_age`, `kdm_delta`, `biomarkers_used`). |
| `derived_metric_records` | `id` (PK) | Histórico de métricas derivadas com chave `UNIQUE(metric_id, algorithm_version, cohort_variant, measured_at)`, `status`, `value`, `input_snapshot_json`, `missing_inputs_json`, `limitations_json`, `source_url`. |

### 2.4 CGM, Intervenções, Experimentos e Suplementos
| Tabela | Chave | Conteúdo e relações principais |
|---|---|---|
| `cgm_readings` | `id` (PK) | Leituras individuais de glicose (`timestamp` com índice único `idx_cgm_readings_ts`, `glucose_mgdl`, `device_id`). |
| `cgm_daily_summary` | `date_ref` (PK) | Resumo diário derivado (`mean_glucose`, `glucose_sd`, `cv_pct`, `time_in_range_pct`, `time_above_range_pct`, `time_below_range_pct`, `total_readings`). |
| `interventions` | `id` (PK) | Intervenções longitudinais (`name`, `category`, `start_date`, `end_date`, `dosage`, `target_metric`, `is_active`). |
| `n_of_1_experiments` | `id` (PK) | Janelas A/B pessoais, status e notas. Médias e estatísticas gravadas são retratos da criação. Consultas e resumo para consulta recalculam com as medições atuais. Estimativas indisponíveis são gravadas como `NULL` em novos experimentos. |
| `protocol_compliance` | `date_ref` (PK) | 4 pilares booleanos (`sleep_schedule_ok`, `supplements_ok`, `exercise_ok`, `fasting_window_ok`) e `compliance_score`. |
| `supplement_stack` | `id` (PK) | Pilha ativa/histórica de suplementos e hormônios (`name`, `dosage`, `category`, `frequency`, `timing`, `start_date`, `is_active`). |
| `supplement_logs` | `id` (PK) | Tomada diária; **FK** `supplement_id → supplement_stack(id) ON DELETE CASCADE`. |
| `supplement_audit_logs` | `id` (PK) | Trilha de criação, alterações, remoção, pausa e retomada em `supplement_stack`. Eventos `PAUSADO` e `RETOMADO` usam JSON em `new_value` com `effective_on` e `resume_on`. A leitura encerra a pausa na data de retorno programada ou na retomada manual. Os lançamentos de `supplement_logs` são preservados. |
| `supplement_catalog_items` | `id` (PK) | Itens personalizados do catálogo (`normalized_name` `UNIQUE`, `common_dosages_json`, `is_custom`). |

### 2.5 Treinos e Catálogo de Exercícios
| Tabela | Chave | Conteúdo e relações principais |
|---|---|---|
| `workouts` | `id` (PK) | Sessões Zepp e Hevy (`workout_date`, `workout_time`, `category`, `activity_type`, `duration_min`, calorias, distância, FC, `volume_kg`, `sets_count`, `reps_count`, `raw_json`, `source`). |
| `workout_exercises` | `id` (PK) | Exercícios de uma sessão; **FK** `workout_id → workouts(id) ON DELETE CASCADE`. |
| `workout_sets` | `id` (PK) | Séries executadas (`weight_kg`, `reps`, `rpe`, distância/duração); **FK** `exercise_id → workout_exercises(id)` e `workout_id → workouts(id)` (`ON DELETE CASCADE`). |
| `exercise_catalog` | `id` (PK) | 1.300+ exercícios populados de `src/longevidade/data/exercises_catalog.json`. |
| `exercise_mappings` | `exercise_title` (PK) | Pareamento automático/manual para `catalog_exercise_id`; **FK** `catalog_exercise_id → exercise_catalog(id) ON DELETE CASCADE`. A sincronização Hevy insere somente títulos ainda sem vínculo com `is_manual=0` e `confidence=1.0` para equivalências únicas. |

### 2.6 Timeline Clínica e Context Engine
| Tabela | Chave | Conteúdo e relações principais |
|---|---|---|
| `health_events` | `id` (PK) | Eventos unificados na linha do tempo (`source_key` `UNIQUE`, `date_ref`, `event_type`, `category`, `significance`, `metadata_json`, `is_pinned`). |
| `health_events_backfill_state` | `source_type` (PK) | Progresso de reconstrução/reconciliação da linha do tempo. |
| `personal_associations` | `id` (PK) | Associações estatísticas pessoais com `UNIQUE(target_metric, factor, window_hours)`. |
| `metric_change_points` | `id` (PK) | Pontos de mudança detectados com `UNIQUE(metric, date_ref, detection_method)`. |
| `insight_feedback` | `id` (PK) | Avaliações de utilidade pelo usuário sobre explicações/associações. |

### 2.7 Avaliações Físicas e Copiloto IA
| Tabela | Chave | Conteúdo e relações principais |
|---|---|---|
| `physical_assessments` | `id` (PK) | Avaliações corporais (`assessment_date`, `weight_kg`, `body_fat_percentage`, `waist_cm`, `abdomen_cm`, `hip_cm`, `notes`). |
| `physical_assessment_photos` | `id` (PK) | Metadados das fotos em `data/physical_assessments/` (`angle`, `body_state`, `relative_path`, `sha256`, dimensões); **FK** `assessment_id → physical_assessments(id) ON DELETE CASCADE`. |
| `ai_settings` | `id` (PK `1`) | Provedor ativo, modelo, `privacy_mode`, flags `has_*_key`, `system_prompt_custom` (e colunas legadas `*_api_key` mantidas para compatibilidade). |
| `ai_insights_history` | `id` (PK) | Histórico das interações/análises do copiloto IA. |
| `ai_reports` | `id` (PK) | Relatórios estruturados de IA (`report_json`, `privacy_mode`, `time_window`, `guardrail_applied`). |

### 2.8 Hub 3.0 — leituras sem persistência derivada

O Hub 3.0 calcula notas sob demanda e não cria cache de notas, histórico de insights ou snapshots. A migração v28 acrescenta os dois campos subjetivos opcionais ao `daily_checkins`; a v29 garante o índice composto `idx_zepp_series_window` para consultas delimitadas de séries Zepp. A v29 não cria tabelas, não reescreve medições nem altera os 41 registros existentes no catálogo de tabelas. Os endpoints novos consultam os dados existentes:

| Dado lido | Fonte existente | Uso |
|---|---|---|
| Métricas por dia | `daily_metrics` | Observações diárias e séries por intervalo civil |
| Qualidade/proveniência por métrica | `daily_metric_quality` | Elegibilidade, origem, método, dispositivo e cobertura |
| Fuso e metas de perfil | `user_profile` | Data local e meta de duração de sono atual |
| Disposição e energia percebidas | `daily_checkins` | A disposição nova tem precedência na prontidão; registros legados sem ela usam `energy_score`. Não são somadas duas percepções subjetivas. |
| Qualidade de sono percebida | `daily_checkins` | Contexto subjetivo exibido; não recebe nota nem substitui dados do wearable |
| Treinos | tabelas consultadas por `LongevityRepository.get_workouts_summary()` | Resumo semanal por origem, com força do Hevy e cardio do Zepp. A seleção é aplicada na leitura. |
| Biomarcadores e avaliações | `lab_results`, `physical_assessments` e APIs existentes | Organização nos pilares e painel de longevidade, sem nova cópia |

As notas e o resumo Markdown exportável são calculados sob demanda. Uma reconsulta histórica pode mudar após correção da proveniência, dos dados ou da meta atual do perfil; não existe hash de entradas nem versão histórica de meta persistidos. GETs não executam migração ou gravação. Persistência imutável de resultados derivados fica para uma etapa futura, após necessidade medida e revisão da política de retenção.

Favoritos de indicadores são preferências locais do navegador em `longevidade_dashboard_preferences_v1`; análises em três fases de intervenções são calculadas sobre `daily_metrics` durante a leitura. Esses recursos não acrescentam tabelas. A v28 acrescenta somente duas colunas opcionais; a v29 acrescenta apenas o índice acima. No banco de benchmark desta revisão, a criação do índice aumentou o arquivo em 178.454.528 bytes (aproximadamente 170,2 MiB); esse valor depende do conteúdo e da configuração física do banco.

Para a prontidão diária, a leitura mantém o intervalo de métricas civis solicitado pela tela, mas limita eventos e séries noturnas ao histórico necessário para baseline e comparações. RMSSD e frequência cardíaca são consultados apenas nas janelas dos episódios de sono encontrados. A consulta usa `idx_zepp_series_window` com limites de `provider`, `data_type` e `start_time`.

---

## 3. Regras e Invariantes Garantidos

1. **Preservação de dados brutos em exames:** nunca descartar ou sobrescrever `raw_value` e `raw_unit` em `lab_results`; `value` e `unit` guardam a conversão canônica via `longevidade.metrics.unit_conversion`.
2. **Proveniência e sobrescrita diária:** gravações em `daily_metrics` não apagam campos com `NULL`; nos caminhos manual e Google, valor e qualidade da observação são gravados na mesma transação. Os campos substituídos invalidam a proveniência prévia e registram a qualidade nova atomicamente. Uma falha não deixa valor sem a proveniência correspondente.

   Nos caminhos Zepp e Google da Fase 4, a inserção dos pontos, a seleção e a gravação de valor e qualidade usam a mesma transação. `daily_metric_quality.original_reference` aponta para a observação escolhida em `health_data_points` quando tem o prefixo `daily-observation:`. O identificador determinístico não depende da hora de importação nem do hash do arquivo inteiro, que pode mudar por causa de outro dia. A primeira ingestão permanece no `recorded_at` do registro interno e o instante de medição é conhecido apenas quando a fonte o informa. As observações concorrentes elegíveis ficam auditáveis. O repositório protege valores legados preenchidos e ajustes manuais da projeção automática.

   O registro manual que contém sistólica e diastólica gera uma referência opaca `manual-bp:<uuid>`, gravada em `daily_metric_quality.original_reference` dos dois campos na mesma transação. A igualdade dessa referência vincula as duas projeções à mesma entrada. A sobrescrita de um único componente substitui sua proveniência e desassocia o par. Linhas anteriores continuam legíveis como componentes independentes quando faltar esse vínculo.
3. **Sem sentinelas enganosas:** `normalize_daily_metric_row()` no repositório converte sentinelas `0` de sono sem timestamps nem estágios em `None` na leitura.
4. **Inicialização limpa:** `initialize_db()` cria o esquema e popula apenas `exercise_catalog`, `user_profile (id=1)` e `ai_settings (id=1)`; **nunca** insere suplementos fictícios (`seed_demo_supplements` é exclusivo de testes).

---

## 4. Como Alterar a Estrutura

1. Explicar a alteração e o impacto nos dados existentes do usuário.
2. Criar uma nova `Migration(version=N+1, name=..., statements=...)` ao final de `MIGRATIONS` em [migrations.py](file:///e:/hermes/longevidade/src/longevidade/db/migrations.py) — **nunca** editar migrations antigas já aplicadas em produção.
3. Adicionar testes de migração e rollback/integridade em [test_db_migrations.py](file:///e:/hermes/longevidade/tests/test_db_migrations.py) usando banco temporário.
4. Atualizar esta tabela em `docs/DATABASE.md` na mesma tarefa.

---

## 5. Backups e Dados de Teste

- **Backup consistente em repouso (SQLite Online Backup API + fotos + manifesto SHA-256):**
  ```powershell
  .venv\Scripts\python.exe -m src.longevidade.backup create
  .venv\Scripts\python.exe -m src.longevidade.backup verify CAMINHO_DO_ZIP
  .venv\Scripts\python.exe -m src.longevidade.backup restore CAMINHO_DO_ZIP --into CAMINHO_ISOLADO
  .venv\Scripts\python.exe -m src.longevidade.backup retention --dir data\backups --keep 10
  ```
- **Obrigatório antes de ingestões em lote/reconciliações** (ver `AGENTS.md` e [operacao-backup-e-fontes.md](file:///e:/hermes/longevidade/docs/operacao-backup-e-fontes.md)).
- **Nota:** o ZIP de backup **não** contém credenciais do cofre (`keyring`) nem `.env` e não é criptografado.
- **Dados de teste:** estritamente sintéticos em `tests/fixtures/` e banco temporário isolado por [conftest.py](file:///e:/hermes/longevidade/tests/conftest.py).
