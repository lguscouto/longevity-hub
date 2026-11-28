# Guia Completo de Extração de Dados da API Zepp / Amazfit (Huami)

**Data da pesquisa:** 26/11/2026  
**Escopo:** Auditoria do estado atual do **Longevidade Hub** (esquema v24), inspeção estrutural dos snapshots locais (`integrations/zepp/data/`), pesquisa aprofundada em código-fonte de repositórios open-source no GitHub e revisão da documentação oficial da **Zepp Open Platform** (`devopen.zepp.com` / `zepp-health/rest-api`) e do **Zepp OS** (`docs.zepp.com`).  
**Privacidade:** Nenhum valor pessoal de saúde, identificador de conta, token, número de série ou coordenada geográfica foi incluído neste documento.

---

## 1. Resumo Executivo: É Possível Extrair Mais Informações da API do Zepp?

**Sim — há um volume expressivo de informações adicionais que podem ser extraídas imediatamente**, divididas em **quatro frentes práticas**:

1. **Dados que já estão salvos localmente nos JSONs do projeto, mas ainda não são decodificados ou persistidos no banco:**
   - **Passos minuto a minuto e por hora** (matriz binária `band_data.data` de 11.520 bytes/dia = 1.440 min × 8 bytes, onde o byte de offset `2` reproduz com 100% de exatidão o total diário de passos).
   - **Zonas de Frequência Cardíaca por treino** (`heart_range` já presente em **99,6%** dos resumos em `workout_history.json`, sem precisar de chamadas extras).
   - **Séries e repetições de musculação no índice** (`strength_training_group`, `total_group`, tempo de descanso entre séries e tempo ativo vs. pausado).
   - **Métricas avançadas de sono** (`obt`/`ebt` entrada e saída da cama, `is` latência para dormir, `lb` permanência na cama após acordar, eficiência do sono derivada, `odd_stage` cochilos diurnos e `slp.rhr` FC de repouso direta do sono).
   - **Biomecânica de corrida, potência, elevação em alta precisão (cm + DEM), recordes pessoais (`pb`), natação (`swolf`, braçadas) e progresso do Zepp Coach** nos ~170 campos de `workout_history.json`.
   - **Série temporal intradiária/noturna de SpO₂** (`spo2.json` / `spo2_all.json` com flag `isAuto`), limites personalizados de FC das zonas **PAI** e janela de expiração de 7 dias (`activityScores` / `nextActivityScores`), índice de apneia em prontidão (`ahiScore` / `ahiBaseline`) e limiar de sobretreinamento (`wtlSumOverreaching`).

2. **Correção de 4 bloqueios/defeitos de contrato no coletor e importador atuais:**
   - **`workout_details` bloqueado para não-corridas:** o coletor chama `/v1/sport/{walking|strength|ride}/detail.json` (que retorna HTTP 404), quando a API Zepp exige a rota universal fixa `/v1/sport/run/detail.json?trackid=<id>&source=<source>` para **qualquer modalidade** (caminhada, musculação, ciclismo, natação). Isso hoje trava a fila de detalhes nos primeiros 25 itens.
   - **Fluxo `Food` (Nutrição) apontando para superfície errada:** está configurado em `/users/{id}/events`, mas o diário alimentar real do Zepp reside em `/v2/users/me/events?eventType=Food` **sem `subType`**.
   - **Escala `10x` do Training Effect (`te` e `anaerobic_te`):** a API entrega `32` para representar `3.2` (escala `0.0–5.0`); o importador atual grava o inteiro `32` sem dividir por `10.0` e descarta `anaerobic_te`.
   - **Filtro de titular da balança (`memberId == "-1"`) e separação de VO₂ Max:** `weightRecords` pode retornar pesagens de familiares na mesma balança se não filtrar `memberId`, e `vo2_max` mistura `vo2_max_run` com `vo2_max_walking`.

3. **Novos endpoints da API privada Huami/Zepp ainda não consultados pelo projeto:**
   - **`GET /sport/config/muscle`** (com headers `lang: pt_BR`, `cv: 151871_10.4.0`, `vn: 10.4.0`): catálogo oficial dinâmico com **mais de 1.000 exercícios de musculação** (`actionType` → nome em português + músculos primários e secundários).
   - **`GET /users/{id}/devices`**: inventário de relógios/pulseiras/anéis vinculados, modelo comercial, firmware, bateria e status ativo.
   - **`GET /users/{id}/gears`**: controle de tênis e bicicletas vinculados aos treinos via `gearId`.
   - **`GET /v1/user/manualData.json`**, **`GET /huami.health.getUserInfo.json`**, **`DailyHealth/summary`** (metas diárias e minutos de queima de gordura), **`single_stress`**, **`hrv_sdnn/real_data`** e **composição corporal completa por bioimpedância (BIA)** (11+ métricas automáticas caso uma balança inteligente Zepp/Xiaomi seja usada).
   - **Autenticação Web (`com.huami.webapp`) sem proxy MITM/HAR:** renovação direta de `apptoken` sem desconectar o aplicativo Zepp no celular.

