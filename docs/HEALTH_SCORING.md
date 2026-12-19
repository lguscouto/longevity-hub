# Motor de Pontuação de Saúde — Hub 3.0

**Versão da prontidão noturna:** `health-scoring@2.1.1` · **Estado:** experimental e calculado sob demanda. A prontidão é compartilhada entre o modelo opcional Hub 3.0, a orientação diária clássica e as séries; ativar o novo layout não altera a metodologia.

## Prontidão noturna 2.1

O dia civil do perfil corresponde ao despertar do episódio principal. Havendo mais de um episódio na data, vence o de maior tempo dormido, com desempate pela extensão e horário de início. Todas as fases da nota vêm do mesmo episódio. A noite atual fica fora da referência. A meta usada é a configuração atual do perfil. A duração recomendada por AASM/SRS (pelo menos 7 h habituais para adultos de 18 a 60 anos) aparece como contexto quando a meta fica abaixo desse valor. [Consenso AASM/SRS](https://pmc.ncbi.nlm.nih.gov/articles/PMC4434546/).

| Sono | Peso | Regra experimental |
| --- | ---: | --- |
| Duração | 50% | Seja `r=min(minutos dormidos / meta em minutos, 1)`. Se `r≥0,80`, `85×r`; se `r<0,80`, `85×r×(r/0,80)²` (`acute_short_sleep_curve@1`). |
| Continuidade | 30% | `máx(0, 100 − 0,75 × min(WASO, 20) − 1,25 × máx(WASO − 20, 0))` |
| Profundo | 10% | Proporção sobre o tempo dormido. `máx(0, 90 − 12 × máx(|proporção − mediana| / máx(1,4826 × MAD, 5 pp) − 1, 0))` |
| REM | 10% | Mesma penalização simétrica da fórmula anterior, com uma série pessoal própria |

WASO é o tempo acordado entre adormecer e o despertar final. Como contexto, o painel usa referências adultas da NSF para WASO até 20 min, latência até 30 min, eficiência a partir de 85% e até um despertar maior que 5 min, conforme a disponibilidade de cada medida. A contagem de despertares longos exige linha do tempo íntegra com total acordado compatível. A contagem total e a nota da Zepp aparecem identificadas à parte. A regularidade usa a mediana das distâncias circulares do horário atual de início e fim para os horários das noites válidas dos sete dias anteriores (mínimo de três). As fases são estimativas de relógio usadas para acompanhar mudanças individuais. [Consenso NSF sobre qualidade](https://pubmed.ncbi.nlm.nih.gov/28346153/) · [Consenso NSF sobre regularidade](https://pubmed.ncbi.nlm.nih.gov/37684151/) · [World Sleep Society](https://sleepcognition-lab.org/wp-content/uploads/2025/04/1-s2.0-S138994572500173X-main.pdf).

**VFC e FC na janela de sono.** Os pontos são recortados pelo intervalo `[início, despertar)` em instantes com fuso. No RMSSD da Zepp, o prefixo numérico que representa a quantidade de pontos é removido da identidade lógica. O identificador bruto, os pontos armazenados e a média civil ficam preservados. Duplicatas idênticas contam uma vez. Valores conflitantes no mesmo instante ou múltiplas identidades invalidam o sinal. A cobertura mínima experimental é de 70% dos blocos de cinco minutos, com lacuna máxima de 60 minutos incluindo as bordas. Cobertura temporal e metadados de qualidade fisiológica têm campos próprios. A VFC noturna usa a mediana dos pontos de RMSSD do episódio (`zepp_rmssd_window_median@1`). A FC usa a média aritmética dos pontos de frequência durante a janela (`zepp_sleep_window_heart_rate_mean@1`). [Padrões de VFC](https://pubmed.ncbi.nlm.nih.gov/8737210/) · [Estudo de validação noturna em outros dispositivos](https://pubmed.ncbi.nlm.nih.gov/40834291/).

**Referência pessoal.** Profundo, REM, RMSSD e FC exigem pelo menos 18 noites ou dias válidos em 30, com alternativa provisória de 9 em 14. Ambas exigem 3 nos 7 dias anteriores. Origem, protocolo e dispositivo devem permanecer comparáveis quando a série usa identidade do dispositivo. A referência e o progresso acompanham a medida elegível; a nota individual depende da referência suficiente.

**Nota de VFC.** Seja `z = (ln(RMSSD) − mediana_log) / máx(1,4826 × MAD_log, ln(1,10))`. O escore é `85 − 20 × máx(−z − 1, 0) − 8 × máx(z − 2, 0)`, limitado ao domínio de 0 a 100. A classificação pessoal usa `z < −1`, `−1 ≤ z ≤ 1` e `z > 1`. A comparação histórica com média e desvio-padrão manteve a mediana e o MAD por limitar a influência dos extremos. Mudanças de relógio iniciam nova referência.

**Nota de FC.** A seleção prioriza a média na janela de sono, a estimativa de método identificado da Zepp e o repouso acordado explicitamente identificado, nessa ordem entre as medições elegíveis. Cada série usa a própria mediana. Para `Δ = valor − mediana`, a nota é `85 − 4 × máx(Δ − 3, 0) − 2 × máx(−Δ − 5, 0)`, limitada ao domínio de 0 a 100. Os limites de +3, +5 e +10 bpm descrevem o desvio. A persistência sinaliza três datas consecutivas acima de +3 bpm frente à referência do dia consultado. No repouso acordado, o painel também mostra a posição em relação à faixa geral de 60–100 bpm da AHA e apresenta o desvio pessoal à parte. [American Heart Association](https://www.heart.org/en/health-topics/high-blood-pressure/the-facts-about-high-blood-pressure/all-about-heart-rate-pulse).

**Nota geral e confiança.** Quando os três sinais têm nota, calcula-se `base=(35 × Sono + 30 × VFC + 25 × FC) / 90`; a prontidão é `floor(máx(0, base − penalidade_de_débito_recente) + 0.5)`, com meio arredondado para cima. Os pesos preservam a proporção objetiva anterior. A disposição de 1 a 5 do check-in fica visível como contexto. Em calibração, a API retorna `score: null`, a contagem de componentes e os motivos. VFC acima do habitual não gera fator favorável automático, e FC muito abaixo do próprio histórico permanece neutra. A nota é comparada somente entre dias de mesmo método, composição e referências compatíveis.

**Duração muito curta e histórico recente.** A curva não linear abaixo de 80% da meta aumenta a sensibilidade a noites muito curtas; 80% é um parâmetro heurístico de produto, não um limite clínico. Para referência, 3h38 com meta de 7h (52% da meta) produz 18,6/100 no subcomponente duração, ante 44,1/100 na curva linear anterior. O consenso AASM/SRS sustenta a importância de pelo menos 7 h habituais para adultos de 18–60 anos, mas não define pontos para esta curva.

A prontidão geral também recebe um ajuste separado pelo débito observado nas **duas datas civis anteriores**, isto é, janela de três noites incluindo a atual. A noite atual não entra neste ajuste: ela já compõe a pontuação de sono. Cada déficit anterior é `máx(0, meta_minutos − minutos_observados)`, ponderado por `2/3` para a noite anterior e `1/3` para a noite de dois dias antes. A penalidade é `min(8, soma_dos_déficits_ponderados / 60)` pontos, aplicada antes do arredondamento final. Só noites registradas com duração entre 1 e 1.080 min participam; lacunas são ignoradas e interrompem a contagem de noites curtas consecutivas. A resposta inclui as noites usadas, pesos, déficit ponderado e pontos subtraídos.

**Escolha da janela.** Uma simulação histórica somente de leitura comparou horizontes de 3 e 14 noites, usando os registros locais pontuáveis e mantendo os demais sinais iguais nos cenários de recuperação. Nos 70 dias pontuáveis simulados, o horizonte de 14 noites aplicou alguma penalidade em todos os dias e aproximou o caso atual do teto de 8 pontos; também manteve o efeito forte após noites adequadas. A janela de três noites produziu menor saturação, reduziu o efeito após cada noite adequada e zerou a contribuição após duas datas anteriores sem novo déficit. Por isso foi escolhida como ajuste de prontidão; a tendência mais longa permanece descritiva e não gera penalidade neste método. O intervalo de 14 dias da Oura inspira a análise de equilíbrio de sono de longo prazo, mas não é copiado para o ajuste agudo do Hub.

Garmin descreve o Training Readiness como combinação de sono da última noite, HRV, carga, recuperação e histórico de sono das três noites; Oura descreve um contribuinte separado de Sleep Balance baseado nas duas semanas anteriores, além de médias pessoais. As marcas não publicam uma fórmula completa que permita reproduzir seus pontos. Assim, o modelo do Hub usa esses princípios de janela como referência de produto, sem alegar equivalência ou validação clínica. [Garmin Training Readiness](https://www8.garmin.com/manuals/webhelp/GUID-EECCAC99-90D6-4AB1-9A3A-EC433D3365E2/EN-GB/GUID-C21BE0C8-A08E-4DA1-B6C6-2E0E2DDDB372.html) · [Contribuintes de prontidão da Oura](https://support.ouraring.com/hc/en-us/articles/360057791533-Readiness-Contributors) · [Consenso AASM/SRS](https://pmc.ncbi.nlm.nih.gov/articles/PMC4434546/).

A confiança do sono usa índice 65 com referência principal e 59 com referência provisória. Para série noturna válida de FC/VFC, o índice sobe de 60 a 74 conforme a cobertura vai de 70% a 100%, limitado a 59 quando metadados de qualidade do sinal não estão disponíveis. Medições elegíveis de FC sem cobertura temporal granular usam 65. Referência provisória também limita a confiança a 59. A confiança geral é a menor das três e fica indisponível durante calibração. O teto matemático do sono é 88, pois o peso de duração limita o seu próprio escore a 85. Os pesos, índices e cortes são heurísticas do Hub para acompanhamento pessoal.

Em `2.1.1`, cada data conta uma vez na referência pessoal. Duplicatas conflitantes da mesma data são excluídas. Sinais fisiológicos exigem origem, método e dispositivo identificáveis, exceto o registro manual explícito de repouso acordado. Resumos Zepp com cobertura desconhecida têm confiança limitada a 59.

## Indicadores civis e método anterior 1.2

As regras abaixo documentam os indicadores civis e o cálculo anterior. Em `health-scoring@1.2.1`, referências civis também excluem valores inválidos e datas duplicadas conflitantes e exigem proveniência identificável. Resultados anteriores usam `health-scoring@1.2.0`. A dashboard e a orientação diária usam a prontidão noturna descrita acima.
**Escopo:** acompanhamento pessoal informativo; não é escala clínica, diagnóstico, prognóstico nem recomendação de tratamento.

## Princípios

- A nota de um indicador e a confiança da estimativa são campos separados.
- Ausência, qualidade não verificável, método incompatível e baseline insuficiente retornam `score: null`, nunca zero artificial.
- O valor observado pode continuar visível mesmo quando não pode ser pontuado.
- Uma linha diária só é considerada para a data civil pedida. A API rejeita datas futuras e responde `Cache-Control: no-store`.
- Baselines excluem o próprio dia e datas posteriores. Amostras históricas precisam ter a mesma origem, método e dispositivo da observação atual. Resumos da Zepp seguem a exceção documentada abaixo.
- Exames laboratoriais, pressão arterial, SpO₂, VO₂ máximo, regularidade/qualidade do sono e composição corporal não recebem nota nesta versão. Os pilares organizam esses registros sem criar um escore agregado.
- Resultados são derivados sob demanda. A migração v28 adiciona apenas dois campos subjetivos opcionais ao check-in; não cria tabela de pontuações, cache nem altera histórico preexistente.

## Classificação interna

Antes da classificação, a nota é limitada a `[0, 100]` e arredondada ao inteiro mais próximo com meio arredondado para cima.

| Nota | Rótulo interno |
|---:|---|
| 90–100 | Excelente |
| 75–89 | Boa |
| 60–74 | Regular |
| 40–59 | Baixa |
| 0–39 | Muito baixa |

Esses rótulos são faixas de interface do aplicativo. Não foram validados como categorias de saúde.

## Métodos individuais ativos

Todas as fórmulas abaixo são heurísticas de produto. Um método pode produzir nota com qualidade parcial quando explicitamente aceito pela regra, mas essa condição é refletida na confiança. A unidade, a data e a origem continuam disponíveis no payload.

| Indicador | Elegibilidade e referência | Fórmula / método | Situações sem nota |
|---|---|---|---|
| Duração do sono | `30–1080 min`, qualidade aceita ou resumo Zepp elegível, e meta de sono do perfil entre `4–14 h` | `min(100, minutos_observados ÷ (meta_h × 60) × 100)` (`personal_sleep_duration_target@1`) | Ausência de meta, valor inválido ou evidência insuficiente |
| VFC · RMSSD | Método do dia em `RMSSD_mean`, `RMSSD` ou `rmssd_ms`; protocolo e origem/dispositivo comparáveis; histórico `high`, `verified` ou `accepted` | Logaritmo natural do RMSSD; mediana e MAD. Baseline de 30 dias com ≥18 dias válidos e ≥3 nos 7 dias anteriores; senão baseline de 14 dias com ≥9 e os mesmos 3 dias recentes. `z=(ln(x)-mediana_log)/max(1,4826×MAD_log, ln(1,10))`; abaixo de `z=-0,5`, `90+20×(z+0,5)`; acima, `90+min(5, 2,5×z)`. Fórmula preservada em `health-scoring@1.1.0` | Método desconhecido/incompatível, valor ≤0, qualidade não verificável ou baseline insuficiente |
| FC de repouso | `20–250 bpm`; mesma origem, método e dispositivo; qualidade aceita ou resumo Zepp elegível com os mesmos mínimos temporais de RMSSD | `z=(x-mediana)/max(1,4826×MAD, 3 bpm)`; nota `90−20×max(z−0,5,0)−10×max(−z−2,0)` (`rhr_personal_median_mad@1`) | Valor inválido, evidência insuficiente ou baseline insuficiente |
| Frequência respiratória | `4–60 rpm`; proveniência comparável; 30 dias/≥18 válidos e ≥3 recentes; fallback 14 dias/≥9 | `z=(x-mediana)/max(1,4826×MAD, 1 rpm)`; nota `95−20×max(|z|−0,75,0)` (`respiratory_rate_personal_median_mad@1`) | Valor inválido, qualidade não verificável ou baseline insuficiente. É exibida, mas não compõe a prontidão |
| Passos | Valor `≥0`; qualidade aceita; meta do dia herdada do detalhe Zepp daquele dia, senão da meta Zepp mais recente, senão meta padrão do app `8.000` | `min(100, passos ÷ meta_do_dia × 100)` (`steps_goal_adherence@1`). Mede adesão à meta de passos, não condição clínica ou atividade física total. | Meta ausente/inválida, valor inválido ou qualidade não verificável |
| Disposição percebida | Campo novo `readiness_self_score` de `1–5`; para compatibilidade, usa `energy_score` em registros/clientes legados que não forneçam disposição | `25 × (x−1)`; confiança `60` (`readiness_self_checkin@1` ou fallback `daily_energy_checkin@1`) | Check-in ausente ou valor fora da escala. Percepção subjetiva, não medida fisiológica |

A versão `1.1.0` registra a mudança de entrada para o componente subjetivo: a disposição para hoje tem precedência sobre energia quando preenchida. Os dois campos não são somados; o fallback permite reproduzir check-ins antigos sem alterar seus dados. `perceived_sleep_quality` também é armazenado no check-in, mas permanece fora da nota até que haja uma regra independente revisada. Campos novos omitidos por clientes antigos preservam o valor existente; um `null` enviado explicitamente pode limpá-lo.

### Calibração e comparação individual

Para RMSSD, FC de repouso e frequência respiratória, a referência é a mediana individual e a dispersão é o desvio absoluto mediano (MAD), que reduz a influência de extremos frente ao desvio-padrão. A janela principal é 30 dias; 14 dias é fallback provisório. Mínimos de cobertura recente evitam pontuar um valor isolado após um intervalo longo sem observação. Janela de 7 dias serve à verificação de recência, enquanto 60/90 dias não participam do cálculo nesta versão.

Esses mínimos são parâmetros experimentais, não limiares fisiológicos. Alterações de dispositivo, fonte ou método quebram a comparabilidade do baseline. Percentis 16/84 são devolvidos como descrição do histórico quando disponíveis; não são intervalos clínicos.

A meta de sono é lida do perfil atual. O esquema atual não guarda histórico de versões dessa preferência; portanto, ao reavaliar uma data antiga a nota usa a meta atualmente configurada. As comparações da prontidão exigem mesma versão, conjunto de componentes, pesos, método, baseline, referência e proveniência. A comparação semanal também exige pelo menos quatro dias comparáveis. Sem comparabilidade, a UI omite o delta/média e explica a falta de cobertura.

### Resumos da Zepp com cobertura desconhecida

A versão `1.2.0` aceita, na prontidão e nas séries de duração do sono e FC de repouso, resumos da data selecionada com origem Zepp, método reconhecido, valor plausível, contagem positiva, referência SHA-256 de importação e ausência de avisos de qualidade. O status original permanece `not_verifiable` e a cobertura continua desconhecida. A nota indica a evidência `zepp_summary_unknown_coverage`. O resumo semanal (`/api/dashboard/weekly`) e os insights/déficit de sono (`/api/dashboard/insights`, `dashboard-insights@1.2.0`) aceitam como noite elegível tanto medições diárias verificadas quanto episódios granulares íntegros de sono (`zepp_sleep_episode`, mesmo critério de entrada da prontidão `health-scoring@2.1.1`), preservando os critérios estritos sobre resumos diários sem evidência granular e registrando a origem de dispositivo para detecção de trocas.

A FC de repouso exige dispositivo identificado. O importador registra separadamente a FC de repouso diária, a FC durante o sono do fluxo de prontidão e a FC durante o sono do resumo da pulseira. Para linhas antigas com método genérico, o Hub consulta os arquivos retidos de frequência cardíaca e prontidão. Só usa um método quando consegue corroborar o valor armazenado na mesma data. Essa confirmação depende da disponibilidade dos arquivos locais e não altera o histórico no banco. O baseline da FC pode usar resumos que atendam aos mesmos critérios quando o valor atual também for um resumo elegível.

## Prontidão diária

| Componente | Peso inicial |
|---|---:|
| Duração do sono | 35% |
| RMSSD | 30% |
| FC de repouso | 25% |
| Energia percebida | 10% |
| Carga de treino | 0% |

A prontidão é a média ponderada dos componentes pontuáveis, renormalizada pelo peso disponível. São exigidos ao menos dois dos três sinais objetivos (sono, RMSSD, FC de repouso) e peso objetivo elegível de pelo menos `55%`. Com dois sinais, a estimativa é parcial e a confiança tem teto moderado. Quando a estimativa usa resumo Zepp com cobertura desconhecida, o teto do índice de confiança é 59 e a cobertura do cálculo é marcada como parcial, mesmo que haja três sinais. Com menos sinais elegíveis, `score` é nulo. A carga de treino é exibida como contexto separado.

Fatores listam a contribuição em relação à âncora interna de 90 pontos e são ordenados pela magnitude. A orientação é conservadora, não incentiva automaticamente treino intenso e recomenda considerar a disposição da pessoa. Nenhuma orientação substitui avaliação profissional.

## Confiança

O índice é independente da nota e heurístico. Dimensões normalizadas:

- **C — completude:** `coverage_pct / 100`, limitada a `[0,1]`; se não existe cobertura registrada, `0,5`.
- **F — atualidade da data:** `1` quando a observação pertence à data civil pontuada. A função reserva `0,5` para um chamador que marque explicitamente contexto histórico; os endpoints atuais pontuam cada série como observação da própria data.
- **Q — qualidade:** `1` para `high`/`verified`/`accepted` e `0,5` para `medium`/`partial`. Resumos Zepp elegíveis têm `Q=0` e teto de confiança de 59. Nos demais casos, `Q=0` bloqueia o cálculo.
- **B — baseline:** `1` para janela de 30 dias; `0,5` para 14 dias. É removido do denominador em métodos que não exigem baseline.

Quando aplicável, `I = 100 × Σ(peso_da_dimensão × valor) ÷ Σ(pesos aplicáveis)`, com pesos `C=0,30`, `F=0,25`, `Q=0,25`, `B=0,20`. Os rótulos são `alta ≥80`, `moderada ≥60`, `baixa >0` e `dados insuficientes` para zero. Cobertura parcial da prontidão limita o índice a 79. A energia percebida recebe confiança moderada fixa; seu campo não está sujeito à qualidade de sensor.

`observed_at` do legado representa ingestão, não necessariamente instante de medição. A versão atual usa a data civil da linha e os estados de qualidade como proxy de atualidade; não infere o horário físico de uma amostra ausente. Por isso, método ou atualidade sem proveniência suficiente devem ser tratados como limitação, e novas regras de TTL dependem de metadados de medição confiáveis.

## Insights e déficit de sono

As regras determinísticas versionadas (`dashboard-insights@1.2.0`) são:

- FC de repouso ≥5% acima da mediana individual por pelo menos três dias consecutivos pontuáveis (ou, na ausência de série diária verificada, a FC noturna elegível do motor `health-scoring@2.1.1` dentro de mesma origem, método e dispositivo).
- RMSSD ≤15% abaixo da mediana individual por pelo menos três dias consecutivos pontuáveis (ou, na ausência de série diária verificada, o RMSSD noturno elegível `hrv_nightly` dentro de mesma origem, método e dispositivo).
- Déficit de sono estimado em 7, 14 e 30 dias, somando `max(0, meta−sono)` apenas em noites elegíveis (qualidade diária aceita ou episódio granular íntegro `sleep_episode`). Cobertura mínima: 5/7, 10/14 e 21/30 noites. Insight de 7 dias aparece a partir de 120 minutos de déficit e expõe as noites elegíveis.

Cada insight inclui ID baseado na regra/período, versão da regra, categoria, relevância, datas, métricas, evidências e instante de geração. Os limites são heurísticos e pequenos desvios não devem gerar alertas. Uma associação temporal não demonstra causalidade. Alertas adicionais só entram depois de revisão da frequência e do ruído observado.

## Idade biológica (fora do Health Score)

PhenoAge combina idade cronológica e nove biomarcadores laboratoriais para produzir uma idade fenotípica relacionada à estratificação de risco de mortalidade em coortes. Isso não constitui medição direta do envelhecimento celular, diagnóstico ou previsão clínica individual. O delta mostrado é apenas a diferença aritmética entre duas idades estimadas/registradas; não deve ser chamado de “rejuvenescimento”, “reserva fisiológica em anos” ou “desgaste celular”.

A razão entre idade fenotípica e idade cronológica não é uma taxa longitudinal de envelhecimento. Por isso, o perfil não publica mais esse quociente como “pace of aging”; o campo de compatibilidade da API retorna null até que exista método longitudinal comparável, documentado e testado. Resultados devem conservar método, data, unidade, origem e insumos. Mudanças em exames só são comparáveis quando o algoritmo, painel, unidades e referências forem compatíveis.

- [Liu et al. (2018), PLOS Medicine — validação populacional independente do Phenotypic Age](https://journals.plos.org/plosmedicine/article?id=10.1371/journal.pmed.1002718)
- [Su et al. (2026), estudo observacional — utilidade para decisão clínica individual ainda requer validação prospectiva e intervencional](https://pmc.ncbi.nlm.nih.gov/articles/PMC13099484/)

## Não pontuados e decisões pendentes

| Métrica / módulo | Comportamento atual |
|---|---|
| Qualidade e regularidade do sono | Valor proprietário/subjetivo permanece separado; sem nota composta nesta versão |
| SpO₂, pressão arterial e biomarcadores laboratoriais | Exibidos com data/origem onde disponível; sem classificação automática até definição de protocolo, população, unidades e revisão clínica |
| VO₂ máximo | Evolução e data de avaliação reutilizadas; sem percentil automático até definir modalidade e referência compatíveis |
| Peso e composição corporal | Tendência/registros; sem direção universal ou nota sem meta e protocolo individuais |
| Pilares da saúde e longevidade | Organização visual sem nota agregada |
| Carga de treinamento | Frequência/sessões e contexto; sem contribuição à prontidão enquanto fontes, modalidades e deduplicação não forem validadas |

Referências não são aplicadas como cortes de escore. O consenso AASM/SRS sobre duração do sono é contexto populacional e não substitui a meta do perfil. Métricas de VFC dependem de protocolo e método; a padronização clássica descreve condições de aquisição e análise, e revisões recentes lembram que desempenho de dispositivos PPG de consumo varia por modelo e condição. Diretrizes da OMS descrevem metas de atividade física populacional; a fórmula de passos acima mede apenas adesão à meta do app.

- [AASM/SRS — consenso de duração de sono para adultos](https://pmc.ncbi.nlm.nih.gov/articles/PMC4434546/)
- [ESC/NASPE — padrões de medição e interpretação da variabilidade da frequência cardíaca](https://pubmed.ncbi.nlm.nih.gov/8737210/)
- [Quigley et al. (2024) — HR/HRV em wearables e validação de dispositivos](https://doi.org/10.1111/psyp.14604)
- [AASM — limitações e validação de tecnologias de sono de consumo](https://pmc.ncbi.nlm.nih.gov/articles/PMC5940440/)
- [OMS — diretrizes de atividade física e comportamento sedentário](https://www.who.int/europe/publications/i/item/9789240014886)
- [AHA — aptidão cardiorrespiratória como sinal clínico](https://www.ahajournals.org/doi/10.1161/CIR.0000000000000461)

Essas fontes fundamentam contexto, medição e necessidade de validação; **não validam as fórmulas, os pesos, as categorias ou os limiares experimentais implementados aqui**.

## Reprodução e validação

O backend centraliza os cálculos em `src/longevidade/metrics/scoring.py`; os routers e o frontend não duplicam fórmulas. Cada resposta traz `method_version` e cada insight traz `rule_id`. Como o cálculo é sob demanda, a pontuação não é um snapshot imutável: alterações posteriores na proveniência, dados ou meta atual podem mudar uma reconsulta histórica. Não há hash persistido dos insumos nesta etapa.

Testes sintéticos cobrem limites de classificação, ausências, qualidade não verificável, dados futuros, comparabilidade por fonte/dispositivo, meta de passos igual a zero, prontidão parcial, série histórica, comparação de conjuntos incompatíveis e evidência correta do déficit de sono. Alterações em políticas exigem atualizar este documento, versionar o algoritmo e acrescentar vetores de referência.
