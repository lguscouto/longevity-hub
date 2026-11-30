# Longevidade Hub 3.0 — Master Plan

**28 de novembro de 2026 · Proposta para aprovação · Base auditada: `main` em `6d2cc79`, versão 2.5.0**

## 1. Decisão de produto

A área **Hoje** deve responder, nesta ordem, como está minha recuperação na data escolhida, o que mudou, quais sinais merecem atenção e o que posso considerar na minha rotina. A leitura clínica de exames fica vinculada às coletas correspondentes. A primeira entrega deve corrigir a orientação histórica e tornar a disponibilidade de cada sinal explicável. Depois, publicar um motor versionado para os sinais com cobertura demonstrável e usar o mesmo resultado nas visões de Hoje, séries e relatórios.

Proponho uma **Prontidão Diária** experimental, quatro pilares de navegação com cobertura explícita e uma área de longevidade com resultados independentes. Uma nota geral de saúde ou longevidade teria de conciliar escalas, frequências e validades incompatíveis. Adiar também a nota por pilar até existir definição de cobertura, comparabilidade e interpretação para cada um.

A sequência recomendada é **P0 → P1 → P2 → P3 → P4**. Os resultados e números operacionais abaixo são de auditoria local. As fórmulas, cortes, metas de desempenho e contratos novos são propostas. A aprovação deste documento antecede qualquer implementação. Mutações no banco operacional, credenciais e políticas de acesso continuam sujeitas às autorizações do projeto.

## 2. Diagnóstico da versão 2.5.0

| Camada | Implementação verificada | Consequência para a evolução |
|---|---|---|
| Aplicação e navegação | SPA React 19, TypeScript estrito, Vite, Tailwind, Recharts e Lucide. `App.tsx` concentra navegação por hash, estado, ingestão iniciada pela UI e montagem da dashboard. FastAPI serve `frontend/dist` na porta 8887. Hoje existe como Visão atual, Dia em foco, Tendências e Painel modular. | Manter a navegação e os quatro modelos durante a transição. Extrair a orquestração de Hoje de forma incremental, com uma consulta ancorada no dia selecionado. |
| Dashboard | `DateNavigator`, `DailyGuidanceCard`, `MetricCard`, `DataConfidenceBadge`, `DailyCheckinCard`, `DailyComplianceWidget`, `TrainingLoadWidget`, `EnergyCircadianWidget`, `PhenoAgeWidget` e componentes de séries em `components/dashboard/`. O resumo proprietário do Zepp tem painel de recuperação e dados por fluxo. | Evoluir componentes e reutilizar primitives. Isolar a contribuição proprietária do dispositivo, a prontidão do Hub e a estimativa de energia. |
| Backend | Routers FastAPI, domínio Python em `src/longevidade/`, acesso SQL no `LongevityRepository`, autorização central e configuração local. Python usa NumPy, pandas e SciPy onde já instalados. | Calcular e explicar no backend. O Portal do Personal permanece restrito às rotas autorizadas de exames e avaliações físicas. |
| Persistência | SQLite WAL, `PRAGMA user_version=27` e 41 tabelas verificadas. `daily_metrics` tem uma linha por data civil, `daily_metric_quality` uma entrada por data e métrica, `health_data_points` séries granulares, `zepp_events` eventos e `pipeline_run` execução por fonte. As famílias de treinos, check-ins, laboratórios, idades, metas e eventos já guardam os dados de domínio. | Manter as tabelas primárias. Consultar projeções diárias com índice por `date_ref` e carregar a qualidade em lote. Tratar séries granulares como detalhe sob demanda. |
| Consolidação | O upsert preserva campos anteriores quando o valor novo é nulo, substitui campos presentes e invalida a qualidade antiga dos campos sobrescritos. A origem da linha pode mudar em dia de origem mista. A API de métricas anexa `metric_provenance`. | A fonte de uma observação deve vir da qualidade do campo. Campo legado com origem não comprovada continua visível e recebe essa marcação. Formalizar precedência por métrica, método, qualidade e contexto, inclusive para empates e reimportações. |
| Zepp | Coleta interna em `integrations/zepp/`, importador com snapshots verificáveis quando há manifesto, estado por fluxo, resumos diários, eventos e amostras. HRV pode vir da média de amostras RMSSD ou do resumo de sono. RHR pode ser valor diário ou fallback de sono. VO₂ tem modalidade e data de medição. | Reusar `/api/zepp/daily`, `/series` e `/capabilities` na inspeção. Registrar método real e impedir mistura silenciosa. Readiness, BioCharge e carga Zepp têm identidade de origem própria. |
| Google Health / Health Connect | Cliente REST v4 com OAuth, consentimento parcial, rollups/reconciliação, dados brutos idempotentes, estado incremental e webhook com regras de autenticação. Há importação local legada de exportações. | Manter os conectores existentes. Tratar fonte/dispositivo original, rollup, permissões parciais, exclusões e agregados de dia civil como casos explícitos. |
| Hevy e treinos | `hevy_client.py` normaliza sessões e séries, persiste exercício, repetições, volume e duração. `/api/workouts` e `/summary` expõem Zepp/Hevy. A normalização usa data e hora sintéticas como fallback quando o início não é utilizável. | Reaproveitar as séries para força e frequência. Excluir timestamps fictícios da análise temporal. Cruzamento Zepp/Hevy pede identificação de duplicatas e preservação da linhagem das duas fontes. |
| Contexto clínico e longitudinal | Timeline, mudanças de nível, detecção de mudanças, associações pessoais, confundidores, experimentos N-of-1, antes/depois, biomarcadores derivados, importação de laudos, PhenoAge, KDM e Doctor Briefing. | Estender leituras existentes e fornecer contexto à dashboard. Manter comparabilidade de amostras, unidade original, acesso do proprietário e geração local. |

Fontes internas: [arquitetura](docs/ARCHITECTURE.md), [banco](docs/DATABASE.md), [API](docs/API.md), [segurança](docs/SECURITY.md), [produto](docs/PRD.md), [manual Zepp](docs/integracao-zepp-implementacao.md), [operação](docs/operacao-backup-e-fontes.md) e [inicialização FastAPI](backend/app/main.py).

### 2.1 Causa raiz da orientação com dados insuficientes

**Datas históricas: defeito confirmado na seleção do baseline.** A rota `GET /api/daily-guidance?date_ref=D` busca o dia por igualdade, depois carrega as 60 **linhas mais recentes do banco inteiro** e só então elimina datas iguais ou posteriores a `D`. Na prática, ao consultar o passado, registros posteriores ocupam as 60 vagas e expulsam os dias elegíveis. Os cards fazem outra leitura e conseguem ter o valor de `D` mesmo quando essa janela ficou vazia. A hipótese de fuso não é necessária para reproduzir esse defeito.

Na leitura local de 28/11, o caso a 59 dias da referência tinha os três sinais preenchidos. O caminho atual entregou zero observações históricas em cada série e retornou **Linha de Base Insuficiente**. Uma consulta de `D−60` a `D−1` encontrou 60 observações de HRV, 58 de FC de repouso e 60 de sono. Com os mesmos dados do dia e a função de orientação atual, a resposta passou a calculável. A varredura exploratória encontrou **208** casos semelhantes entre **248** datas com os três campos preenchidos nos 366 dias consultados. Esses totais usam a normalização do repositório e o algoritmo atual, sem aplicar elegibilidade ou garantias de qualidade da 3.0. A rota Python reproduziu o problema em SQLite em memória com 14 dias anteriores e 70 posteriores. Com a consulta ancorada, o mesmo motor passou a retornar nota.

**Data de referência da auditoria: ausência real dos sinais na linha diária.** Em 28/11, no fuso salvo `America/Sao_Paulo`, a linha tinha dado de outra métrica, sem HRV, RHR e sono. A véspera era a data mais recente para os três sinais. O pipeline registrou execuções bem-sucedidas de Zepp, Google Health e Hevy em 28/11. Esse status confirma execução registrada, mas não garante que cada fonte tenha entregue todos os sinais do dia. O resultado foi **Dados do Dia Insuficientes** com as duas versões da janela. Os três valores da véspera vinham do Zepp e estavam marcados como `not_verifiable`. A orientação legada retornou confiança alta para a véspera porque mede presença e baseline, sem examinar essa proveniência. A auditoria confirma o estado do banco nesta consulta. A data selecionada, os payloads e a revisão do build no momento do relato original permanecem desconhecidos.

**Como a regra atual funciona.** Cada sinal precisa de valor no dia e pelo menos sete observações históricas aceitas pela função simples. Basta um sinal elegível para haver nota. Parte de 75, penaliza HRV abaixo de −10%, RHR acima de +5% e sono abaixo de −15%, premia os desvios no sentido oposto conforme seus cortes, ajusta pela energia percebida e limita a nota a 70 quando faltam sinais. Com zero sinais elegíveis a nota é nula. Falhas ao ler check-in são absorvidas no router. O componente clássico apresenta nota e confiança. A apresentação editorial reduz o resultado a orientação, estado e limitações.

**Divergências adicionais confirmadas.**

- O painel clássico consulta `/api/metrics?days=N` em ordem de recência global e procura a data escolhida no resultado. Os layouts customizados com leitura de métricas já usam intervalo civil dirigido pela data. O frontend inicia o dia no fuso do navegador, o Copiloto usa `date.today()` do servidor e a Timeline resolve o fuso do perfil. Um viajante ou uma troca de dia pode produzir chaves distintas. Esse cenário permanece um risco, sem evidência de ter causado o relato original.
- O card aceita RHR/HRV não nulos e tem validação própria para sono. O motor não lê `daily_metric_quality`; ele combina métodos, fontes e dispositivos e o baseline simples descarta NaN, mas aceita infinito e zeros. Na amostra retrospectiva de 90 dias havia 72 valores Zepp de HRV sem método explícito, 11 `RMSSD_mean` e um de resumo de sono. Exigir método imediatamente sem fase de calibração reduziria a disponibilidade.
- `observed_at` é preenchido com o relógio de processamento em caminhos Zepp e manual. A atualização do registro não comprova o horário físico da medição. A rota de qualidade mede cobertura de uma lista fixa de métricas e pode considerar `not_verifiable` disponível. Ela é útil para diagnóstico da ingestão, mas tem denominador diferente da confiança de qualquer escore.
- O widget de energia chama outro motor. O Copiloto repete o histórico de 60 linhas, omite o check-in nesses cálculos e pode projetar RHR histórico para preencher a entrada. O valor projetado deve ficar identificado como estimativa e fora da via oficial de pontuação. O nome `daily_metrics.readiness_score` representa leitura do fornecedor quando importado. Não o sobrecarregar com a nota do Hub.
- Métricas e orientação usam requisições independentes. O refresh da orientação é ligado à data e ao evento de check-in. O refresh geral dos cards e a sincronização não incrementam esse mesmo marcador. Há risco de renders com revisões diferentes após atualização, mesmo sem mudar o dia.