4. **Canais oficiais complementares (`api-open.zepp.com` OAuth2 e Zepp OS):**
   - A **Zepp Open Platform** oficial permite baixar arquivos `.FIT` originais de 1 Hz (com campos proprietários `total_muscle_load`, `total_cardiac_load`, `total_exertion_load`, `threshold_speed`) e **enviar planos de treino estruturados para o relógio** (`POST /users/-/workouts` v2.0.0), mas **não substitui** a API privada porque não expõe RMSSD, Readiness, BioCharge real, curva de estresse 24h, ODI noturno nem frequência respiratória.

---

## 2. Panorama Atual da Integração no Longevidade Hub

Após as migrações `v21–v24` (documentadas em `docs/integracao-zepp-implementacao.md`), o Longevidade Hub já opera um pipeline robusto com 23 fluxos mapeados:

| Camada | O que o Longevidade Hub já extrai e persiste hoje |
|---|---|
| **`daily_metrics`** | Passos, calorias ativas, minutos de sono (profundo, leve, REM, acordado), início/fim, `sleep_score`, despertares (`wc`), RHR, FC média, HRV diária (`hrv_ms` com `hrv_method`/`hrv_source`), Readiness + JSON de componentes, BioCharge inicial/final, PAI diário/total/zonas, estresse diário resumido, SpO₂ (média/mín/máx/contagem), ODI e queda OSA, frequência respiratória média, `skin_temp_delta_c`, carga de treino (diária, acumulada, faixa ótima), `vo2_max` + data da medição, peso e IMC. |
| **`health_data_points`** | Séries temporais granulares de `hrv_rmssd`, `heart_rate_band` (1.440 min), `heart_rate_event`, `respiratory_rate` (1.440 min), `body_battery` (`total`, `physical`, `mental`) e `all_day_stress`. |
| **`zepp_events`** | Episódios de sono com hipnograma (`stage`), detalhes decodificados de alguns treinos (`workout_detail`), eventos `spo2_odi`, `spo2_osa`, `lactate_threshold`, `charge_insight` e `nutrition`. |
| **`workouts`** | Resumo básico de treinos (`category`, `activity_type`, `duration_min`, `calories`, `distance_km`, `avg_hr`, `max_hr`, `training_effect`, `steps`, `city`, `device`) + payload original preservado em `raw_json`. |

---

## 3. Quatro Problemas Críticos Encontrados que Bloqueiam Dados Já Disponíveis

Antes mesmo de adicionar novos endpoints, a auditoria cruzada entre os snapshots locais e o código de referência do `lingcang728/ZeppBridge` e `DhavalBhimani44/zepp-mcp` revelou quatro ajustes que destravam grande volume de dados:

### 3.1. Rota incorreta em `workout_details` (bloqueando musculação, caminhada e ciclismo)
- **Onde ocorre:** `integrations/zepp/scripts/fetch_zepp_data.py` mapeia `sport_by_type = {1: "run", 6: "walking", 8: "run", 9: "ride", 10: "ride", 52: "strength"}` e chama `/v1/sport/{sport}/detail.json`.
- **Fato técnico verificado:** Assim como `/v1/sport/run/history.json`, a rota de detalhes na nuvem Huami/Zepp usa **sempre o segmento fixo `run`**:
  ```http
  GET /v1/sport/run/detail.json?trackid=<trackid>&source=<source>
  ```
  Qualquer outro slug (`walking`, `strength`, `ride`, `swimming`) retorna **HTTP 404**.
- **Impacto observado nos snapshots locais:** 100% dos treinos `run` consultados completaram com sucesso (`status = complete`), enquanto 100% dos treinos `walking` e `strength` falharam com `detail_fetch_failed` e permaneceram presos em `pending[:25]`, impedindo que os mais de 1.000 treinos restantes (incluindo centenas de sessões de musculação com séries, cargas e FC por série) tivessem seus detalhes baixados.

### 3.2. Superfície incorreta e `subType` obrigatório no fluxo `Food` (Alimentação)
- **Onde ocorre:** `zepp_health.py` declara `"food": ("Food", None)` em `USER_EVENT_PRESETS` (`/users/{id}/events`) e `cmd_events` exige `--subtype` não nulo para `/v2/users/me/events`.
- **Fato técnico verificado (`ZeppBridge` + `lcanis/zepp-food-extractor`):** O registro alimentar por foto/IA do app Zepp é servido exclusivamente em:
  ```http
  GET /v2/users/me/events?eventType=Food&from=<ms>&to=<ms>&limit=1000&reverse=1
  ```
  **Sem o parâmetro `subType`**. Enviar `subType` inventado ou consultar `/users/{id}/events` retorna lista vazia (`items: []`), gerando falso negativo mesmo quando o usuário registra refeições no app.

### 3.3. Escala `10x` de `te` (Training Effect Aeróbico) e ausência de `anaerobic_te`
- **Onde ocorre:** `src/longevidade/ingestion/zepp_importer.py` converte `te` com `int(float(item.get("te")))`.
- **Fato técnico verificado:** A API Zepp armazena `te` e `anaerobic_te` multiplicados por **10** (ex.: `32` significa `3.2` na escala fisiológica `0.0–5.0`). Sem dividir por `10.0`, um efeito de treino moderado (`2.5`) é salvo como `25`, e o efeito anaeróbico (`anaerobic_te`, populado em centenas de treinos locais) é ignorado.

