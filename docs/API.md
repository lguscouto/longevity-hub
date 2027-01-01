# API.md — Longevidade Hub (`v2.5.0`)

> Contrato completo da API REST FastAPI (**140 caminhos HTTP** em 28 routers + `access.py` + `main.py`).
>
> **Base local:** `http://127.0.0.1:8887` (prefixo `/api`) | **Proxy Dev (Vite):** `http://127.0.0.1:8886/api` | **OpenAPI ao vivo (autenticado):** `/docs`, `/openapi.json`.

---

## 1. Formato de Dados e Erros

- **Formato padrão:** `application/json` UTF-8. Exceções: `multipart/form-data` (uploads de laudos, CSV de CGM e fotos), `image/*`, `application/pdf`, `application/zip`, `text/csv` e `text/html` (callback OAuth).
- **Formato real de erro (FastAPI):**
  - Erros de negócio/auth/validação manual: `{"detail": "Mensagem descritiva em pt-BR"}` (`HTTPException`).
  - Erros de validação Pydantic: `422` com `{"detail": [{"loc": [...], "msg": "...", "type": "..."}]}`.
  - Status usados: `200`/`201`, `400`, `401` (sem sessão), `403` (origem inválida ou troca inicial remota de senha do personal sem sessão do proprietário), `404`, `409` (duplicata/conflito), `413` (arquivo > limite), `422`, `429` (rate limit login), `500`, `503`.
