# API.md — Longevidade Hub (`v2.5.0`)

> Contrato completo da API REST FastAPI (**136 caminhos HTTP** em 27 routers + `access.py` + `main.py`).
>
> **Base local:** `http://127.0.0.1:8887` (prefixo `/api`) | **Proxy Dev (Vite):** `http://127.0.0.1:8886/api` | **OpenAPI ao vivo (autenticado):** `/docs`, `/openapi.json`.

---

## 1. Formato de Dados e Erros

- **Formato padrão:** `application/json` UTF-8. Exceções: `multipart/form-data` (uploads de laudos, CSV de CGM e fotos), `image/*`, `application/pdf`, `application/zip`, `text/csv` e `text/html` (callback OAuth).
- **Formato real de erro (FastAPI):**
  - Erros de negócio/auth/validação manual: `{"detail": "Mensagem descritiva em pt-BR"}` (`HTTPException`).
  - Erros de validação Pydantic: `422` com `{"detail": [{"loc": [...], "msg": "...", "type": "..."}]}`.
  - Status usados: `200`/`201`, `400`, `401` (sem sessão), `403` (origem inválida, PIN fora de loopback ou troca inicial remota sem sessão), `404`, `409` (duplicata/conflito), `413` (arquivo > limite), `422`, `429` (rate limit login), `500`, `503`.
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
| `POST` | `/api/owner/login` | Público | Autentica proprietário (`LONGEVIDADE_OWNER_USERNAME` + senha ≥ 12 chars ou PIN local 4 dígitos estritamente em loopback HTTP) |
| `GET` | `/api/owner/session` | Público | Valida cookie `longevidade_owner` (retorna `authenticated`, `username`, `is_local_pin`, `public_url`) |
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
| `GET` | `/api/pipeline-runs` | Proprietário | Histórico sanitizado de execuções de sincronização (`?limit=20`) |
| `GET` | `/api/quality/daily` | Proprietário | Diagnóstico de qualidade e cobertura observacional diária |
| `GET` | `/api/daily-guidance` | Proprietário | Orientação diária *fail-closed* baseada em HRV, RHR, sono e check-in |
| `GET` | `/api/energy-circadian` | Proprietário | Energy Bank e janelas circadianas |
| `GET` | `/api/correlations` | Proprietário | Correlações longitudinais |

### 3.2 Perfil, Check-ins, Métricas e Passos
| Método | Caminho | Quem | Finalidade |
|---|---|---|---|
| `GET`, `POST` | `/api/profile` | Proprietário | Consulta ou atualiza `user_profile (id=1)` e contexto clínico |
| `POST` | `/api/profile/onboarding-complete` | Proprietário | Marca `onboarding_completed = 1` |
| `GET` | `/api/checkins` | Proprietário | Lista check-ins subjetivos diários |
| `GET`, `PUT` | `/api/checkins/{date_ref}` | Proprietário | Consulta ou grava check-in da data `YYYY-MM-DD` |
| `GET`, `POST` | `/api/metrics` | Proprietário | Consulta séries (`?days=` ou `start_date`/`end_date` ≤ 90 dias) ou faz upsert diário com proveniência |
| `GET` | `/api/steps/analytics` \| `/api/metrics/steps/analytics` | Proprietário | Analítica detalhada de passos diários/horários |
| `GET` | `/api/metrics/sync/status` \| `/api/sync/status` | Proprietário | Estado atual da sincronização em andamento |
| `POST` | `/api/metrics/sync/zepp` \| `/api/v1/sync/zepp` | Proprietário | Executa sincronização Zepp (+ ingestão local) sob `file_sync_lock` |
| `POST` | `/api/metrics/sync/all` \| `/api/sync/all` | Proprietário | Sincronização combinada Zepp + Google Health |