### 3.4. Filtragem de `memberId` na balança e separação de `VO2_max`
- **Balança compartilhada:** `GET /users/{id}/members/-1/weightRecords` pode devolver registros de outros membros da família cadastrados na balança (`memberId` positivo). É necessário aceitar apenas `memberId` ausente/nulo ou `"-1"` / `-1`, além de validar consistência aritmética ` IMC ≈ peso / (altura/100)² `.
- **VO₂ Max por modalidade:** O endpoint `WatchSportStatistics/VO2_MAX` retorna campos distintos `vo2_max_run` e `vo2_max_walking`. Colapsá-los sem registrar a modalidade mistura estimativas de corrida e caminhada.

---

## 4. Informações Já Presentes nos Snapshots Locais e Ainda Não Extraídas

A tabela abaixo lista dados **comprovadamente presentes** nos payloads já baixados pelo coletor local e que podem ser extraídos offline (zero novas requisições HTTP):

| Domínio | Fonte / Campo no JSON | O que entrega | Verificação Técnica / Regra de Decodificação |
|---|---|---|---|
| **Passos por minuto e por hora** | `band_data.json` → `data[].data` (Base64, 11.520 bytes/dia) | Curva de passos minuto a minuto (1.440 min), passos por hora (24h), tempo sedentário vs. ativo | Com `byteLength=8`, cada minuto ocupa 8 bytes (`1440 × 8 = 11520`). O **byte de offset `2`** (`raw[i*8 + 2]`) é a contagem exata de passos do minuto — a soma dos 1.440 minutos bate 100% com `summary.stp.ttl` em todos os dias ativos testados. |
| **Atividade diária e blocos ativos** | `band_data.json` → `summary.stp` (`dis`, `wk`, `rn`, `stage[]`) | Distância diária total (`m`), minutos caminhando/correndo, períodos contínuos de atividade com cadência | `stage[]` traz `{start, stop, mode, step, dis}` em minutos desde a meia-noite local (`mode 3` = caminhada ~95 spm, `mode 4` = corrida ~150 spm). **Atenção:** ignorar `stp.runDist` (semântica não verificada; representa ~80% de `dis` mesmo em dias sem corrida). |
| **Latência, eficiência e janela de cama do sono** | `band_data.json` → `summary.slp` (`obt`, `ebt`, `is`, `lb`, `usrSt`, `usrEd`) | Horário que deitou (`obt`), levantou (`ebt`), latência para adormecer (`is`, min), tempo na cama após acordar (`lb`, min) e eficiência do sono (%) | Identidades matemáticas exatas confirmadas: `st == obt + is`, `ebt == ed + lb` e `lt + dp + dt + wk == (ed - st)/60`. `obt` e `ebt` são minutos relativos à meia-noite da data de despertar (negativos antes da 00:00). Eficiência derivada: `sono_total / (ebt - obt) × 100`. |
| **Cochilos diurnos (Naps) e RHR do sono** | `band_data.json` → `summary.slp` (`odd_stage[]`, `rhr`) | Contagem e duração de cochilos diurnos por estágio; FC de repouso do sono mesmo sem Readiness | `odd_stage` usa os mesmos códigos de `stage` (`4`=leve, `5`=profundo, `7`=acordado, `8`/`11`=REM), separado do sono noturno principal. `slp.rhr` iguala `readiness.sleepRHR` e cobre dias anteriores ao suporte de Readiness. |
| **Zonas de FC por treino (Zona 1–5)** | `workout_history.json` → `summary[].heart_range` | Tempo exato (segundos e %) em cada uma das zonas de FC personalizadas do relógio em **quase 100% dos treinos** | String `segundos,bpm_superior;...` (6 faixas). Soma dos segundos reproduz `run_time`. Essencial para monitorar volume semanal de **Zona 2** e **Zona 5 (VO₂ Max)** sem baixar `detail.json`. |
| **Musculação estruturada** | `workout_history.json` (`strength_training_group`, `total_group`, `restTimeBetweenGroupsWithMillis`) + `detail.lap` | Séries, repetições por exercício (`actionType`), carga (`kg`/`lb`), volume total (`kg`), duração da série, FC média por série e descanso | No histórico, `strength_training_group` é JSON `[{"actionType": int, "count": int}]` (inclui edições feitas no app Zepp; ler apenas quando `type == 52` ou `total_group > 0`, pois corridas podem herdar lixo residual). No `detail.lap` (62 colunas), `col[21]`=carga, `col[22]`=reps, `col[23]`=unidade (`0`=kg, `1`=lb, `-1`=peso corporal/kg), `col[28]`=`actionType`, `col[4]`=FC média, `col[15]`=kcal, `col[43]`=duração ms. Reconciliar via LCS (`ZeppBridge`). |
| **Tempo em movimento vs. pausa** | `workout_history.json` (`exerciseTimeWithMillis`, `pauseTimeWithMillis`, `totalTimeWithMillis`) + `detail.pause` | Tempo real em exercício, tempo pausado e histórico de pausas automáticas/manuais | Identidade exata: `totalTimeWithMillis == exerciseTimeWithMillis + pauseTimeWithMillis`. Ritmo (pace) deve usar sempre o tempo em movimento. |
| **Carga, TE Anaeróbico, Potência e Biomecânica** | `workout_history.json` (`exercise_load`, `anaerobic_te`, `average_power`, `max_power`, `averageGct`, `averageVo`, `avgVertStrideRatio`, `avgEquivPace`) | Carga individual do treino (TL/EPOC), efeito anaeróbico (0–5), potência em Watts, tempo de contato com o solo (ms), oscilação vertical (mm) e razão vertical (%) | `te` e `anaerobic_te` divididos por `10.0`; `avgVertStrideRatio` dividido por `10.0`; `avgEquivPace` já vem em `s/km` (pace ajustado/equivalente), enquanto `avg_pace` vem em `s/m`. |
| **Altimetria barométrica vs. DEM e Clima** | `workout_history.json` (`elevationGain`, `elevationLoss`, `add_info.adjust_dem_altitude`, `avg_temperature`, `weatherInfo`) | Ganho/perda de elevação com precisão decimal, altimetria corrigida por modelo digital de terreno (DEM) e temperatura do treino | `elevationGain`, `elevationLoss`, `highestAltitude`, `lowestAltitude` e `equivDistance` estão em **centímetros (`÷ 100`)**, enquanto `altitude_ascend`/`avg_altitude` estão em metros inteiros. Sentinelas: `-20000` para altitude e `-100` para ganho/perda. |
| **Natação, Pular Corda, Multiesporte e Zepp Coach** | `workout_history.json` (`swolf`, `total_strokes`, `swim_pool_length`, `rope_skipping_count`, `pb`, `parent_trackid`, `child_list`, `runningProgram`, `dailyScore`) | Eficiência aquática SWOLF, braçadas por estilo, saltos contínuos, recordes pessoais da sessão, triatlo/multiesporte e aderência ao plano Zepp Coach | Planos ativos do **Zepp Coach** não têm endpoint próprio (22 rotas sondadas retornam 400/404), mas preenchem `runningProgram`, `runningType`, `dailyPlanFinished` e `dailyScore` em cada treino realizado. |
| **Série temporal de SpO₂ e detalhes OSA/ODI** | `spo2.json`, `spo2_all.json`, `spo2_odi.json`, `spo2_osa.json` | Curva temporal de SpO₂ (automática `isAuto` vs. manual), FC no momento da dessaturação OSA (`extra.hr`), score respiratório noturno (`score`) e horas monitoradas (`cost / 3600`) | `spo2.extra` e `spo2_osa.extra` são strings JSON aninhadas dentro do JSON externo. Em `spo2_odi`, `odi == odiNum / (cost / 3600)`. |
| **PAI avançado, Overreaching e AHI** | `pai.json`, `training_load.json`, `readiness.json`, `charge_insight.json` | Limiares de FC das zonas PAI (`low/medium/highZoneLowerLimit`), decaimento de 7 dias (`activityScores`/`nextActivityScores`), teto `wtlSumOverreaching`, `ahiScore`/`ahiBaseline` e vínculo BioCharge ↔ `trackId` | Em `readiness.json`, descartar `phyBaseline` e `mentBaseLine` (duplicam `phyScore`/`mentScore` em 100% dos registros auditados no `ZeppBridge`) e filtrar sentinela `255`. |

