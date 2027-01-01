# PRD.md — Longevidade Hub (`v2.5.0`)

> Documento de referência do produto: o que o **Longevidade Hub** é hoje, para quem serve, o que entra no próximo nível e o que está explicitamente fora de escopo.

---

## 1. O produto

- **Nome:** Longevidade Hub
- **Versão atual unificada:** `2.5.0`
- **Numa frase:** Plataforma web local-first, privada e auditável para consolidar métricas de wearables, exames laboratoriais, idade biológica, treinos, intervenções e contexto clínico em um único painel.
- **Plataforma:** Web responsiva (Desktop `1280px+` e Mobile-first a partir de `375px`), servida localmente por FastAPI (`127.0.0.1:8887`) com suporte a acesso em rede local/remoto via HTTP ou HTTPS (autenticação por senha forte ou PIN opcional de 4 dígitos — ver riscos documentados em [SECURITY.md](SECURITY.md)).

---

## 2. O problema

Dados de saúde e longevidade ficam fragmentados entre aplicativos de wearables (Zepp/Amazfit, Google Health), planilhas ou apps de treino (Hevy), laudos laboratoriais em PDF/imagem, sensores contínuos de glicemia (CGM) e anotações avulsas de suplementação — sem normalização confiável de unidades, sem trilha de proveniência e sem memória histórica organizada para decisões pessoais ou consultas médicas.

---

## 3. Para quem é

- **Proprietário (paciente/titular):** centraliza seus próprios dados, acompanha prontidão e tendências, importa e confere laudos, conduz experimentos pessoais *N-of-1*, consulta o Copiloto de IA sob controle estrito de privacidade e gera relatórios médicos.
- **Personal Trainer (acesso restrito e somente leitura):** acompanha exames laboratoriais, medidas antropométricas e fotografias corporais pelo Portal do Personal (`#personal`) sem acesso a perfil, credenciais, IA, treinos completos ou mutações.
- **Médico (consumidor indireto):** recebe o relatório *Doctor Briefing* (Markdown/PDF) ou pacote portátil de medições exportado pelo proprietário para apoio à consulta clínica.

---

## 4. Capacidades atuais em produção (`v2.5.0`)

As 6 áreas canônicas da aplicação já implementadas:

- **Hoje (`today` / `overview`):** cartões diários (passos, RHR, HRV, sono, VO₂ máximo, pressão arterial), gráficos 7/30/90 dias, `DailyGuidanceCard`, `EnergyCircadianWidget`, `TrainingLoadWidget`, `DailyCheckinCard`, `DailyComplianceWidget` e `ZeppRecoveryPanel`.
  O registro manual sugere a data consultada no fuso do perfil. Uma medição isolada de pressão ou peso aparece com data e origem em Hoje. Os componentes da pressão formam um par quando a proveniência confirma uma única leitura.
  As novas projeções de Google Health e Zepp atribuem a fonte por campo, protegem valores manuais e preservam a cobertura como desconhecida quando faltam evidências.
- **Saúde (`health`):**
  - Exames Laboratoriais (`labs`) com prévia local PDF/imagem + OCR Tesseract, validação de duplicatas/unidades, comparação entre coletas e exportação CSV/ZIP.
  - Biomarcadores Derivados (`biomarkers`): **67 métricas** em 7 módulos (PhenoAge 2018, Light/GOLD BioAge, KDM Age, HOMA-IR/TyG/METS-IR, índices inflamatórios, esteatose/FIB-4, lipídico/renal CKD-EPI 2021, adiposidade).
  - Sono (`sleep`), Passos (`steps`), Linha do Tempo clínica + Context Insights (`timeline`) e Avaliações Físicas com fotos corporais por ângulo (`physical-assessments`).
- **Treinos (`workouts`):** sincronização Zepp + Hevy, séries/repetições, catálogo de 1.300+ exercícios com pareamento semântico e acesso ao Portal do Personal. As análises usam o Hevy para força e o relógio via Zepp para corrida, caminhada e cardio.
- **Intervenções (`interventions`):** pilha de suplementos/hormônios com catálogo customizável, registro diário, trilha de auditoria e experimentos pessoais *N-of-1*. A comparação mostra séries, cobertura, diferença observada e fatores de influência registrados. A estimativa de Welch e o d de Cohen, quando elegíveis, são exploratórios.
- **IA e Copiloto (`ai`):** provedores BYOK (`OpenRouter`, `OpenAI`, `Anthropic`), revisão obrigatória e temporária para chat, análise, suplementos e síntese externa, modos `minimal` e `full` e relatórios estruturados. O histórico de novos envios em modo mínimo guarda apenas metadados.
- **Perfil (`profile`):** perfil clínico/estilo de vida, conexão Google Health API v4 (OAuth 2.0 + Webhooks), credenciais Zepp/Hevy, histórico de pipelines/diagnóstico e gestão de **Acessos** (`access` — contas do Portal do Personal e link compartilhável `#personal`).