- **Cliente frontend:** todas as chamadas devem usar `requestJson` em [api.ts](file:///e:/hermes/longevidade/frontend/src/lib/api.ts).

---

## 2. Quem Pode Chamar (Matriz Real de Autorização)

Implementado em `authorization_middleware` ([access.py](file:///e:/hermes/longevidade/backend/app/access.py)):

| Papel | Rotas liberadas | Mecanismo de sessão |
|---|---|---|
| **Público (sem sessão)** | `POST/GET /api/owner/{login,session,logout}`, `POST/GET /api/personal/{login,session,logout,change-password}`, `GET /api/google-health/callback`, `POST /api/google-health/webhook` | Callback valida `state` OAuth; webhook exige segredo/assinatura; `change-password` inicial exige loopback ou sessão do proprietário |
| **Personal Trainer (`GET` restrito)** | `GET /api/labs`, `GET /api/physical-assessments`, `GET /api/physical-assessments/{compare,timeline,athlete-profile,scientific-report,triptych}`, `GET /api/physical-assessments/{id}/photos/{download,{photo_id}/content}` | Cookie `longevidade_trainer` (`HttpOnly`) ou header `X-Personal-Token` / `Authorization: Bearer` (bloqueado se `requires_password_change=true`) |
| **Proprietário** | **Todas** as demais rotas `/api/*` (inclusive `/api/health`, `/api/version`, `/docs`, `/redoc`, `/openapi.json`) | Cookie `longevidade_owner` (`HttpOnly`, `SameSite=Strict`, `Secure` em HTTPS) |

---

## 3. Endpoints por Domínio

### 3.1 Autenticação e Sistema
| Método | Caminho | Quem | Finalidade |
|---|---|---|---|
| `POST` | `/api/owner/login` | Público | Autentica proprietário (`LONGEVIDADE_OWNER_USERNAME` + senha ≥ 12 chars ou PIN de 4 dígitos, aceitos em acesso local e remoto via HTTP/HTTPS) |
| `GET` | `/api/owner/session` | Público | Valida cookie `longevidade_owner` (retorna `authenticated`, `username`, `public_url`, aceitando sessões de senha e de PIN em acesso local e remoto) |
| `POST` | `/api/owner/logout` | Público | Revoga e encerra sessão persistente do proprietário |
| `POST` | `/api/personal/login` | Público | Autentica personal trainer (`username`, `password`, com upgrade transparente de hashes PBKDF2 antigos) |
| `GET` | `/api/personal/session` | Público | Verifica token/cookie persistente do personal (`public_url` incluso) |
| `POST` | `/api/personal/logout` | Público | Revoga e encerra sessão do personal |
| `POST` | `/api/personal/change-password` | Público* | Troca senha do personal (`min_length=12`; senha inicial exige loopback ou proprietário autenticado) e revoga sessões anteriores |
| `GET`, `POST` | `/api/personal/accounts` | Proprietário | Lista contas cadastradas ou cria nova conta de Personal Trainer (`min_length=12`) |
| `PATCH`, `DELETE` | `/api/personal/accounts/{username}` | Proprietário | Ativa/desativa (`is_active`), ajusta nome/exigência de troca ou exclui conta, revogando sessões |
| `POST` | `/api/personal/accounts/{username}/reset-password` | Proprietário | Redefine senha da conta de Personal Trainer (`min_length=12`) e revoga sessões ativas |
| `GET` | `/api/health` | Proprietário | Status, conexão SQLite, `PRAGMA user_version` e versão `2.5.0` |
| `GET` | `/api/version` | Proprietário | `{ "version": "2.5.0", "system": "Longevidade Hub" }` |
| `GET` | `/api/pipeline-runs` | Proprietário | Histórico sanitizado de execuções de sincronização (`?limit=20`), incluindo interrupções e contenções de lock |
| `GET` | `/api/pipeline-runs/logs` | Proprietário | Logs estruturados e sanitizados de `sync.log` (`?limit=100&level=&source=&origin=&q=`, `Cache-Control: no-store`) |
| `GET` | `/api/quality/daily` | Proprietário | Diagnóstico de qualidade e cobertura observacional diária |
| `GET` | `/api/daily-guidance?date_ref=AAAA-MM-DD` | Proprietário | Usa `health-scoring@2.1.1` com a mesma qualidade, baseline, curva de duração e ajuste de histórico de sono de `/api/dashboard/day`. Rejeita datas futuras no fuso do perfil. `Cache-Control: no-store`. |
| `GET` | `/api/energy-circadian` | Proprietário | Energy Bank e janelas circadianas |
| `GET` | `/api/correlations` | Proprietário | Correlações longitudinais |
| `GET` | `/api/mcp/status` | Proprietário | Estado do servidor MCP local (`enabled`, `read_only`, contagens de tools/resources/prompts e snippets para agentes; `Cache-Control: no-store`) |
| `PUT` | `/api/mcp/settings` | Proprietário | Liga/desliga o servidor MCP local (`enabled`) ou alterna `read_only` com persistência atômica em `data/mcp_settings.json` e efeito imediato (`Cache-Control: no-store`; `422` se payload vazio) |

### 3.2 Perfil, Check-ins, Métricas e Passos
| Método | Caminho | Quem | Finalidade |
|---|---|---|---|
| `GET`, `POST` | `/api/profile` | Proprietário | Consulta ou atualiza `user_profile (id=1)` e contexto clínico. O resumo de idade biológica informa o método e preserva a distinção entre razão de idades e velocidade de envelhecimento. O GET retorna o fuso IANA efetivo em `timezone`. No POST, omitir o campo preserva a preferência. Enviar vazio ou nulo restaura o padrão `America/Sao_Paulo`. Um fuso inválido retorna 422. |
| `POST` | `/api/profile/onboarding-complete` | Proprietário | Marca `onboarding_completed = 1` |
| `GET` | `/api/checkins` | Proprietário | Lista check-ins subjetivos diários |
| `GET`, `PUT` | `/api/checkins/{date_ref}` | Proprietário | Consulta ou grava check-in da data `YYYY-MM-DD`; inclui energia, disposição percebida e qualidade subjetiva do sono em escala opcional de 1–5 (valores omitidos por clientes antigos preservam os campos novos) |
| `GET`, `POST` | `/api/metrics` | Proprietário | Consulta séries (`?days=` ou `start_date`/`end_date` ≤ 90 dias) ou faz upsert diário com proveniência. O GET inclui `training_sessions` com contagem e minutos das sessões selecionadas por origem no dia. Os campos diários originais mantêm a proveniência. O POST aceita `rhr_protocol: "awake_resting"` com `rhr_bpm` válido quando a medição ocorreu em repouso acordado. O método fica na proveniência da FC. |
| `GET` | `/api/steps/analytics` \| `/api/metrics/steps/analytics` | Proprietário | Analítica detalhada de passos diários/horários |
| `GET` | `/api/metrics/sync/status` \| `/api/sync/status` | Progresso e histórico persistido. Com `details=true`, acrescenta o estado e os horários de Zepp, Google Health e Hevy. |
| `POST` | `/api/metrics/sync/zepp` \| `/api/v1/sync/zepp` | Proprietário | Executa sincronização Zepp (+ ingestão local) sob `file_sync_lock` |
| `POST` | `/api/metrics/sync/all` \| `/api/sync/all` | Proprietário | Sincronização síncrona combinada Zepp + Google Health + Hevy; consultar `GET /api/sync/status` para identificar a etapa atual durante operações longas |

No registro manual, `date_ref` é o dia civil da medição em `AAAA-MM-DD`. Datas inválidas ou posteriores ao dia atual no fuso do perfil retornam HTTP 422. Campos omitidos ou nulos no upsert preservam o valor e a proveniência existentes. Enviar os dois componentes não nulos da pressão no mesmo registro manual cria uma referência compartilhada. O GET retorna `blood_pressure_paired: true` quando ambos os componentes atuais têm essa referência na proveniência. Registros legados sem a referência e componentes atualizados independentemente retornam `false`. Os campos individuais continuam disponíveis.

Nas novas projeções de Google Health e Zepp, `metric_provenance[metric]` pode incluir `measured_at` em UTC quando a fonte comprova um instante e `ingested_at` com o horário da primeira ingestão da observação selecionada. `date_ref` preserva o dia civil da fonte. `device_id` pode ser nulo quando a fonte não atribui um dispositivo único. `sample_count` contabiliza os pontos usados quando verificável e `coverage_pct: null` indica cobertura desconhecida. O valor zero observado é retornado normalmente. O endpoint mantém o formato legado e omite referências internas e identificadores dos pontos brutos.

O estado da sincronização mantém `is_syncing`, `started_at`, `current_source`, `source_statuses` e `lock_holder` (operação detentora do `sync.lock` quando ativo) para acompanhamento da última execução. `last_attempt` e `last_attempt_status` identificam a tentativa mais recente, inclusive `lock_busy`. `last_sync` indica a última execução concluída com sucesso ou parcialmente. Quando o processo anterior perdeu o lock sem registrar conclusão, a execução aparece como `interrupted`. Com `details=true`, cada item de `sources` retorna `status`, `last_attempt`, `last_success`, `latest_data` (dia da última observação atribuível à fonte) e `recovery` (`retry`, `wait` ou `configure`, quando aplicável).

As rotas de sincronização retornam `outcome` com `success`, `partial`, `error`, `not_configured` ou `no_new_data` quando aplicável. O HTTP 409 sinaliza o lock ocupado. O erro da coleta primária Zepp continua retornando HTTP 502 antes da importação secundária.

### 3.3 Zepp e Google Health API v4

Na importação Google Health, a proveniência de VFC distingue o resumo diário da média de amostras e registra a plataforma quando informada. A VFC exclusiva do sono profundo permanece no registro bruto e não substitui a VFC diária. Os limites de confiança da SpO₂ diária não são mínimos ou máximos observados. Esses extremos exigem amostras. A data do sono considera o encerramento civil ou o offset fornecido pela origem. A temperatura relativa exige uma referência basal ou um delta explícito. [Guia de sono](https://developers.google.com/health/data-types/sleep) · [Referência REST](https://developers.google.com/health/reference/rest/v4/users.dataTypes.dataPoints).

O fallback entre tipos Google ocorre por data, usando o primeiro tipo com valor válido. Quando a sessão principal é conhecida, amostras de VFC e resumos respiratórios de sono precisam coincidir com sua janela física e com os atributos de origem disponíveis. Resumos sem sessão conhecida permanecem identificados como tal. A projeção de sono seleciona duração, estágios e horários da mesma observação, preservando registros legados protegidos.

Na sincronização, uma alteração de conteúdo sob o mesmo identificador Google gera uma versão bruta imutável. A versão ativa determina a projeção e permite retirar a contribuição anterior quando a data muda. Notificações de exclusão com identificador removem apenas os registros Google correspondentes e suas projeções rastreáveis, preservando outras fontes. Uma marca local impede a reimportação de respostas antigas. Exclusões sem identificador exigem verificação e podem permanecer pendentes. [Notificações do Google](https://developers.google.com/health/notifications) · [Consulta de registros](https://developers.google.com/health/reference/rest/v4/users.dataTypes.dataPoints/list).

| Método | Caminho | Quem | Finalidade |
|---|---|---|---|
| `GET` | `/api/zepp/status` | Proprietário | Estado de configuração Zepp (token mascarado) |
| `GET` | `/api/zepp/capabilities` | Proprietário | Cobertura, contadores e último sucesso por fluxo em `zepp_sync_state` |
| `GET` | `/api/zepp/daily` | Proprietário | Métricas, proveniência e eventos Zepp do dia (`?date=YYYY-MM-DD`) |
| `GET` | `/api/zepp/series` | Proprietário | Séries `raw`/`hour`/`day` (`max 90 dias`, `limit 1..2000`, `cursor`, sem interpolação) |
| `GET` | `/api/zepp/nutrition` | Proprietário | Refeições e nutrientes com unidade explícita (`max 90 dias`) |
| `POST` | `/api/zepp/credentials` | Proprietário | Salva credenciais Zepp no cofre do SO |
| `GET` | `/api/google-health/status` | Proprietário | Estado OAuth, permissões e estado de sincronização v4 |
| `GET` | `/api/google-health/auth-url` | Proprietário | Gera URL OAuth 2.0 com `state` e `redirect_uri` resolvido |
| `GET` | `/api/google-health/callback` | Público | Callback OAuth 2.0 (valida `state` e grava token no cofre) |
| `POST` | `/api/google-health/credentials` | Proprietário | Configura `client_id`/`client_secret` no cofre |
| `POST` | `/api/google-health/disconnect` | Proprietário | Remove/desconecta integração Google Health |
| `POST` | `/api/google-health/sync` | Proprietário | Dispara sincronização Google Health API v4 (`dailyRollUp` / `reconcile`) |
| `POST` | `/api/google-health/webhook` | Público* | Recebe 1–99 notificações coalescidas ou `DELETE` (exige segredo/assinatura ECDSA) |

#### Catálogo Google Health — corrida e telemetria v4beta

`exercise` é uma sessão da API estável `v4`. `exercise.metricsSummary` pode trazer médias da sessão. O objeto opcional `mobilityMetrics` reúne as métricas de dinâmica das corridas avançadas. [Esquema do resumo da sessão](https://developers.google.com/health/reference/rest/v4/users.dataTypes.dataPoints#MetricsSummary).

| Métrica | Campo em `exercise.metricsSummary` (`v4`) | Série independente (`v4beta`) e campo da amostra |
|---|---|---|
| Velocidade (mm/s) | `averageSpeedMillimetersPerSecond` | `speed` → `millimetersPerSecond` |
| Cadência (passos/min) | `mobilityMetrics.avgCadenceStepsPerMinute` | `step-cadence` → `stepsPerMinute` |
| Comprimento da passada (mm) | `mobilityMetrics.avgStrideLengthMillimeters` | `stride-length` → `millimeters` |
| Oscilação vertical (mm) | `mobilityMetrics.avgVerticalOscillationMillimeters` | `running-vertical-oscillation` → `millimeters` |

As quatro séries são coleções de leitura com amostras datadas por `sampleTime`. Podem ser consultadas na janela da sessão via `list` ou `reconcile`, com autorização de leitura `activity_and_fitness.readonly`. A existência de um campo no resumo e a disponibilidade da série dependem da cobertura da origem. [Guia de treinos do Google Health](https://developers.google.com/health/data-types/workouts#speed-and-running-dynamics).

O Hub opera em `v4` com o conjunto atual de permissões OAuth. A entrada `heart-rate-notification` da beta descreve eventos de alerta de FC alta ou baixa e fica fora do cálculo de prontidão. [Notas de versão do Google Health](https://developers.google.com/health/release-notes).

### 3.4 Exames Laboratoriais, Biomarcadores Derivados, PhenoAge e KDM
| Método | Caminho | Quem | Finalidade |
|---|---|---|---|
| `POST` | `/api/labs/preview` | Proprietário | Upload `multipart/form-data` (PDF/PNG/JPEG ≤ 16 MB); extração/OCR local em subprocesso sem gravar |
| `POST` | `/api/labs/validate-preview` | Proprietário | Valida unidades e detecta duplicatas em lote (1–500 registros) sem gravar |
| `POST` | `/api/labs/confirm` | Proprietário | Cria/verifica backup atômico e grava lote revisado (`confirmed=true`) preservando `raw_value`/`raw_unit` |
| `GET` | `/api/labs` | Proprietário / Personal | Lista histórico de exames laboratoriais |
| `GET` | `/api/labs/latest` | Proprietário | Último valor por `metric_key` |
| `GET` | `/api/labs/targets` | Proprietário | Catálogo de referências ótimas de longevidade |
| `POST` | `/api/labs/batch` | Proprietário | Inserção direta em lote + cálculo PhenoAge |
| `DELETE` | `/api/labs/date/{collected_at}` | Proprietário | Exclui exames e PhenoAge de uma coleta |
| `POST` | `/api/labs/delete` | Proprietário | Alternativa JSON para exclusão por `collected_at` |
| `GET` | `/api/labs/export` | Proprietário | Exportação tabular de exames |
| `GET` | `/api/biomarkers/catalog` | Proprietário | Catálogo das **67 métricas derivadas** em 7 módulos (§12) |
| `GET` | `/api/biomarkers/derived` | Proprietário | Calcula e retorna biomarcadores derivados + séries diretas (pareamento ±7 dias) |
| `POST` | `/api/biomarkers/derived/recalculate` | Proprietário | Recalcula e persiste registros em `derived_metric_records` |
| `POST` | `/api/biomarkers/evaluate` | Proprietário | Avaliação síncrona sem persistência para insumos arbitrários |
| `GET` | `/api/phenoage/history` | Proprietário | Histórico de PhenoAge |
| `POST` | `/api/phenoage/calculate` | Proprietário | Calcula e persiste PhenoAge (Morgan Levine 2018 Gompertz) |
| `GET` | `/api/kdm/latest` \| `/api/kdm/history` | Proprietário | Último registro e histórico Klemera-Doubal |
| `POST` | `/api/kdm/calculate` | Proprietário | Calcula e persiste idade biológica KDM |

### 3.5 CGM, Intervenções, N-of-1, Suplementos e Conformidade
| Método | Caminho | Quem | Finalidade |
|---|---|---|---|
| `GET` | `/api/cgm/summary` | Proprietário | Resumos diários derivados de `cgm_readings` |
| `POST` | `/api/cgm/batch` | Proprietário | Grava lote de leituras e recalcula resumo diário |
| `POST` | `/api/cgm/readings` | Proprietário | Insere leitura individual (dedup por timestamp) e recalcula resumo |
| `POST` | `/api/cgm/upload-csv` | Proprietário | Upload CSV Libre/Dexcom (`;` ou `,`, dias com ≥ 3 leituras) |
| `GET` | `/api/cgm/export-csv` | Proprietário | Download CSV separado por `;` |
| `GET`, `POST` | `/api/interventions` | Proprietário | Lista ou cria intervenções longitudinais |
| `PUT`, `DELETE` | `/api/interventions/{intervention_id}` | Proprietário | Atualiza ou remove intervenção |
| `GET`, `POST` | `/api/n-of-1` | Proprietário | Lista ou cria experimento N-of-1 com séries, médias observadas, cobertura, aderência e estimativa exploratória quando elegível |
| `GET`, `POST` | `/api/supplements` | Proprietário | Lista pilha ativa ou cadastra suplemento/hormônio (+ catálogo opcional). O GET com `date_ref=AAAA-MM-DD` inclui `routine_pause` (nulo ou objeto com `effective_on` e `resume_on`) para aquela data |
| `POST`, `PUT` | `/api/supplements/update` | Proprietário | Atualiza composto e grava trilha em `supplement_audit_logs` |
| `POST` | `/api/supplements/{id}/pause` | Proprietário | Pausa a partir de hoje no fuso do perfil. Envie `resume_on` posterior a hoje para retorno automático nessa data ou `null` para retomada manual |
| `POST` | `/api/supplements/{id}/resume` | Proprietário | Retoma hoje um item pausado, inclusive antes do retorno programado. Pausa duplicada ou retomada de item já ativo retorna 409 |
| `GET` | `/api/supplements/audit-logs` | Proprietário | Histórico de alterações na pilha. Eventos `PAUSADO` e `RETOMADO` incluem `routine_change` |
| `GET`, `POST` | `/api/supplements/catalog` | Proprietário | Lista ou cadastra itens personalizados no catálogo |
| `DELETE` | `/api/supplements/catalog/{item_id}` | Proprietário | Remove item personalizado do catálogo |
| `GET` | `/api/supplements/logs/{date_str}` | Proprietário | IDs marcados como tomados na data |
| `POST` | `/api/supplements/toggle` | Proprietário | Alterna tomada diária. Retorna 409 se o item estiver pausado na data informada |
| `POST` | `/api/supplements/analyze-ai` | Proprietário | Alias da análise de suplementos, com o mesmo `review_hash` obrigatório |
| `DELETE` | `/api/supplements/{supplement_id}` \| `POST /api/supplements/delete` | Proprietário | Remove composto com auditoria |
| `POST` | `/api/compliance` | Proprietário | Registra os 4 pilares diários (`0..100%`) |
| `GET` | `/api/compliance/history` | Proprietário | Histórico de conformidade |

O `GET /api/n-of-1` recalcula cada experimento a partir dos registros diários atuais, sem gravar no banco. Para cada período, retorna `*_series` com pontos em ordem civil (`date_ref`, `value`, `source`, `method`) e os campos `*_elapsed_days`, `*_observations`, `*_missing`, `*_excluded` e `*_coverage_pct`. Os prefixos são `control` e `treatment`. O denominador inclui os dias decorridos no fuso do perfil. Períodos futuros têm zero dias decorridos e cobertura `null`. A média de um período sem observação é `null`. A diferença observada `diff_mean` é intervenção menos controle quando ambas as médias existem. `diff_pct` exige média de controle diferente de zero.

`inference.status` distingue `exploratory` e `unavailable`. Quando indisponível, `inference.reason` e `inference.message` explicam o motivo e `cohens_d`, `p_value`, `statistically_significant`, `effect_interpretation` e `inference.method` são `null`. O `POST` retorna a mesma cobertura no nível superior e o mesmo cálculo em `stats`, inclusive com poucos dados. `saved` e `id` continuam indicando a gravação. Com menos de três observações em qualquer período, `status` é `insufficient_data` e apenas `save_incomplete: true` autoriza salvar. Janelas invertidas ou sobrepostas continuam rejeitadas. [Método e limites](importacao-laudos-e-exportacao.md#histórico-e-experimentos)

### 3.6 Treinos e Avaliações Físicas
| Método | Caminho | Quem | Finalidade |
|---|---|---|---|
| `GET` | `/api/workouts` | Proprietário | Lista sessões por modalidade com força do Hevy e corrida, caminhada e cardio do Zepp. A seleção antecede os filtros e o limite. |
| `GET` | `/api/workouts/athlete?start_date=AAAA-MM-DD&end_date=AAAA-MM-DD` | Proprietário | Sessões em ordem decrescente, exercícios, séries, alvos já vinculados e zonas cardíacas Zepp quando presentes. Intervalo inclusivo de até 366 dias. Leitura única consistente, sem importação, associação automática ou dados brutos de GPS. |
| `GET` | `/api/workouts/summary` | Proprietário | Resumo agregado de volume, frequência e carga sobre a mesma seleção de sessões da listagem. |
| `GET` | `/api/workouts/hevy/status` | Proprietário | Status de configuração Hevy |
| `POST` | `/api/workouts/hevy/credentials` | Proprietário | Salva `HEVY_API_KEY` no cofre |
| `POST` | `/api/workouts/hevy/sync` | Proprietário | Sincroniza treinos da API Hevy e associa títulos sem vínculo ao catálogo quando há correspondência única. Preserva os vínculos existentes. |
| `GET` | `/api/workouts/catalog` \| `/api/workouts/catalog/{catalog_id}` | Proprietário | Busca catálogo de 1.300+ exercícios ou detalhe individual |
| `POST` | `/api/workouts/exercises/link` | Proprietário | Associa manualmente nome do treino a um exercício do catálogo |
| `GET` | `/api/workouts/{workout_id}` | Proprietário | Detalhe completo com séries e decodificação Zepp |
| `GET`, `POST` | `/api/physical-assessments` | `GET`: Prop. / Personal; `POST`: Prop. | Lista ou cria avaliação física |
| `GET` | `/api/physical-assessments/compare` \| `timeline` \| `athlete-profile` \| `scientific-report` \| `triptych` | Proprietário / Personal | Comparativo pareado, evolução corporal, perfil atlético, relatório científico e tríptico |
| `GET`, `PUT`, `PATCH`, `DELETE` | `/api/physical-assessments/{assessment_id}` | `GET`: Prop. / Personal; demais: Prop. | Detalhe, atualização ou exclusão da avaliação e fotos |
| `POST` | `/api/physical-assessments/{assessment_id}/photos` | Proprietário | Upload de fotos (`JPEG`/`PNG`/`WEBP` ≤ 15 MB, máx 20/avaliação, remoção EXIF) |
| `GET` | `/api/physical-assessments/{assessment_id}/photos/download` | Proprietário / Personal | Download ZIP das fotos da avaliação |
| `PATCH`, `DELETE` | `/api/physical-assessments/{assessment_id}/photos/{photo_id}` | Proprietário | Atualiza metadados ou remove foto |
| `GET` | `/api/physical-assessments/{assessment_id}/photos/{photo_id}/content` | Proprietário / Personal | Stream seguro da imagem (protegido contra path traversal) |

### 3.7 Timeline, Context Insights, Copiloto IA e Relatórios
| Método | Caminho | Quem | Finalidade |
|---|---|---|---|
| `GET` | `/api/timeline/clinical` | Proprietário | Histórico clínico somente leitura por marcador e período |
| `GET` | `/api/timeline` | Proprietário | Feed de eventos clínicos e de saúde |
| `GET` | `/api/timeline/summary/weekly` \| `/api/timeline/summary/monthly` | Proprietário | Resumos agregados semanais e mensais |
| `POST` | `/api/timeline/events` | Proprietário | Cria evento manual associado opcionalmente ao check-in/intervenção |
| `PATCH`, `DELETE` | `/api/timeline/events/{event_id}` | Proprietário | Edita/remove eventos manuais (eventos importados são protegidos) |
| `POST`, `GET` | `/api/timeline/reconcile` \| `/api/timeline/reconcile/status` | Proprietário | Dispara/consulta reconciliação da timeline (com backup prévio) |
| `GET`, `PUT` | `/api/timeline/timezone` | Proprietário | Lê ou altera timezone do perfil |
| `GET` | `/api/context/changes/{metric}` \| `/api/context/explain/{metric}` | Proprietário | Mudanças recentes e explicação determinística |
| `POST` | `/api/context/explain/synthesize` | Proprietário | Recebe `metric`, `date_ref` e `review_hash` para síntese externa. Sem chave configurada, retorna a explicação local |
| `POST` | `/api/context/feedback` | Proprietário | Registra feedback do usuário (`insight_feedback`) |
| `GET`, `POST` | `/api/context/associations` \| `/api/context/associations/recompute` | Proprietário | Consulta ou recalcula `personal_associations` |
| `GET`, `POST` | `/api/context/change-points` \| `/api/context/change-points/detect` | Proprietário | Lista ou detecta `metric_change_points` |
| `GET` | `/api/context/before-after/{intervention_id}?days_before=30&days_during=30&days_after=30` | Proprietário | Mantém os campos legados da comparação e acrescenta médias, medianas e cobertura descritivas para antes/durante/após. Janelas entre 7 e 180 dias; o período posterior só aparece após o fim registrado. Não demonstra causalidade. |
| `GET` | `/api/context/n-of-1/{experiment_id}/confounders` | Proprietário | Fatores de influência registrados nos dias decorridos do experimento N-of-1 |
| `POST` | `/api/context/confounders/balance` | Proprietário | Análise customizada de confundidores |
| `POST` | `/api/ai/context-preview` | Proprietário | Prévia local com provedor, modelo, privacidade, `user_prompt`, `system_prompt` e `review_hash` temporário |
| `GET`, `POST` | `/api/ai/settings` | Proprietário | Lê/grava provedor, modelo, `privacy_mode` (`minimal`/`full`) e chaves no cofre (retorno mascarado) |
| `POST` | `/api/ai/test-connection` | Proprietário | Testa conectividade com prompt fixo, sem contexto clínico |
| `POST` | `/api/ai/generate-insights` \| `chat` \| `analyze-supplements` | Proprietário | Executa análise/chat/parecer usando o `review_hash` revisado e grava histórico |
| `GET` | `/api/ai/history` \| `reports` \| `reports/latest` \| `reports/{report_id}` | Proprietário | Histórico de interações e relatórios de IA persistidos |
| `GET` | `/api/reports/measurements-export` | Proprietário | ZIP portátil UTF-8 com manifesto e JSONs de uma única leitura consistente, servido em blocos com `Content-Length` e `no-store` |
| `GET` | `/api/reports/doctor-briefing/options` | Proprietário | Opções de exames elegíveis e eventos. Aceita `q`, `collected_from` e `collected_until` inclusivos para exames. `labs_truncated` sinaliza mais de 500 opções no filtro. |
| `GET`, `POST` | `/api/reports/doctor-briefing` \| `/api/reports/doctor-briefing/pdf` | Proprietário | Gera *Doctor Briefing* em Markdown ou PDF em memória (`Cache-Control: no-store`, ≤ 10 perguntas de ≤ 300 chars) |

**Revisão de envio externo.** Solicite a prévia com `action=chat` e `prompt`, `action=analysis` e `time_window`, `action=supplements` e a mesma `date_ref` usada no envio, ou `action=synthesis` com `metric` e `date_ref`. A prévia retorna também `context` e `review_expires_in`, usa `Cache-Control: no-store` e não grava histórico. Uma síntese sem provedor configurado devolve `local_result` já na prévia.

Após a confirmação, repita os parâmetros na rota correspondente com o `review_hash` retornado. O valor é opaco e dura até 600 segundos no processo que o emitiu. Revisão ausente, inválida, vencida ou incompatível retorna `409` antes da chamada ao provedor. Falhas do provedor retornam mensagem genérica `502` ou a síntese local, quando aplicável. A resposta imediata contém o texto gerado. No modo mínimo, o histórico contém somente metadados e o relatório salvo exibe um aviso em vez do conteúdo gerado.

### 3.8 Dashboard Hub 3.0
| Método | Caminho | Quem | Finalidade |
|---|---|---|---|
| `GET` | `/api/dashboard/day?date_ref=AAAA-MM-DD` | Proprietário | Prontidão experimental `health-scoring@2.1.1`, componentes, confiança, cobertura, fatores, orientação e `sleep_history` rastreável (noites observadas, pesos e penalidade); inclui comparações compatíveis e indicadores com proveniência. Sem data, usa o dia civil no fuso do perfil. Rejeita datas futuras e envia `Cache-Control: no-store`. |
| `GET` | `/api/dashboard/series?metric=&start_date=AAAA-MM-DD&end_date=AAAA-MM-DD` | Proprietário | Série diária para `readiness`, `sleep_composite`, `hrv_nightly`, `readiness_heart_rate`, `sleep_minutes`, `hrv_ms`, `rhr_bpm`, `steps` e `respiratory_rate_rpm`. Até 366 datas inclusivas. Cada ponto fornece estado, versão, método de medição, valor observado e nota (`value`). |
| `GET` | `/api/dashboard/insights?date_ref=AAAA-MM-DD&limit=3` | Proprietário | Regras determinísticas versionadas para desvios sustentados de HRV/RHR e déficit de sono 7/14/30 dias, com período e evidências. Retém somente o episódio mais recente por métrica e gera o insight de sono na transição do limite, reduzindo repetição sem estado persistido. `limit` de 1 a 10. Não demonstra causalidade. |
| `GET` | `/api/dashboard/weekly?week_of=AAAA-MM-DD` | Proprietário | Resumo da semana ISO (segunda a domingo), cobertura e prontidão média apenas entre componentes comparáveis, comparação com a semana anterior somente com pelo menos 4 dias compatíveis em cada período, sono limitado a observações com qualidade elegível e contagens de registros de treino por origem. Retorna `report_markdown` para download manual pela interface; A seleção por modalidade é indicada por `training.deduplication = "source_by_modality"`. Carrega até 60 dias de histórico antes da semana anterior para reproduzir o baseline comparável. Sem data, usa o dia civil do perfil. |

O resumo semanal acrescenta `step_adherence` com dias elegíveis e dias que atingiram a meta. Em `days`, `step_adherence` é `null` quando falta medida ou meta utilizável. `checkin` indica registro no dia, `readiness_comparable` indica inclusão na média, `sleep_status` explica a elegibilidade e `sleep_device_changed` indica uma mudança entre dispositivos conhecidos. [Revisão semanal e piloto](evolucao-fase-7.md)

Os quatro endpoints são somente leitura e usam o middleware de autorização existente. Não persistem notas ou insights, não introduzem tabelas e não concedem acesso ao Portal do Personal. Métodos, referências e limites experimentais estão em [HEALTH_SCORING.md](HEALTH_SCORING.md). `observed_at` legado pode ser instante de ingestão, não horário de medição.

A prontidão exige três sinais objetivos elegíveis. A resposta parcial mantém `score: null` e informa `coverage.objective_components`. Os indicadores noturnos usam `missing`, `invalid`, `coverage_unknown`, `insufficient_coverage`, `calibrating`, `target_missing` ou `eligible`. A VFC preserva o registro civil em `hrv_ms`; `hrv_nightly` expõe cobertura temporal e histórico comparável separadamente. A FC da prontidão detalha cada tipo de medição em `cardiovascular`; o contexto AHA depende de protocolo de repouso acordado. O upsert desse protocolo usa o mesmo espaço diário de FC já existente, com o comportamento de substituição de `rhr_bpm`.

---

## 4. Limites e Serviços Externos

- **Rate limit de login:** máximo **8 tentativas a cada 60s** por `(client_ip, path)` em `/api/owner/login` e `/api/personal/login` (`HTTP 429`).
- **Limites de upload e janela:** laudos PDF/imagem ≤ `16 MB`, `20` páginas e `20` megapixels (timeout 60s); fotos corporais ≤ `15 MB` e `20` fotos por avaliação; consultas de séries Zepp e métricas por intervalo limitadas a `90` dias.
- **Falhas em serviços externos:**
  - *Zepp / Google Health / Hevy:* falhas HTTP/timeouts/401 são capturadas e registradas em `pipeline_run`, `zepp_sync_state` ou `google_health_sync_state` sem sobrescrever snapshots válidos anteriores.
  - *OpenAI / Anthropic / OpenRouter:* falta de chave retorna `HTTP 400`; falha do provedor retorna `HTTP 500` sanitizado sem expor chaves nem corromper dados locais.