---

## 5. Novos Endpoints da API Privada Huami/Zepp Disponíveis para Coleta

Estes endpoints já foram validados em código aberto (`ZeppBridge`, `zepp-mcp`, `ha-zepp`, `SmartScaleConnect`, `zepp-health-cli`) sobre o mesmo host regional (`https://api-mifit-*.zepp.com`) usando o mesmo `apptoken`:

### 5.1. Catálogo Completo de Exercícios e Músculos em Português (`GET /sport/config/muscle`)
Resolve definitivamente os códigos numéricos `actionType` (tanto a tabela clássica `0..130` quanto os mais de **1.000 exercícios de firmwares novos `1001..10067`**):
- **Rota:** `GET /sport/config/muscle`
- **Headers obrigatórios (descoberta crítica `#163` no ZeppBridge):**
  - `lang: pt_BR` (o idioma é controlado pelo header HTTP `lang`, não por query param!)
  - `cv: 151871_10.4.0` e `vn: 10.4.0` (**sem um `cv` moderno, o servidor devolve apenas ~125 exercícios antigos; com ele, devolve o catálogo completo de 1.000+ exercícios!**)
- **Campos retornados por item:**
  - `actionType` (int): código exato usado em `strength_training_group` e na coluna 28 de `detail.lap`.
  - `actionName` (str): nome oficial do exercício em Português.
  - `mainPositions` / `subPositions` (list[int]): IDs anatômicos primários e secundários, independentes de idioma:
    - `1, 2, 7, 8` → `core` (reto abdominal / oblíquos)
    - `3, 4, 38, 39, 40, 41` → `shoulders` (deltoides / pescoço)
    - `5, 6` → `chest` (peitoral)
    - `10, 11` → `biceps`
    - `12, 13, 24, 25` → `forearms` (antebraços)
    - `19, 20, 34, 35, 36, 37` → `back` (dorsais, trapézio, eretores da espinha)
    - `22, 23` → `triceps`
    - `26, 27` → `glutes` (glúteos)
    - `14..17, 28..33, 42..47` → `legs` (quadríceps, posteriores, panturrilhas, adutores, flexores do quadril)
  - `selfWeightType` (`1` = peso corporal, `0` = carga externa).