---

## 5. Prioridades do Próximo Nível (vNext)

Itens do ciclo de profissionalização e hardening:

- [x] **Segurança e sessões persistentes:** sessões em memória substituídas por persistência em SQLite (`auth_sessions`, Migration 27) com tokens em hash `SHA-256`, revogação explícita e PBKDF2 `600_000` iterações.
- [x] **Remoção de hardcodes pessoais e gestão de acessos:** usuário proprietário via `LONGEVIDADE_OWNER_USERNAME`, fim do seed automático `willian:1234`, remoção de domínio/IP pessoais, correção do downgrade `https: -> http:` com `LONGEVIDADE_PUBLIC_URL` e painel administrativo em **Perfil → Acessos**.
- [x] **Qualidade contínua e automação:** configurados `ruff`, `eslint` e checagens de lint/typecheck no CI (`.github/workflows/ci.yml`).
- [ ] **Dívidas incrementais contínuas:** reduzir gradualmente o baseline do Design System (`audit-baseline.json`), eliminar colunas textuais legadas de API keys em `ai_settings` e limpar warnings legados de lint.

### 5.1 Hub 3.0 — rollout incremental e opcional

Esta implementação acrescenta **Hub 3.0** como modelo selecionável, sem substituir o modelo atual, mudar a versão unificada `2.5.0` ou promover pontuações experimentais a escalas clínicas.

A revisão semanal apresenta até três destaques com evidências por data. O piloto de quatro a seis semanas mede cobertura, uso, compreensão e utilidade antes de uma eventual promoção do layout. [Protocolo e critérios](evolucao-fase-7.md)

- **P0 concluído nesta entrega:** corrige a seleção do histórico da orientação diária para consultar `D−60…D−1`; o construtor do contexto da IA usa a data civil do perfil.
- **P1 em piloto:** prontidão noturna `health-scoring@2.1.1` com baselines e confiança separados. Sono usa duração, tempo acordado, sono profundo e REM; a duração abaixo de 80% da meta recebe curva experimental não linear e as duas noites anteriores geram ajuste decrescente de débito, sem contar a noite atual duas vezes. VFC e FC usam séries comparáveis. A prontidão geral depende dos três sinais objetivos, com disposição e regularidade exibidas como contexto.
- **P2 disponível no modelo opcional:** painel de prontidão, comparações compatíveis, fatores, sparklines, detalhe de método/proveniência e quatro pilares sem nota agregada. A direção visual B · Bio Intelligence organiza a leitura por prontidão, cobertura e valores/origens dos sinais; o widget existente de Energia e ritmo circadiano entra na composição padrão de Hub 3.0, sem alterar seu cálculo. Preferências de dashboard já salvas permanecem intactas.
- **P3 inicial:** calendário mensal/anual de cinco séries, insights determinísticos de HRV/RHR com supressão de repetições, déficit de sono 7/14/30, resumo semanal comparável com Markdown para download manual e check-in existente. Os pontos do calendário abrem o mesmo dia no restante do painel.
- **Reuso P4:** apresenta o painel de longevidade, análise descritiva antes/durante/após intervenções e favoritos dos indicadores elegíveis do Hub, sem combinar PhenoAge, KDM ou biomarcadores em uma nota comum.

Continuam fora do escopo da pontuação experimental a regularidade, a qualidade percebida do sono, SpO₂, pressão arterial, VO₂, laboratórios e composição corporal. O check-in da migração v28 fornece disposição autorreferida e qualidade percebida do sono como registros opcionais. As metodologias, critérios e fontes do piloto estão documentados em [HEALTH_SCORING.md](HEALTH_SCORING.md).

---

### 5.2 Neofuturista