### 3.3 Zepp e Google Health API v4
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
| `GET`, `POST` | `/api/n-of-1` | Proprietário | Lista ou cria experimento N-of-1 (Welch *t*, *Cohen's d*, *p-value*, aderência, mudanças simultâneas) |
| `GET`, `POST` | `/api/supplements` | Proprietário | Lista pilha ativa ou cadastra suplemento/hormônio (+ catálogo opcional) |
| `POST`, `PUT` | `/api/supplements/update` | Proprietário | Atualiza composto e grava trilha em `supplement_audit_logs` |
| `GET` | `/api/supplements/audit-logs` | Proprietário | Histórico de alterações na pilha |
| `GET`, `POST` | `/api/supplements/catalog` | Proprietário | Lista ou cadastra itens personalizados no catálogo |
| `DELETE` | `/api/supplements/catalog/{item_id}` | Proprietário | Remove item personalizado do catálogo |
| `GET` | `/api/supplements/logs/{date_str}` | Proprietário | IDs marcados como tomados na data |
| `POST` | `/api/supplements/toggle` | Proprietário | Alterna tomada diária |
| `POST` | `/api/supplements/analyze-ai` | Proprietário | Parecer de IA sobre a pilha ativa |
| `DELETE` | `/api/supplements/{supplement_id}` \| `POST /api/supplements/delete` | Proprietário | Remove composto com auditoria |
| `POST` | `/api/compliance` | Proprietário | Registra os 4 pilares diários (`0..100%`) |
| `GET` | `/api/compliance/history` | Proprietário | Histórico de conformidade |

### 3.6 Treinos e Avaliações Físicas
| Método | Caminho | Quem | Finalidade |
|---|---|---|---|
| `GET` | `/api/workouts` | Proprietário | Lista sessões Zepp/Hevy |
| `GET` | `/api/workouts/summary` | Proprietário | Resumo agregado de volume, frequência e carga |
| `GET` | `/api/workouts/hevy/status` | Proprietário | Status de configuração Hevy |
| `POST` | `/api/workouts/hevy/credentials` | Proprietário | Salva `HEVY_API_KEY` no cofre |
| `POST` | `/api/workouts/hevy/sync` | Proprietário | Sincroniza treinos da API Hevy |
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
| `POST` | `/api/context/explain/synthesize` | Proprietário | Síntese explicativa via IA |
| `POST` | `/api/context/feedback` | Proprietário | Registra feedback do usuário (`insight_feedback`) |
| `GET`, `POST` | `/api/context/associations` \| `/api/context/associations/recompute` | Proprietário | Consulta ou recalcula `personal_associations` |
| `GET`, `POST` | `/api/context/change-points` \| `/api/context/change-points/detect` | Proprietário | Lista ou detecta `metric_change_points` |
| `GET` | `/api/context/before-after/{intervention_id}` | Proprietário | Comparação antes/depois de intervenção |
| `GET` | `/api/context/n-of-1/{experiment_id}/confounders` | Proprietário | Balanço de confundidores para experimento N-of-1 |
| `POST` | `/api/context/confounders/balance` | Proprietário | Análise customizada de confundidores |
| `POST` | `/api/ai/context-preview` | Proprietário | Prévia exata do provedor, prompt e contexto + `review_hash` SHA-256 (sem chamar LLM) |
| `GET`, `POST` | `/api/ai/settings` | Proprietário | Lê/grava provedor, modelo, `privacy_mode` (`minimal`/`full`) e chaves no cofre (retorno mascarado) |
| `POST` | `/api/ai/test-connection` | Proprietário | Testa conectividade com provedor de IA |
| `POST` | `/api/ai/generate-insights` \| `chat` \| `analyze-supplements` | Proprietário | Executa análise/chat/parecer usando o `review_hash` revisado e grava histórico |
| `GET` | `/api/ai/history` \| `reports` \| `reports/latest` \| `reports/{report_id}` | Proprietário | Histórico de interações e relatórios de IA persistidos |
| `GET` | `/api/reports/measurements-export` | Proprietário | ZIP portátil UTF-8 (`manifest.json`, `LEIA-ME.txt`, JSONs; sem fotos nem segredos) |
| `GET` | `/api/reports/doctor-briefing/options` | Proprietário | Opções de exames elegíveis e eventos para seleção no relatório |
| `GET`, `POST` | `/api/reports/doctor-briefing` \| `/api/reports/doctor-briefing/pdf` | Proprietário | Gera *Doctor Briefing* em Markdown ou PDF em memória (`Cache-Control: no-store`, ≤ 10 perguntas de ≤ 300 chars) |

---

## 4. Limites e Serviços Externos

- **Rate limit de login:** máximo **8 tentativas a cada 60s** por `(client_ip, path)` em `/api/owner/login` e `/api/personal/login` (`HTTP 429`).
- **Limites de upload e janela:** laudos PDF/imagem ≤ `16 MB`, `20` páginas e `20` megapixels (timeout 60s); fotos corporais ≤ `15 MB` e `20` fotos por avaliação; consultas de séries Zepp e métricas por intervalo limitadas a `90` dias.
- **Falhas em serviços externos:**
  - *Zepp / Google Health / Hevy:* falhas HTTP/timeouts/401 são capturadas e registradas em `pipeline_run`, `zepp_sync_state` ou `google_health_sync_state` sem sobrescrever snapshots válidos anteriores.
  - *OpenAI / Anthropic / OpenRouter:* falta de chave retorna `HTTP 400`; falha do provedor retorna `HTTP 500` sanitizado sem expor chaves nem corromper dados locais.