- **Sinergia com o Longevidade Hub:** Permite mapear automaticamente qualquer treino de força gravado no relógio Amazfit para o catálogo local de 1.300+ exercícios do Longevidade/Hevy, calculando volume semanal por grupo muscular.

### 5.2. Inventário de Dispositivos Pareados (`GET /users/{user_id}/devices`)
- **Parâmetros:** `enableMultiDevice=true&device_type=android_phone`
- **O que fornece:** Lista de wearables e balanças da conta (`deviceSource`, `productId`, `model`, `firmwareVersion`, `hardwareVersion`, `activeStatus`, `bindingStatus`, `lastSyncTime` e nível de bateria em `additionalInfo.battery.level`).
- **Segurança obrigatória:** Aplicar **allowlist estrita de campos**, pois `additionalInfo.auth_key` contém a chave secreta de pareamento Bluetooth (BLE), além de MAC e número de série.

### 5.3. Equipamentos Esportivos / Calçados (`GET /users/{user_id}/gears`)
- **O que fornece:** Tênis de corrida e bicicletas cadastrados no app Zepp, permitindo cruzar o campo `gearId` (já presente em 151 treinos locais!) para monitorar quilometragem e desgaste de calçados.

### 5.4. Metas Diárias e Minutos Ativos (`DailyHealth/summary`)
- **Rota:** `GET /v2/users/me/events?eventType=DailyHealth&subType=summary&from=<ms>&to=<ms>&limit=200`
- **O que fornece:** `totalSteps`, `totalCalories`, `totalDistance`, **`totalBurningDuration`** (minutos diários de queima de gordura / intensidade moderada-vigorosa calculados pelo relógio, ausentes de `band_data`), `stepGoal`, `calorieGoal`, `burningDurationGoal`, `totalRunningDistance` (distância total a pé em treinos) e `totalCyclingDistance`.

### 5.5. Composição Corporal Completa via Balança de Bioimpedância (`/users/{id}/members/-1/weightRecords`)
O endpoint já consultado pelo projeto retorna apenas peso e IMC quando alimentado manualmente ou via Health Connect, mas **automaticamente entrega 11+ métricas** quando há uma balança inteligente compatível (Mi Body Composition Scale / Amazfit Smart Scale):
- `fatRate` (% gordura corporal), `bodyWaterRate` (% água corporal), `boneMass` (massa óssea kg), `muscleMass` / `muscleRate`, `proteinRatio` (% proteína), `visceralFat` (grau de gordura visceral 1–30), `metabolism` (taxa metabólica basal kcal/dia), `muscleAge` (idade metabólica/muscular), `bodyScore` (0–100), `bodyBalanceScore` (equilíbrio corporal em um pé, 0–100) e `impedance` (ohms — nota: `encryptImpedance` na prática traz o mesmo inteiro em string, sem criptografia real).

### 5.6. Outros Endpoints Privados Mapeados na CLI / Comunidade
| Endpoint | Parâmetros Principais | Conteúdo / Status de Verificação |
|---|---|---|
| `GET /huami.health.getUserInfo.json` | `userid={id}` | Altura, peso, mês/ano de nascimento e `config.wearHand` (punho esquerdo/direito). Já existe em `zepp_health.py`, não chamado pelo sync. |
| `GET /v1/user/manualData.json` | `userid={id}&type=sleep&date=YYYY-MM-DD` | Hábitos pré-sono e humor ao acordar registrados manualmente no app Zepp (retorna histórico completo da conta). |
| `GET /users/me/bloodPressure` | `days=7&toDate=YYYY-MM-DD&sourceArrayStr=com.huami.midong.associated,com.huami.midong` | Leituras de pressão arterial de relógios com calibração PumpBeats™ ou inserção manual no app. |
| `GET /users/{id}/events` | `eventType=single_stress` | Medições pontuais (manuais) de estresse ao longo do dia. |
| `GET /v2/users/me/events` | `eventType=hrv_sdnn&subType=real_data` | Série de HRV em **SDNN** (distinta de `HRVRMSSD`; disponível apenas em determinados modelos/firmwares — manter sempre separada de RMSSD). |
| `GET /v2/users/me/events` | `eventType=Emotion&subType=real_data` | Registros de estado emocional / humor em dispositivos compatíveis. |
| `GET /users/me/fileInfo/events` | `eventType=second_heart_rate&subType=real_data` (ou `blood_oxygen/real_data`) | Índice/manifesto de arquivos densos (FC de 1 segundo). A URL de download direto dos blobs binários na nuvem permanece parcialmente documentada. |
| Sondagem experimental (`probe_candidates.py`) | `exertion/algo_result`, `sport/recovery_hr`, `skinTemp/real_data`, `phn/daily_analysis`, `blood_pressure/manually_add_data` | Candidatos reportados em clientes externos; testar sempre contra um **controle negativo** (`eventType=ZZZ_NOT_REAL`), pois `/v2/users/me/events` retorna HTTP 200 vazio tanto para "sem dados" quanto para "tipo inexistente". |