Painel esportivo independente para o proprietário, acessível pelo seletor de modelos da tela Hoje. Reúne indicadores diários, séries por músculo, estatísticas, conexões semanais, evolução, calendário e integrações. A intensidade muscular representa séries registradas nos últimos sete dias. O calendário apresenta sessões já existentes. [Detalhes](neofuturista.md)

## 6. O que NÃO entra (Anti-Escopo)

A IA **não deve** implementar nenhum item abaixo, mesmo que pareça conveniente:

- **Diagnóstico ou prescrição médica automática:** o sistema é estritamente organizacional e informativo; jamais recomendar doses médicas, suspender tratamentos ou simular parecer clínico vinculante.
- **Multi-tenant / SaaS comercial ou migração para banco em nuvem agora:** manter arquitetura local-first com SQLite (`data/longevity.sqlite3`).
- **Aplicativo móvel nativo (iOS/Android):** manter experiência web responsiva a partir de `375px`.
- **Dados fictícios/simulados em produção:** proibido preencher métricas ausentes com defaults ou mock data na UI ou em cálculos clínicos.
- **Envio automático a LLMs sem ação explícita:** chamadas externas de IA exigem gatilho manual e revisão prévia do contexto.

---

## 7. Percursos principais

1. **Rotina diária e sincronização:** proprietário autentica (senha ou PIN de 4 dígitos) → dispara sync Zepp/Google/Hevy (ou depende da tarefa agendada `Longevidade_DailySync`) → confere **Hoje**, registra check-in e marca adesão/suplementos.
2. **Importação auditada de exames:** abre **Saúde → Exames** → envia PDF/imagem local em `POST /api/labs/preview` → revisa/edita na tela → valida duplicatas e unidades em `validate-preview` → confirma (`confirm`), gerando backup atômico antes da gravação.
3. **Acompanhamento com Personal:** proprietário compartilha link `#personal` → personal autentica em `/api/personal/login` (troca obrigatória da senha inicial) → consulta somente exames e avaliações/fotos.
4. **Consulta médica:** proprietário gera *Doctor Briefing* (Markdown/PDF local somente leitura) selecionando exames, eventos e perguntas da consulta.

---

## 8. Regras de negócio inegociáveis

- Em **Rotina → Minha rotina**, o proprietário pode pausar um item até uma data ou até retomar manualmente. A data escolhida é o primeiro dia de volta à rotina, no fuso do perfil. A contagem exclui o item nos dias de pausa e o histórico conserva as tomadas e alterações do plano.

1. **Fuso horário:** `America/Sao_Paulo` como padrão (`APP_TIMEZONE` / `user_profile.timezone`), sem interpolação silenciosa de lacunas em séries temporais.
2. **Transparência epistemológica:** distinguir visual e estruturalmente *Dado Observado* vs *Modelo Matemático* vs *Inferência de IA*.
3. **Ausência ≠ Zero (`no_data` ≠ `0`):** zero real medido é preservado; falta de registro nunca vira `0` nem fallback numérico estático.
4. **Integridade de exames:** toda inserção em `lab_results` preserva `raw_value` e `raw_unit` originais ao lado de `value` e `unit` normalizados via `longevidade.metrics.unit_conversion`.
5. **Motores *fail-closed*:** algoritmos (`Daily Guidance`, `Energy Bank`, `PhenoAge`, `KDM`, `derived_catalog`) recusam imputação silenciosa (`missing_inputs` ou `blocked_reference`).
6. **Segurança antes de mutações em lote:** backup consistente verificado (`src.longevidade.backup`) antes de confirmações de laudos e reconciliações; concorrência coordenada via `file_sync_lock`.
7. **Invariante de filtros clínicos:** contadores de resumo (Hero Bar/KPI) devem corresponder exatamente à quantidade de cartões exibidos quando filtrados.

---

## 9. Critérios de pronto e itens "Por decidir"

### Está pronto quando
- Suítes backend (`pytest`) e frontend (`tsc --noEmit`, `vitest`, `audit:design-system`, `vite build`) passam sem regressão e com isolamento total do banco operacional.
- Fluxos críticos de UI funcionam em `375px` e `1280px` nos temas `dark` e `light`.

### Por decidir (próximos ciclos)
- **Por decidir:** política de retenção e expurgo automático para `ai_insights_history`, `ai_reports` e backups antigos.
- **Por decidir:** adoção opcional de checagem estática de tipos (`mypy`/`pyright`) em `src/` no CI.
