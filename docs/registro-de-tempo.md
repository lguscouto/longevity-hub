# Registro de Tempo — Longevidade Hub

> Documento vivo de rastreabilidade do tempo investido no **Longevidade Hub** (`e:\hermes\longevidade`, nascido como `e:\antigravity\projetos\longevidade` em 28/07/2026) e nos seus repositórios antecessores diretos.
> **Atualização obrigatória:** todo trabalho futuro no projeto deve adicionar uma nova linha na seção [Registro contínuo de trabalhos futuros](#7-registro-contínuo-de-trabalhos-futuros) e atualizar o quadro [Acumulado atual](#acumulado-atual) (regra definida em [`AGENTS.md`](../AGENTS.md) e [`GEMINI.md`](../GEMINI.md)).

---

## Acumulado atual

| Escopo | Corte histórico (`23/12/2026 10:57`) | Entradas futuras registradas | **Total acumulado** |
|---|---:|---:|---:|
| **Longevidade Hub (projeto principal)** | **123h41min** (`123,68 h`) | 3h06min (`3,10 h`) | **126h47min** (`126,78 h`) |
| **Hub + Antecessores Pré-Hub (união sem dupla contagem)** | **129h07min** (`129,11 h`) | 3h06min (`3,10 h`) | **132h13min** (`132,21 h`) |

*Última atualização: `2027-01-01T09:03-03:00` (critério oficial: tempo ativo consolidado com `gap ≤ 15 min`, sem dupla contagem entre agentes/sessões).*

---

## 1. Resumo executivo (corte: `2026-12-23T10:57:25-03:00`)

| Métrica | Valor medido | Observação |
|---|---:|---|
| **Tempo ativo consolidado — Longevidade Hub** | **123h41min (`123,68 h`)** | União de intervalos ativos (Antigravity + Codex), `gap ≤ 15 min` |
| — Antigravity (sessões principais + subagentes) | 88h18min (`88,31 h`) | 88 conversas principais + 24 subagentes (`28/07` a `16/12/2026`) |
| — Codex (threads principais + subagentes + guardian) | 35h23min (`35,39 h`) | 13 threads principais + 13 subagentes + 38 reviews (`08/11` a `19/12/2026`) |
| — Sobreposição Antigravity × Codex descontada | 0,01 h (~0,8 min) | Quase toda a operação alternou entre ferramentas sem paralelismo |
| **Antecessores Pré-Hub** (`E:\projetos\longevidade`, `zepp`) | **5h45min (`5,76 h`)** | 4 conversas Antigravity + clusters Git (`62 + 11 + 5` commits) |
| — Sobreposição Hub × Pré-Hub descontada | 0,33 h (~19,6 min) | Já subtraída no total geral consolidado |
| **Total geral (Hub + Antecessores, sem dupla contagem)** | **129h07min (`129,11 h`)** | **62 dias ativos** (57 no Hub + 5 exclusivos pré-Hub) |
| **Cobertura do histórico Git do Hub** | **100% (38/38 dias, 223/223 commits)** | Zero dias com commit no Hub sem sessão registrada em Antigravity ou Codex |

### Faixa de sensibilidade (efeito do limite de ociosidade)

Como sessões interativas têm pausas curtas enquanto o usuário lê, revisa telas ou formula o próximo pedido, o quadro abaixo expõe o total real medido em três limites de agregação:

| Limite de lacuna (`gap`) | Antigravity (Hub) | Codex (Hub) | **Longevidade Hub (união)** | Pré-Hub (união) | **Total geral (união)** |
|---|---:|---:|---:|---:|---:|
| `gap ≤ 10 min` *(conservador)* | `85,31 h` | `35,18 h` | **120h29min (`120,48 h`)** | `5,12 h` | **125h21min (`125,35 h`)** |
| **`gap ≤ 15 min` *(referência oficial)*** | **`88,31 h`** | **`35,39 h`** | **123h41min (`123,68 h`)** | **`5,76 h`** | **129h07min (`129,11 h`)** |
| `gap ≤ 30 min` *(inclui pausas longas)* | `102,20 h` | `35,77 h` | **137h58min (`137,96 h`)** | `10,44 h` | **147h37min (`147,62 h`)** |

### Indicadores de escala entregues (contexto)

- **Commits no Hub:** `223` (de `2026-07-29T09:35:44-03:00` a `2026-12-19T15:45:15-03:00`), todos do autor `Gustavo`, distribuídos em **38 dias de commit** ao longo de **144 dias corridos** (`29/07` → `19/12/2026`; ou **149 dias corridos** desde `28/07/2026`).
- **Tags e releases:** `27` tags (`v1.0.0` → `v2.5.0`), mais consolidação posterior da `v2.9.0` (`19/12/2026`).
- **Volume atual do repositório:** `1.605` arquivos rastreados (`docs`: 1.007; `frontend`: 320; `tests`: 108; `src`: 85; `backend`: 35; `scripts`: 16; `integrations`: 15; raiz: 15; `.agents`: 2; `.github`: 1; `data`: 1).
- **Entregas formais registradas pelo Codex no Obsidian:** `80` notas em `00 - Sistema/Codex/Entregas/2026/2026-12/` (`11/12` → `19/12/2026`).

---

## 2. Metodologia, fontes auditadas e limitações

### Fontes auditadas em modo somente leitura

1. **Antigravity (`C:\Users\gustavo\.gemini\antigravity\brain\*/.system_generated/logs/transcript.jsonl`):**
   - Cada passo possui timestamp exato em UTC (`created_at`), convertido para `-03:00`.
   - Para evitar falsos positivos causados pelo carregamento automático de `AGENTS.md` em `<user_rules>`, apenas conversas cujas chamadas de ferramenta (`tool_calls`) operam nos caminhos do repositório — `e:\hermes\longevidade` ou o caminho original `e:\antigravity\projetos\longevidade` — ou cujo pedido inicial trata diretamente do app (verificado manualmente) foram incluídas no Hub.
   - Os antecessores `E:\projetos\longevidade`, `E:\antigravity\projetos\zepp` e `E:\projetos\zepp` foram classificados em separado como **Pré-Hub**.
   - A sessão `01d95214` (`28/07`–`29/07/2026`, `4,47 h`) foi corretamente atribuída ao **Hub**, pois criou e realizou os 24 commits iniciais do repositório originalmente em `e:\antigravity\projetos\longevidade` (movido para `e:\hermes\longevidade` em `29/07/2026`).
2. **Codex (`C:\Users\gustavo\.codex\state_5.sqlite` e `thread_history_1.sqlite`):**
   - Threads filtradas exatamente por `cwd = E:\hermes\longevidade` (`64` threads: `13` principais, `13` subagentes, `38` reviews `guardian`; `424` turnos).
   - Verificação de sono/ociosidade do PC: todos os **26 turnos acima de 20 min** foram auditados item a item via `thread_items.created_at_ms`. **25 de 26 turnos** foram execução contínua real (lacuna interna máxima entre `0,5` e `5,2 min`, incluindo o turno de `186,9 min` / `1.487` itens em `13/11/2026`). Apenas o turno de `2026-12-19T13:39:39` (`43,8 min` brutos) continha pausa interna de `23,2 min`, automaticamente reduzida para **`20,6 min` ativos** pelo critério `gap ≤ 15 min`.
   - Dois turnos `inProgress` de `14/12/2026` (`13:04:07` e `15:06:56`), sem `duration_ms` fechado, tiveram suas atividades reais medidas via `thread_items`.
3. **Git (`e:\hermes\longevidade` e repositórios antecessores):**
   - `e:\hermes\longevidade`: `223` commits (`29/07` → `19/12/2026`).
   - `E:\projetos\longevidade` ("Longevidade Blueprint"): `62` commits (`24/07` → `29/07/2026`, autor `Hermes Agent`) + arquivos de fundação datados de `20/07`–`21/07/2026` (`hermes.md`, `ACOMPANHAMENTO_14_DIAS.csv`, `00_LINHA_BASE.md`, `01_PLANO_14_DIAS.md`, `02_GUIA_DE_REGISTRO.md`).
   - `E:\antigravity\projetos\zepp`: `11` commits (`27/07` → `31/08/2026`).
   - `E:\projetos\zepp`: `5` commits (`27/07` → `16/08/2026`).
4. **Obsidian Second Brain (`05 - Diário/` e `00 - Sistema/Codex/Entregas/`):**
   - Verificado para cruzar datas de trabalho anteriores (`25/07`, `27/07`, `28/07`, `29/07`, `31/07` e `11–19/12/2026`) e confirmar as `80` entregas Codex de dezembro.
5. **Claude Code (`C:\Users\gustavo\.claude\transcripts/`):**
   - Apenas 1 arquivo de `154 bytes`, sem relação com o projeto.

### Conversas Antigravity excluídas na triagem

- `1f41eb03` / `51f8a06b` (`23/12/2026 10:57`): a própria sessão atual de auditoria e criação deste arquivo (registrada separadamente na [Seção 7](#7-registro-contínuo-de-trabalhos-futuros)).
- `ea6fcb98` (`23/12/2026 09:39`, `1,5 min`): dúvida pessoal de uso de peptídeos por terceiro (não desenvolvimento).
- `f2824ab2` (`21/11/2026 01:41`, `7,5 min`): consulta apenas ao vault Obsidian sobre exames laboratoriais.
- `0aefda0c` (`18/08/2026 09:49`, `1,5 min`): organização de pasta `Desktop\exames` fora do repositório.

### Limitações explícitas (o que **não** está incluído no total medido)

- **Tempo humano offline:** planejamento mental, leitura de relatórios/PDFs, validação visual manual no navegador fora de turnos de agente e decisões tomadas longe das ferramentas não deixam carimbo de tempo e não foram estimadas artificialmente.
- **Sessões do Hermes Agent sem log local:** o trabalho realizado no `E:\projetos\longevidade` (20–29/07/2026) tem commits Git contabilizados (`62` commits), mas não há banco local de logs de sessão do Hermes para medir o tempo entre o primeiro planejamento de `20/07` e o commit inicial de `24/07`, nem eventuais pausas entre commits.
- **Esforço paralelo bruto vs. tempo de relógio:** o total oficial elimina sobreposições (ex.: subagentes rodando em paralelo ao agente principal). O esforço computacional somado é detalhado na [Seção 3](#3-detalhamento-por-ferramenta-e-volume-computacional).

---

## 3. Detalhamento por ferramenta e volume computacional

| Ferramenta / Camada | Sessões / Threads | Eventos / Turnos | Tempo somado bruto *(inclui paralelismo)* | **Tempo ativo único (`gap ≤ 15 min`)** | Volume de tokens |
|---|---:|---:|---:|---:|---:|
| Antigravity — Principais (Hub) | `88` | `48.801` passos (`579` prompts) | `85,13 h` | `83,94 h` | `57.519.466` in / `790.670.969` cache / `4.953.308` out |
| Antigravity — Subagentes (Hub) | `24` | *(incluído acima)* | `6,04 h` | `4,53 h` | *(incluído acima)* |
| **Antigravity — União Hub** | **`112`** | **`48.801` passos** | **`91,17 h`** | **`88,31 h`** | **`853.143.743` total** |
| Codex — Threads principais (Hub) | `13` | `214` turnos | `35,27 h` *(duration_ms)* | — | — |
| Codex — Subagentes (Hub) | `13` | — | `0,62 h` *(duration_ms)* | — | — |
| Codex — Reviews Guardian (Hub) | `38` | — | `0,19 h` *(duration_ms)* | — | — |
| **Codex — União Hub** | **`64`** | **`424` turnos** | **`36,08 h`** | **`35,39 h`** | **`1.538.968.016` total** |
| **União Hub (AG + Codex)** | — | — | — | **`123,68 h` (123h41min)** | — |
| Antigravity — Antecessores (Pré-Hub) | `4` | `1.779` passos (`40` prompts) | — | `5,76 h` *(com clusters Git)* | — |
| **Total geral (união sem dupla contagem)** | — | — | — | **`129,11 h` (129h07min)** | — |

*(Nota: `Codex — duration_ms` bruto de turnos fechados soma `36,08 h`, com união bruta de turnos de `35,30 h`; usando os carimbos reais de `thread_items` com `gap ≤ 15 min` — que descontam a pausa interna de `23,2 min` em `19/12` e incluem os 2 turnos `inProgress` de `14/12` — o tempo ativo consolidado é `35,39 h`.)*

---

## 4. Evolução mensal (até `2026-12-23T10:57:25-03:00`)

| Mês | Dias ativos (Hub) | Antigravity (Hub) | Codex (Hub) | **Hub (união)** | Pré-Hub | Geral (união) | Commits (Hub) | % do tempo Hub |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Julho/2026 | 3 | 6,90 h | 0,00 h | **6,90 h** (6h54min) | 4,20 h | 10,78 h | 24 | 5,58% |
| Agosto/2026 | 4 | 7,21 h | 0,00 h | **7,21 h** (7h13min) | 1,19 h | 8,40 h | 21 | 5,83% |
| Setembro/2026 | 10 | 24,49 h | 0,00 h | **24,49 h** (24h30min) | 0,36 h | 24,86 h | 34 | 19,80% |
| Outubro/2026 | 11 | 25,80 h | 0,00 h | **25,80 h** (25h48min) | 0,00 h | 25,80 h | 63 | 20,86% |
| Novembro/2026 | 20 | 21,87 h | 18,51 h | **40,37 h** (40h22min) | 0,00 h | 40,37 h | 51 | 32,64% |
| Dezembro/2026 (até 22/12) | 9 | 2,03 h | 16,88 h | **18,90 h** (18h54min) | 0,00 h | 18,90 h | 30 | 15,28% |
| **Total** | **57** | **88,31 h** | **35,39 h** | **123,68 h (123h41min)** | **5,76 h** | **129,11 h (129h07min)** | **223** | **100,00%** |

*(Obs.: a soma das colunas `Pré-Hub` mensais equivale a `5,75 h` por arredondamento individual vs. `5,76 h` exato; no mês de julho, a união `Geral` já desconta a sobreposição de `0,33 h` em `28/07/2026`.)*

---

## 5. Distribuição por fase / marco do projeto

| Fase / Marco | Período | Dias ativos | Antigravity (Hub) | Codex (Hub) | Hub (união) | Pré-Hub | Commits |
|---|---|---:|---:|---:|---:|---:|---:|
| 0. Antecessores Pré-Hub (Blueprint + Zepp) | 20/07/2026 – 27/07/2026 | 4 (pré-Hub) | 0,00 h | 0,00 h | 0,00 h | 2,60 h | 59 (pré-Hub) |
| 1. Fundação React + FastAPI e estabilização (`v0.x`) | 28/07/2026 – 31/08/2026 | 7 (+7 pré) | 14,12 h | 0,00 h | 14,12 h | 2,79 h | 45 (+19 pré) |
| 2. Integrações Zepp, Hevy e Google Health API v4 (`v1.0`–`v1.9.7`) | 01/09/2026 – 30/09/2026 | 10 (+1 pré) | 24,49 h | 0,00 h | 24,49 h | 0,36 h | 34 |
| 3. Sono Circadiano, UX/UI `v2.0`–`v2.4.6`, Perfil e Passos | 01/10/2026 – 31/10/2026 | 11 | 25,80 h | 0,00 h | 25,80 h | 0,00 h | 63 |
| 4. Auditoria, Exames, Hardening `v2.5.0` e Hub 3.0 | 01/11/2026 – 30/11/2026 | 20 | 21,87 h | 18,51 h | 40,37 h | 0,00 h | 51 |
| 5. Fases 0–8, Design Lab, Forma Viva 2.0 e `v2.9.0` | 01/12/2026 – 22/12/2026 | 9 | 2,03 h | 16,88 h | 18,90 h | 0,00 h | 30 |
| **Total** | **20/07/2026 – 22/12/2026** | **57 Hub (+ pré)** | **88,31 h** | **35,39 h** | **123,68 h** | **5,76 h** | **223 (+78 pré)** |

---

## 6. Detalhamento diário completo (64 datas com evidência)

> Critério: tempo ativo consolidado com `gap ≤ 15 min` (fuso `UTC-3`). Datas com `0,00 h` de sessão referem-se exclusivamente a commits únicos isolados em repositórios antecessores pré-Hub (`02/08`, `16/08`).

| Data | AG (Hub) | Codex (Hub) | Hub (união) | Pré-Hub | Geral (união) | Commits | Marco / Primeiro commit do dia |
|---|---:|---:|---:|---:|---:|---:|---|
| 2026-07-24 | — | — | — | 1,00 h | 1,00 h | 0 (+33 pré) | [Pré-Hub] chore: preserve longevity project baseline (+32) |
| 2026-07-25 | — | — | — | 0,85 h | 0,85 h | 0 (+17 pré) | [Pré-Hub] build: pin reproducible Python environment (+16) |
| 2026-07-26 | — | — | — | 0,02 h | 0,02 h | 0 (+4 pré) | [Pré-Hub] fix(ops): unify Windows dashboard startup on project venv (+3) |
| 2026-07-27 | — | — | — | 0,72 h | 0,72 h | 0 (+5 pré) | [Pré-Hub] feat: integrate photo assessment into blueprint (+4) |
| 2026-07-28 | 1,99 h | — | 1,99 h | 1,39 h | 3,26 h | 0 | Sessão sem commit direto (análise, plano, validação ou suporte) |
| 2026-07-29 | 2,49 h | — | 2,49 h | 0,21 h | 2,49 h | 24 | feat: initial commit - Longevidade Hub (+23) |
| 2026-07-30 | 2,43 h | — | 2,43 h | 0,00 h | 2,43 h | 0 | Sessão sem commit direto (análise, plano, validação ou suporte) |
| 2026-08-02 | — | — | — | — | — | 0 (+1 pré) | [Pré-Hub] fix: make health metrics sleep data consistent |
| 2026-08-03 | 1,56 h | — | 1,56 h | — | 1,56 h | 1 | feat: entrega do Longevidade Hub e corrige sync Zepp |
| 2026-08-05 | 2,43 h | — | 2,43 h | — | 2,43 h | 8 | feat: evolucao completa do Longevidade Hub (migracoes, qualidade, ch (+7) |
| 2026-08-08 | 0,54 h | — | 0,54 h | — | 0,54 h | 2 | feat(sleep): add dedicated sleep tab with stacked sleep stages chart (+1) |
| 2026-08-16 | — | — | — | — | — | 0 (+1 pré) | [Pré-Hub] fix(zepp): use Amazfit sleep resting heart rate |
| 2026-08-18 | 2,68 h | — | 2,68 h | — | 2,68 h | 10 | fix(profile): synchronize chronological age automatically from birth (+9) |
| 2026-08-31 | — | — | — | 1,19 h | 1,19 h | 0 (+9 pré) | [Pré-Hub] feat: complete web dashboard, fastapi backend, sleep break (+8) |
| 2026-09-02 | 2,91 h | — | 2,91 h | — | 2,91 h | 0 | Sessão sem commit direto (análise, plano, validação ou suporte) |
| 2026-09-03 | 4,05 h | — | 4,05 h | 0,36 h | 4,42 h | 1 | feat: add Google Cloud credentials link in auth modal, workouts trac |
| 2026-09-13 | 0,49 h | — | 0,49 h | — | 0,49 h | 0 | Sessão sem commit direto (análise, plano, validação ou suporte) |
| 2026-09-20 | 1,51 h | — | 1,51 h | — | 1,51 h | 1 | feat(workouts): integrar API Hevy, catalogo exercises-dataset com GI |
| 2026-09-21 | 0,08 h | — | 0,08 h | — | 0,08 h | 1 | feat(mobile): otimizar responsividade para smartphones e auditar lay |
| 2026-09-22 | 0,99 h | — | 0,99 h | — | 0,99 h | 0 | Sessão sem commit direto (análise, plano, validação ou suporte) |
| 2026-09-24 | 5,15 h | — | 5,15 h | — | 5,15 h | 11 | feat(integrations): migrar para Google Health API v4 com OAuth 2.0 e (+10) |
| 2026-09-25 | 3,63 h | — | 3,63 h | — | 3,63 h | 10 | feat(google-health): implementar GetIdentity, lotes de webhook e enr (+9) |
| 2026-09-28 | 3,24 h | — | 3,24 h | — | 3,24 h | 0 | Sessão sem commit direto (análise, plano, validação ou suporte) |
| 2026-09-30 | 2,44 h | — | 2,44 h | — | 2,44 h | 10 | feat(ai): adicionar persistencia de relatorios, trio de janelas temp (+9) |
| 2026-10-01 | 1,23 h | — | 1,23 h | — | 1,23 h | 2 | feat(sleep): horarios de dormir/acordar, eficiencia combinada e bump (+1) |
| 2026-10-02 | 7,15 h | — | 7,15 h | — | 7,15 h | 38 | feat(ux): implement UX-P1-01..03 quick actions, sync ops and profile (+37) |
| 2026-10-03 | 8,05 h | — | 8,05 h | — | 8,05 h | 14 | feat(ux-ui): complete UX/UI v2.1.0 reaudit master plan (UX_UI_34 to  (+13) |
| 2026-10-04 | 0,77 h | — | 0,77 h | — | 0,77 h | 3 | feat(ux): padronizacao de microcopy brasileira comercial v2.3.0 (UX_ (+2) |
| 2026-10-05 | 1,14 h | — | 1,14 h | — | 1,14 h | 1 | feat(ux): refinamento de dialogos, modais e confirmacoes (UX_UI_65)  |
| 2026-10-06 | 3,80 h | — | 3,80 h | — | 3,80 h | 3 | feat(profile): redesenho do perfil de longevidade, onboarding wizard (+2) |
| 2026-10-11 | 0,77 h | — | 0,77 h | — | 0,77 h | 1 | feat(network): permitir acesso em rede local e atualizar configuraco |
| 2026-10-14 | 0,21 h | — | 0,21 h | — | 0,21 h | 0 | Sessão sem commit direto (análise, plano, validação ou suporte) |
| 2026-10-18 | 0,20 h | — | 0,20 h | — | 0,20 h | 0 | Sessão sem commit direto (análise, plano, validação ou suporte) |
| 2026-10-26 | 2,31 h | — | 2,31 h | — | 2,31 h | 1 | feat(steps): adicionar aba e painel analitico de passos diarios inte |
| 2026-10-31 | 0,16 h | — | 0,16 h | — | 0,16 h | 0 | Sessão sem commit direto (análise, plano, validação ou suporte) |
| 2026-11-03 | 1,86 h | — | 1,86 h | — | 1,86 h | 4 | feat(assessments): redesign visual da comparacao de periodos com fot (+3) |
| 2026-11-06 | 0,18 h | — | 0,18 h | — | 0,18 h | 0 | Sessão sem commit direto (análise, plano, validação ou suporte) |
| 2026-11-07 | 1,75 h | — | 1,75 h | — | 1,75 h | 0 | Sessão sem commit direto (análise, plano, validação ou suporte) |
| 2026-11-08 | 2,18 h | 0,23 h | 2,41 h | — | 2,41 h | 8 | docs: adicionar analise inicial completa, diretrizes AGENTS e govern (+7) |
| 2026-11-09 | 4,80 h | — | 4,80 h | — | 4,80 h | 9 | feat(labs): adicionar script de ingestao do laudo laboratorial de 07 (+8) |
| 2026-11-11 | — | 3,71 h | 3,71 h | — | 3,71 h | 11 | chore: registrar reavaliação e ajustes iniciais de interface (+10) |
| 2026-11-12 | 0,61 h | 2,80 h | 3,39 h | — | 3,39 h | 3 | feat: criar dashboards personalizáveis (+2) |
| 2026-11-13 | — | 4,52 h | 4,52 h | — | 4,52 h | 0 | Sessão sem commit direto (análise, plano, validação ou suporte) |
| 2026-11-15 | — | 0,03 h | 0,03 h | — | 0,03 h | 0 | Sessão sem commit direto (análise, plano, validação ou suporte) |
| 2026-11-16 | 0,18 h | — | 0,18 h | — | 0,18 h | 0 | Sessão sem commit direto (análise, plano, validação ou suporte) |
| 2026-11-17 | 0,17 h | — | 0,17 h | — | 0,17 h | 0 | Sessão sem commit direto (análise, plano, validação ou suporte) |
| 2026-11-22 | 1,94 h | — | 1,94 h | — | 1,94 h | 0 | Sessão sem commit direto (análise, plano, validação ou suporte) |
| 2026-11-23 | 0,32 h | — | 0,32 h | — | 0,32 h | 0 | Sessão sem commit direto (análise, plano, validação ou suporte) |
| 2026-11-24 | 1,35 h | — | 1,35 h | — | 1,35 h | 6 | feat(ui): compacta header mobile com bottom nav e remove sub-abas du (+5) |
| 2026-11-25 | 1,78 h | — | 1,78 h | — | 1,78 h | 5 | feat(google-health): alinha registry, filtros AIP-160 e chunking de  (+4) |
| 2026-11-26 | 2,53 h | — | 2,53 h | — | 2,53 h | 0 | Sessão sem commit direto (análise, plano, validação ou suporte) |
| 2026-11-27 | 1,52 h | — | 1,52 h | — | 1,52 h | 0 | Sessão sem commit direto (análise, plano, validação ou suporte) |
| 2026-11-28 | 0,47 h | 3,38 h | 3,84 h | — | 3,84 h | 2 | feat: consolida hardening, Zepp avançado, docs canônicos e release v (+1) |
| 2026-11-29 | 0,23 h | 2,85 h | 3,08 h | — | 3,08 h | 1 | feat: evolve Hub 3.0 readiness and health workflows |
| 2026-11-30 | — | 1,00 h | 1,00 h | — | 1,00 h | 2 | feat: recalibrate readiness for short sleep (+1) |
| 2026-12-05 | — | 0,41 h | 0,41 h | — | 0,41 h | 2 | feat: filter Google Health data points by source family (+1) |
| 2026-12-06 | — | 0,05 h | 0,05 h | — | 0,05 h | 1 | Corrige envio de campos vazios no registro manual de pressão |
| 2026-12-11 | — | 1,47 h | 1,47 h | — | 1,47 h | 3 | test: prepara linha de base da fase 0 (+2) |
| 2026-12-12 | — | 2,15 h | 2,15 h | — | 2,15 h | 7 | feat: persiste estado de sincronização e protege restauração (+6) |
| 2026-12-13 | — | 2,59 h | 2,59 h | — | 2,59 h | 6 | fix: corrige a apresentação dos dados de saúde e documenta a fase 01 (+5) |
| 2026-12-14 | — | 5,67 h | 5,67 h | — | 5,67 h | 3 | feat: aprimora relatórios clínicos e documenta a validação final (+2) |
| 2026-12-15 | 1,89 h | 1,94 h | 3,84 h | — | 3,84 h | 4 | feat: integra redesign Bio Intelligence/Forma Viva, fallback de peso (+3) |
| 2026-12-16 | 0,14 h | — | 0,14 h | — | 0,14 h | 1 | feat: refina Forma Viva 2.0, alinha sinais noturnos e elegibilidade  |
| 2026-12-19 | — | 2,59 h | 2,59 h | — | 2,59 h | 3 | feat: consolida reconciliacao de saude e prepara v2.9.0 (+2) |

---

## 7. Registro contínuo de trabalhos futuros

### Protocolo obrigatório para registrar cada próximo trabalho

Ao concluir **qualquer** sessão, tarefa, correção, auditoria, redesign, documentação ou manutenção neste repositório (`e:\hermes\longevidade`) — via **Antigravity**, **Codex**, **Claude Code**, **Hermes** ou **trabalho manual** — o agente ou desenvolvedor deve:

1. Medir o intervalo real da sessão usando timestamps verificáveis (`Início` e `Fim` no fuso `-03:00`). Se houver pausas superiores a **15 minutos**, descontar o tempo ocioso e informar o tempo **ativo líquido**.
2. Adicionar uma nova linha **ao final** da tabela abaixo (nunca apagar ou reescrever entradas históricas).
3. Atualizar imediatamente o quadro **[Acumulado atual](#acumulado-atual)** no topo deste arquivo (somando a nova duração ao total do Hub e ao total Hub + Antecessores).
4. Não misturar sessões paralelas como dupla contagem; em caso de sobreposição conhecida com outra ferramenta, registrar a observação na coluna `Notas / Evidência`.
5. Quando a tarefa gerar commit, preencher o hash curto (ex.: `711773b`). Caso contrário, informar `sem commit`.
6. **Privacidade:** nunca registrar segredos, tokens, credenciais ou dados clínicos pessoais neste documento.

### Modelo de linha

```markdown
| # | Data | Início | Fim | Duração ativa | Ferramenta | Tipo | Escopo / Entregáveis | Commit / Refs | Acumulado Hub | Notas / Evidência |
```

### Entradas registradas (após o corte `2026-12-23T10:57:25-03:00`)

| # | Data | Início | Fim | Duração ativa | Ferramenta | Tipo | Escopo / Entregáveis | Commit / Refs | Acumulado Hub | Notas / Evidência |
|---:|---|---|---|---|---|---|---|---|---:|---|
| 1 | 2026-12-23 | 10:57 | 11:03 | 6 min (`0,10 h`) | Antigravity | Documentação / Auditoria | Auditoria completa de logs Antigravity, Codex, Git (Hub + 3 antecessores) e Obsidian; criação de `docs/registro-de-tempo.md`; adição da regra obrigatória em `AGENTS.md`, `GEMINI.md` e link em `README.md`. | sem commit *(pendente)* | **123h47min (`123,78 h`)** | Sessão contínua medida de `2026-12-23T10:57:25-03:00` a `11:03-03:00`. |
| 2 | 2026-12-23 | 11:07 | 11:07 | 1 min (`0,02 h`) | Antigravity | Git / Governança | Commit local das alterações de registro de tempo e regras obrigatórias (`AGENTS.md`, `GEMINI.md`, `README.md`, `docs/registro-de-tempo.md`). | `HEAD` *(commit criado nesta ação)* | **123h48min (`123,80 h`)** | Commit solicitado pelo usuário; arquivos não rastreados pré-existentes preservados fora do staging. |
| 3 | 2026-12-23 | 17:08 | 17:12 | 4 min (`0,07 h`) | Antigravity | Auditoria / Planejamento | Avaliação técnica completa de esforço (horas e tokens) para migração do Longevidade Hub para Rust (inventário real de LOC/dependências/rotas/testes, comparação Cenário Backend Rust vs. Full-Stack Rust/WASM vs. Híbrido PyO3). | sem commit | **123h52min (`123,87 h`)** | Sessão contínua medida de `2026-12-23T17:08:38-03:00` a `17:12-03:00`; somente leitura do código-fonte e atualização deste registro. |
| 4 | 2026-12-27 | 00:56 | 01:23 | 27 min (`0,45 h`) | Codex | Implementação / Validação | Neofuturista, consulta de treinos somente leitura, seis telas, modelo 3D, testes e documentação | sem commit | **124h19min (`124,32 h`)** | Build, 745 testes de backend e teste adicional da rota, 603 testes de frontend, 48 capturas e regressão visual. |
| 5 | 2026-12-27 | 01:23 | 01:36 | 13 min (`0,22 h`) | Codex | Refinamento visual / Validação | Neofuturista, revisão das seis telas, malha anatômica contínua, esfera e gráficos interativos | sem commit | **124h32min (`124,54 h`)** | Comparativo com seis quadros do vídeo, 48 capturas responsivas, 10 cenários de navegador, build e auditoria. |
| 6 | 2026-12-27 | 12:17 | 12:21 | 4 min (`0,07 h`) | Codex | Implementação / Validação | Neofuturista no seletor de modelos de Hoje e remoção do atalho principal | sem commit | **124h36min (`124,61 h`)** | 603 testes Vitest, 42 cenários de navegador, build e auditoria. |
| 7 | 2026-12-27 | 13:37 | 13:39 | 2 min (`0,03 h`) | Codex | Diagnóstico | Conferência do Hevy e do mapa muscular no Neofuturista | sem commit | **124h38min (`124,64 h`)** | Comparação em leitura do conector, SQLite e vínculos de catálogo. |
| 8 | 2026-12-27 | 14:07 | 14:10 | 2 min (`0,03 h`) | Codex | Catálogo / Validação | Vínculos manuais do Hevy e conferência do mapa Neofuturista | sem commit | **124h40min (`124,67 h`)** | Backup, transação e verificação do cálculo do painel. |
| 9 | 2026-12-27 | 14:57 | 15:18 | 21 min (`0,35 h`) | Codex | Implementação / Validação | Vínculos automáticos de exercícios na sincronização Hevy | sem commit | **125h01min (`125,02 h`)** | Pareamento, transação, revisão histórica em leitura, Ruff e 748 testes de backend. |
| 10 | 2026-12-27 | 15:18 | 15:42 | 24 min (`0,40 h`) | Codex | Implementação / Validação | Regra de origem por modalidade nas consultas e painéis de treinos | sem commit | **125h25min (`125,42 h`)** | Conferência em leitura, 749 testes de backend, 603 de frontend, 26 cenários de navegador e build. |
| 11 | 2026-12-27 | 15:45 | 15:47 | 2 min (`0,03 h`) | Codex | Validação | Conferência da Linha do Tempo e do Neofuturista após reinício | sem commit | **125h27min (`125,45 h`)** | Consultas locais em leitura com identificadores coincidentes. Interface exigiu autenticação. |
| 12 | 2026-12-29 | 01:58 | 02:01 | 3 min (`0,05 h`) | Antigravity | Diagnóstico | Investigação de falha `net::ERR_HTTP_RESPONSE_CODE_FAILURE` no acesso remoto ao Hub via agente externo (verificação do middleware em `backend/app/access.py`, resposta HTTP na porta `8887`, firewall, Tailscale e arquitetura de egress proxy do cliente). | sem commit | **125h30min (`125,50 h`)** | Sessão contínua em modo somente leitura (`2026-12-29T01:58-03:00` a `02:01-03:00`); raiz `/` confirmada em HTTP 200 OK. |
| 13 | 2026-12-29 | 02:02 | 02:05 | 3 min (`0,05 h`) | Antigravity | Exportação | Geração de SQLite mínimo isolado em `data/exports/` (ignorado pelo Git) com recorte de 15 dias de sono (`sleep_daily`) e treinos deduplicados (`workouts`, `workout_exercises`, `workout_sets`, `metadata`) via leitura somente leitura do banco operacional. | sem commit | **125h33min (`125,55 h`)** | Leitura `mode=ro` preservando `data/longevity.sqlite3`; `PRAGMA integrity_check = ok` e `foreign_key_check = 0` no artefato gerado. |
| 14 | 2026-12-29 | 02:06 | 02:07 | 1 min (`0,02 h`) | Antigravity | Exportação | Geração do equivalente em Markdown (`data/exports/`, ignorado pelo Git) a partir do SQLite mínimo de 15 dias de sono e treinos. | sem commit | **125h34min (`125,56 h`)** | Leitura somente leitura do recorte de 15 dias; arquivo `.md` verificado em UTF-8. |
| 15 | 2026-12-30 | 09:31 | 10:04 | 33 min (`0,55 h`) | Antigravity | Implementação / Testes / Docs / Git | Planejamento e implementação do servidor MCP local `stdio` (`src/longevidade/mcp/`, SDK oficial `mcp==2.4.1`, 38 tools de leitura + fotos via `ImageContent`, 4 tools de escrita operacional, 5 resources, 4 prompts, modo `--read-only`, `--print-config`), extração de serviços compartilhados (`dashboard_service`, `steps_analytics`, `engine`, `zepp_workout_decoder`), atualização de locks/docs (`docs/MCP.md`, `ARCHITECTURE.md`, `SECURITY.md`, `README.md`), testes unitários/segurança/E2E `stdio` e consolidação em commit/push (com auditoria de exclusão de artefatos locais). | `HEAD` *(commit nesta sessão)* | **126h07min (`126,11 h`)** | Sessão contínua (`09:31` a `10:04-03:00`); Ruff aprovado, versão `2.9.0` consistente, lock `--only-binary=:all:` validado, 749 testes existentes + 6 novos testes MCP (incluindo E2E `stdio` real) aprovados (`755` no total). |
| 16 | 2026-12-30 | 10:05 | 10:18 | 13 min (`0,22 h`) | Antigravity | Diagnóstico / Implementação / UI / Testes / Docs | Verificação de inicialização do servidor local (`:8887`) e implementação da seção do Servidor MCP Local em `#integrations` com toggle de ligar/desligar e modo somente leitura com efeito imediato (`src/longevidade/mcp/settings.py`, `backend/app/routers/mcp_settings.py`, conversão `McpDomainError`→`ToolError`/`ResourceError`, primitiva acessível `ui/Switch.tsx`, `ProfileMcpSection.tsx`, `BioIntelligenceTheme.css`, testes backend/stdio/Vitest/Playwright em `dark`/`light` e `375px`/`1280px`, `docs/API.md`, `docs/MCP.md` e build de produção). | sem commit | **126h20min (`126,33 h`)** | Sessão contínua (`10:05` a `10:18-03:00`); Ruff + 20 testes pytest (MCP + acesso + E2E stdio toggle ao vivo), ESLint, TypeScript, Design System Audit sem regressões, Vitest, Playwright 4/4 (`375px`/`1280px`, `dark`/`light`) e `npm run build` aprovados. |
| 17 | 2026-12-30 | 14:15 | 14:18 | 3 min (`0,05 h`) | Antigravity | Auditoria / Diagnóstico | Verificação do bug de fuso horário em `src/longevidade/ingestion/hevy_client.py` (`normalize_hevy_workout` gravando `start_time` em UTC sem conversão para `America/Sao_Paulo`), impacto secundário de deslocamento duplo na projeção `health_events` (`context/events.py` / `context/backfill.py`), auditoria somente leitura em `data/longevity.sqlite3` (306 sessões Hevy) e verificação de `tests/test_hevy_client.py` e `zepp_importer.py`. | sem commit | **126h23min (`126,38 h`)** | Sessão contínua em modo somente leitura no código e no banco (`mode=ro`) de `2026-12-30T14:15-03:00` a `14:18-03:00`; somente atualização deste registro de tempo. |
| 18 | 2026-12-30 | 14:19 | 14:27 | 8 min (`0,13 h`) | Antigravity | Correção / Testes / Operação | Correção da conversão de fuso horário UTC → fuso do perfil (`America/Sao_Paulo` padrão) em `src/longevidade/ingestion/hevy_client.py` (`_resolve_timezone`, `normalize_hevy_workout`, `sync_hevy_workouts`), atualização e novos testes em `tests/test_hevy_client.py` (incluindo virada de meia-noite UTC e roundtrip `health_events`), backup atômico prévio de `data/longevity.sqlite3`, re-sync das 306 sessões Hevy sob `file_sync_lock` e reconciliação de `health_events` (`backfill_workouts`). | sem commit | **126h31min (`126,51 h`)** | Sessão contínua (`14:19` a `14:27-03:00`); backup `longevity_backup_20261230_142011_889670.zip`, `306/306` sessões Hevy e projeções `health_events` verificadas sem divergências (`PRAGMA quick_check = ok`), `ruff check src backend tests` limpo e `759 passed` no `pytest` completo. |
| 19 | 2026-12-30 | 14:36 | 14:38 | 2 min (`0,03 h`) | Antigravity | Git / Governança | Conclusão nas notas do Obsidian (`Health - Sono 2027.md` e `Health - Linha de Base 2026-12-30.md`), commit e push isolado da correção de fuso do Hevy (`src/longevidade/ingestion/hevy_client.py`, `tests/test_hevy_client.py`, `docs/registro-de-tempo.md`) para `origin/main`. | `HEAD` *(commit criado nesta ação)* | **126h33min (`126,54 h`)** | Alterações pré-existentes fora do escopo preservadas intactas fora do staging. |
| 20 | 2027-01-01 | 08:47 | 08:57 | 10 min (`0,17 h`) | Antigravity | Auth / UI / Testes / Docs | Habilitação do login e das sessões por PIN de 4 dígitos também em acesso remoto (`backend/app/access.py`, `backend/app/routers/workouts.py`), atualização dos avisos em `frontend/src/components/OwnerAccess.tsx`, cobertura de testes (`tests/test_access_boundary.py`, `frontend/src/components/OwnerAccess.test.tsx`), documentação do risco assumido e novo contrato (`docs/SECURITY.md`, `docs/acesso-e-credenciais.md`, `docs/API.md`, `docs/PRD.md`, `docs/ARCHITECTURE.md`, `AGENTS.md`) e rebuild de produção do frontend. | sem commit | **126h43min (`126,71 h`)** | Sessão contínua (`08:47` a `08:57-03:00`); Ruff limpo, `759 passed` no `pytest` completo, ESLint + TypeScript limpos, Vitest (`99` arquivos / `607` testes, com `App.test.tsx` revalidado após contenção de CPU), Design System Audit `WARN` sem regressões e `npm run build` concluído. |
| 21 | 2027-01-01 | 08:58 | 09:00 | 2 min (`0,03 h`) | Antigravity | Operação | Reinício do servidor Uvicorn integrado em `0.0.0.0:8887` (`--no-proxy-headers`, modo rede) para carregar a atualização de autenticação por PIN remoto e o novo bundle `frontend/dist`. | sem commit | **126h45min (`126,74 h`)** | Novo processo validado na porta `8887` com HTTP 200 (`Cache-Control: no-store`), bundle atualizado servido e requisições autenticadas remotas confirmadas nos logs. |
| 22 | 2027-01-01 | 09:00 | 09:01 | 1 min (`0,02 h`) | Antigravity | Git / Governança | Commit e push isolado da habilitação de PIN remoto, testes e documentação (`backend/app/access.py`, `backend/app/routers/workouts.py`, `frontend/src/components/OwnerAccess.tsx`, `frontend/src/components/OwnerAccess.test.tsx`, `tests/test_access_boundary.py`, `docs/SECURITY.md`, `docs/acesso-e-credenciais.md`, `docs/API.md`, `docs/PRD.md`, `docs/ARCHITECTURE.md`, `AGENTS.md`, `docs/registro-de-tempo.md`) para `origin/main`. | `HEAD` *(commit criado nesta ação)* | **126h46min (`126,76 h`)** | Alterações pré-existentes fora do escopo (inclusive os hunks de MCP em `docs/API.md`) preservadas fora do staging. |
| 23 | 2027-01-01 | 09:02 | 09:03 | 1 min (`0,02 h`) | Antigravity | Git / Governança | Commit e push isolado da seção e controles ao vivo do Servidor MCP Local (`src/longevidade/mcp/*`, `backend/app/routers/mcp_settings.py`, `backend/app/main.py`, `frontend/src/components/ui/Switch.tsx`, `ProfileMcpSection`, `ProfileIntegrationsSection`, `BioIntelligenceTheme.css`, testes backend/Vitest/Playwright, `docs/API.md`, `docs/MCP.md` e `docs/registro-de-tempo.md`) para `origin/main`. | `HEAD` *(commit criado nesta ação)* | **126h47min (`126,78 h`)** | Artefatos locais não rastreados (`.codex-attachments/`, `design-lab/`, `docs/auditoria-visual/evidencias/`, `test-results/`, `=`) preservados fora do staging. |

---

## 8. Como reauditar os números históricos

O levantamento inicial até `2026-12-23T10:57:25-03:00` é reproduzível a partir das fontes locais (somente leitura):

- Histórico Git de `e:\hermes\longevidade` (`git log --all --reverse --format="%H|%aI|%an|%s"`).
- Repositórios antecessores: `E:\projetos\longevidade`, `E:\antigravity\projetos\zepp` e `E:\projetos\zepp`.
- Logs de sessão Antigravity: `C:\Users\gustavo\.gemini\antigravity\brain\<id>\.system_generated\logs\transcript.jsonl`.
- Bancos Codex: `C:\Users\gustavo\.codex\state_5.sqlite` (`threads`) e `thread_history_1.sqlite` (`thread_turns`, `thread_items`).
- Entregas Codex no Obsidian: `00 - Sistema/Codex/Entregas/2026/2026-12/`.