### 5.7. Renovação de Token Sem Proxy MITM (`com.huami.webapp`)
Os projetos `yardeff/ha-zepp` e `DhavalBhimani44/zepp-mcp` documentam que o login em duas etapas usando o identificador do cliente web **`com.huami.webapp`** funciona em 2026 e **não desconecta o app Zepp do celular** (pois usa o slot de sessão web separado do slot mobile `com.huami.midong`):
1. `POST https://api-user.huami.com/registrations/{email}/tokens` (`app_name=com.huami.webapp`, `client_id=HuaMi`, `token=access`, `json_response=true`) → retorna `access`, `country_code` real da conta e `expiration`.
2. `POST https://account.huami.com/v2/client/login` (`app_name=com.huami.webapp`, `grant_type=access_token`, `code=<access>`) → retorna `token_info.app_token`, `token_info.user_id` e `domains` regionais.
- **Salvaguarda crítica de segurança:** O passo 1 possui um contador global `attempts=N&max_attempts=10` compartilhado entre todas as regiões. **Nunca** fazer loop automático de tentativas com senha incorreta para evitar bloqueio da conta; armazenar apenas no Windows Credential Vault (`keyring`).

---

## 6. Comparativo Técnico: API Privada vs. Zepp Open Platform Oficial vs. Zepp OS / BLE

A pesquisa na documentação oficial (`devopen.zepp.com`, `zepp-health/rest-api` e `docs.zepp.com`) e na implementação oficial do `ZeppBridge` (`official/fetch.rs`) esclarece exatamente o que cada canal entrega:

| Característica / Métrica | API Privada (`api-mifit-*.zepp.com`) | Zepp Open Platform Oficial (`api-open.zepp.com` / `api-open.huami.com`) | Zepp OS App + Side Service (`docs.zepp.com`) / BLE (`Gadgetbridge`) |
|---|---|---|---|
| **Autenticação** | `apptoken` via captura HAR ou login `com.huami.webapp` (~10–30 dias TTL) | OAuth 2.0 (`auth.zepp.com/v2/oauth2/*`) com `refresh_token`; **exige `client_secret` em servidor parceiro aprovado** | Pareamento Bluetooth local (`auth_key`) ou Mini-Program instalado no relógio |
| **Passos, Calorias, Sono e Peso** | Completo (resumo + grade 1 min) | Completo (`/users/-/sleep`, `/users/-/activities?interval=daily\|hourly`, `/users/-/body`) | Tempo real no pulso (`@zos/sensor` `Step`, `Calorie`, `Sleep`, `Stand`) |
| **HRV Intranoturna (RMSSD por minuto)** | **Sim (`HRVRMSSD/real_data`)** | **Não** (apenas `lastNightAvg` sem algoritmo/unidade definidos) | Sincronizável via BLE no Gadgetbridge em modelos suportados |
| **BioCharge (Físico, Mental, Total)** | **Sim (`Charge/real_data` + `insight_data`)** | **Não** (`hybridCharge` oficial é apenas nota subjetiva manual, não o score energético!) | Não exposto na API pública `@zos/sensor` |
| **Readiness, Estresse 24h, Resp. Rate, ODI/OSA, LTHR, VO₂ Max e Carga Diária** | **Sim (todos disponíveis)** | **Não disponíveis** (ou marcados apenas como `[Upcoming]` sem liberação geral) | Estresse e SpO₂ pontuais via `@zos/sensor`; sem histórico retroativo da nuvem |
| **Treinos — Abrangência de Modalidades** | **Todas as 140+ modalidades** em `/v1/sport/run/history.json` | Parcial em `/users/-/sports` (retorna corrida/caminhada; omite musculação/ciclismo em várias contas), mas envia **arquivos `.FIT` completos via webhook Ping-Pull** | Hooks em tempo real via `Workout` sensor |
| **Arquivos `.FIT` Nativos (1 Hz) e Campos Avançados** | Requer conversão local das strings delta de `detail.json` | **Nativo** (link de uso único válido por 24h; inclui `Set` de força, `Length` de natação, `TimeInZone` e developer fields `total_muscle_load`, `total_cardiac_load`, `total_exertion_load`, `threshold_speed`) | Exportação GPX/FIT local via Gadgetbridge |
| **ECG (`/users/-/ecg`)** | Não exposto nas rotas comuns; restrito por região/hardware | Documentado em `zepp-health/rest-api` (`api-ecg-doc.html`: amostragem 250 Hz em array `data` de inteiros) apenas para parceiros aprovados e relógios com ECG | Restrito a apps de sistema certificados |
| **Escrita: Enviar Planos de Treino ao Relógio** | Não suportado | **Sim! `POST /users/-/workouts` (`version=2.0.0`)** envia treinos estruturados (intervalos, zonas de FC/potência/pace) para aparecerem no relógio nos próximos 7 dias (suporta `RUNNING`, `CYCLING`, `LAP_SWIMMING`, `OPEN_WATER_SWIMMING`) | Apenas via apps próprios no Zepp OS |
| **Sensores Físicos Brutos (Acelerômetro, Giroscópio, Barômetro, Uso no Pulso)** | Não | `/users/-/sensorData` legado (links `.zip` S3 apenas para parceiros) | **Sim**, tempo real via `@zos/sensor` (`Accelerometer`, `Gyroscope`, `Pressure`, `Wear`, `Geolocation`) + envio HTTP via Side Service |