Evidências: [rota de orientação](backend/app/routers/daily_guidance.py#L10), [consultas por data do repositório](src/longevidade/db/repository.py#L609), [algoritmo atual](src/longevidade/algorithms/daily_guidance.py), [baseline atual](src/longevidade/algorithms/personal_baseline.py), [dashboard](frontend/src/App.tsx#L331), [card](frontend/src/components/DailyGuidanceCard.tsx), [qualidade](backend/app/routers/quality.py), [RHR projetado](src/longevidade/ai/safety_policy.py) e [contexto do Copiloto](src/longevidade/ai/context_builder.py#L68).

### 2.2 Correção proposta em P0

1. Validar `date_ref` como data civil. Resolver **Hoje** pelo relógio injetável e fuso IANA do perfil; usar `APP_TIMEZONE` e `America/Sao_Paulo` como fallback documentado. Passar a mesma data para cards, orientação, check-in e detalhes. Preservar datas legadas sem reinterpretá-las em viagens. Para eventos com instante, usar UTC de armazenamento e intervalos locais semiabertos `[início, fim)`. Atribuir a noite principal ao dia local de término e registrar o fuso da atribuição. Aceitar dias de 23/25 horas.
2. Carregar `D` separadamente e histórico civil inclusivo `[D−60, D−1]` com `get_daily_metrics_between`. Reusar um resolvedor no router e no contexto do Copiloto. Tratar a projeção de RHR como informação auxiliar no Copiloto e manter sua procedência. Rodar inicialmente a regra legada em dados sintéticos, preservando o comportamento de consumidores enquanto o contrato 3.0 é introduzido.
3. Devolver motivos por sinal, como `no_observation`, `baseline_insufficient`, `incompatible_method`, `quality_unverified`, `stale`, `partial_day` ou `invalid_value`. Distinguir falha técnica de ausência de dado, inclusive para check-in. Mostrar contagem `n/mínimo`, data da última observação e estado verificado da origem. Não copiar valores da véspera em Hoje. A visibilidade de um valor continua independente de sua elegibilidade.
4. Ligar refresh de métricas, prontidão e qualidade à mesma seleção e revisão após sync, entrada manual e check-in. Ignorar resposta fora de ordem. Unificar as leituras da UI no contrato agregado em P2. Separar metadados de medição, ingestão e sincronização. Testar a gravação atômica de valor + proveniência nos caminhos manual e Google, que hoje têm chamadas separadas.
5. Registrar cobertura, latência e razões de bloqueio com contadores sanitizados. Não executar backfill para validar o conserto. A eventual reconciliação histórica ou revisão da precedência entre fontes recebe prévia, autorização e rollback próprios.

## 3. Arquitetura, contratos temporais e reaproveitamento

```text
Zepp / Google Health / Hevy / manual / laudos / avaliações
  → ingestão e normalização existentes → SQLite + qualidade por observação
  → repositório de leituras do dia e intervalos → resolvedor de observações
  → baseline robusto e registro de políticas por métrica
  → pontuação + confiança → orientação / séries / calendário / relatório
  → Context Engine para eventos e evidência longitudinal → frontend
```

O resolvedor retorna `metric_key`, valor, unidade, `date_ref`, origem do campo, método/dispositivo comparáveis, tipo (`observed`, `estimated`, `derived`, `subjective`), intervalo de coleta e relógios separados `measured_at`/ `imported_at` quando conhecidos. Acrescenta estado de cobertura, qualidade, completude e referências qualificadas. Resumos sem horário real retornam dia + precisão `day`. Para valores legados a origem pode ser desconhecida. A regra de escolha é versionada por métrica. Conflito sem evidência tem prioridade para revisão, com leitura compatível preservada. Agrupamentos de fonte, dispositivo, postura, modalidade e janela de medição pertencem ao contrato, incluindo troca de dispositivo com reinício de calibração ou equivalência demonstrada.

Para um lote diário, ler dados e qualidade num snapshot consistente e sem escrita. Consumidores com recorte anual recebem série diária compacta. A expansão de amostras usa a paginação granular existente. Qualquer dia reprocessado tem identidade estável, assinatura dos insumos e recálculo determinístico. Mudança relevante de fonte, janela, metas ou fórmula entra na chave de versão. O modo retroativo padrão usa dados atualmente disponíveis **atribuídos** à data, com baseline anterior a ela e rótulo de recálculo. Reprodução do que o usuário viu em um dia específico exige um snapshot daquela execução, inclusive revisão dos insumos.

| Aproveitar | Evolução proposta |
|---|---|
| `algorithms/personal_baseline.py` e `context/baselines.py` | Reusar estatística e lógica temporal após normalização. Manter uma implementação comum de mediana, MAD e percentis com vetores canônicos. Preservar a interpretação atual de `/api/context` até validar o novo consumidor. |
| `algorithms/daily_guidance.py` | Evoluir para compositor puro de sinais e motivos. Manter adapter para o contrato legado durante a transição. O widget de energia e o score proprietário continuam identificados com seus próprios métodos. |
| `context/change_detection.py`, `personal_associations.py`, `windows.py`, `service.py`, `analytics/correlations.py` | Reusar detecção robusta, janelas, eventos, comparações e balanço de confundidores. Insights de Hoje usam evidência e IDs do mesmo domínio. |
| `metrics/catalog.py`, `derived_catalog.py`, `metrics/engine.py`, `unit_conversion.py` | Catálogo de chaves, unidades, cálculos, referências e proveniência de exames. Acrescentar políticas de avaliação ao domínio de métricas sem reimplementar fórmulas clínicas. |
| `/api/checkins`, `/api/compliance/history`, `/api/timeline` e `/api/context/before-after/{id}` | Check-in matinal, adesão confirmada, treinos, eventos, histórico de intervenção e notas. Complementar campos e períodos nos contratos já existentes. |
| `PhenoAgeWidget`, `BiologicalAgeSnapshotCard`, `BiomarkersView`, `AssessmentHistory` e `doctor_briefing` | Mostrar idades com coletas e método. Reusar avaliações, métricas derivadas e estrutura de cobertura do briefing no relatório semanal. |
| `DashboardEditor`, `CustomDashboard`, `DashboardSeries` e `preferences.ts` | Evoluir layouts, widgets, mover, ocultar e restaurar. Adicionar favoritos, preservar configurações e opção de navegação por teclado. |

## 4. Health Scoring Engine e baseline

### 4.1 Regras compartilhadas

- Política por métrica versionada, com `method_id`, parâmetros, unidade, população/contexto, vigência, fontes científicas, versão de entrada e testes de referência. A saída inclui valor, nota ou nulo, classe, confiança, razões codificadas, componentes, versão, corte dos dados, referência usada e ID/assinatura de evidência. Classificar a nota inteira arredondada uma vez (meio para cima) em **Excelente 90–100**, **Boa 75–89**, **Regular 60–74**, **Baixa 40–59**, **Muito baixa 0–39**. Os rótulos são internos. Uma nota de adesão ou de proximidade ao habitual descreve sua própria finalidade.
- Referências tipadas e exibidas separadamente: **pessoal fisiológica** (descritiva), **populacional ou clínica** (versão, população, técnica), **meta pessoal**, **tendência histórica** (comparação equivalente) e **qualidade/atualidade** (atributos da observação). Em biomarcadores, manter o intervalo do laudo separado do alvo de diretriz e da meta pessoal. Um baseline estável pode coexistir com um achado clinicamente relevante.
- Usar dias civis distintos com amostras comparáveis, finitas, validadas por unidade, domínio e definição de medida. Zero faz sentido em passos/duração de atividade com cobertura efetiva. Dados inválidos, ausentes, desatualizados e inaplicáveis têm razão distinta e nota nula. Segmentar métodos, rejeitar duplicatas e registrar exclusões. Não descartar a priori alterações reais por serem extremas. Validar artefatos do dispositivo e conservar medição original no detalhe.
- Aplicar a mesma política e a mesma revisão do dado ao mostrar o dia em qualquer tela. Gráficos históricos exibem lacunas e indicam versão e mudança de fonte. Evitar comparar séries de versões, escopos ou combinações de insumos divergentes. Médias de notas devem informar denominador e cobertura.

### 4.2 Calibração individual proposta

Para uma data `D`, calcular em `[D−W,D−1]` por método e contexto, com um agregado elegível por dia. Mínimos iniciais de dias válidos para **7/14/30/60/90**: **5/9/18/36/54**. Os 7 dias servem para tendência curta, 14 para calibração inicial, 30 para referência principal, 60 e 90 para estabilidade e mudança de patamar. Para escore, usar 30 dias se elegível e 14 como fallback provisório com confiança no máximo moderada, exigindo pelo menos três observações nos últimos sete dias em ambos os casos. Sem cobertura mínima nessas janelas, 60/90 dias informam contexto de histórico e a nota dependente de baseline fica indisponível. Essas escolhas são parâmetros experimentais a avaliar retrospectivamente por modalidade. Faixas com poucos pontos aparecem como provisórias ou ausentes.

Calcular mediana `m`, `MAD=mediana(|xᵢ−m|)` e percentis lineares P16/P84. Usar a mediana pela resistência a extremos e P16/P84 como faixa habitual descritiva. Usar média móvel de sete dias com mínimo de cinco registros para visualização, com denominador explícito. Média/desvio-padrão simples podem servir a estudos de sensibilidade quando a distribuição é estável. Para calcular desvio robusto com MAD zero, usar `s=max(1,4826×MAD, piso_de_ruído)`. O piso deve ser específico de métrica, método e unidade. Para RMSSD, aplicar em escala logarítmica e apresentar mediana/percentis de volta em ms. Uma linha de base móvel é atualizada quando chegam dados, sob regra versionada. Comparações de intervenções fixam a referência inicial e distinguem essa análise da tendência móvel.

### 4.3 Métodos por indicador e liberação

Em todas as fórmulas, `clip` limita o resultado à faixa indicada. Constantes numéricas de pontuação e janelas de atualidade abaixo são parâmetros internos de piloto. As referências externas fundamentam o **sinal, o protocolo ou o contexto**, e não a escala 0–100.

| Indicador | Método proposto e elegibilidade | Atualidade e entrega |
|---|---|---|
| Duração do sono | Meta `T` em minutos, historizada. Com noite principal verificável, `100 × clip(minutos/T,0,1)`. Sem meta explícita, disponibilizar valor e contexto populacional sem atribuir meta pessoal. Se duração excede a meta, a nota de adesão satura. Alterações longas ou abruptas exigem contexto separado. Cochilos aparecem à parte. [AASM/SRS](https://pmc.ncbi.nlm.nih.gov/articles/PMC4434546/) | Noite encerrada em `D`. P1. |
| Qualidade do sono | Exibir score Zepp rotulado como estimativa proprietária e percepção subjetiva em escala própria. Em piloto, se início, fim e tempo em cama forem verificáveis e `0 < sono ≤ cama`, escore de eficiência `100×sono/cama`, rotulado **eficiência estimada**, sem combinar estágios comerciais ou chamar o número de qualidade global. [AASM, tecnologia de consumo](https://pmc.ncbi.nlm.nih.gov/articles/PMC5940440/) | Noite de `D`. P1 para leitura, P3 para percepção e piloto de eficiência. |
| Regularidade do sono | Mediana circular do ponto médio da noite em 14 dias, mínimo de nove noites anteriores com horários, agrupamento por fuso e rotina. Distância circular `d` em minutos e escore experimental `100×clip(1−max(d−30,0)/120,0,1)`. Sono em turnos pede rotinas separadas. SRI publicado só quando houver série sono/vigília pareada a cada 24 horas e cobertura suficiente. [Phillips et al.](https://doi.org/10.1038/s41598-017-03171-4) | Noite de `D`. P3 após validar timestamps. |
| HRV (RMSSD) | Somente RMSSD confirmado pelo método, janela e dispositivo. `z=(ln(x)−m)/max(1,4826×MAD,ln(1,10))`. Piloto: começa em 90, reduz 20 pontos por unidade de `z` abaixo de −0,5. Entre 0 e +2, bônus limitado a 5. Acima de +2 fica sob observação e sem promoção adicional; outlier extremo ou suspeita de artefato bloqueia a nota até regra por protocolo. Resumo Zepp sem confirmação fica visível como outra série. [Task Force ESC/NASPE](https://pubmed.ncbi.nlm.nih.gov/8737210/), [Kiviniemi et al.](https://pubmed.ncbi.nlm.nih.gov/17849143/) | Dia `D`; protocolo diário ou noturno explícito. P1 condicionado à cobertura. |
| FC de repouso | `z=(x−m)/max(1,4826×MAD,3 bpm)`. Piloto: `clip(90−20×max(z−0,5,0)−10×max(−z−2,0),0,100)`. Valor muito baixo também pode exigir verificação. Comparar repouso diário com repouso diário e RHR do sono com RHR do sono. Contexto clínico independente e revisado. [Padronização de FC/HRV](https://doi.org/10.1111/psyp.14604) | Dia `D`. RHR projetada excluída. P1. |
| Taxa respiratória e temperatura | Série de respiração durante sono separada de medições diurnas. Piloto respiratório `clip(95−20×max(abs(z)−0,75,0),0,100)`, com piso inicial de 1 rpm. Temperatura cutânea/variação tem contexto e baseline separado de temperatura corporal. Usar tendência antes de atribuir nota. Revisar com especialista faixas, método local e impacto de viagem, fase do ciclo ou doença. | Dia `D`. P1 para observação e calibração, escore respiratório atrás de validação. |
| SpO₂ | Exibir estatística, período, dispositivo, cobertura e tipo de medição. Mínimo isolado é dado de baixa confiabilidade para pontuação. Adiar nota automática. Uma futura avaliação pode usar tempo abaixo de limite revisado em protocolo qualificado, com artefatos excluídos e referência compatível. [FDA](https://www.fda.gov/medical-devices/products-and-medical-procedures/pulse-oximeters) | Medição datada e estimativa quando wearable. P1 para leitura, sem nota na primeira versão. |
| Passos | Dia encerrado ou leitura parcial indicada. Com meta válida para o dia e cobertura adequada, `100×clip(passos/meta,0,1)`. Usar as metas e exceções de calendário da área Passos. Contagem zero só com observação explícita. A nota mede cumprimento de meta. [Paluch et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC9289978/) | Dia `D`, parcial até fechamento. P1. |
| Atividade física | Exibir duração por modalidade, força e minutos aeróbicos qualificáveis. Se houver intensidade verificável, `equivalentes=minutos_moderados+2×minutos_vigorosos` e adesão semanal `100×clip(equivalentes/meta_semanal,0,1)`, com meta explícita e cobertura informada. Força usa meta de sessões independente. [OMS](https://www.who.int/publications-detail-redirect/9789240015128) | Janela semanal e status parcial. P3 após deduplicação e cobertura. |
| VO₂ máximo | Comparar estimativas do mesmo dispositivo e modalidade ou testes diretos do mesmo protocolo. Se existir referência compatível por idade, sexo e teste, nota opcional igual ao percentil de referência, descrita como posição populacional. Na falta dela, exibir evolução absoluta e percentual. O estimado do relógio conserva essa qualificação. [AHA](https://doi.org/10.1161/CIR.0000000000000461), [FRIEND, cicloergometria](https://pubmed.ncbi.nlm.nih.gov/27938891/) | Mostrar data real de avaliação, aviso de revisão após 90 dias como piloto. P2 para evolução, percentil em P4 condicionado à referência. |
| Pressão arterial | Tratar sistólica e diastólica como par de uma sessão. Mostrar médias protocoladas de medidas verificáveis, contexto e faixa revisada para local de medida. Publicar categorias clínicas da diretriz com identificação; manter nota 0–100 suspensa até política validada. Valores isolados e pares de origens diferentes ficam fora da classificação automática. [Diretriz AHA/ACC 2025](https://doi.org/10.1161/CIR.0000000000001356) | Por sessão/episódio, sem carregar como medida do dia. P4 para comparação estruturada. |
| Composição corporal | Peso, gordura, cintura e massa muscular têm direções dependentes do objetivo e erro de método. Comparar medidas equivalentes com intervalos e incerteza. Quando existir faixa pessoal `[a,b]` e tolerância revisada `e>0`, opção de **aderência** `100×clip(1−dist(x,[a,b])/e,0,1)`. Sem meta e tolerância, exibir tendência. Cintura/altura usa medidas pareadas e critérios de aplicabilidade da diretriz. [NICE NG246](https://www.nice.org.uk/guidance/ng246/chapter/Identifying-and-assessing-overweight-obesity-and-central-adiposity) | Data da avaliação e protocolo, faixa piloto de revisão em 90 dias para o resumo. P4. |
| Indicadores metabólicos | Glicemia, HbA1c, insulina, HOMA-IR, triglicérides, ApoB e demais marcadores usam metodologia, unidade, jejum/condições e intervalo do laboratório. Comparar coletas do mesmo método e coletas compatíveis para métricas derivadas. Sem notas de saúde uniformes. Qualquer escore futuro exige política por marcador com direção, população, limites e validação adequados. [ADA 2026](https://doi.org/10.2337/dc26-s002) | Por exame. Exibir a idade da coleta e a periodicidade revisada do marcador, sem prazo único para todos. P4. |

### 4.4 Confiança independente

Proposta operacional para o piloto: registrar quatro dimensões normalizadas em `[0,1]` — completude/amostras `C` (fração da cobertura esperada, limitada a 1), atualidade `F` (1 válida, 0,5 parcial permitida, 0 fora da janela), qualidade e consistência `Q` (1 compatível e verificada, 0,5 evidência parcial sem conflito, 0 ausente ou incompatível) e baseline `B` (1 elegível a 30 dias, 0,5 provisório a 14, 0 insuficiente). Quando a metodologia dispensa baseline, excluir sua parcela do denominador. O índice `I=100×(0,30C+0,25F+0,25Q+0,20B)/Σpesos aplicáveis` é heurístico. Limiares propostos: alta ≥80, moderada ≥60, baixa abaixo de 60. Se o método falhar na elegibilidade, publicar **Dados insuficientes** e os motivos. Se a procedência exigida não estiver verificada, bloquear o escore daquele método. O valor pode continuar visível com descrição da limitação.

Tabelar o mínimo de amostras e a cobertura por método. O total de amostras brutas é um atributo de completude, e não substitui dias distintos ou proveniência. Confiança do cálculo, cobertura global da ingestão e validação científica têm significados diferentes na UI. Sinais ausentes não derrubam a nota por artifício de limite como acontece hoje. Eles reduzem a cobertura e podem impedir um composto.

### 4.5 Prontidão diária experimental

| Componente | Peso | Uso |
|---|---:|---|
| Duração do sono | 35% | Sinal comportamental direto em relação à meta medida na noite principal. Regularidade e eficiência ficam como contexto, evitando contar o mesmo sono várias vezes. |
| RMSSD | 30% | Desvio do padrão pessoal quando o protocolo é verificável. |
| FC de repouso | 25% | Sinal complementar que requer método comparável. |
| Disposição percebida | 10% | Check-in subjetivo. Reusar energia enquanto disposição específica não estiver disponível. Converter escala 1–5 em 0–100 com `25×(x−1)`. Aplicar um único campo por dia. |
| Carga de treino | 0% no lançamento | Exibir como contexto e avaliar contribuição separada. A mistura de volume de musculação e carga cardiovascular ainda não está calibrada. Piloto posterior versionado pode reservar 10%, com balanço de pesos 30/25/25/10/10, condicionado à validação de carga por modalidade. |

Usar média ponderada `Σ(wᵢ×sᵢ)/Σ(wᵢ válidos)`. Exigir pelo menos dois dos três sinais objetivos, peso objetivo elegível ≥55/90 e cobertura e qualidade mínimas por sinal. Com dois sinais, rotular **estimativa parcial**, limitar a confiança a moderada, exibir componentes faltantes e manter a orientação conservadora. Para confiança, combinar as dimensões por sinal com os pesos efetivos e publicar a cobertura nominal em separado. Para resultado ausente, manter `score=null`. Os pesos dão predominância a observações da noite e sinais fisiológicos e reduzem dupla contagem. São hipótese de produto, sem calibração clínica.

Comparar com `D−1` e média de `D−7…D−1` somente com método, revisão de meta, conjunto de componentes e condição de cobertura comparáveis, com pelo menos quatro das sete notas válidas para a média. Se as combinações de sinais mudarem, oferecer comparação por sinal. Fatores mostram distância da referência e contribuição em relação a uma âncora de 90 pontos usando os pesos efetivos, com ranking e empate determinístico. O score tem classificação interna. A orientação usa regras conservadoras e texto informativo baseado nos fatores, com curto limite assistencial. Eliminar incentivo automático a treino intenso por escore alto. Respostas sobre manejo clínico, doses ou prescrição ficam fora do escopo.

## 5. Viabilidade por funcionalidade e desenho da solução

| Proposta | Viabilidade no projeto atual | Decisão recomendada |
|---|---|---|
| Baseline, escore e confiança | Alta para baseline técnico e leitura explicável. Variável para HRV por método, sono verificável e dados legados. | P1 executa avaliação em sombra. Promover por métrica após revisão de cobertura, causas de ausência e coerência. |
| Prontidão diária e cards | Alta em infraestrutura. Depende de payload temporal comum e da qualidade do P1. | P2 mantém layout clássico acessível em paralelo, usa um painel principal e amplia o card atual. |
| Quatro pilares | Alta como organização. Cobertura heterogênea torna uma única nota por pilar de baixo valor inicial. | P2 introduz agrupamento sem nota. P4 amplia as fontes, cadência e detalhes. |
| Calendário de saúde | Alta para séries diárias compactas. Dia de treino ou adesão exige cobertura explícita e ligação com a Timeline. | P3 abre primeiro em modo mensal e depois anual. Selecionar prontidão, sono, HRV, RHR, atividade ou adesão às metas. |
| Motor de insights | Alta para regras auditáveis e persistência de contexto existente. Fragilidade para inferência causal e mudanças de método. | P3 começa com três a cinco regras de alto valor e expande depois da análise de alertas. |
| Gráficos de evolução | Alta para valores diários. Séries granulares, eventos e versões mistas pedem paginação e política de downsampling. | Sparkline em P2; detalhe avançado em P3. Carregar pontos diários por intervalo e granulares sob demanda. |
| Longevidade | Alta para composição de dados existentes; KDM demanda revisão do ajuste e do histórico. | P4 separa PhenoAge, KDM, idade cronológica e contexto cardio-metabólico. |
| Déficit de sono | Alta para meta registrada, duração confiável e denominador explícito. | P3 soma déficit observado por 7/14/30 dias. |
| Check-in matinal | Alta com a API e o cartão atuais. | P3 reaproveita energia, humor, estresse, dor muscular e notas. Acrescenta disposição e qualidade percebida do sono apenas como campos opcionais. |
| Recordes pessoais | Média: comportamento depende da métrica, da estabilidade e das unidades. | P3 começa com frequência de treino, VO₂ de modalidade comparável ou marcos de meta confirmados. Nenhum recorde de menor SpO₂/RHR/peso ou máximo HRV. |
| Carga de treino | Alta para frequência, duração e volume de força exibidos separadamente. Média para uma carga normalizada. | P3 deduplica sessões e calcula tendências descritivas. Piloto de peso na prontidão fica condicionado. |
| Análise de intervenções | Alta para extensão do antes/depois. Média para dados suficientes, comparabilidade e controle de confundimento. | P4 adiciona período durante intervenção, transparência de amostra e associação temporal. |
| Relatório semanal | Alta com resumos da Timeline e modelos do Doctor Briefing. | P3 gera automaticamente na leitura da semana fechada, localmente. Distribuição programada exige autorização e escopo próprios. |
| Personalização | Alta com persistência local existente. Sincronizar preferências entre dispositivos é escopo adicional. | P4 adiciona favoritos e ocultação individual às funções prévias de layout. |

### 5.1 Pilares e painel de longevidade

- **Recuperação:** sono, VFC, RHR, disposição, estresse, respiração, SpO₂ noturna contextual e carga de treino identificada por origem. A nota diária pertence ao dia e tem cobertura própria.
- **Cardiovascular:** VO₂ por modalidade, pressão arterial pareada, FC com contexto, capacidade aeróbica, passos e atividade cardiovascular. Referências de laboratório e estimativas de relógio aparecem como séries distintas.
- **Metabólica:** glicemia, HbA1c, insulina, HOMA-IR, perfil lipídico, triglicérides e outros marcadores do catálogo, com data de coleta, unidade, método, condições e referência. `BiomarkersView` continua fonte da leitura completa.
- **Composição corporal:** peso, massa muscular, gordura, cintura e relação cintura/altura. Integrar avaliações físicas, distinguir medição de estimativa de bioimpedância e comparar protocolos compatíveis.
- **Longevidade:** idade cronológica na coleta, PhenoAge, KDM e deltas de cada método. Exibir trajetória por método/modelo, datas dos exames, insumos, cobertura e limitações, mais VO₂, cintura/altura, massa muscular, inflamação e vínculos com os pilares metabólico e cardiovascular. Quando houver menos de dois pontos compatíveis, mostrar resultado isolado. PhenoAge usa o modelo fenotípico sanguíneo do trabalho de Levine; distingui-lo do DNAm PhenoAge. Hoje o KDM ajusta regressões a partir do histórico disponível e pode estimar com conjuntos de marcadores diferentes. Coortes de referência e ajuste longitudinal de um único indivíduo têm validades distintas. Congelar a definição de ajuste, referência, coortes/inputs e versão antes de usar deltas longitudinais. Se não houver método comparável, preservar os registros históricos como exploratórios. [Levine et al.](https://www.aging-us.com/article/101414/text), [Klemera e Doubal](https://www.sciencedirect.com/science/article/abs/pii/S0047637405002654), [BioAge, Kwon e Belsky](https://doi.org/10.1007/s11357-021-00480-5), [implementação KDM](src/longevidade/calculators/kdm_age.py).

### 5.2 Calendário, séries e detalhe

O calendário terá célula por data civil, seis seletores de métrica e legenda com classe, texto e padrão para falta de dados. Diferenciar sem dado, parcial, desatualizado e nota baixa, inclusive por leitor de tela. Vista mensal com navegação por setas e foco previsível. Vista anual compacta com navegação por semanas e alternativa em lista; em tela estreita o grid anual pode rolar dentro da seção. Cada seleção abre o detalhe do dia com valores, notas, confiança, treinos, intervenções, observações pessoais e fatores que realmente entraram no cálculo. Buscar os eventos e as notas por demanda, preservando o dia e a posição de foco.

O detalhe do card oferece 7/30/90/180/365 dias e personalizado, com limite inicial de 366 dias por chamada e navegação para intervalos anteriores. Camadas selecionáveis fornecem valor, escore (eixo separado), média móvel, mediana e faixa habitual, metas, referência clínica aplicável, eventos e comparação de períodos de duração equivalente. O gráfico usa lacunas para ausências, encerra linhas na troca de método e oferece tabela alternativa. Exames são pontos de coleta, com unidade e data. Intervalos maiores podem obter resumos por semana/mês com cobertura e lacunas informadas. Clicar um evento traz o contexto preservando o filtro. Detalhe inclui explicação da nota, versão, fatores conhecidos e qualidade. O sparkline inicial contém os sete dias até `D` e até sete pontos. Cadências mais longas usam os últimos pontos datados ou deixam o minigráfico indisponível.

### 5.3 Insights e acompanhamento

Usar regras determinísticas com `insight_id`, `rule_id@version`, categoria, relevância, período, chaves e revisão das métricas, observações/IDs de evidência, cobertura, limiar, descrições, `generated_at` e ação informativa. ID estável por regra, métrica, início do episódio e versão. Atualizar o mesmo episódio e seu marcador de duração, com geração nova só após encerramento ou mudança material de relevância. Ordenar por relevância, novidade e cobertura com desempate estável. Limitar Hoje a três itens úteis e aplicar janela inicial de sete dias para reapresentação. Controlar frequência de falsos positivos e permitir feedback do proprietário pela estrutura existente.

| Regra | Proposta de disparo e controle |
|---|---|
| RHR elevado / HRV reduzido sustentado | Três dias civis consecutivos com dados comparáveis e fora da faixa robusta, mais limiar mínimo por unidade e protocolo. Falta de dia interrompe a contagem. Comparar à referência anterior ao início do episódio para evitar adaptação imediata. |
| Melhora / piora persistente | Comparar medianas de duas semanas adjacentes, com ≥5 dias válidos em cada e diferença acima do limiar prático por métrica, confirmada por persistência ou mudança de patamar. Tendência neutra quando direção benéfica for desconhecida. |
| Sono acumulado | `Σmax(0,meta_do_dia−sono_observado)` por 7/14/30 dias. A soma é dos dias observados e usa a meta vigente em cada data. Dia ausente não vira déficit. Cobertura abaixo de 70% mostra soma parcial sem emitir alerta. Reportar dias elegíveis e contextos como cochilo/turno. |
| VO₂ e composição | Últimas duas ou mais avaliações comparáveis, variação absoluta e relativa, data e precisão; exigir diferença mínima acima da repetibilidade estimada do método. Evitar elogiar mudanças só pelo sinal aritmético para composição. |
| Treino e metas | Comparar frequência e volume dentro da modalidade; adesão calculada em dias com meta e medição confirmadas. Ausência de ingestão não equivale a descanso. Um novo insight depende de cobertura e mudança relevante. |
| Biomarcadores | Classificar alteração usando método, unidade, intervalo do laboratório e variabilidade biológica quando houver parâmetros aplicáveis. Separar mudança de valor e cruzamento de referência. Exigir revisão clínica antes de habilitar alertas automáticos específicos. |

**Check-in e carga.** Manter a gravação `PUT /api/checkins/{date_ref}`, com validação 1–5, edição de data, persistência transacional e sem converter campo omitido em zero. Energia, humor, estresse, disposição, dores musculares e sono percebido têm ajuda curta e semântica de direção por item. Para carga, agrupar por sessão, modalidade e fonte. Em força, mostrar volume sessional `Σ carga×repetições` somente nas séries com peso externo conhecido, mais séries, repetições e duração. Exercícios corporais e assistidos têm tratamento distinto. Em cardio, usar duração e intensidade verificadas, com método explicitado. Dedupe por IDs conhecidos primeiro, depois sobreposição de horários mais modalidade/duração e confiança suficiente. Em caso ambíguo, marcar candidatos e preservar ambos os originais. Comparar carga de ontem e 7/28 dias com a prontidão subsequente em séries separadas. Não inferir risco individual de lesão de uma razão de cargas.

**Intervenções.** Ampliar o antes/depois com antes, durante e depois, janelas de transição definidas por intervenção, tamanho de amostra, método estável, calendário e lacunas. Reusar N-of-1 para desenhos planejados e balanço de confundidores para indicar diferenças de sono, doença, treino ou sazonalidade. Para avaliação observacional, mostrar mediana, dispersão, delta e contexto e registrar sobreposição de intervenções. Quando faltarem dias ou as janelas se sobrepuserem, mostrar dado e limitação sem conclusão causal.

**Relatório semanal.** Janela civil de segunda a domingo, com semana em andamento sinalizada quando consultada. Resumo gerado de forma determinística com tendências e cobertura, principais melhoras, itens de atenção, metas, prontidão média comparável, consistência de treino e prioridades informativas. Links para evidências locais. Evitar perda de evidência causada por médias de scores incompatíveis. Computar localmente ao abrir a semana. Reusar Doctor Briefing se for aprovada exportação.

## 6. Layout, design e componentes

```text
Desktop ≥1280 px
Hoje                       Data · Voltar a hoje · Estado da sincronização
┌─ Prontidão Diária ──────────────────────────┬─ O que merece atenção ──┐
│ Anel + nota/classe · confiança · ontem/7d    │ Até três insights      │
│ Fatores positivos/negativos · orientação    │ Check-in compacto      │
└─────────────────────────────────────────────┴────────────────────────┘
Indicadores favoritos · Recuperação · Cardiovascular · Metabólica · Composição
Cards compactos com valor, referência, tendência e qualidade
Calendário de saúde / Evolução por período
Longevidade · Últimos exames e avaliações · Relatório semanal

Mobile 375 px
Data / Hoje → Prontidão → Fatores e orientação → Check-in → Indicadores
→ Insights → Calendário/Evolução → Longevidade e relatório
```

No card, hierarquizar ícone e nome, valor/unidade, nota e qualificação, minigráfico, referência e diferença, com linha compacta para origem, data real e confiança. Indicar `+/-` e unidade da variação. Mostrar em detalhes o que couber melhor no painel acessível. Onde o relógio de medição é desconhecido, apresentar só a data ou precisão disponível. Um card histórico diz **valor na data**. Um card episódico usa **última avaliação** com data. Metas e limites clínicos mantêm rótulos e autoria explícitos.

Seguir tokens e tipografia atuais (Plus Jakarta Sans e JetBrains Mono). Usar cores semânticas verde favorável, amarelo atenção moderada, laranja desfavorável, vermelho atenção prioritária e cinza indisponível/desatualizado. Reaproveitar tokens e verificar contraste antes de propor novos. Fornecer texto e ícone, não depender da cor. O anel tem valor textual e rótulo acessível, e não aparece como 0% quando a nota é nula. Estados de carregamento, erro acionável, cobertura parcial e ausência são distintos. `Drawer` gerencia foco, teclado, Esc e retorno. Navegação por botões explícitos para reordenar, além de arrastar se fizer sentido. Tooltips acionáveis pelo teclado, expansão com `aria-expanded` e respeito a movimento reduzido. Painéis recolhidos por ação do usuário. Cartões clínicos e KPIs existentes preservam a correspondência entre contador e filtro. [Design System](docs/DESIGN_SYSTEM.md), [exceções](docs/DESIGN_SYSTEM_EXCEPTIONS.md).

Para personalização, manter os IDs antigos e migrar chaves de widget, ordem e áreas para preferência v2 compatível. Permitir favoritos, ocultação individual e restauração por layout, com aviso de falha no armazenamento. Guardar somente IDs e preferências de layout no `localStorage`, sem valores ou histórico de saúde. Voltar ao layout clássico é o primeiro mecanismo de rollback visual.

Referências de produto: WHOOP e Oura para relação de recuperação e contexto pessoal; Garmin para VO₂ por modalidade; Athlytic para leitura de sinais fisiológicos; InsideTracker para navegar de marcador a referência; Apple Health para hierarquia e tendência. São referências de interação, sem reutilização de fórmulas ou interfaces proprietárias. [WHOOP Recovery Impacts](https://support.whoop.com/s/article/Recovery-Insights), [Oura Readiness](https://ouraring.com/blog/readiness-score/), [Garmin VO₂](https://support.garmin.com/en-US/?faq=lWqSVlq3w76z5WoihLy5f8), [Athlytic](https://www.athlyticapp.com/), [InsideTracker](https://developer.insidetracker.com/docs/supported-biomarkers), [Apple Health](https://support.apple.com/guide/iphone/view-your-data-in-health-iphe3d379c32/ios).

## 7. Banco de dados, desempenho, migração e reversão

| Etapa | Alteração de persistência proposta | Motivo e reversão |
|---|---|---|
| P0 | Sem migração de esquema. Leitura por intervalo e qualidade existente. Medir origens/métodos ausentes em modo somente leitura. | Correção reversível por versão de código. Proibir mutação ou reconstrução de datas legadas sem plano autorizado. |
| P1 | Se cobertura exigir, expandir proveniência existente com timestamps de medição/ingestão e contexto de método opcionais, preservando `observed_at` legado. Uma revisão de metas de sono com `effective_from`, `goal_key`, unidade/valor, origem e revisão torna histórico reproduzível. Preferir histórico de metas vigente quando já existir (Passos); completar só o domínio faltante. | Aditiva. Leitura distingue meta sem vigência conhecida e bloqueia recomputação retroativa com meta atual. Registrar a regra anterior e a revisão. |
| P1/P3, sob evidência | Cálculo sob demanda é a opção inicial. Se desempenho ou reprodução do exibido exigirem, adicionar tabela pequena de resultados derivados com chave `(date_ref, metric_key, method_id, method_version, inputs_hash)`, nota/nulo, estado, confiança, corte, evidência mínima e momento do cálculo. Índice por métrica e data. Campo de tipo distingue prontidão, adesão e avaliação. | Uma consulta GET não grava cache persistente. Materialização eventual explícita local, idempotente e com retenção definida. Evidência ligada a IDs/revisões ou snapshot mínimo local para garantir reprodução após correções de origem. |
| P3 | Campos opcionais `readiness_self_score` e `perceived_sleep_quality` em `daily_checkins`, se a UI precisar de conceitos separados. Insights derivados sob demanda; reusar armazenamento de mudanças e feedback existentes. | Migração aditiva e valores legados nulos. Registros de check-in e feedback preservados. |
| P4 | Preferências v2 no navegador. Aumentar metadados de histórico de idade apenas se a trilha atual não tiver data da coleta, método/fit, versão e referência dos insumos suficientes. | Manter preferências v1 durante a transição. Novos metadados não retificam registros antigos automaticamente. |

**Custo de consultas.** O arquivo operacional media cerca de 1,36 GB (1,27 GiB). A consulta por intervalo em `daily_metrics` usou o índice único de `date_ref`. Uma consulta granular de teste por provedor, tipo e tempo usou índice de provedor/tipo e ordenação temporária. Não foi encontrado índice composto que cubra os três. P0/P1 devem usar as tabelas diárias e consultas explícitas em lote, com projeção de colunas, sem carregar `raw_json` ou fazer uma consulta por dia. P3 aplica paginação para eventos e granularidade progressiva. Antes de propor um novo índice, medir `EXPLAIN QUERY PLAN` de queries reais, custo em disco, crescimento de WAL, tempo de criação e impacto na ingestão em cópia isolada. Não fazer backfill de amostras para preencher heatmap.

**Cache e consistência.** Preferir memoização no escopo da requisição e cache local de curta duração por proprietário, faixa, fuso, método, revisão de metas e revisão dos dados. Invalidar após ingestão web, webhook, agendador, inserção manual, correção, alteração de check-in ou unidade. Se a revisão compartilhada entre processos ainda não estiver disponível, dispensar cache cruzado. Um insumo corrigido em `D` invalida `D` e o máximo das janelas futuras que dependem dele, inclusive comparação semanal e episódios. Respostas de saúde usam `Cache-Control: no-store` no HTTP. Sem telemetria externa, armazenar localmente contadores agregados de latência, tamanho e elegibilidade.

**Execução e rollback.** Para mudanças aprovadas de esquema ou dados, fazer dry-run numa cópia sem credenciais usando testes sintéticos, medir espaço para DB + WAL + backup e obter aprovação operacional. Criar e verificar backup pelo módulo `src.longevidade.backup` e testar restauração isolada antes do cutover. Coordenar escrita com `file_sync_lock` e o agendador diário 07h/21h. Aplicar migração aditiva transacional com `PRAGMA user_version`, checar integridade, contagens agregadas, consultas e compatibilidade, e validar ausência de escrita nos GETs. Rollback de produto desativa o recurso sem excluir originais. Rollback binário respeita a recusa de versões futuras: se o executável antigo não aceitar o schema novo, recuperar versão compatível ou restaurar backup em diretório isolado, preservar o banco mais recente e reconciliar escritas posteriores antes de qualquer troca. A rotina existente de reconciliação Zepp admite prévia e reversão por ID, com verificação de alterações concorrentes. Mantê-la fora do rollout da dashboard.

## 8. API e arquivos impactados

### 8.1 Endpoints

Todas as leituras novas ficam atrás da autorização de proprietário. Datas validadas como civis, parâmetros e chaves enumerados, faixas limitadas, erros de contrato em 422 e indisponibilidade válida em 200 com estado e motivos. Uma falha técnica permanece erro. Respostas agregadas indicam fuso, `date_ref`/`today`, `as_of`, revisão de dados e versões. Valores nulos são serializados como nulos.

| Etapa | Endpoint recomendado | Contrato |
|---|---|---|
| P0 | **Evoluir** `GET /api/daily-guidance?date_ref=D` | Janela correta, razões por sinal, contagens de calibração, disponibilidade e última observação. Campos novos aditivos. Preservar estados e compatibilidade no período de transição. |
| P0 | **Reusar** `GET /api/metrics?start_date=&end_date=` e `GET /api/quality/daily?date_ref=` | Projeção temporária de leituras da mesma data; antigo `days=N` permanece para consumidores existentes. Não alterar silenciosamente o limite de 90 dias da consulta civil atual. |
| P1/P2 | **Novo** `GET /api/dashboard/day?date_ref=D` (opcional, assume Hoje) | Um payload compacto com prontidão, confiança, comparações, fatores, orientação, métricas, proveniência e até sete pontos por métrica elegível. Resolução comum de data. Detalhes em endpoints separados. |
| P2/P3 | **Novo** `GET /api/dashboard/series?metric=&start_date=&end_date=` | Até 366 dias por consulta em resolução diária, com unidade, valores, notas e motivos, referência histórica, metas vigentes e cobertura. O calendário reutiliza esta série; detalhe de eventos vem da Timeline. Originais granulares Zepp preservam seu endpoint e paginação. |
| P3 | **Novo** `GET /api/context/insights?date_ref=D` | Insights determinísticos com evidência, relevância, versões e janelas. Feedback reutiliza `POST /api/context/feedback` após validar identidade de regra. |
| P3 | **Evoluir** `GET/PUT /api/checkins/{date_ref}` e **reusar** `GET /api/timeline` | Campos subjetivos opcionais; Timeline filtra intervalo do dia e tipos de eventos. Para detalhe de treino reusar `GET /api/workouts/{workout_id}`. |
| P3 | **Novo** `GET /api/reports/weekly?week_of=D` | Encapsula leituras existentes de resumo semanal, sinais e metas. Determinístico e local, com semana, indicadores, cobertura e evidência. |
| P4 | **Evoluir** `GET /api/context/before-after/{intervention_id}` | Acrescentar durante, perdas de cobertura, confundidores, versões e janela de transição. Reusar `GET /api/biomarkers/derived`, `/api/phenoage/history`, `/api/kdm/history`, `/api/kdm/latest` e avaliações físicas no painel de longevidade. Criar agregador de longevidade só se o volume/consistência justificar. |

Exemplo de campos do contrato de um indicador. Dados sintéticos, exclusivos de especificação:

```json
{
  "metric_key": "hrv_ms",
  "date_ref": "2026-11-20",
  "value": 30,
  "unit": "ms",
  "value_kind": "observed",
  "status": "baseline_insufficient",
  "score": null,
  "confidence": "unavailable",
  "provenance": {
    "source": "Zepp",
    "method": "RMSSD_mean",
    "measured_at": null,
    "time_precision": "day"
  },
  "reasons": [{"code": "baseline_insufficient", "valid_days": 6, "required_days": 9}],
  "method_version": "hrv.rmssd.personal@1.0.0"
}
```

### 8.2 Estrutura de diretórios e componentes

| Área | Evoluir | Novos arquivos quando necessários |
|---|---|---|
| Dados e ingestão | `src/longevidade/db/repository.py`, `db/migrations.py`, `ingestion/{zepp_importer,google_importer,hevy_client}.py`, `integrations/google_health/client.py` | Migrações no registro existente e testes de proveniência/temporalidade. |
| Pontuação | `algorithms/{daily_guidance,personal_baseline}.py`, `context/baselines.py`, `ai/context_builder.py` | `src/longevidade/metrics/observations.py` para contrato compartilhado e `metrics/scoring.py` para políticas e confiança, dividindo arquivos apenas se a dimensão justificar. |
| API | `backend/app/routers/{metrics,quality,daily_guidance,checkins,context_insights,reports}.py`, `backend/app/main.py` | `backend/app/routers/dashboard.py`, modelos Pydantic na fronteira da rota. |
| Contexto e relatórios | `src/longevidade/context/{service,change_detection,windows,confounders}.py`, `src/longevidade/reports/briefing_context.py` | `context/insights.py` e `reports/weekly_summary.py` se a ampliação não couber nas responsabilidades atuais. |
| Hoje e navegação | `frontend/src/App.tsx`, `DateNavigator.tsx`, `DailyGuidanceCard.tsx`, `MetricCard.tsx`, `DataConfidenceBadge.tsx`, `DailyCheckinCard.tsx`, `OverviewSection.tsx` | Em `frontend/src/components/dashboard/`, orquestração de Hoje, `ReadinessPanel.tsx` ao evoluir o card existente, `MetricDetailView.tsx`, `HealthHeatmap.tsx` e `WeeklySummary.tsx`. |
| Séries, pilares e preferências | `dashboard/{DashboardSeries,DashboardEditor,CustomDashboard}.tsx`, `dashboard/{dateRange,preferences}.ts`, `PhenoAgeWidget.tsx`, `profile/BiologicalAgeSnapshotCard.tsx`, componentes de timeline e insights | Um `LongevityPanel.tsx` que compõe resultados atuais. Representação mínima de série que funcione no heatmap, detalhe e gráficos. |
| Validação e documentação | `tests/`, testes colocados junto aos componentes, `frontend/e2e/` e `docs/{PRD,ARCHITECTURE,DATABASE,API,SECURITY,DESIGN_SYSTEM,DESIGN_SYSTEM_EXCEPTIONS,CODE_STYLE}.md` conforme impacto | Especificação versionada das metodologias e exemplos determinísticos com vetores sintéticos. |

## 9. Evidência científica, riscos e decisões

| Tipo de evidência | Serve de base para | Limite |
|---|---|---|
| Diretrizes e consenso profissional | Duração/regularidade de sono, atividade física, referência e protocolo clínico no contexto aplicável | Referência populacional com população, técnica e data. Fórmulas de aderência, pesos, prazos e limiares de alertas deste plano exigem validação própria. |
| Padronização de variabilidade e estudos em protocolos específicos | Definição de RMSSD, controle de janela, postura, sensor e interpretação intraindividual | Resultados de ECG, PPG em repouso e PPG noturna podem divergir. Um estudo em treino orientado por HRV não valida uma nota de treino intenso para qualquer usuário. [Validade de PPG em repouso em protocolo específico](https://pmc.ncbi.nlm.nih.gov/articles/PMC8747571/). |
| Coortes observacionais e registros de teste | Trajetória de passos, regularidade, VO₂ e localização em população de referência | Associações e percentis descrevem os grupos estudados; condições e equipamentos modulam comparabilidade. Nenhum uso causal automático. |
| Fórmulas de idade biológica publicadas | PhenoAge e KDM com insumos e método identificados | São estimativas com incerteza; comparações requerem o mesmo algoritmo, referência e painel. Não converter diferenças pequenas em afirmações de envelhecer ou rejuvenescer. |
| Heurísticas do Hub | Baseline robusto operacional, cobertura, buckets, confidence, prontidão e alertas | Versionar, testar em sombra, documentar hipóteses e limitar a uso informativo. Alterar estratégia se o score aumentar interpretações enganosas. |

Riscos prioritários e controles:

1. **Falso dado atual ou falha mascarada.** Distinguir coleta, apuração e ingestão. Usar `D` e timezone canônicos, guardar motivos e testar meias-noites, viagens e atrasos.
2. **Queda abrupta de cobertura por legado.** Medir elegibilidade por método/dispositivo antes de promover, preferir estado de calibração verificável a preencher valores e preservar a série legada rotulada.
3. **Multiplicidade, viés de dispositivo e mudança de regime.** Estratificar por modalidade, trocar baseline ao trocar hardware, monitorar distribuição de razões e alertas em piloto e rever thresholds. Um desvio extremo pode refletir artefato ou condição real.
4. **Look-ahead e comparações falsas.** Excluir `D` e datas posteriores do baseline. TTL e regras de metas/versões devem depender da data avaliada, sem aplicar preferências de hoje a séries históricas. Replay em modo `as_of` usa somente dados que existiam até o corte.
5. **Privacidade e autorização.** Restringir endpoints a proprietário, manter respostas sem cache intermediário, omitir identificadores sensíveis e payloads de logs, evitar novos acessos de Personal ou envio automático a LLM. Testar fronteiras de autorização e Origin sem alterar a política atual.
6. **Peso operacional e regressões.** Evitar duplicar `health_data_points`, controlar tamanho de payload e medir UI com massa sintética realista. Reusar UI, integração, fórmulas e backups existentes. Manter rollback de camada sem restaurar todo o banco por uma regressão visual.
7. **Peso, pressão, SpO₂ e metabolismo:** diferenciar alerta de dado, meta pessoal e sinal clínico. Qualquer limiar de alerta exigirá revisão de unidade, contexto, população, fonte e protocolo.

**Por decidir antes da liberação clínica ou do piloto:** política e limites de escore para SpO₂, pressão e laboratórios; qual referência de VO₂ e KDM é aplicável; quais protocolos Zepp/Google são comparáveis; limites de exclusão de artefatos, amostras mínimas e qualidade por dispositivo; faixa e peso de carga se os dados sustentarem um piloto. Requerem evidência local, definição de produto e revisão apropriada. Os passos de confiabilidade de P0 podem avançar sem essas decisões após aprovação do plano.

## 10. Roadmap, validação e critérios de aceitação

| Etapa | Entregas em ordem e dependência | Aceitação objetiva |
|---|---|---|
| **P0 — Confiabilidade** | P0.1 congela fixtures do caso histórico e de dia recente. P0.2 define dia civil e atualização de tela. P0.3 corrige histórico ancorado na data, razões por métrica e divergências de qualidade. P0.4 mede cobertura e identifica opções de consolidação. | Mesmo valor e dia entre card e orientação; caso sintético calculável após correção e invariável ao acrescentar datas futuras; data realmente vazia permanece nula; método e fonte são explicáveis; refresh sincronizado; sem alteração de schema ou de histórico operacional. |
| **P1 — Motor** | Após P0. P1.1 resolvedor e catálogo; P1.2 baselines e confiança; P1.3 políticas sono/RMSSD/RHR/passos, composição de prontidão atrás de opção local; P1.4 replay em cópia autorizada ou conjunto sintético representativo, revisão dos motivos e política de cobertura. | Cada nota reproduzível a partir dos insumos, método e metas; testes de limites, null, zero válido, dispersão, fuso e amostras incompatíveis; mudanças relevantes alteram componente correto; pontuação e confiança independentes; tráfego de laboratório excluído do score diário. |
| **P2 — Dashboard 3.0** | Após P1. P2.1 payload diário; P2.2 painel Prontidão, cards e sparklines; P2.3 pilares, drawer e leitura diária coerente nos quatro layouts. | Anel, confiança, fatores, meta e baseline; ontem e sete dias exibidos quando comparáveis; origem/data acessíveis; ausência, estado parcial e erro distintos; 375/1280 px, ambos os temas, teclado e contraste; layout legado disponível no rollout. |
| **P3 — Inteligência** | Depende de P1/P2. P3.1 séries, detalhe e calendário; P3.2 déficit 7/14/30, check-in e dedupe de carga; P3.3 insights, recordes selecionados e relatório semanal. | Mesma série e revisão em cards, calor e gráficos; dia vazio distinto de nota baixa; 7/30/90/180/365/custom exercitados; insights rastreáveis, com ID estável e supressão comprovada; totais semanais coerentes com as datas, treinos e metas; sem IA obrigatória e sem exportação automática. |
| **P4 — Longevidade e personalização** | Depende de P2/P3. P4.1 valida resultados existentes de idade e cobertura; P4.2 painel e intervenções; P4.3 favoritos e migração de preferências; P4.4 revisão de métricas clínicas opcionais. | PhenoAge e KDM com datas, versões, inputs e deltas; comparações só com métodos compatíveis; antes/durante/depois com perdas e confundidores; reordenar, ocultar, favoritar e restaurar funciona após recarregar; nenhuma regressão em exames, métricas, treinos e autorizações. |

### 10.1 Estratégia de testes e rollout

- **Unidade:** vetores analíticos para percentis, MAD zero, RMSSD constante na escala log, limites/igualdades das classes, arredondamento, seleção de baseline, truncamento, fim de janela, saída detalhada e nota parcial. Propriedades esperadas por método, inclusive saturação, invariância ao acréscimo de futuro e simetria onde aplicável. Recuperar amostras inválidas, zeros legítimos e dados desatualizados.
- **Integração com SQLite temporário:** fixture `client: TestClient`, keyring em memória, ambiente sem `.env` real, relógio fixado. Validar a matriz sem/uma/duas/três fontes, mesmo dia com dados mistos, precedência e reimportação, qualidade atômica, check-in omitido ou falha, dedup de treino, reprocessamento/idempotência, origem manual tardia, consentimento parcial, webhook com exclusão e regressões Zepp. Teste da rota P0 deve colocar pelo menos 60 linhas mais novas que a data pedida, mantendo sete anteriores elegíveis. Garantir GET sem escrita e Personal bloqueado.
- **Migração e desempenho:** criar banco anterior compatível, migrar, comparar contagens/assinaturas e rodar rollback/restore isolado. Carregar massa sintética equivalente ao uso real e cenário de sync simultâneo. Metas iniciais a calibrar: p95 local ≤250 ms para visão diária e ≤700 ms para série anual, cada uma em 50 chamadas, com medição de latência fria e quente, SQL e payload. Ajustar o alvo se o hardware ou a volumetria da baseline justificar. Verificar que carregamento de 365 dias não consulta amostras granulares em massa.
- **Frontend:** Vitest para estados, proveniência, navegação, ausência/lacunas, comparação, preferências v1/v2 e resposta HTTP fora de ordem. E2E Playwright com fixtures, teclado e foco, 375 e 1280 px nos temas claro e escuro, calendários mensal/anual, novos filtros e fluxo de manual/sync/check-in. Inspecionar snapshots e contraste, e só promover novos baselines Win/Linux após revisão. Executar lint, typecheck, Vitest, auditoria de design e `npm run build` após qualquer mudança em `frontend/`. Rodar E2E funcional e visual conforme regras do repo.
- **Rollout:** integração em incrementos pequenos. P0 atualiza caminhos antigos; P1 executa em sombra; P2 coloca Hoje 3.0 como opção antes de promovê-lo; P3/P4 liberam módulos após critérios. Avaliar frequência de insuficiência, proporção de método desconhecido, deriva de nota e quantidade de insights por semana. Revisar exemplos sintéticos rotulados, origem e clareza com o proprietário. A revisão científica define quais interpretações poderão sair do piloto.

### 10.2 Testes auditados e recomendações adicionais

O CI atual roda Ruff e Pytest, lint/typecheck, testes Vitest, auditoria de design, build e suíte visual/viewport. O harness isola o banco em fixtures e o cofre por monkeypatch. A cobertura existente inclui motor de orientação, qualidade, janela de métricas, baseline de Context, energia, check-ins, Google v4 e temporalidade, Zepp/reconciliação, Hevy, idade biológica e UI. Nesta auditoria, Ruff aprovou a verificação. As suítes completas passaram com **615 testes Python** e **522 Vitest** em 90 arquivos, incluindo os 39 e 47 testes focais executados antes. O Pytest apresentou aviso de depreciação do TestClient e o Vitest emitiu aviso de canvas no jsdom. As duas suítes terminaram sem falhas. Build, E2E e regressão visual não foram executados nesta entrega documental. O defeito histórico atravessa o endpoint e a query e não era coberto pelos testes puros do motor de orientação.

Recomendações decorrentes da auditoria:

1. Atualizar o guia de desenvolvimento em P0. Ele ainda menciona projetos irmãos, números históricos e advertência sobre fixture de KDM anterior ao isolamento atual. Usar a configuração e o CI como verificações e registrar divergências com o checkout.
2. Sanear o fallback de horário sintético da normalização Hevy antes de calcular consistência, e auditar a precedência de escrita manual, Zepp e Google por campo. Validar valores infinitos, datas inválidas e zeros sentinela na borda de ingestão.
3. Revisar os caminhos de qualidade preenchidos em chamadas separadas e as origens legadas sem método de HRV. Um dia com leitura recente e data de importação presente pode continuar com horário real desconhecido.
4. Reduzir requisições concorrentes e acoplamento de `App.tsx` junto do agregado diário. Medir antes de extrair módulos amplos. A escolha de arquitetura mantém SQLite e dependências instaladas.
5. Definir política de retenção e custo de consultas granulares antes de qualquer lote. O histórico Zepp já tem mecanismo de reconciliação passível de revisão e autorização próprias.
6. Vincular cada metodologia e política ativa às evidências, ao responsável pela revisão e aos testes de referência. Manter registro de alterações de pesos, janelas, limiares e elegibilidade para comparações históricas.

Limites desta entrega: inspeção de código, documentação, testes existentes e consulta SQL agregada em modo somente leitura. A auditoria não sincronizou serviços externos, acionou o agendador, acessou credenciais nem executou migrações. A reprodução do problema histórico foi validada na rota com SQLite em memória e em leitura controlada do banco local; a sessão do navegador e a data do relato original não estavam disponíveis para confirmar aquele episódio específico. Nenhum algoritmo ou componente 3.0 foi implementado nesta etapa.

## 11. Registro de execução — 28/11/2026

Este registro complementa a auditoria acima, que descreve corretamente o estado anterior à aprovação e execução do plano. O trabalho abaixo é uma primeira entrega evolutiva e opcional; não representa a conclusão integral de P0–P4 nem uma promoção clínica dos algoritmos.

### Entregue

- **P0:** orientação diária e construtor de contexto agora ancoram o histórico à data civil do usuário e ao fuso do perfil. A consulta de baseline não deixa datas futuras expulsarem dias anteriores elegíveis. A falha do armazenamento local de métricas não é apresentada como dado fisiológico ruim.
- **P0 — causa temporal adicional:** o Doctor Briefing ainda usava `date.today()` do host e cortava `created_at` do SQLite como texto. Corrigido para usar a data civil do perfil nos relatórios Markdown/PDF e converter timestamps UTC (incluindo virada de dia) ao fuso antes de montar a linha do tempo; regressão testada com evento às 23h30 em São Paulo.
- **P1:** motor sob demanda `health-scoring@1.0.0`, com métodos separados para duração do sono, RMSSD verificável, FC de repouso, respiração descritiva, passos/meta e disposição. Baselines individuais usam mediana e MAD com suficiência explícita; ausência, origem não verificável e baixa confiança não viram zero. Prontidão exige cobertura objetiva mínima e mantém confiança separada da nota. Fórmulas e limites estão em `docs/HEALTH_SCORING.md`.
- **P2:** Hub 3.0 pode ser escolhido como layout da dashboard, preservando o layout clássico como padrão. Inclui prontidão diária, fatores, confiança, dados/proveniência, comparação compatível, séries com intervalos de 7/30/90/180/365 dias e período personalizado, e agrupamento visual dos quatro pilares sem nota agregada. O painel de prontidão foi reorganizado conforme o conceito visual enviado: anel, interpretação e fatores no destaque, comparações compactas, barras para sono/VFC/FC de repouso/disposição e orientação em faixa própria; componente sem nota fica cinza e não recebe zero.
- **P3:** série diária alimenta calendário mensal/anual; foram adicionados insights determinísticos com evidências para sinais selecionados, estimativa de déficit de sono em 7/14/30 dias e resumo semanal. Nesta continuação, o resumo compara prontidão somente entre semanas com método compatível e pelo menos quatro dias elegíveis por período; a janela de baseline da semana anterior é carregada integralmente; a média de sono exclui observações sem qualidade elegível; os treinos são contados sem truncamento, discriminados por origem e declarados como não deduplicados entre fontes. O relatório Markdown fica disponível para download manual. Os endpoints são somente leitura e os resultados são calculados sob demanda.
- Correção responsiva no cabeçalho reutilizado de idade biológica identificada pela matriz mobile; preferências de layout têm cobertura unitária.
- A leitura de PhenoAge/KDM no perfil passou a identificar a estimativa e seu método, sem rótulos de rejuvenescimento ou de velocidade baseados na razão entre idades; inclui referência populacional e limitações. O objetivo de perfil foi renomeado para “Acompanhar PhenoAge”.
- Nenhuma migração, escrita no banco operacional, sincronização externa ou alteração de integração foi executada.

### Continuação — resumo semanal exportável

- `GET /api/dashboard/weekly` retorna a comparação com a semana anterior somente quando ambas têm pelo menos quatro dias pontuáveis com componentes e referências compatíveis. A consulta começa 67 dias antes da segunda-feira atual para preservar os 60 dias de histórico exigidos pelo cálculo do início da semana anterior.
- A média semanal de sono considera apenas observações com qualidade elegível; ausência e observação inelegível ficam separadas. A contagem de treinos não usa limite de listagem, separa Hevy, Zepp e outras origens e informa que não deduplica sessões entre fontes.
- A interface oferece download manual do relatório Markdown, que inclui período, cobertura, evidências diárias, fontes, orientação informativa e limites metodológicos.
- Testes focais cobrem compatibilidade entre semanas, histórico do baseline, filtros de qualidade, mais de 100 registros de treino e o link de download.

### Continuação — insights, intervenções e favoritos

- **P3 — insights:** a regra `dashboard-insights@1.1.0` (`rule_id @2`) conserva somente o episódio sustentado mais recente por métrica e gera o insight de déficit de sono quando cruza o limite de 120 minutos, comparando a janela anterior. O mecanismo continua determinístico e sem gravação de estado.
- **P4 — intervenções:** `/api/context/before-after/{id}` mantém os campos legados e passa a retornar média, mediana, cobertura e janela de observação para antes, durante e após, quando o fim está registrado. O resumo é descritivo, respeita dados ausentes e o fuso do perfil; não interpreta associação como causalidade.
- **P4 — favoritos:** indicadores elegíveis podem ser favoritados nos cards do Hub 3.0. A preferência é local ao navegador, validada ao carregar e os favoritos aparecem primeiro na lista. A restauração de layout não apaga os favoritos.
- Não foram alterados dados operacionais nem adicionadas tabelas nesta continuação.

### Estado parcial no checkpoint anterior à autorização de schema (atualizado pela seção 12 quando aplicável)

- P0 não alterou de forma abrangente o ciclo de atualização das demais telas nem resolveu toda a atomicidade/proveniência dos fluxos de ingestão.
- P1 não foi promovido após replay representativo sobre cópia isolada de dados reais. A prontidão é experimental. Carga de treinamento não recebe peso; indicadores sem método comparável, cobertura suficiente ou metodologia segura permanecem sem nota.
- P2 ainda não substitui o layout clássico por padrão e não cobre todas as telas de detalhe exigidas no plano.
- P3 ainda não entrega check-in ampliado, deduplicação/razão de carga entre treino e recuperação ou recordes pessoais. A migração para os dois campos opcionais do check-in aguarda autorização explícita. As integrações e o check-in atuais foram preservados.
- P4 reaproveita o resumo e os registros existentes de PhenoAge/KDM e acrescenta comparação descritiva antes/durante/após e favoritos locais dos sete sinais expostos no painel de prontidão. Ainda falta validar uma trajetória de longevidade; exames e demais cartões não participam dos favoritos. Pilares novos são apenas agrupamentos sem pontuação.
- Pontuações clínicas para pressão, SpO₂, exames laboratoriais e demais itens sem política validada continuam deliberadamente indisponíveis. O histórico de metas não é versionado; quando a meta pessoal atual é usada para reproduzir dias antigos, isso está identificado na documentação como limitação.

### Validações da continuação

- Backend: Ruff aprovado e **628 testes Pytest aprovados** (incluindo 7 testes focais da dashboard); permanece um aviso de depreciação do `TestClient`.
- Frontend: **529 testes Vitest aprovados**, typecheck aprovado e build aprovado. O lint terminou sem erros e manteve 145 avisos existentes; a auditoria de design continua em `WARN` por dívida de tokens/controles nativos. O bundle principal gerado tem 517,17 kB e excede o limite informativo de 500 kB.
- E2E do Hub: **8/8** combinações passaram (dark/light, 375/1280 px, Chromium/mobile), incluindo o link de download; não houve overflow horizontal.
- `git diff --check` passou. A base operacional `data/longevity.sqlite3` não aparece alterada; nenhuma migração, sincronização externa, commit ou deploy foi executado.

### Verificações adicionais — continuação P3/P4

- Backend: Ruff aprovado e **629 testes Pytest aprovados**; há um aviso de depreciação do `TestClient`.
- Frontend: **531 testes Vitest aprovados**, typecheck aprovado e build aprovado. Lint sem erros, com 144 avisos; auditoria do design system em `WARN`. O bundle principal tem 519,67 kB, acima do limite informativo de 500 kB.
- E2E do Hub: **8/8** combinações dark/light em 375/1280 px passaram, incluindo a resposta ampliada do resumo e seus controles; nenhum overflow horizontal.
- Testes de UI também cobrem favoritos e as três fases de intervenção. O diff não mostrou alterações no banco operacional.

### Verificações desta execução

- Ruff e suíte backend: **627 testes aprovados**, com um aviso de depreciação do `TestClient`; a regressão de timezone também foi repetida isoladamente após fixar o perfil em `America/Sao_Paulo`.
- Frontend: **528 testes Vitest aprovados** em 91 arquivos; typecheck e build aprovados.
- E2E funcional: na suíte integral, **132 aprovados, 1 ignorado e 1 timeout intermitente** no clique de “Saúde” do cenário Chromium/iPhone SE. O arquivo de fluxos móveis foi repetido isoladamente e passou **16/16**; o caso de filtro de exames também passou isolado nas duas larguras móveis. Os quatro casos do Hub 3.0 passaram em dark/light a 375/1280 px e não houve overflow na matriz de viewports.
- Regressão visual: **24/24 aprovados** após revisão e atualização dos dois baselines desktop do Perfil (dark/light) para a explicação corrigida do PhenoAge.
- Lint: sem erros e com **145 avisos** no projeto. Auditoria do design system: `WARN` por dívida de raio/controles nativos e exceções documentadas. O bundle principal de **515,68 kB** ultrapassa o limite informativo de 500 kB do build.
- Banco operacional e diretório de dados não aparecem como alterados no Git; `git diff --check` passou. Nenhum commit ou deploy foi realizado.

## 12. Execução autorizada com alteração aditiva do SQLite — 28/11/2026

Esta seção atualiza os itens que estavam pendentes no registro anterior. A autorização posterior permitiu migrações SQLite. O objetivo continua sendo concluir o plano sem fabricar resultados clínicos nem reclassificar retroativamente a qualidade das integrações.

### Entregas desta continuação

- **P0 — data e revisão da tela:** a dashboard clássica consulta exatamente a data civil selecionada em `/api/metrics?start_date=D&end_date=D`, em vez de pesquisar essa data dentro das linhas mais recentes. A orientação histórica limita a janela a `[D−60,D−1]`; datas posteriores não expulsam o baseline. Sincronização, alteração de data e check-in invalidam a revisão da orientação.
- **P0 — origem e transação:** inserções manuais e importação Google Health API/arquivo salvam valor diário e respectiva proveniência no mesmo upsert. Falhas na API Google não são convertidas silenciosamente para o importador legado de arquivo. A importação por arquivo continua visível, mas sua qualidade é marcada como não verificável e não pode pontuar.
- **P1 — mesma prontidão nas telas:** `/api/daily-guidance` e `/api/dashboard/day` agora chamam `build_daily_readiness` (`health-scoring@1.1.0`), com método, baseline, qualidade, confiança e ausência iguais. A orientação conserva campos usados pelo componente legado. O cálculo do contexto interno da IA e a bateria Energy Bank seguem isolados; a projeção de RHR não participa do score da dashboard.
- **P1/P3 — check-in ampliado:** migração v28 adiciona `daily_checkins.readiness_self_score` e `perceived_sleep_quality`, ambas opcionais e limitadas a 1–5. O check-in visual inclui energia, humor, estresse, dor muscular, disposição e qualidade percebida do sono. A disposição substitui energia na prontidão quando preenchida; não são somadas. Qualidade percebida do sono é contexto, sem nota fisiológica.
- **Compatibilidade:** clientes antigos que omitem os campos novos preservam os valores previamente salvos; `null` explícito limpa o campo. Registros históricos permanecem `NULL`, sem backfill.
- **Reuso de recordes:** o máximo histórico de passos já existe na área de passos. Não foi criado um segundo “recorde de saúde” para métricas bidirecionais como VFC, RHR, SpO₂ ou peso, nas quais máximo/mínimo não significam universalmente melhora.
- **Docs e rastreabilidade:** `docs/API.md`, `DATABASE.md`, `ARCHITECTURE.md` e `HEALTH_SCORING.md` descrevem o contrato atualizado, a v28, o método 1.1.0 e os limites. Fórmulas permanecem heurísticas de acompanhamento e não são apresentadas como escala clínica validada.

### Migração, backup e integridade

- Antes da alteração foi criado e verificado `data/backups/longevity_backup_20261128_225124.zip` (backup íntegro do schema v27; restauração não aplicada).
- A v28 foi reproduzida primeiro em uma cópia isolada e aplicada ao banco operacional com `file_sync_lock` em `data/sync.lock`.
- Resultado observado: `user_version` 27 → 28; as três linhas existentes em `daily_checkins` foram preservadas; nenhum campo novo recebeu backfill; `PRAGMA quick_check = ok`; `PRAGMA foreign_key_check` sem violações. Nenhum dado histórico foi recalculado, sincronizado ou reimportado.
- Rollback preserva o banco v28 e restaura o backup somente em caminho isolado. Binários anteriores que recusarem schema futuro não devem abrir o banco novo; a restauração no caminho operacional exige uma decisão operacional posterior e reconciliação de eventuais gravações posteriores.

### Limites que permanecem deliberadamente fora da liberação

- **Prontidão real:** o replay de 365 dias em cópia do banco local produziu 0 dias pontuáveis. Os valores podem ser mostrados como observados, mas sua proveniência está predominantemente `not_verifiable`, a comparabilidade do protocolo RMSSD não está confirmada e faltam métodos em registros históricos. Por isso a interface retorna dados insuficientes/null, sem nota zero. Promover a nota, elevar confiança ou editar qualidade em lote seria enganoso sem validar origem e protocolo; nenhuma sincronização ou reconciliação foi autorizada por esta migração.
- **Carga e deduplicação de treino:** Hevy e Zepp não têm uma identidade cruzada comprovada para a mesma sessão nem política validada para combinar força, cardio e recuperação. O resumo mantém contagens por origem e declara que não deduplica; ACWR/razão de carga e peso na prontidão continuam desativados.
- **Longevidade longitudinal:** a leitura agregada do banco encontrou PhenoAge em apenas dois dias distintos e KDM em um. Isso não sustenta uma curva comparável nem uma taxa de envelhecimento. Os métodos continuam separados e sem score geral.
- **Recordes:** o recorde histórico de passos continua na área existente. Recordes para variáveis não monotônicas aguardam semântica definida por métrica; nenhum máximo ou mínimo fisiológico foi rotulado como melhora.
- **Política clínica:** scores para pressão, SpO₂, biomarcadores, VO₂ por percentil e pilares não foram habilitados. População, protocolo, unidade, idade/sexo e limites exigem política e revisão antes de publicação.
- **Histórico de metas:** a meta de sono atual segue sendo usada ao reproduzir datas passadas. O projeto não guarda o histórico anterior das alterações; não há como reconstruí-lo sem evidência. A nota histórica deve ser interpretada com essa limitação.
- **Rollout:** Hub 3.0 continua opcional e a dashboard clássica permanece padrão. A baixa elegibilidade observada impede promover o score como recurso operacional geral.

### Validações finais desta execução

- Backend: Ruff aprovado; **635 testes Pytest aprovados**, mais a repetição isolada do teste da rota de data futura. Permanece um `StarletteDeprecationWarning` sobre `httpx`/`TestClient`.
- Frontend: **533 testes Vitest em 91 arquivos**, typecheck aprovado, lint sem erros (144 avisos preexistentes) e build aprovado. O chunk principal tem 519,64 kB e supera o limite informativo de 500 kB.
- Auditoria de design: global `WARN` por dívida preexistente de raio e controles HTML nativos; tipografia micro, exceções, foco e movimento sem novas violações. Nenhum baseline foi atualizado nesta execução.
- Playwright funcional: **133 aprovados e 1 ignorado** na suíte integral; o cenário de falha/repetição foi repetido e passou em Chromium desktop e mobile após remover o alerta duplicado. Hub 3.0 passou em tema claro/escuro, 375/1280 px; a matriz informou zero overflow horizontal nos viewports verificados.
- Regressão visual: **24/24 aprovados** (mobile/desktop, dark/light).
- `git diff --check` aprovado. Nenhuma sincronização externa, reconciliação Zepp, commit ou deploy foi executado.