> **Conclusão arquitetural sobre os canais:** A **API Privada (`api-mifit`) deve continuar sendo o canal primário** do Longevidade Hub, pois é a única fonte capaz de fornecer HRV RMSSD por minuto, BioCharge real, Readiness, curva de estresse 24h, ODI/OSA, frequência respiratória, carga de treino e 100% das modalidades esportivas. O canal oficial OAuth2 só se justifica no futuro caso se deseje **publicar treinos estruturados diretamente no relógio** ou consumir webhooks `.FIT` com um backend intermediário aprovado pela Zepp.

---

## 7. Tabela de Armadilhas Semânticas, Sentinelas e Regras de Ouro

Qualquer expansão do parser do Longevidade Hub deve respeitar rigorosamente os contratos validados abaixo para evitar corrupção silenciosa de indicadores clínicos:

| Campo / Endpoint | Armadilha Observada | Tratamento Correto Obrigatório |
|---|---|---|
| `te` e `anaerobic_te` (`workout_history`) | Vêm multiplicados por `10` (ex.: `34` = `3.4`) e `-1` quando ausentes | Filtrar `> 0` e dividir por `10.0` (`round(val / 10.0, 1)`). |
| `elevationGain`, `elevationLoss`, `highestAltitude`, `lowestAltitude`, `equivDistance` | Vêm em **centímetros** (`27961` = `279.61 m`), enquanto `altitude_ascend` vem em metros inteiros | Dividir campos em cm por `100.0`; filtrar sentinelas `-20000` (altitude) e `-100` (elevação). |
| `avgVertStrideRatio` (`workout_history`) | Vem multiplicado por `10` (`98` = `9.8%`) | Dividir por `10.0` após filtrar sentinelas negativas. |
| `averageRTPC` / `bestRTPC` | Vale `21.0` fixo em todos os esportes não-corrida | Tratar `21.0` como sentinela "não aplicável" fora de corrida. |
| `readiness/watch_score` e `Charge/real_data` | `255` significa "não calculado"; `32767`/`-32768` indicam baseline térmico não calibrado; `deviceId: "app"` gera curva sintética antes do pareamento | Descartar `255`, `32767`, `-32768` e descartar envelopes `Charge` com `deviceId == "app"` e `total == 255`. |
| `skinTempCalibrated` | É um **delta** em centésimos de °C sobre a linha de base pessoal (`+26` = `+0.26 °C`), nunca temperatura absoluta | Manter exclusivamente em `skin_temp_delta_c` (`calibrated / 100.0`); nunca somar `36.5 °C` arbitrários. |
| `band_data.summary.tz` em Horário de Verão | Em regiões com DST, alguns firmwares gravam o offset padrão em vez do offset de verão, deslocando `data_hr` e sono em 1h | Usar `APP_TIMEZONE` IANA local para validar o offset efetivo da data civil (`effective_band_offset`). |
| `weightRecords` vs. `events` (Timestamps) | `weightRecords` exige `fromTime`/`toTime` em **segundos Unix**, enquanto `/events` exige **milissegundos** | Nunca passar milissegundos para `weightRecords` (gera janela no ano 52.000 e resposta vazia). |
| Códigos de Esporte (`type` em `workout_history`) | Códigos `< 18` divergem do ID Bluetooth do relógio (`8` pode ser esteira ou caminhada conforme conta; `9` = ciclismo; `14` = natação piscina); códigos `>= 18` seguem exatamente o catálogo Zepp OS (`21` = corda, `22` = trilha, `52` = musculação, `60` = yoga) | Ampliar `ZEPP_TYPE_NAMES` para os 141 códigos catalogados (`zepp-mcp` / `ZeppBridge`), permitindo override local quando necessário. |
| Privacidade em `kilo_pace` / `mile_pace` | A **coluna `2`** de cada parcial contém um **geohash de localização geográfica** do fim do km | Omitir/sanitizar sempre a coluna `2` ao expor parciais fora do escopo autenticado do proprietário. |

---

## 8. Roadmap Priorizado de Implementação Recomendado para o Longevidade Hub

### Fase A — Correções Imediatas de Alto Impacto (Baixo Esforço / Alto Retorno)
1. **Corrigir `workout-detail` para usar sempre `--sport run`** em `fetch_zepp_data.py` e limpar o erro dos itens `walking`/`strength` pendentes na fila, destravando detalhes para todas as modalidades.
2. **Corrigir o fluxo `food`** em `zepp_health.py` e `fetch_zepp_data.py` para consultar `GET /v2/users/me/events?eventType=Food` sem `subType`.
3. **Corrigir a escala de `te` (`÷ 10.0` float)** e adicionar `anaerobic_te` (`÷ 10.0`), `exercise_load` e `min_heart_rate` na ingestão de `workouts`.
4. **Filtrar `memberId` em `weightRecords`** (`None` ou `"-1"`) e preservar `vo2_max_run` vs. `vo2_max_walking`.

### Fase B — Aproveitamento Total dos Dados Já Salvos Localmente (Zero Novas Chamadas de Rede)
1. **Zonas de FC por treino (`heart_range`):** decodificar os tempos nas 5/6 zonas diretamente de `workout_history.json` e exibir distribuição semanal de Zona 2 vs. Zona 4/5 no painel de Treinos e Longevidade.
2. **Musculação completa (Zepp ↔ Catálogo de Exercícios):** extrair `strength_training_group`, `total_group` e `restTimeBetweenGroupsWithMillis` do histórico e reconciliar via LCS com as séries detalhadas de `detail.lap` (carga `kg`, repetições, duração e FC por série).
3. **Métricas avançadas de sono e cochilos:** extrair latência (`is`), tempo na cama (`ebt - obt`), eficiência do sono (%), cochilos (`odd_stage`) e `slp.rhr` de `band_data.json`.
4. **Passos por hora / minuto (`band_data.data` byte 2):** agregar em 24 buckets horários por dia (evitando inflar `health_data_points` com 1.440 linhas extras/dia se o espaço em SQLite for sensível, ou persistindo apenas resumos horários de movimento/sedentarismo).
5. **Série de SpO₂ e enriquecimento de PAI/Carga:** extrair leituras individuais de `spo2_all.json` (com `isAuto`), `wtlSumOverreaching` e decaimento de 7 dias do PAI.

### Fase C — Novos Endpoints na Nuvem Zepp
1. **Sincronizar e cachear mensalmente `GET /sport/config/muscle` (`lang: pt_BR`, `cv: 151871_10.4.0`)** em `integrations/zepp/data/strength-catalog-pt_BR.json` para nomear automaticamente todos os exercícios e grupos musculares dos treinos de força do Amazfit.
2. **Adicionar `GET /users/{id}/devices` (com allowlist sem segredos BLE) e `GET /users/{id}/gears`** para exibir na tela de status do Zepp o modelo exato do relógio/anel/pulseira, firmware, bateria, último sync e quilometragem de tênis/bikes.
3. **Adicionar `DailyHealth/summary` e suporte automático aos 11 campos de Bioimpedância (`weightRecords`)** para alimentar diretamente o módulo de Avaliações Físicas caso uma balança compatível seja utilizada.

### Fase D — Experiência de Autenticação e Canais Futuros (Opcional)
1. Avaliar fluxo opcional de renovação de token via `com.huami.webapp` (com trava estrita de tentativa única para respeitar `max_attempts=10`) para eliminar a necessidade de captura periódica de arquivo `.har` a cada ~30 dias.

---

## 9. Referências Técnicas Consultadas

### Repositórios Open-Source no GitHub / Codeberg
- **ZeppBridge (`lingcang728/ZeppBridge`)** — Conector duplo (API privada + Zepp Open Platform oficial), catálogo `/sport/config/muscle`, reconciliação LCS de musculação, normalizadores de `band_data`, `Food` e sondagem de capacidades: https://github.com/lingcang728/ZeppBridge
- **Zepp MCP (`DhavalBhimani44/zepp-mcp`)** — Auditoria matemática de identidades de payload (`api-findings.md` e `capability-matrix.md`), decodificação de `band_data.data` byte 2, zonas `heart_range`, 141 códigos de esporte e script de sondagem controlada: https://github.com/DhavalBhimani44/zepp-mcp
- **Home Assistant Zepp (`yardeff/ha-zepp`)** — Autenticação web `com.huami.webapp` sem derrubar sessão mobile e descoberta automática de hosts regionais e múltiplos dispositivos: https://github.com/yardeff/ha-zepp
- **Zepp Food Extractor (`lcanis/zepp-food-extractor`)** — Esquema de refeições, fotos/IA e macronutrientes do evento `Food`: https://github.com/lcanis/zepp-food-extractor
- **SmartScaleConnect (`AlexxIT/SmartScaleConnect`)** — Esquema completo de bioimpedância em `weightRecords`: https://github.com/AlexxIT/SmartScaleConnect
- **Zepp Health CLI (`m4ary/zepp-health-cli`)** — Wrapper Python base dos endpoints móveis Huami/Zepp: https://github.com/m4ary/zepp-health-cli
- **Mi Fit and Zepp Workout Exporter (`rolandsz/Mi-Fit-and-Zepp-workout-exporter`)** e **Zepp FIT Extractor (`H3llK33p3r/zepp-fit-extractor`)** — Paginação `trackid` e exportação GPX/FIT: https://github.com/rolandsz/Mi-Fit-and-Zepp-workout-exporter e https://github.com/H3llK33p3r/zepp-fit-extractor
- **Gadgetbridge (`Freeyourgadget/Gadgetbridge`)** — Protocolo BLE local e catálogo `ZeppOsActivityType` / `HuamiSportsActivityType`: https://codeberg.org/Freeyourgadget/Gadgetbridge

### Documentação Oficial Zepp Health
- **Zepp OS Developer Documentation (`@zos/sensor`, `@zos/user`, Side Service & OAuth Component):** https://docs.zepp.com/
- **Zepp Health Official Cloud REST API Reference (Repositório Oficial Huami/Zepp — `api-doc.html`, `api-ecg-doc.html`, `api-event-doc.html`, `api-sensor-doc.html`):** https://github.com/zepp-health/rest-api
