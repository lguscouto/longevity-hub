# Longevidade Hub · Auditoria visual e de experiência

**12 de dezembro de 2026 · v2.5.0 · Windows · referência local `0303590837ac69981c083e1dce5c6f02f8a6119f`**
Escopo de diagnóstico e planejamento. Toda informação de saúde nas imagens é sintética. Nenhuma mudança de produto foi aplicada.

[Diagnóstico](#b) · [Problemas e módulos](#c) · [Comparações e propostas](#d) · [Design System](#e) · [Ganhos rápidos](#f) · [Plano](#g) · [Validação](#testes)

## A — Sumário executivo

**Recomendo preservar a arquitetura visual e corrigir primeiro o que a interface afirma sobre os dados.** No mesmo dia simulado, a pessoa encontra hemoglobina glicada e triglicerídeos em Exames e glicemia no painel modular. Ao abrir o Hub 3.0 diretamente, vê “0/3 registros”. O painel deixou de pedir essas fontes. Em outra jornada, o Copiloto afirma que usou 14 exames, 30 noites e 12 treinos sem receber essas contagens. Esses dois resultados inviabilizam usar a aparência de segurança da interface como evidência de confiabilidade.

| Decisão | Fundamentação |
|---|---|
| Corrigir oito problemas P0 antes de promover o novo painel | Há risco de ler ausência, classificação, identidade do exame, data ou origem incorretamente. A gravidade mede interpretação potencial. Não se observou dano real. |
| Manter o clássico como controle e o Hub 3.0 opcional | O primeiro já dá acesso à prontidão e ao detalhe. O segundo agrupa melhor os sistemas, mas ainda perde dados e alonga a leitura móvel. |
| Adotar **C · Personal Longevity OS** em piloto | Condição do dia, confiança, sinais, pendências e evolução cabem em uma ordem legível. Reservar a precisão editorial de A para laudos e a comparação de B para tendências. |
| Manter tipografias, ícones, filtros e componentes acessíveis | O problema principal está na composição e no uso desigual dos padrões. O filtro de biomarcadores correspondeu aos contadores em 20 de 20 combinações. |

**Maturidade intermediária.** A base técnica é mais madura que a apresentação. Há tokens semânticos, diálogo de confirmação, prévia da IA, navegação móvel, normalização e estados específicos. O usuário ainda precisa integrar mentalmente o que é de hoje, o que é o último registro e o que é uma estimativa. O produto se diferencia pela possibilidade de comparar fontes e métodos. A identidade deve tornar isso visível.

![Comparação das três direções propostas com dados sintéticos](auditoria-visual/evidencias/painel-propostas.png)

### Escopo, referência e evolução

- Inspeção do [repositório](https://github.com/lguscouto/longevity-hub) no checkout `main` e do [histórico](https://github.com/lguscouto/longevity-hub/commits/main), com 17 commits locais de referência. O [commit auditado](https://github.com/lguscouto/longevity-hub/commit/0303590837ac69981c083e1dce5c6f02f8a6119f) fixa a avaliação independentemente de avanços remotos. Itens locais não rastreados preexistentes preservados.
- Leitura de [AGENTS](../AGENTS.md), [README](../README.md), [PRD](PRD.md), [arquitetura](ARCHITECTURE.md), [sistema visual](DESIGN_SYSTEM.md), [exceções](DESIGN_SYSTEM_EXCEPTIONS.md), [pontuações](HEALTH_SCORING.md), [glossário](GLOSSARY.md), [estilo](CODE_STYLE.md), [segurança](SECURITY.md), [validação](development-and-validation.md), [fase 7](validacao-final-fase-7.md), [fase 8](evolucao-fase-8.md) e [referências visuais](screenshots/README.md). Contexto cruzado com [mudanças](../CHANGELOG.md), [planos](PLANS/), auditorias históricas, CSS, Tailwind, testes e componentes atuais.
- SPA React 19.3.1, TypeScript 5.9.3, Vite 8.3.5, Tailwind 4.3.3, Recharts 3.10.1, Lucide 1.61.0, Fontsource Variable 5.3.0. Node 26.13, npm 12.0.2, Vitest 5.0.5, Playwright 1.64.1 e Chromium 156.0.8078.4. `frontend/src/App.tsx` coordena vistas e consultas condicionais. O servidor integrado serve `frontend/dist`. FastAPI 0.165.0, Python 3.14.6 e camada de domínio em `src/longevidade`. SQLite 3.50.4 é o runtime. Esquema 29 é a referência do código, sem abrir banco. Pytest 9.2. A contagem estática de chamadas `include_router` é 29 frente a 28 documentadas. Isso não mede endpoints.
- Os ciclos documentados nos planos 00–62 e relatórios anteriores já trataram densidade, primitivas, privacidade, mobilidade e baselines. Na referência móvel 2.2 o título aparecia perto de y=410. Em 2.4.6 e 2.5, perto de 287, com navegação inferior. A melhora é real. Na amostra atual o título começa em 280 e os indicadores principais em 724. A próxima redução deve vir da reorganização dos controles.
- Separação de causas. `6d2cc79` e `10cde3b` fazem parte da evolução visual anterior. `2e3cc12` já entrega revisão de contexto. O corte de chamadas em `db9c92b` explica C01 e contribui para C09. O ramo contraditório de C03 já existia em `74b569b`. Os demais itens são observações atuais sem atribuição temporal comprovada.

<a id="b"></a>
## B — Diagnóstico quantitativo

Notas de julgamento especializado. Escala de 0 a 10, com 0 para ausência funcional, 3 para falha que compromete uma tarefa central, 5 para tarefa possível com interpretação ou esforço excessivo, 7 para uso consistente com exceções, 9 para alto acabamento respaldado por validação ampla e 10 para atendimento integral demonstrado. Cada dimensão tem peso igual. Os P0 têm poder de bloquear a recomendação de expansão, independentemente da média. Não houve pesquisa com usuários ou cálculo de significância.

| Dimensão | Nota | Evidência determinante |
|---|---:|---|
| Identidade visual | 6,5 | Pulso reconhecível, porém pouco específico. A marca perde espaço para chips e controles. |
| Qualidade estética | 6,5 | Boa base geométrica e cromática. Molduras, fundos e selos repetidos fragmentam a tela. |
| Hierarquia visual | 5,0 | Em 375 os três sinais competem com duas camadas de orientação antes da dobra. |
| Consistência | 6,0 | Primitivas amplamente usadas convivem com unidades duplicadas e estados divergentes. |
| Usabilidade | 6,0 | Filtros previsíveis e retorno de foco. Ajuda por clique e seleção temporal são ambíguas. |
| Arquitetura da informação | 6,0 | Dia, evolução e detalhe existem. A influência de cada período depende da vista. |
| Responsividade | 7,0 | 414 de 420 cenários sem excesso horizontal global. Há colisões internas independentes disso. |
| Acessibilidade | 5,0 | Foco visível na amostra. Contraste e nome acessível falham em controles centrais. |
| Visualização científica de dados | 5,0 | Há séries com lacunas corretas e outras que conectam ausências ou comprimem tempo. |
| Comunicação de incerteza | 4,0 | Confiança e método disponíveis, prejudicados por 100% sem base e rejuvenescimento atribuído. |
| Maturidade do Design System | 7,5 | Tokens, inventário, auditoria e exceções. Dívida mensurada e cobertura parcial de SVG. |
| Acabamento profissional | 5,5 | Corte de textos, fórmulas de baixo contraste e apresentação de ausências inconsistentes. |
| Experiência mobile | 5,5 | Navegação inferior ajuda. Alvos estreitos e páginas com mais de nove telas de altura. |
| Transparência e confiança | 4,0 | Prévia de contexto funcional. Evidências fixas e resumos antigos com aparência atual. |
| Qualidade dos relatórios | 4,5 | Exportação estruturada, com campos nulos literais, glifo ausente e tabela quebrada. |

**Nota geral de 5,6/10** pela média das 15 notas, arredondada a uma casa. As medidas objetivas aparecem separadamente no protocolo final.

<a id="c"></a>
## C — Inventário de problemas

Cada ID cruza duas tabelas, uma de diagnóstico e outra de decisão. A prioridade aparece no título do grupo. O link **Ver** abre a captura sintética. Quando o texto indica risco ou hipótese, a imagem localiza a superfície e o código sustenta a análise. Os números após o nome indicam linhas do commit de referência. Salvo caminho explícito, nomes de componentes correspondem a `frontend/src/components/<nome>.tsx`, `App` a `frontend/src/App.tsx` e `index.css` a `frontend/src/index.css`. Arquivos irmãos do relatório ficam em `src/longevidade/reports/`.

**Esforço** P localizado, M envolve múltiplas condições ou consumidores, G estrutural. **Risco** B baixo, M médio, A alto. As estimativas são relativas. H1 visibilidade do estado, H2 linguagem e correspondência com o mundo real, H3 controle, H4 consistência, H5 prevenção, H6 reconhecimento, H7 eficiência, H8 economia visual, H9 recuperação de erro e H10 ajuda. A classificação usa as dez heurísticas de Nielsen.

### P0 · Integridade e interpretação

| ID e tela | Evidência, consequência e heurística | Componente e arquivo |
|---|---|---|
| **C01** · Hub 3.0 · Saúde metabólica | [Ver](auditoria-visual/evidencias/teste-hub3.png) · Pilar mostra 0/3 sem consultar exames ou CGM. [Tráfego](auditoria-visual/evidencias/requisicoes.json), [Exames](auditoria-visual/evidencias/teste-labs.png) e [controle modular](auditoria-visual/evidencias/teste-modular.png) têm o mesmo cenário. Uma omissão do cliente parece ausência de medição. H1/5 | `App:603–617,638,1042–48` · `dashboard/HealthPillars:8–12,29,55` |
| **C02** · Copiloto · Análise | [Ver](auditoria-visual/evidencias/anotada-teste-ai.png) · Quantidades fixas, CGM e modelos sugeridos por padrão. Texto gerado pode virar “Dado medido”. Etapas variam com segundos. Falsa rastreabilidade. H1/2/5 | `ai/AnalysisPanel:44–94,175–219,330` · `ai/EvidenceBlock:16–24,66–73,117` |
| **C03** · Prontidão · Detalhe diário | [Ver](auditoria-visual/evidencias/prontidao-375-light.png) · Com 48, faixa baixa e fator desfavorável, a explicação inclui “A nota está em uma faixa favorável do Hub”. Risco de inverter a orientação. H2/4 | `dashboard/ReadinessPanel:389–398,448–451` |
| **C04** · Sono · Noite e mês | [Ver](auditoria-visual/evidencias/anotada-teste-sleep.png) · Quatorze noites com duração e sem horários suficientes. A última tem 420 min, sem fases. A tela atribui 0%, eficiência de 100% e regularidade de 100% “Consistente”. Ausência parece qualidade máxima. H2/5 | `sleep/types.ts:195–203` · `sleep/SleepMonthlyTable:73–89` · `SleepView:166–192` · `sleep/SleepStagesChart:48–52,377` |
| **C05** · Exames · Destaques do painel | [Ver](auditoria-visual/evidencias/teste-labs.png) · “Hemoglobina glicada” vira “Hemoglobina” ao dividir o nome no primeiro espaço. HbA1c pode ser confundida com outro exame. H2/5 | `LabResultsTable:155` · `labs/labMarkers.ts` |
| **C06** · CGM · Análises clássicas | [Ver](auditoria-visual/evidencias/analises-1280-light.png) · Em 28/11 um resumo de 10/11 com nove leituras e média 108 aparece como 24h e “Sensor ativo”. Meta sugerida >95% e cor sem contexto. Confusão temporal e de referência. H1/2/5 | `App:1139,1468` · `CGMDashboard:25,82,138–167` |
| **C07** · Biomarcadores · Idade | [Ver](auditoria-visual/evidencias/idade-light.png) · 41,00 frente a 45 gera “rejuvenescimento biológico estimado acentuado”. Ajuda fala em ritmo real. Uma diferença aritmética vira alegação de mudança biológica. H2/4/5 | `labs/derivedBiomarkerReferences.ts:68,185` · `ui/TermHelp:15` · `PhenoAgeWidget:406` |
| **C08** · Avaliações · Composição corporal | [Ver](auditoria-visual/evidencias/teste-physical-assessments.png) · Sete usos de connectNulls e dois eixos automáticos. Na série de gordura, a linha atravessa uma medição ausente entre visitas. Sugere continuidade e equivalência de escalas. H2/5 | `BodyCompositionChart:498–671` |

| ID | Proposta | Esforço e risco | Dependência | Critério de aceitação |
|---|---|---|---|---|
| C01 | Incluir as dependências do pilar ativo. Expor erro por fonte e respeitar data de corte, pois latestLab ordena sem corte próprio. | M·A | Contrato de data e fontes | Entrada direta retorna os três resultados do dia. Uma fonte em 503 fica indisponível. Dado posterior não aparece como observado naquele dia. |
| C02 | Renderizar só evidência estruturada do relatório autorizado. Na ausência, “Fontes não informadas”. Progresso indeterminado quando faltar evento. | M·A | Metadados do relatório e consentimento | Sem metadados, zero contagens ou fontes inventadas. Revogar um domínio o remove dos próximos contextos. Nunca classificar prosa do modelo como medição. |
| C03 | Resolver a frase pela faixa e elegibilidade já recebidas. Separar o efeito do fator da faixa geral. Manter a nota intacta. | P·M | Contrato atual em src/longevidade/metrics/nightly_scoring.py:407,464 | Matriz de faixa, confiança, fator positivo, negativo, neutro e calibração sem frases conflitantes. Exercitar limites abaixo, em e acima de 60. |
| C04 | Condicionar a apresentação à disponibilidade dos insumos. Exibir duração válida, indicar quais sinais faltam e quantas noites permitem comparação. | M·A | Nulabilidade e elegibilidade de cada indicador | Duração isolada não produz fases, eficiência ou regularidade aparentes. Diferenciar zero observado, uma noite com horário e duas noites utilizáveis. |
| C05 | Usar o nome íntegro ou sigla inequívoca vinculada à chave normalizada. Quebrar linha. | P·M | Vocabulário em src/longevidade/ingestion/lab_normalization.py:220 | Hemoglobina e HbA1c simultâneas continuam distintas no destaque, laudo, nome acessível e cartão móvel. |
| C06 | Exibir data real, unidade, quantidade, cobertura conhecida e origem da faixa. Reservar atividade do sensor para telemetria confirmada. Distinguir último resumo de dia selecionado. | M·A | date_ref e ordem em src/longevidade/db/repository.py:1257 | Sem dados hoje, último resumo datado separadamente. Sem telemetria, nenhum estado ativo. Sem cobertura, nenhuma conclusão de dia completo. |
| C07 | Alinhar cartão, ajuda e glossário a HEALTH_SCORING § PhenoAge. Mostrar modelo, data, diferença assinada e limite de interpretação. | P·M | Revisão editorial de docs/GLOSSARY.md e docs/HEALTH_SCORING.md | Exemplo vira “PhenoAge estimada em 41 anos, 4 abaixo da idade cronológica”. Nenhuma conclusão longitudinal com um ponto. Conferir também KDM e dados insuficientes. |
| C08 | Interromper a linha na lacuna e marcar visitas. Distinguir observação de eventual linha de referência. Separar kg e % em painéis alinhados. | M·M | Datas de visitas e séries opcionais | Três visitas com nulo central mostram dois pontos separados naquela série. Data e unidade continuam legíveis. Não mudar série válida. |

### P1 · Alto impacto

| ID e tela | Evidência, consequência e heurística | Componente e arquivo |
|---|---|---|
| **C09** · Exames · Lista inicial | [Ver](auditoria-visual/evidencias/exames-loading.png) · Chamada retida mostra “Nenhum exame cadastrado”, igual ao [vazio confirmado](auditoria-visual/evidencias/exames-empty.png). Em [503](auditoria-visual/evidencias/exames-error.png) há avisos redundantes. Usuário pode tentar importar de novo. H1/5/9 | `App:586–617,1246,1548` · `LabResultsTable` |
| **C10** · Hoje · Check-in clássico | [Ver](auditoria-visual/evidencias/checkin-375-light.png) · Em quatro aberturas o espaço inicial ficou vazio. Alternar para 7 dias mostrou o formulário sem nova consulta. Hipótese de montagem tardia do portal. H1/6 | `App:226–250,1207,1230,1426` · `DailyCheckinCard` |
| **C11** · Hoje · Controles e resumo | [Ver](auditoria-visual/evidencias/overview-375-light.png) · Ações, data, janela e título antecedem recuperação. Indicadores começam fora da dobra. Leitura rápida exige rolagem. H6/8 | `Header` · `HeaderUtilityActions` · `OverviewSection` · `App:1288` |
| **C12** · Hoje e Tendências · Janela | [Ver](auditoria-visual/evidencias/sete-light.png) · 30→7 altera a seleção, porém o clássico não atualiza a série por rede e o texto do Hub 3.0 fica igual. Em Tendências o intervalo é explícito. Escopo incerto. H1/4 | `DateNavigator` · `App:386–419,1288` |
| **C13** · Hoje · Métricas cardiovasculares | [Ver](auditoria-visual/evidencias/overview-1280-light.png) · bpm, ms, rpm e % aparecem duas vezes. “Alta confiança (95.5%)” concorre com confiança baixa da prontidão. Metas fixas parecem pessoais. H2/4 | `App:480–536` · `MetricCard:81` · `DataConfidenceBadge:70–86` |
| **C14** · Acessibilidade · Seleções e legendas | [Ver](auditoria-visual/evidencias/anotada-foco-light.png) · Texto normal branco sobre verde ou ciano abaixo de 4,5:1. Legendas e ausências também perdem contraste. H4/6 | `DateNavigator` · `LabResultsTable` · `SleepView` · `MetricCard` · `index.css` |
| **C15** · Navegação · Rotina | [Ver](auditoria-visual/evidencias/supplements-375-light.png) · Nome visível Rotina e nome acessível Intervenções. Comando por voz pode não localizar o destino. H2/4 | `Header:69,230` |
| **C16** · Ações e ajuda · Toque | [Ver](auditoria-visual/evidencias/ajuda-375-light.png) · Registrar e Resumo têm 36×44, sincronizar 34×44. Ajuda 18×18. Clique após foco pode fechar imediatamente a explicação. H3/5/10 | `HeaderUtilityActions` · `ui/IconButton` · `ui/TermHelp:178–225` |
| **C17** · Passos, Sistema e Personal · Refluxo | [Ver](auditoria-visual/evidencias/estreito-system-light.png) · Em 320, excesso horizontal global de 3, 23 e 9 px em ambos os temas. [Passos](auditoria-visual/evidencias/estreito-steps-light.png) e [Personal](auditoria-visual/evidencias/estreito-personal-light.png). H4/7 | `steps/DailyStepsView` · `profile/ProfileSystemSection` · `PersonalTrainerView` |
| **C18** · Hub 3.0 e Resumo · Cabeçalhos | [Ver](auditoria-visual/evidencias/hub3-375-light.png) · Controle Calcular disputa largura com modelo. [Título do resumo](auditoria-visual/evidencias/resumo-375-light.png) truncado e descrição limitada. Risco de perder contexto. H5/6 | `PhenoAgeWidget:312–336` · `ui/Modal:103` · `DoctorBriefingModal` |
| **C19** · Tendências · Datas ausentes | [Ver](auditoria-visual/evidencias/trends-1280-light.png) · Risco pelo código. Remover nulos comprime datas, posicionar a curva por índice pode ocultar intervalos irregulares e a contagem de séries ausente pode virar zero. H2/5 | `dashboard/ReadinessPanel:140–154,262–264` · `steps/StepsTrendChart:73–96` · `workouts/WorkoutSessionCard:303–323,543` |
| **C20** · Biomarcadores · Razões | [Ver](auditoria-visual/evidencias/biomarkers-375-light.png) · Três razões antes do painel, com “Calculado (Sem dados)” e “Alvo Ótimo”, ficam fora dos contadores. A lista parece discordar do total. H1/4 | `labs/CardiovascularRatios:39–131` · `labs/DerivedBiomarkersPanel:298–355,702` |
| **C21** · Integrações · Atualização | [Ver](auditoria-visual/evidencias/teste-integrations.png) · Na simulação, sucesso global coexiste com Zepp parcial, Google desconectado e Hevy sem novos dados. O topo não explica o escopo. H1/9 | `HeaderUtilityActions` · `ui/SyncStatusBadge` · `profile/ProfileIntegrationsSection:26–57` |
| **C22** · Relatórios · PDF e Markdown | [Ver](auditoria-visual/evidencias/consulta-1.png) · Glifo quadrado, referência “None - 40” no PDF, “—-40” no Markdown e unidade sem número. [Segunda página](auditoria-visual/evidencias/consulta-2.png) sem cabeçalho repetido. Leitura isolada insegura. H2/4/5 | `src/longevidade/reports/doctor_briefing_pdf.py:89–195` · `doctor_briefing.py:126` · `briefing_context.py:177–204` |

| ID | Proposta | Esforço e risco | Dependência | Critério de aceitação |
|---|---|---|---|---|
| C09 | Estado por recurso com carregamento, sucesso vazio, sucesso, erro e atualização. Uma mensagem acionável por falha. | M·M | Ciclo de consultas opcionais | Com rede lenta não aparece vazio. Com 200 sem itens aparece vazio. Com 503 há um retry com foco preservado. |
| C10 | Fixar o vínculo quando o destino montar. Preservar uma instância e rascunho ao trocar aba. | M·A | Suspense e ref do destino | Carga fria e quente exibem o mesmo formulário sem interação adicional. Nenhuma duplicação e nenhum salvamento em troca de período. |
| C11 | Agrupar utilidades em Mais e manter acesso direto a data e Registrar. Logo abaixo, estado, confiança, sinais e pendências. | M·A | Protótipo C e navegação atual | Em 375×667, estado, confiança, primeiro fator e sinais legíveis sem rolar. Em 320, estado e motivo acima da barra. Todas as ações encontráveis por teclado. |
| C12 | Associar controle ao bloco afetado. Nomear “Dia selecionado”, “Últimos 7 dias” e “Último disponível” separadamente. | P·M | [Comparação de períodos](auditoria-visual/evidencias/periodos.json) | Cada troca indica qual intervalo mudou, mantém data e não promete atualizar medições pontuais. |
| C13 | Um único formatador por valor. Nomear cobertura do dia e confiança do modelo. Identificar a espécie e a fonte da referência. | M·M | Unidades das propriedades e referência já aprovada | Casos com e sem unidade geram uma unidade. Leitor identifica denominador, data, fonte e alcance de cada qualificador. |
| C14 | Par semântico de fundo e texto por estado, incluindo seleção e foco. Ver medições em C.3. | M·M | Tokens e auditoria de contraste | Texto normal ≥4,5:1, grande ≥3:1 e informação gráfica necessária ≥3:1 nos dois temas, inclusive hover. |
| C15 | Começar o nome acessível por Rotina. Manter Intervenções na descrição. | P·B | [Árvore](auditoria-visual/evidencias/acessibilidade.json) | Nome contém Rotina em desktop e celular. Seleção anunciada e atalhos existentes preservados. |
| C16 | Aumentar área efetiva sem sobrepor vizinhos. Separar hover, foco e abertura persistente por toque. | M·M | [Interações](auditoria-visual/evidencias/interacao.json) e espaço da barra | Alvos móveis 44×44 testados nas bordas. Primeiro toque abre, segundo fecha, Escape dispensa e foco permanece utilizável. |
| C17 | Permitir quebra de ações e nomes, min-width zero em filhos flex e grid. Conter tabelas dentro de regiões nomeadas. | M·M | Revisão dos filhos e fontes | scrollWidth do documento ≤ clientWidth a 320. Sem esconder excesso por recorte. Repetir com zoom real. |
| C18 | Empilhar ação e título em largura curta. Permitir quebra do texto essencial e manter fechar acessível. | P·M | Layout de diálogos | Nome completo, modelo e ação sem colisão a 320–390 e 200%. Primeiro foco dentro do diálogo e retorno ao acionador. |
| C19 | Preservar domínio temporal e lacunas. Descrever a janela efetivamente calculada e exibir séries não informadas como indisponíveis. | M·A | Contrato temporal e coordenadas válidas | Testar intervalos irregulares, ausência no meio e contagem zero legítima. Nenhuma linha liga ponto desconhecido. Janela corresponde à legenda. |
| C20 | Delimitar o universo dos filtros, trazer busca e total ao topo. Nas razões indicar pendência e insumo necessário. | P·M | Mesma coleção de itens elegíveis | Repetir matriz dos cinco estados e busca. Razões independentes explicitamente fora do total. Nenhuma categoria oculta. |
| C21 | Nomear status do processo e mostrar exceções por origem, instante da medição e última tentativa no detalhe. | M·A | Respostas de estado independentes | Simular sucesso com fonte parcial, permissão ausente, credencial expirada, sem novidade e erro. Cada caso tem mensagem e ação próprias. |
| C22 | Formatar ausências antes dos dois formatos. Fonte com cobertura verificada. Repetir rótulos, número de página, escopo e ressalva. | M·M | Renderizador e [Markdown](auditoria-visual/evidencias/consulta-sintetica.md) | 18 exames e 11 dias quebram em páginas legíveis. Sem None, unidade órfã ou glifo ausente. Mesma informação em tela, Markdown e PDF. |

### P2 · Qualidade e consistência

| ID e tela | Evidência, consequência e heurística | Componente e arquivo |
|---|---|---|
| **C23** · Perfil · Metas e protocolos | [Ver](auditoria-visual/evidencias/profile-375-light.png) · “— kg” com “Meta pessoal configurada” e rótulo padrão de protocolo ativo. Confiança indevida em cadastros incompletos. H1/2 | `profile/ProfilePersonalSection:116` · `profile/ProfileHeroCard:39,78` |
| **C24** · Tendências e Passos · Escalas | [Ver](auditoria-visual/evidencias/teste-trends.png) · Eixos de 10 e 11 px escapam da inspeção de classes. Passos tem piso visual de 10 mil e curva limitada a 2–98%. Picos e zeros perdem fidelidade. H2/6 | `dashboard/DashboardSeries:118,155–172` · `BodyCompositionChart` · `steps/StepsTrendChart:73–96` |
| **C25** · Treinos · Histórico e catálogo | [Ver](auditoria-visual/evidencias/catalogo.png) · Encontrar exercício e interpretar carga são tarefas separadas. “Sobrecarga Aguda” pode soar diagnóstica fora da faixa estimada. H2/6 | `WorkoutsView` · `WorkoutsTable` · `ExerciseCatalogView` · `TrainingLoadWidget:74–131` |
| **C26** · Rotina · Compostos e uso | [Ver](auditoria-visual/evidencias/compostos.png) · Catálogo, frequência planejada e tomada têm muitos campos. Uma frequência cadastrada pode ser lida como adesão ou indicação profissional. Risco de leitura. H5/6 | `supplements/RoutineTodayView` · `supplements/SupplementModals` · `supplements/AuditHistoryView` |
| **C27** · Experimentos · Comparação | [Ver](auditoria-visual/evidencias/n-of-1-1280-light.png) · Diferença +13 depende do título para unidade. Períodos 6/7 e 5/7 têm bases diferentes. Comparação pode sugerir causa. H2/10 | `NOf1Tracker:80–134` · `contextInsights/InsightDrawer` |
| **C28** · Copiloto · Conversa e revisão | [Ver](auditoria-visual/evidencias/previa-light.png) · Respostas, contexto e histórico competem na largura estreita. Perde-se a conexão entre resposta, provedor e janela ao rolar. Risco ergonômico. H1/3/8 | `AICopilotView` · `ai/ReportHistoryList` · `ai/useAIContextReview.ts` |
| **C29** · Agenda e semana · Descoberta | [Ver](auditoria-visual/evidencias/timeline-375-light.png) · Dia, semana do calendário, resumo do Hub e janela móvel têm objetivos próximos em lugares diferentes. Custo de reorientação. H4/6 | `timeline/TimelineView` · `dashboard/HubFollowup:282–305` · `CheckinEvents` |
| **C30** · Configurações · Sistema e acesso | [Ver](auditoria-visual/evidencias/system-375-light.png) · Sistema explica armazenamento local, mas não orienta sobre backup e restauração. As ações de acesso exigem cuidado em dispositivo compartilhado. H3/5 | `ProfileView` · `profile/ProfileSystemSection` · `profile/ProfileAccessSection` · `personalTrainer/PersonalTrainerNotes:146` |
| **C31** · Sistema visual · Primitivas | [Ver](auditoria-visual/evidencias/painel-desktop.png) · Múltiplas formas de moldura e botão. Auditoria deixa passar detalhes de gráficos. Custo de manutenção e inconsistência. H4/8 | `ui/Button` · `ui/Card` · `ui/ResponsiveDataTable` · `index.css` · `frontend/tailwind.config.js` |

| ID | Proposta | Esforço e risco | Dependência | Critério de aceitação |
|---|---|---|---|---|
| C23 | Renderizar valor, unidade e status do mesmo registro. Ação Configurar quando ausente. | P·B | Estado do perfil | Sem peso alvo não há kg nem confirmação. Sem protocolo vigente não há ativo. |
| C24 | Ticks de 12–14 px e menos datas. Domínio contém zero, meta e extremo reais, com margem de desenho fora da escala. | M·M | Biblioteca e SVG | Zero na base, pico com valor integral e datas sem colisão em 7, 30 e 90 dias. Testar valores muito baixos e atípicos. |
| C25 | Apresentar sessão, origem e unidade junto de cada total. Vincular histórico compatível ao exercício e indicar o modelo da carga. | M·M | Identidade do exercício e origem | Reabrir sessão anterior mantendo busca e período. Carga Zepp, volume em kg e frequência não são somados. |
| C26 | Separar registro pessoal, orientação documentada e conteúdo educativo. Exibir planejado e registrado com horários, inclusive ausência. | M·M | Status existente e origem declarada | É possível distinguir agendado, registrado, pausado e sem registro. Editar cadastro não comunica tomada nem altera o histórico no protótipo. |
| C27 | Exibir unidade e n/N por coluna, direção temporal e ressalva junto da diferença. Explicar d e Welch somente quando elegíveis. | P·B | Estatísticas já expostas | O resultado lido isoladamente comunica unidade, janelas, cobertura e caráter exploratório. Sem estimativa válida não há zero estatístico. |
| C28 | Carimbo persistente por resposta, parágrafos curtos, fontes expandidas sob demanda. Preservar prévia e cancelamento. | M·A | Relação entre contexto aprovado e histórico | Em 375 localizar provedor, período e exclusões, cancelar sem envio e voltar à conversa mantendo posição. |
| C29 | Mostrar intervalo explícito e atalho para a mesma semana, distinguindo evento, percepção e medição. | M·M | Data compartilhada e limites semanais | Navegar de um evento ao resumo e voltar sem perder dia. Semana parcial informa dias decorridos, com medida e elegíveis. |
| C30 | Agrupar por finalidade, isolar ações destrutivas e antecipar escopo, destino, reversibilidade e permissões. Manter avisos existentes. | M·A | Autorização atual, diálogos e escopo do Personal | Orientação localiza o procedimento existente sem dispará-lo. Cancelar ação de acesso não envia mutação. Usuário distingue exportar de restaurar e proprietário de Personal, inclusive por teclado. |
| C31 | Convergir por consumo e equivalência semântica. Documentar variante destructive e mapear exceções verificadas. | M·M | [Auditoria](auditoria-visual/evidencias/design.json) e baselines | Nenhuma regra piora. Um módulo piloto reduz dívida e mantém estados, responsividade e foco. |

### P3 · Acabamento

| ID e tela | Evidência, consequência e heurística | Componente e arquivo |
|---|---|---|
| **C32** · Marca · Assinatura e acabamento | [Ver](auditoria-visual/evidencias/painel-movel.png) · Traço de pulso é legível em tamanho comum, mas genérico. Muitos selos e caixas diluem a distinção entre marca, ação e estado. H8 | `Header` · `frontend/public/longevidade-icon.svg` · `index.css` |

| ID | Proposta | Esforço e risco | Dependência | Critério de aceitação |
|---|---|---|---|---|
| C32 | Manter o pulso. Unificar espessuras ópticas, reservar cor para ação e informação, usar divisores em subgrupos. | P·B | Prova de redução e paleta aprovada | Marca identificável em 16 e 32 px nos dois fundos. Nenhum estado depende da cor da marca. |

### C.1 — Leitura por jornada

**1 · Visão Geral, Dia em foco e modelos de painel.** O clássico responde parcialmente “como estou”. Baixa é visível em 375, mas o usuário precisa rolar para conferir os sinais. Dia em foco aproxima orientação e percepção. Modular dá controle e Hub 3.0 relaciona pilares, calendário, fatores, resumo semanal e idade. A repetição de títulos do Hub e as divisões internas dão peso de seção principal a configurações e explicações. Em 375 o clássico tem 3.854 px e o Hub 6.231 px. A sequência proposta é estado do dia com data e confiança → sinais alterados e faltantes → comparação válida → medições complementares → método e configuração. Manter acesso direto a registrar, consultar fonte, mudar data e abrir detalhes. Tratar um alerta de origem, uma alteração observada e uma tarefa pendente de formas distintas. C01 e C09–13.

**2 · Prontidão, orientação e energia.** A [metodologia corrente](HEALTH_SCORING.md) é noturna e experimental. Sono, VFC e FC elegíveis sustentam a nota. Os pesos relativos 35, 30 e 25 e o ajuste pelas duas noites anteriores pertencem ao método. As regras históricas de dois sinais são de outra versão. No [estado de calibração](auditoria-visual/evidencias/hub3-1280-dark.png), explicitar qual sinal falta, preservar o sinal válido e evitar arco zerado. Na [nota baixa](auditoria-visual/evidencias/prontidao-1280-dark.png), apresentar faixa + confiança + causa disponível. “3 de 3” indica presença de componentes, sem garantir alta confiança. Manter energia percebida do check-in fora da nota. `EnergyCircadianWidget:71–112` já informa recarga, consumo, insumos incompletos e limitação clínica. Aproximar “estimativa do Hub” do número e distinguir de BioCharge importado e do ritmo circadiano. Não somar os indicadores. C03, C10 e C13.

**3 · Sono e recuperação.** Em 375, 6.469 px de altura. A primeira leitura deve combinar duração total, período real, minutos acordado quando disponíveis e vínculo com o dia de despertar. Em seguida, distribuição em sono leve, profundo e REM com denominador visível. Um histograma de durações não permite reconstruir a sequência noturna. Usar hipnograma apenas com episódios temporizados. Marcar cochilos, fuso e trechos sem classificação. Para regularidade apresentar noites com horários válidos e para eficiência informar o intervalo que a sustenta. Preservar o detalhe mensal e o histórico após o resumo. C04 e C14.

**4 · Cardiovascular e registros manuais.** A experiência está distribuída entre métricas do dia, pilares, séries e Zepp. FC instantânea, média do sono e repouso em bpm têm janelas diferentes. Nomear VFC como RMSSD em ms apenas se o método for conhecido. Pressão exige sistólica/diastólica juntas em mmHg, horário e origem, inclusive quando houver várias leituras no dia. VO₂ máximo em mL/kg/min precisa da data da avaliação e do método do dispositivo. Distinguir média de SpO₂ em % de mínimo e frequência respiratória em respirações/min de frequência cardíaca. Os alvos como FC <55, VFC >50 e VO₂ >45 no resumo precisam de rótulo e base explícitos. Não promovê-los a critérios clínicos universais. No [formulário manual](auditoria-visual/evidencias/registro-375-dark.png), a futura regressão deve incluir salvar só a pressão em ambiente sintético e provar que peso e origem anteriores permanecem iguais. Não houve gravação na auditoria. C13.

**5 · Exames e biomarcadores.** A jornada por laudo tem uma boa divisão entre [entrada e validação](auditoria-visual/evidencias/importacao.png), [painel detalhado](auditoria-visual/evidencias/laudo.png), comparação e CSV. Preservar revisão de nome, material, método, unidade original, conversão, duplicidade e data antes da confirmação. A imagem corresponde ao detalhe estruturado. A fidelidade de um PDF original importado não foi testada. O resumo precisa indicar se está contando painéis, resultados ou indicadores. Em 375 o painel de indicadores começa perto de y=669 e a vista tem 4.415 px. Trazer busca e filtros para antes das razões. Mostrar resultado atual, data e unidade na mesma linha de leitura, evolução com pontos de coleta e referência da respectiva coleta. Mudança de unidade, método ou referência deve interromper comparação incompatível. Separar sistemas fisiológicos por títulos e subtotais. Manter a expansão automática nos filtros e o marcador direto no cartão com série. C05, C09 e C20.

| Teste executado | Contador | Cartões encontrados em cada execução |
|---|---:|---|
| Faixa Ótima | 1 | PhenoAge |
| Faixa Normal | 1 | HOMA-IR |
| Atenção | 1 | PCR ultrassensível, marcador direto com série |
| Alerta | 1 | Índice de massa corporal |
| Pendentes | 2 | McAuley e Indicador adicional de categoria extra |

[Registro dos cliques e identidades](auditoria-visual/evidencias/filtros.json). Cinco filtros × 375 e 1280 × dois temas. A soma é seis em cada cenário. Ao buscar McAuley em Pendentes, houve um resultado nas quatro execuções e os demais contadores foram a zero. A amostra não prova todas as combinações clínicas. Manter teste de igualdade de conjuntos além da cardinalidade, inclusive categoria nova, múltiplos itens do mesmo estado e busca sem correspondência.

| Informação | Tratamento de leitura recomendado |
|---|---|
| Medido ou importado | Resultado, unidade, data, material e origem. Importação descreve o transporte e não determina o método. |
| Derivado | Rótulo “Calculado”, versão, fórmula sob demanda, insumos e datas. |
| Referência do laboratório | Intervalo, unidade e população informados no laudo. Ausência explícita se a fonte não trouxer. |
| Faixa de longevidade | Nome da proposta, fonte e incerteza. Nunca substituir a faixa do laboratório. |
| Meta pessoal | Origem no perfil e vigência se conhecida. Sem classificação clínica automática. |
| Pendente | Qual insumo ou verificação falta e onde conferir. Não usar posição zero no medidor. |

**6 · Idade biológica.** `PhenoAgeWidget:305–362,400–450` distingue modelos, marcadores utilizados e ausentes e restringe o cálculo ao que está disponível. `App:1023` já avisa que a estimativa mais recente fica fora do filtro histórico. Conservar ambos. Exibir idade cronológica na data relevante, estimativa e diferença em anos com a mesma data-base, sem centésimos no destaque. Manter precisão original no detalhe. Nove marcadores pertencem ao fluxo PhenoAge. Não estender essa lista ao KDM. Mostrar série por modelo somente quando houver múltiplos cálculos comparáveis e explicitar estimativa única no outro caso. Não interpolar entre modelos. A [publicação sobre idade fenotípica](https://journals.plos.org/plosmedicine/article?id=10.1371/journal.pmed.1002718) trata associações em população. A distância cronológica isolada não estabelece rejuvenescimento individual. C07 e C18.

**7 · Treinos e desempenho.** Na amostra há uma sessão Hevy com 8 séries, 80 repetições e volume exibido de 1,6 t. Busca, filtro de fonte, expansão e catálogo já resolvem recuperação de sessão. No [histórico](auditoria-visual/evidencias/workouts-1280-light.png) manter o volume em kg no detalhe e a conversão explícita no resumo. Frequência por semana precisa de dias cobertos. Progressão só entre o mesmo exercício e variante identificados. Grupos musculares do catálogo não demonstram por si só a distribuição do volume. Não foi confirmado gráfico agregado por grupo nem série de progressão por exercício na jornada testada. Só propor esses agrupamentos havendo vínculos confiáveis. Separar atividade cardiovascular Zepp, carga acumulada, faixa estimada e recuperação. Preservar pausa na demonstração do catálogo. `workouts/WorkoutSummaryCards:59` também requer distinguir volume ausente de zero. C19 e C25.

**8 · Composição e avaliações.** Peso de balança ou manual, antropometria e estimativas de composição precisam de fonte e método por ponto. Massa magra e muscular não são intercambiáveis. Distinguir gordura percentual, índice visceral do aparelho e circunferência em cm. No histórico escolher duas avaliações com data, método e unidade comuns. Para fotografias, preservar acesso restrito, comparar mesma pose e proporção, sem corte automático que altere referência anatômica. Ocultar imagens em exportações por padrão e pedir seleção explícita se houver recurso autorizado. A galeria com fotos reais e as permissões operacionais não foram acessadas. `physicalAssessments/AssessmentHistory` e `personalTrainer/PersonalTrainerComposition` reutilizam o gráfico, logo C08 precisa de regressão nas duas vistas.

**9 · Rotina e intervenções.** Separar “Hoje”, catálogo de protocolos, histórico de alterações e análise. Mostrar hora programada e registro efetivo para suplementos e medicamentos cadastrados. O progresso diário descreve registros e pode ter denominador parcial. Manter composto, frequência, horários e observações agrupados no formulário. Mostrar quem registrou uma orientação apenas se documentado. Uma falta de lançamento não confirma que o usuário deixou de tomar algo. Não sugerir doses ou modificar o protocolo. C15 e C26.

**10 · CGM.** Na superfície inspecionada há resumo com média, tempo na faixa de 70–140 mg/dL, CV em % e importação/exportação CSV. A interface cita Libre e Dexcom. O [roteador](../backend/app/routers/cgm.py) e a documentação não substituem teste de compatibilidade com exportações reais. Não houve importação. Não encontrei curva intradiária, distribuição horária ou picos nesse painel. O resumo diário não permite reconstruí-los. Exibir quantidade, intervalo coberto se conhecido, fuso e lacunas antes de interpretar a faixa. Rotular a faixa do Hub e a origem de qualquer meta. O [consenso sobre tempo em faixa](https://pubmed.ncbi.nlm.nih.gov/31177185/) diferencia contextos e populações. Nenhuma mudança de limite é proposta. C01 e C06.

**11 · N-of-1, linha do tempo e associações.** O [formulário](auditoria-visual/evidencias/experimento.png) separa controle e intervenção. No resultado, mostrar calendário dos dois períodos, médias na unidade original, diferença com ordem da subtração, cobertura e limitações de amostra. Identificar d como medida padronizada sem unidade e Welch como comparação estatística quando retornado. Não inferir efeito causal, significância ou ausência de efeito a partir de um campo ausente. Manter o estado de histórico insuficiente na linha do tempo e os fatores concomitantes no detalhe. C27 e C29.

**12 · IA.** A [conversa](auditoria-visual/evidencias/chat-light.png), o histórico e a síntese precisam distinguir data do relatório de janela analisada. Preservar seleção de OpenAI, Anthropic e OpenRouter e controles existentes de privacidade. A [prévia](auditoria-visual/evidencias/previa-dark.png) foi aberta com pergunta sintética e fechada com Escape, sem provedor externo. Tornar explícito o que sai do dispositivo e o que foi excluído. Indicar “Gerando resposta” enquanto não houver evento confiável de progresso. Para textos longos limitar a coluna a 65–75 caracteres, abrir com conclusão qualificada e manter limitações próximas. A IA não substitui avaliação profissional. C02 e C28.

| Rótulo na resposta | Condição necessária |
|---|---|
| Observado | Campo de origem verificável, data e unidade |
| Derivado | Insumos e operação identificados |
| Modelo | Método, versão disponível e elegibilidade |
| Inferência da IA | Síntese gerada, com caminho até o contexto autorizado |
| Referência científica | Fonte bibliográfica identificável e verificável, distinta de dado pessoal |
| Hipótese | Relação exploratória, com alternativas e limites |
| Informação insuficiente | Evidência ou permissão ausente. Nenhum preenchimento fictício |

**13 · Integrações.** Google Health API v4, Health Connect, Zepp/Amazfit e Hevy não devem parecer quatro conexões equivalentes. A tela observada oferece cartões Zepp, Google Health e Hevy. Identificar Health Connect como origem ou caminho de transporte quando comprovado. No Zepp mostrar fluxo afetado e horário da amostra, em Hevy distinguir sessão já conhecida de ausência de treinos e em Google discriminar autorização parcial, escopo faltante e reconexão. Para registros manuais, laudos e sensores separar data medida, importada e conciliada. No detalhe de uma métrica, mostrar fonte escolhida e duplicata ignorada somente quando essa decisão vier do sistema. Não deduzir sincronização bem-sucedida de um arquivo presente. C21.

**14 · Resumo de consulta.** [Página 1](auditoria-visual/evidencias/consulta-1.png), [página 2](auditoria-visual/evidencias/consulta-2.png) e [Markdown](auditoria-visual/evidencias/consulta-sintetica.md) são saídas do gerador em memória. A versão PDF usa folha Carta de 612 × 792 pontos. A tabela continua sem cabeçalho e tendências em texto corrido consomem espaço. No Markdown a falta de limite inferior pode parecer número negativo. Não há gráfico de série no exemplo. Proposta editorial em C22 e E. Não houve impressão física.

**15 · Perfil, acesso e semana.** Manter dados pessoais, identificação médica e hábitos separados de credenciais, qualidade, sincronização e gerenciamento do Personal. Preservar o aviso em navegador compartilhado. A [entrada do Personal](auditoria-visual/evidencias/personal-375-light.png) e o [acesso do proprietário](auditoria-visual/evidencias/login-375-dark.png) são telas de entrada, sem autenticação real. Em Sistema, usar “Onde ficam meus dados” com link local para backup e restauração documentados. Não identifiquei assistente de restauração no frontend. CSV, Markdown e PDF têm escopos distintos de um backup. Explicar esses limites antes de exportar. O resumo semanal já tem adesão por dias elegíveis e download Markdown. Expor cobertura e atalho no calendário preservando essas regras. C23, C29 e C30.

### C.2 — Visualização científica

| Superfície e pergunta | Leitura atual | Especificação de evolução e vínculo |
|---|---|---|
| `dashboard/DashboardSeries:118–233,320` · o que mudou? | Séries principais e miniaturas. Há preservação intencional de nulos. Barras para sono e passos, linhas para grandezas contínuas. | Preservar lacunas e média com n/N. Barras partem de zero. Linha com domínio explícito e referência identificada. Sparkline sempre acompanhada de período e último valor. C24 |
| `dashboard/ReadinessPanel` e `HubFollowup` · quais dias são comparáveis? | Nota, traçado e calendário navegável. Filtrar nulos pode encurtar o tempo visual. | Fixar dia civil no eixo. Calendário como mapa de calor discreto com número, símbolo de ausência e nome acessível. Sem delta entre métodos diferentes. C03, C19 |
| `ZeppRecoveryPanel:180–237` e `sleep/SleepStagesChart` · quando ocorreu? | Séries temporizadas e estados de sono. Há tratamento de lacunas Zepp que merece ser preservado. | Degraus para estágio, faixa vazia para período desconhecido. Não suavizar transições. Horário inicial e final no toque. Barras de duração por noite e linha de tendência separada. C04 |
| `steps/StepsTrendChart` e `StepsWeeklyBreakdown` · quanto caminhei? | Barras, meta, MA7 recebida e resumos semanal e mensal. Em períodos densos sobra pouco espaço entre barras. | Abreviar rótulos, manter datas reais e tabela diária. Sem meta válida, omitir linha e percentual de atingimento. Indicar dias elegíveis. C17, C19, C24 |
| `BodyCompositionChart` · houve mudança comparável? | Áreas, linhas suavizadas, eixos duplos e referência de peso. | Pequenos múltiplos sincronizados por data, pontos reais, reta entre observações contíguas quando apropriada. Área apenas quando a base tiver significado. C08 |
| `WorkoutSessionCard:288–327` · como foi a sessão? | SVG com min–máx e média, segmentos após 120 s e percurso normalizado separadamente em cada eixo. | Preservar a ruptura. Indicar tempo e unidade, descrever percurso como esquemático enquanto a proporção espacial não for preservada. Evitar inferir distância pela imagem e expor pontos privados. C19, C25 |
| `TrainingLoadWidget`, `EnergyCircadianWidget` e `DailyComplianceWidget` · onde estou na escala? | Faixas, progresso, nível e contagens usam recursos semelhantes para conceitos diferentes. | Barra com referência marcada (bullet chart) para carga. Progresso linear para adesão com n/N. Indicador circular somente para proporção limitada com total conhecido, nunca como prova de certeza. C13, C25, C26 |
| `labs/DerivedBiomarkersPanel`, razões e `PhenoAgeWidget` · qual é a referência? | Cartões, posicionamento em faixas, histórico e diferença etária. | Linha de referência com fonte e limites escritos. Extremos fora da escala com seta e valor real. Um ponto não gera tendência. Preservar unidades e métodos. C07, C20 |
| CGM · houve excursão? | Agregados não resolvem horário nem duração de pico. | Somente com amostras temporizadas, linha por hora e faixa sobreposta identificada. Interromper lacunas. Comparar dias com o mesmo domínio. Sem amostras, manter resumo. C06 |
| N-of-1, insights e semana · qual a magnitude? | Tabelas e comparativos de períodos, sem distribuição completa na amostra. | Usar pontos pareados apenas com pares reais. Distribuição ou box plot com observações suficientes, n e quartis explicáveis. Dispersão apenas para pares com unidade, tempo e cobertura. Não inferir causalidade. C27, C29 |

**Contrato transversal.** Nome da pergunta, unidade e período persistem fora do tooltip. Teclado e toque devem recuperar o mesmo dado de hover. Alternativa tabular e frase com início, fim, extremos, n/N e limitações. Linhas distintas também por traço ou marcador. Sem eixo duplo para unidades não comparáveis. Não truncar outliers para melhorar a aparência. Separar observação, média, referência e estimativa na legenda, limitar casas decimais pela resolução disponível e usar convenção pt-BR. Antes de adicionar uma visualização, testar se uma linha de texto com diferença e cobertura responde à pergunta.

### C.3 — Responsividade, ergonomia e WCAG 2.2 AA

[420 combinações de DOM e geometria](auditoria-visual/evidencias/matriz.json) em CSS px. As colunas y indicam, no tema claro do clássico, o início do título da vista, da classificação e de Indicadores Principais. Excesso é do documento inteiro em cada tema, sem contar rolagem interna intencional. Os links mostram o clássico.

| Resolução | Claro / escuro | y título / estado / indicadores | Excesso horizontal e leitura |
|---|---|---|---|
| 320×568 | [C](auditoria-visual/evidencias/overview-320-light.png) / [E](auditoria-visual/evidencias/overview-320-dark.png) | 318 / 531 / 820 | Passos +3, Sistema +23, Personal +9. Estado junto à barra inferior. |
| 360×800 | [C](auditoria-visual/evidencias/overview-360-light.png) / [E](auditoria-visual/evidencias/overview-360-dark.png) | 280 / 455 / 724 | Zero. Início dos sinais perto da navegação. |
| 375×667 | [C](auditoria-visual/evidencias/overview-375-light.png) / [E](auditoria-visual/evidencias/overview-375-dark.png) | 280 / 455 / 724 | Zero. Apenas a classificação entra com folga. |
| 390×844 | [C](auditoria-visual/evidencias/overview-390-light.png) / [E](auditoria-visual/evidencias/overview-390-dark.png) | 280 / 455 / 724 | Zero. Primeira linha de indicadores parcialmente disponível. |
| 768×1024 | [C](auditoria-visual/evidencias/overview-768-light.png) / [E](auditoria-visual/evidencias/overview-768-dark.png) | 427 / 543 / 786 | Zero. Faixa intermediária gasta mais altura no cabeçalho. |
| 1280×800 | [C](auditoria-visual/evidencias/overview-1280-light.png) / [E](auditoria-visual/evidencias/overview-1280-dark.png) | 333 / 449 / 672 | Zero. Complementares começam em y=885. |
| 1366×768 | [C](auditoria-visual/evidencias/overview-1366-light.png) / [E](auditoria-visual/evidencias/overview-1366-dark.png) | 285 / 401 / 624 | Zero. Pouco espaço para detalhe antes da dobra. |
| 1920×1080 | [C](auditoria-visual/evidencias/overview-1920-light.png) / [E](auditoria-visual/evidencias/overview-1920-dark.png) | 285 / 401 / 624 | Zero. Possível comparar resumo e parte dos complementares. |
| 2560×1440 | [C](auditoria-visual/evidencias/overview-2560-light.png) / [E](auditoria-visual/evidencias/overview-2560-dark.png) | 285 / 401 / 624 | Zero. Manter largura de leitura limitada. |
| 3440×1440 | [C](auditoria-visual/evidencias/overview-3440-light.png) / [E](auditoria-visual/evidencias/overview-3440-dark.png) | 285 / 401 / 624 | Zero. Preferir margens a espalhar sinais pelo monitor. |

**Violações confirmadas na amostra**, conforme [WCAG 2.2](https://www.w3.org/TR/WCAG22/). Em 1.4.3, texto normal requer 4,5:1. Em 2.5.3, o nome acessível precisa conter o rótulo visível. C15 falha em Rotina. Os pares abaixo foram medidos em superfícies opacas por estilos computados, com conversão para sRGB. Composições com transparência e fundo complexo exigem amostragem adicional. [Inspeção](auditoria-visual/evidencias/inspecao.json).

| Amostra | Cor / fundo | Razão | Avaliação |
|---|---|---:|---|
| Hoje 14 px claro e Novo Painel de Exames 12 px nos dois temas | #FFFFFF / #009966 | 3,65 | Reprova |
| Sono, Todos nos dois temas | #FFFFFF / #00B8DB | 2,37 | Reprova |
| Sem registro no escuro | #62748E / #131C2E | 3,57 | Reprova |
| Texto de fórmula no claro | #90A1B9 / #F8FAFC | 2,51 | Reprova |

**Testes automatizados e inspeção visual.** [Foco claro](auditoria-visual/evidencias/foco-light.png) e [escuro](auditoria-visual/evidencias/foco-dark.png) após Tab. Em [oito sequências](auditoria-visual/evidencias/teclado.json), Enter abriu Registro e Resumo, Shift+Tab foi exercitado, Escape fechou e o foco retornou em 8/8. Em Resumo móvel nos dois temas o foco não foi detectado dentro aos 350 ms. Revalidar após montagem e animação, incluindo 2.4.3, 2.4.7 e 2.4.11. Para drawer de insights e confirmação sobre modal, verificar bloqueio do fundo, ordem, Escape só na camada superior e retorno ao elemento correto. A cobertura automatizada de empilhamento não esgota esses casos.

**Riscos que pedem verificação manual.** O critério 2.5.8 AA admite 24×24 CSS px ou condições de espaçamento e exceções. O projeto exige 44×44 em celular. As medidas C16 reprovam o padrão interno. `IconButton` pequeno usa pseudo-elemento ampliado e `Button` pequeno expande verticalmente. Contagens de retângulos pequenos são triagem. Em ajuda, hover abriu e Escape fechou, mas o clique subsequente deixou o conteúdo fechado em quatro provas. Verificar persistência e deslocamento do ponteiro segundo 1.4.13. Em `ResponsiveDataTable` manter associação entre cabeçalhos e células na troca para cards, além da ordem do DOM. A tabela semanal de Passos requer contenção e indicação de rolagem local.

**Zoom e movimento.** Em 14 provas de refluxo a 640×400, equivalentes à área útil de 1280×800 a 200%, não houve excesso global. [Exemplo](auditoria-visual/evidencias/refluxo-overview-light.png). O atalho de zoom nativo não alterou a viewport headless. [Zoom CSS de 200%](auditoria-visual/evidencias/zoom.json) em cinco telas e dois temas resultou em +14 px na [Visão Geral](auditoria-visual/evidencias/zoom-overview-light.png) nos dois temas. É teste auxiliar, não certifica 1.4.4 ou 1.4.10. O excesso a 320 é real, mas a análise normativa depende de perda funcional e exceções. A regra `index.css:323–344` reduz movimento e a mídia foi reconhecida. Duas animações ainda constavam em execução na amostra instantânea. Conferir duração perceptível, animação de login, SVG, gráficos e mídia de exercícios em hardware real.

**Ainda necessários.** NVDA com Firefox/Chrome, VoiceOver com Safari e TalkBack no Android, zoom nativo, texto ampliado, alto contraste, teclado virtual, orientação horizontal e navegação completa sem mouse. A [árvore acessível](auditoria-visual/evidencias/acessibilidade.json) abrange 21 cenários a 375 no claro. Ela não simula a fala de um leitor. Não há declaração de conformidade AA global.

<a id="d"></a>
## D — Comparações visuais

### Interface atual

[Prancha desktop](auditoria-visual/evidencias/painel-desktop.png) · [Prancha móvel](auditoria-visual/evidencias/painel-movel.png) · [Índice de medições](auditoria-visual/evidencias/matriz.json). Capturas da aplicação real com API simulada. Os estados variam por fixture. Na captura da página inteira elementos fixos podem aparecer no meio do documento. Só considerei sobreposição quando respaldada pela geometria ou pela viewport.

| Vista | 1280 | 1280 | 375 | 375 |
|---|---|---|---|---|
| Visão Geral clássica | [Claro](auditoria-visual/evidencias/overview-1280-light.png) | [Escuro](auditoria-visual/evidencias/overview-1280-dark.png) | [Claro](auditoria-visual/evidencias/overview-375-light.png) | [Escuro](auditoria-visual/evidencias/overview-375-dark.png) |
| Dia em foco | [Claro](auditoria-visual/evidencias/day-1280-light.png) | [Escuro](auditoria-visual/evidencias/day-1280-dark.png) | [Claro](auditoria-visual/evidencias/day-375-light.png) | [Escuro](auditoria-visual/evidencias/day-375-dark.png) |
| Tendências | [Claro](auditoria-visual/evidencias/trends-1280-light.png) | [Escuro](auditoria-visual/evidencias/trends-1280-dark.png) | [Claro](auditoria-visual/evidencias/trends-375-light.png) | [Escuro](auditoria-visual/evidencias/trends-375-dark.png) |
| Modular | [Claro](auditoria-visual/evidencias/modular-1280-light.png) | [Escuro](auditoria-visual/evidencias/modular-1280-dark.png) | [Claro](auditoria-visual/evidencias/modular-375-light.png) | [Escuro](auditoria-visual/evidencias/modular-375-dark.png) |
| Hub 3.0 | [Claro](auditoria-visual/evidencias/hub3-1280-light.png) | [Escuro](auditoria-visual/evidencias/hub3-1280-dark.png) | [Claro](auditoria-visual/evidencias/hub3-375-light.png) | [Escuro](auditoria-visual/evidencias/hub3-375-dark.png) |
| Exames | [Claro](auditoria-visual/evidencias/labs-1280-light.png) | [Escuro](auditoria-visual/evidencias/labs-1280-dark.png) | [Claro](auditoria-visual/evidencias/labs-375-light.png) | [Escuro](auditoria-visual/evidencias/labs-375-dark.png) |
| Biomarcadores | [Claro](auditoria-visual/evidencias/biomarkers-1280-light.png) | [Escuro](auditoria-visual/evidencias/biomarkers-1280-dark.png) | [Claro](auditoria-visual/evidencias/biomarkers-375-light.png) | [Escuro](auditoria-visual/evidencias/biomarkers-375-dark.png) |
| Passos | [Claro](auditoria-visual/evidencias/steps-1280-light.png) | [Escuro](auditoria-visual/evidencias/steps-1280-dark.png) | [Claro](auditoria-visual/evidencias/steps-375-light.png) | [Escuro](auditoria-visual/evidencias/steps-375-dark.png) |
| Sono | [Claro](auditoria-visual/evidencias/sleep-1280-light.png) | [Escuro](auditoria-visual/evidencias/sleep-1280-dark.png) | [Claro](auditoria-visual/evidencias/sleep-375-light.png) | [Escuro](auditoria-visual/evidencias/sleep-375-dark.png) |
| Linha do tempo | [Claro](auditoria-visual/evidencias/timeline-1280-light.png) | [Escuro](auditoria-visual/evidencias/timeline-1280-dark.png) | [Claro](auditoria-visual/evidencias/timeline-375-light.png) | [Escuro](auditoria-visual/evidencias/timeline-375-dark.png) |
| Avaliações físicas | [Claro](auditoria-visual/evidencias/physical-assessments-1280-light.png) | [Escuro](auditoria-visual/evidencias/physical-assessments-1280-dark.png) | [Claro](auditoria-visual/evidencias/physical-assessments-375-light.png) | [Escuro](auditoria-visual/evidencias/physical-assessments-375-dark.png) |
| Treinos | [Claro](auditoria-visual/evidencias/workouts-1280-light.png) | [Escuro](auditoria-visual/evidencias/workouts-1280-dark.png) | [Claro](auditoria-visual/evidencias/workouts-375-light.png) | [Escuro](auditoria-visual/evidencias/workouts-375-dark.png) |
| Rotina | [Claro](auditoria-visual/evidencias/supplements-1280-light.png) | [Escuro](auditoria-visual/evidencias/supplements-1280-dark.png) | [Claro](auditoria-visual/evidencias/supplements-375-light.png) | [Escuro](auditoria-visual/evidencias/supplements-375-dark.png) |
| N-of-1 | [Claro](auditoria-visual/evidencias/n-of-1-1280-light.png) | [Escuro](auditoria-visual/evidencias/n-of-1-1280-dark.png) | [Claro](auditoria-visual/evidencias/n-of-1-375-light.png) | [Escuro](auditoria-visual/evidencias/n-of-1-375-dark.png) |
| Copiloto | [Claro](auditoria-visual/evidencias/ai-1280-light.png) | [Escuro](auditoria-visual/evidencias/ai-1280-dark.png) | [Claro](auditoria-visual/evidencias/ai-375-light.png) | [Escuro](auditoria-visual/evidencias/ai-375-dark.png) |
| Perfil | [Claro](auditoria-visual/evidencias/profile-1280-light.png) | [Escuro](auditoria-visual/evidencias/profile-1280-dark.png) | [Claro](auditoria-visual/evidencias/profile-375-light.png) | [Escuro](auditoria-visual/evidencias/profile-375-dark.png) |
| Integrações | [Claro](auditoria-visual/evidencias/integrations-1280-light.png) | [Escuro](auditoria-visual/evidencias/integrations-1280-dark.png) | [Claro](auditoria-visual/evidencias/integrations-375-light.png) | [Escuro](auditoria-visual/evidencias/integrations-375-dark.png) |
| Sistema | [Claro](auditoria-visual/evidencias/system-1280-light.png) | [Escuro](auditoria-visual/evidencias/system-1280-dark.png) | [Claro](auditoria-visual/evidencias/system-375-light.png) | [Escuro](auditoria-visual/evidencias/system-375-dark.png) |
| Gerenciar acesso | [Claro](auditoria-visual/evidencias/access-1280-light.png) | [Escuro](auditoria-visual/evidencias/access-1280-dark.png) | [Claro](auditoria-visual/evidencias/access-375-light.png) | [Escuro](auditoria-visual/evidencias/access-375-dark.png) |
| Entrada do Personal | [Claro](auditoria-visual/evidencias/personal-1280-light.png) | [Escuro](auditoria-visual/evidencias/personal-1280-dark.png) | [Claro](auditoria-visual/evidencias/personal-375-light.png) | [Escuro](auditoria-visual/evidencias/personal-375-dark.png) |
| Entrada do proprietário | [Claro](auditoria-visual/evidencias/login-1280-light.png) | [Escuro](auditoria-visual/evidencias/login-1280-dark.png) | [Claro](auditoria-visual/evidencias/login-375-light.png) | [Escuro](auditoria-visual/evidencias/login-375-dark.png) |

**Anotações sobre as telas reais.** As marcas laterais explicam o problema. A imagem original de cada caso permanece disponível na mesma pasta.

![Evidência anotada de origem e contagens no Copiloto](auditoria-visual/evidencias/anotada-teste-ai.png)

![Evidência anotada de dados ausentes em Sono](auditoria-visual/evidencias/anotada-teste-sleep.png)

![Evidência anotada de hierarquia, foco e seleção](auditoria-visual/evidencias/anotada-foco-light.png)

### Atual e depois proposto

Os estudos são imagens conceituais estáticas. Demonstram composição e tipografia, sem nova rota nem comportamento implementado. Valores ilustrativos independentes das fixtures de regressão, inclusive a série de VFC com 7/7. A navegação móvel inferior e as demais seções ficam fora do recorte conceitual e devem ser preservadas na aplicação. Dados faltantes na proposta pressupõem resposta concluída da respectiva fonte.

| Vista | 1280 | 1280 | 375 | 375 |
|---|---|---|---|---|
| Atual | [Claro](auditoria-visual/evidencias/overview-1280-light.png) | [Escuro](auditoria-visual/evidencias/overview-1280-dark.png) | [Claro](auditoria-visual/evidencias/overview-375-light.png) | [Escuro](auditoria-visual/evidencias/overview-375-dark.png) |
| A · Clinical Premium | [Claro](auditoria-visual/evidencias/conceito-A-1280-light.png) | [Escuro](auditoria-visual/evidencias/conceito-A-1280-dark.png) | [Claro](auditoria-visual/evidencias/conceito-A-375-light.png) | [Escuro](auditoria-visual/evidencias/conceito-A-375-dark.png) |
| B · Performance Intelligence | [Claro](auditoria-visual/evidencias/conceito-B-1280-light.png) | [Escuro](auditoria-visual/evidencias/conceito-B-1280-dark.png) | [Claro](auditoria-visual/evidencias/conceito-B-375-light.png) | [Escuro](auditoria-visual/evidencias/conceito-B-375-dark.png) |
| C · Personal Longevity OS | [Claro](auditoria-visual/evidencias/conceito-C-1280-light.png) | [Escuro](auditoria-visual/evidencias/conceito-C-1280-dark.png) | [Claro](auditoria-visual/evidencias/conceito-C-375-light.png) | [Escuro](auditoria-visual/evidencias/conceito-C-375-dark.png) |

| Momento | Atual | Depois proposto em C |
|---|---|---|
| Chegada | Utilidades, navegação, janela, título e data ocupam a entrada | Data e registro primeiro. Estado, confiança, sinais e motivo imediatamente abaixo. |
| Dúvida | Vários selos com escopos diferentes | A explicação pertence ao valor. Ver cálculo e Ver fontes têm destinos distintos. |
| Falta de sinal | Vazio, ausência ou dado anterior podem parecer equivalentes | Indicar “Sem leitura hoje” e data anterior ou “Não foi possível consultar”, com nova tentativa. |
| Evolução | Indicadores separados da escolha de período | Uma série comparável, unidade, período e cobertura próximos. Acesso ao conjunto completo. |

**Wireframe funcional do piloto C**
Desktop de 12 colunas. No celular, a ordem de leitura segue os números. Em calibração, substituir a nota pela causa de indisponibilidade.

```text
01  Marca     Hoje   Saúde   Treinos   Rotina   IA   Perfil         Registrar
02  Hoje · data do dia                                      Fontes e exceções
03  Prontidão estimada  | confiança | motivo       04  Sono  | VFC | FC
    Ver cálculo                                       origem e momento
05  O que conferir e como resolver                 06  Tendência com período
    Pendências de medição e de fonte                   dias válidos e unidade
07  Check-in  →  demais medições  →  revisão semanal  →  detalhes de método
```

### Direção de arte

As paletas seguem a ordem **fundo, superfície, texto principal, secundário, ação, divisor**. Divisores são decorativos. Para limites necessários à operação aplicar contraste de componente. Os pares de ação usam texto de superfície. O âmbar #874407 no claro e #FFD08A no escuro marca atenção com rótulo explícito nos estudos.

| Proposta | Claro | Escuro |
|---|---|---|
| A | #F3F6F9 · #FFFFFF · #112F46 · #456073 · #165B88 · #CEDDE7 | #0C1722 · #132635 · #EBF6FF · #AEC6D8 · #89D4FF · #294658 |
| B | #EEF3F7 · #FFFFFF · #101F34 · #435B72 · #344DC0 · #CAD6E4 | #0A1220 · #111F33 · #F1F7FF · #B0C2DC · #97B0FF · #2B405B |
| C | #F4F8F7 · #FFFFFF · #112E32 · #435E62 · #006B5B · #CEDFDC | #0B171C · #11242A · #EEF8F6 · #B0C9C7 · #5ADBC3 · #2B454A |

**A · Clinical Premium.** A página se lê como um resumo de consulta. Azul sóbrio, margens generosas, colunas de valor e origem alinhadas, divisores finos. Plus Jakarta Sans 500–750, JetBrains Mono 500 apenas em valores tabulares. Lucide em contorno 1,75 px. Pendências ao lado do estado, lista de medidas e linha temporal discreta. Facilita comparação e impressão. A evolução e a dimensão pessoal perdem destaque em telas curtas. Complexidade média e alta compatibilidade com tabelas e tokens atuais. Melhor destino nos laudos e em Exames.

**B · Performance Intelligence.** O foco é a relação entre recuperação e tendência. Índigo, traçado mais presente e numerais JetBrains Mono 600–700, com Plus Jakarta Sans 500–700 nos rótulos. Ícones de 2 px, controles de período junto ao gráfico e valores compactos. A curva ganha presença na primeira linha do desktop. No celular, empurra avisos para baixo. Boa comparação para usuários experientes, com risco de supervalorizar a nota e a precisão do modelo. Complexidade média a alta pelo trabalho de gráficos acessíveis. Compatibilidade alta nas primitivas, média na composição.

**C · Personal Longevity OS.** Verde-petróleo controlado e faixa vertical de assinatura, independente de risco clínico. Plus Jakarta Sans com algarismos tabulares para o destaque e JetBrains Mono 500 para eixos e dados alinhados. Lucide 1,75–2 px. Estado e evidência formam um par, seguido por lacunas resolvíveis e uma série. O mesmo vocabulário serve a wearable, laboratório e check-in. Exige coordenação de datas e estados entre módulos, por isso a complexidade é média a alta. Alta compatibilidade com tokens e componentes. **Recomendação principal**, condicionada à correção dos P0 e a um teste de compreensão em estado incompleto. Não criar três temas concorrentes.

![Proposta C de desktop em tema claro](auditoria-visual/evidencias/conceito-C-1280-light.png)

[Celular claro](auditoria-visual/evidencias/conceito-C-375-light.png) · [Celular escuro](auditoria-visual/evidencias/conceito-C-375-dark.png) · [Desktop escuro](auditoria-visual/evidencias/conceito-C-1280-dark.png)

### Referências internacionais

Fontes públicas consultadas, incluindo guias, apresentações, material de produto e documentação. Alguns materiais retratam versões históricas. A coluna da direita explicita decisões de densidade, tipografia, navegação e celular para o Hub. Não atribuo às marcas fontes específicas, funções privadas ou desempenho que não pude verificar.

| Referência | Padrão documentado | Adaptação proposta para o Hub |
|---|---|---|

| [WHOOP](https://www.whoop.com/us/en/thelocker/the-all-new-whoop-home-screen/) | Indicadores separados de sono, recuperação e esforço com aprofundamento. | Poucos números grandes. Toque abre fatores e mantém a unidade. |
| [Oura](https://support.ouraring.com/hc/en-us/articles/360058599753-How-to-Use-the-Oura-App) | Today, Vitals e My Health organizam por horizonte. | Separar hoje, sinais e história. Títulos curtos em celular. |
| [Apple Health](https://support.apple.com/guide/iphone/view-your-health-data-iphe3d379c32/26/ios/26) | Destaques e tendências com acesso pelo gráfico. | Miniatura com resumo textual e toque para detalhe. Baixa densidade inicial. |
| [Garmin Connect](https://support.garmin.com/en-GB/?faq=35qboQSvKC2WpKkTaDaRP7&productID=125677&tab=topics) | In Focus e At a Glance com resumos históricos configuráveis. | Distinguir principal e complementar, limitar o tamanho dos rótulos sem cortar nomes. |
| [Fitbit](https://support.google.com/googlehealth/answer/14225687?hl=en) | Guia de navegação no dispositivo, com estatísticas a partir do relógio. | Uma tarefa por gesto e leitura curta. Não extrapolar para a aplicação inteira. |
| [Ultrahuman](https://www.ultrahuman.com/science/explainers/sleep-stages/) | Aba de sono após sincronização, estágios apresentados como estimativas. | Legenda persistente e acesso simples ao método. Duração antes da distribuição. |
| [Athlytic](https://athlyticapp.com/widgets/) | Widgets específicos de recuperação, carga, bateria e resumo diário. | Componente compacto de uma pergunta, valor e horário sem múltiplos selos. |
| [Function Health](https://www.functionhealth.com/how-it-works) | Testagem, revisão clínica e acesso aos resultados. | Separar resultado e interpretação com subtítulos. Facilitar entrega para consulta. |
| [InsideTracker](https://info.insidetracker.com/hubfs/SALES%20ENABLEMENT%20-%20CURRENT/InsideTracker%20Personalized%20Platform%20Overview%204.29.pdf#page=1) | Apresentação pública com histórico móvel e zonas diferenciadas. | Valores tabulares e legenda junto ao ponto. Identificar o tipo de faixa. |
| [Superpower](https://superpower.com/landing/welcome-v2) | Painel distingue o que pede atenção após exames. | Ordenar itens verificáveis com razão textual, evitando automatizar conduta. |
| [Human Longevity](https://know.humanlongevity.com/) | Relatório no aplicativo e PDF para consulta. | Mesma hierarquia entre telefone e impressão, com títulos, datas e categorias. |
| [Heads Up Health](https://headsuphealth.com/longevity-dashboard) | Dados de laboratório e dispositivos em painel com filtros. | Densidade maior só no detalhe. Chips de origem próximos de valores selecionados. |
| [Hevy](https://www.hevyapp.com/features/gym-progress/) | Histórico e progresso de exercícios em gráficos. | Escolher exercício antes da comparação. Alinhar números de sessões no celular. |
| [Strong](https://www.strong.app/) | Diário, gráficos e mapa muscular entre os recursos divulgados. | Priorizar registro rápido, séries tabulares e detalhe por toque. Evitar mapas sem cobertura. |
| [Strava](https://support.strava.com/en-us/articles/15402077-training-log) | Registro semanal com atividades representadas por círculos e filtros. | Comparar frequência por calendário, oferecer contagem escrita e lista acessível. |
| [TrainingPeaks](https://help.trainingpeaks.com/hc/en-us/articles/204071764-Form-TSB) | Linha e identificação de Form no gráfico de desempenho. | Vincular modelo à legenda e ao período. Explicar abreviações no próprio contexto. |
| [Linear](https://linear.app/now/how-we-redesigned-the-linear-ui) | Revisão de abas, painéis e cabeçalhos para reduzir ruído. | Alinhar títulos e ações em uma grade, reduzindo molduras. Reordenar em telas curtas. |
| [Apple HIG](https://developer.apple.com/design/human-interface-guidelines/charts) | Descrição clara para leitura acessível de gráficos. | Uma frase sobre mudança, rótulos legíveis e tabela alternativa. |
| [Stripe](https://docs.stripe.com/dashboard/search) | Pesquisa entre recursos com filtros e operadores. | Busca visível, filtros progressivos e contagem ativa, sem exigir sintaxe no celular. |

<a id="e"></a>
## E — Longevity UI — Next Generation

Nome de trabalho para uma evolução gradual da apresentação. A mudança significativa está no vínculo entre medição, origem, data e confiança. As primitivas e o contrato de dados atuais são a base.

### Diagnóstico da identidade

O [favicon](../frontend/public/longevidade-icon.svg) usa pulso branco, quadro arredondado e gradiente esmeralda–ciano. O traço é coerente com Activity no cabeçalho. A margem e a espessura precisam de prova óptica a 16 px. Manter essa continuidade. O pulso sozinho é comum no setor. A assinatura mais própria pode vir da combinação recorrente entre faixa lateral discreta, número tabular, motivo e data verificável. Um selo para cada atributo devolve ao conjunto a aparência de painel administrativo.

No claro, canvas #F8FAFC, painel e cartão brancos dependem de borda para criar hierarquia. No escuro, canvas #0B0F17, painel #0F172A e cartão #131C2E oferecem profundidade útil, mas parte dos blocos ainda usa fundo translúcido legado. A soma de fundo, borda, raio, sombra e subtítulo em cartões filhos torna a página pesada. O ciano de seleção disputa atenção com azul de dado derivado. Verde de ação não deve significar automaticamente resultado adequado. Reservar cor forte para ações, exceções e séries identificadas.

**Manter as duas fontes.** Plus Jakarta Sans Variable dá personalidade aos títulos e funciona bem em rótulos curtos. Em pesos 800–900, caixa alta e tamanhos pequenos, as formas ficam densas. JetBrains Mono Variable alinha números, mas alarga frases e unidades em celular. Não há evidência que justifique custo e risco de trocar a família. Adotar algarismos tabulares na sans e usar mono onde o alinhamento posicional ou leitura de uma série o exija. Provar com 1/I/l, 0/O, µ, ≤, sinal de menos, vírgula, VO₂ e unidades compostas.

### Implementação existente e dívida mensurável

[CSS](../frontend/src/index.css) e [Tailwind](../frontend/tailwind.config.js) já têm superfícies, texto, dados, bordas, elevação, foco e tema por classe. São 22 componentes visuais em `ui/` e `EvidenceBlock` no domínio de IA. A coluna de consumo conta arquivos de uso estático no recorte de produção fora das definições de UI e testes, incluindo o hook de toast. Não é frequência em runtime. [Mapa com arquivos consumidores](auditoria-visual/evidencias/componentes.json).

| Componente | Arquivos | Uso observado e decisão |
|---|---:|---|
| Button | 71 | Base das ações. Alinhar documentação de danger à variante real destructive. Revisar texto sobre preenchimento e ampliação vertical. |
| IconButton | 17 | Ação compacta. Manter nome acessível, testar área expandida sem sobreposição e migrar utilidades compatíveis. |
| TimeRangeControl | 4 | Janelas temporais. Vincular grupo ao gráfico e mostrar intervalo por extenso. Evitar recriar opções locais equivalentes. |
| FormField | 17 | Agrupa rótulo e ajuda. Exigir vínculo programático, erro específico e unidade persistente. |
| Input | 33 | Manter formatação local e distinguir em branco de zero. Provar teclado decimal sem alterar dados. |
| Checkbox | 7 | Ampliar toque pelo rótulo e garantir estado intermediário quando aplicável. |
| Select | 25 | Preservar controle nativo encapsulado, largura útil e opção completa. |
| Textarea | 6 | Rascunho, expansão e mensagem de limite junto ao campo. |
| CompoundCombobox | 1 | Em SupplementModals. Manter busca especializada e testar setas, Enter, Escape, opção ativa e nenhum resultado. |
| Card | 2 | Baixo consumo frente aos painéis montados com classes. Preferir seção semântica quando o grupo não exige superfície. |
| Modal | 23 | Alto impacto de qualquer alteração. Título com quebra, corpo rolável e ação final visível sem encobrir foco. |
| Drawer | 1 | InsightDrawer. Preservar fechamento e retorno. Evitar empilhar drawer e modal com duas cadeias de foco. |
| ConfirmDialog | 8 | Explicitar objeto e consequência. Foco inicial seguro e cancelamento sem perda. |
| Toast | 9 | Alertas breves com anúncio apropriado. Falha persistente também precisa de recuperação local. |
| EmptyState | 28 | Boa cobertura. Exigir resposta vazia confirmada antes da exibição. |
| LoadingIndicator | 9 | Vincular à região carregada e evitar anúncio repetido a cada tentativa. |
| ErrorState | 5 | Consolidar falhas de módulo com nova tentativa. Manter erro de campo junto ao controle. |
| StatusBadge | 8 | Estado com texto e símbolo. Evitar sinônimo de origem ou validade científica. |
| SyncStatusBadge | 1 | No cabeçalho. Indicar escopo de sincronização e acesso aos detalhes. |
| SourceTag | 3 | Reutilizar junto a medições e separar tipo de evidência de nome de dispositivo. |
| TermHelp | 5 | Melhorar alvo e comportamento de clique em C16. Limite científico essencial deve ficar visível. |
| EvidenceBlock | 1 | Em AnalysisPanel. Corrigir proveniência antes de considerar reuso em outros domínios. |
| ResponsiveDataTable | 3 | Revalidar cabeçalhos, ordem e leitura dos cartões. Comparar com tabelas de Passos e Sono antes de migrar. |

O [scanner](../frontend/scripts/audit-design-system.mjs) retornou **WARN**. [Detalhes](auditoria-visual/evidencias/design.json). `radius.non-token` 314 abertos para baseline 319, `native.button` 114/117, `native.input` 6/6. Demais regras com zero aberto. São 434 ocorrências em regras, não 434 defeitos distintos. Há 17 justificadas, sendo 9 gradientes, 3 blurs e 5 botões, sem justificativa obsoleta apontada. Reavaliar gradiente de marca separadamente de ornamento de painel. Botões de calendário com semântica e navegação próprias podem exigir exceção. Trocar fundo translúcido estático por sólido é preferível onde não há camada móvel. Não há base para revogar todas as exceções em bloco. Nenhum baseline deve subir.

A coexistência de `glass-*`, `surface-*` e utilitários de cor locais permite receitas diferentes para a mesma função. Há aliases de raios, sombras de card e elevação e camadas numéricas em vez de nomes. A raiz de duplicação é o padrão de uso, não a ausência de componentes. Zero violações de classes de microtexto não cobre `fontSize` em SVG. Incluir inspeção de props, estilos computados e auditoria de nome acessível sem dispensar a revisão visual.

### Especificação proposta

| Família | Especificação e impacto | Compatibilidade e risco |
|---|---|---|
| Paleta C | Mapear os seis valores de C para canvas, panel, text-primary, text-secondary, action-primary e border-subtle. Card igual ao painel quando filho. Ação #006B5B com #FFFFFF no claro e #5ADBC3 com #11242A no escuro. | Aplicar primeiro em escopo opt-in do piloto. Risco alto em botões com branco fixo no escuro. |
| Semântica | Texto sobre painel claro/escuro. Favorável #146343/#80E3B2, atenção #874407/#FFD08A, alerta #A01C36/#FF9BAA, indisponível #435E62/#B0C9C7. Dados observados, derivados, modelos, inferência e referência mantêm tokens próprios, ícone e nome. | Testar cada par final e daltonismo. Nunca colorir por simples existência de valor. Risco médio. |
| Tipografia | Corpo 16/24 peso 450–500. Rótulo 14/20 peso 600. Metadado 13/18 peso 500. Eixo 12/16 mínimo. Títulos 24/32 móvel e 32/40 desktop peso 700. KPI 28/34 ou 32/38 peso 700. Nota principal 48/54 móvel e 64/72 desktop, com sufixo fora da ênfase. | Converter px de referência para rem com base 16. Preservar zoom e line-height. Validar números longos e datas. Risco médio de quebra. |
| Espaço e grid | Escala 4, 8, 12, 16, 24, 32, 48. Margens 12 a 320, 16 a 375, 24 no tablet, 32 no desktop. 4, 8 e 12 colunas. Usar sm 640, md 768, lg 1024, xl 1280 e 2xl 1536 existentes. Corpo até 1.280, leitura textual até 72ch. | Não adicionar breakpoint para cada aparelho. Testar transições ±1 px e ultrawide. Risco médio. |
| Superfícies | Raio 8 em selos, 12 em controles, 16 em painéis e diálogos. Um painel por tarefa, linhas internas com 1 px, sem sombra. Sombras nas camadas flutuantes. | Reaproveitar surface-xs/sm/md/lg. Mapear aliases progressivamente. Sem mudança global de raio. Risco baixo. |
| Camadas | base 0, sticky 20, dropdown 30, drawer 40, modal 50, confirmação 60 e toast 70. Tooltip de modal no contexto da própria camada. | Valores já disponíveis. Usar nomes e validar portais, captura de foco e áreas seguras. Risco alto. |
| Interação | Padrão, hover, pressionado, selecionado com marca e aria, foco de 2 px com afastamento de 2, desabilitado explicado, ocupado e falha. Foco #005E9C/#92D8FF com separador contrastante conforme o fundo. 44×44 efetivos no móvel. | Preservar elementos nativos e atributos existentes. Transição 120–160 ms apenas quando útil. Movimento reduzido sem deslocamentos decorativos. Risco médio. |
| Ícones e gráficos | Lucide de 16, 20 e 24 px. Ícone decorativo oculto da árvore. Linha 2 px, alvo do ponto ampliado, marcador e legenda direta, referências tracejadas. | Manter Recharts e SVG. Ver contrato C.2. Risco alto se houver mudança de escala ou unidade. |

**Migração.** Começar com aliases e exemplos em um cabeçalho de módulo, um cartão e um gráfico. Medir contra o tema atual. Só então migrar consumidores por tarefa. Manter APIs externas e semântica, registrar padrões aceitos em DESIGN_SYSTEM e exceções individualmente justificadas. Reverter removendo o escopo do piloto. Evitar substituição mecânica de controles nativos e novas dependências.

**Padrão editorial do resumo de consulta.** Prova em A4 retrato de 210 × 297 mm, margens de 16 mm e teste também no formato Carta atual. Fonte incorporável com acentos verificados, corpo 10,5–11 pt, tabela ≥9,5 pt, títulos 15–18 pt. Cabeçalho de duas linhas com identificação mínima, emissão e janela. Primeiro bloco de cobertura e limitações. Depois tendências com unidade, n/N e datas, exames com valor, referência e origem, por fim métodos e notas. Repetir cabeçalho de tabela, impedir quebra de linha de resultado entre páginas e numerar página x de y. Texto escuro e sinais distinguíveis em cinza. Markdown na mesma ordem. Sem gráficos decorativos nem anexos pessoais automáticos. Usar série somente com dados temporais suficientes. Comparar extração textual e rasterização das duas saídas com a fonte sintética, sem recalcular valores.

<a id="f"></a>
## F — Quick wins

Ordem de retorno imediato, priorizando interpretação, usabilidade e visibilidade e, em empate, menor esforço e risco. As ações delimitadas abaixo são partes pequenas de algumas correções maiores. Não substituem os critérios integrais dos P0.

| Ordem | Entrega | Visual | Uso | Esforço | Risco |
|---:|---|---|---|---|---|
| 1 | C05 usar nome inequívoco de HbA1c | Alto | Alto | P | Médio |
| 2 | C03 corrigir precedência do texto de prontidão | Alto | Alto | P | Médio |
| 3 | C07 alinhar linguagem de idade e ajuda | Alto | Alto | P | Médio |
| 4 | C06 exibir data real e suprimir estado ativo sem evidência | Alto | Alto | P | Médio |
| 5 | C02 retirar contagens e fontes de fallback | Alto | Alto | P | Médio |
| 6 | C14 trocar pares de seleção reprovados nos três controles medidos | Alto | Alto | P | Médio |
| 7 | C13 remover unidade duplicada e identificar cobertura | Alto | Alto | P | Médio |
| 8 | C15 alinhar Rotina ao nome acessível | Baixo | Alto | P | Baixo |
| 9 | C18 permitir duas linhas para o título e empilhar ação | Alto | Médio | P | Médio |
| 10 | C23 omitir unidade e confirmação de meta ausente | Médio | Médio | P | Baixo |
| 11 | C27 colocar unidade ao lado da diferença | Médio | Médio | P | Baixo |

<a id="g"></a>
## G — Roadmap de implementação

Plano sujeito à aprovação. Os caminhos seguem a convenção de C. Cada fase preserva os resultados anteriores. Corrigir um bloqueador de acesso ou integridade assim que identificado, independentemente da fase temática.

| Fase e objetivo | Tarefas e arquivos principais | Dependências | Conclusão e testes | Risco |
|---|---|---|---|---|
| 1 · Correções críticas e confiabilidade visual | C01–09, C14–15. App, HealthPillars, AnalysisPanel, EvidenceBlock, ReadinessPanel, SleepView, sleep/*, LabResultsTable, CGMDashboard, derivedBiomarkerReferences, TermHelp, BodyCompositionChart e Header. | Contratos existentes, caso sintético por falha e aprovação do plano. | Reproduzir primeiro, depois passar em todos os critérios P0. Testar entrada fria, vazio, atraso, 503, dado futuro e fonte ausente. Vitest e Playwright. Valores científicos de entrada e saída idênticos. | Alto |
| 2 · Identidade e Design System | C31–32. Pilotar C em index.css, tailwind.config.js, Header, ui/Button, ui/Card e documentação. Preservar o SVG até prova de redução. | Fase 1 e aprovação visual dos pares. | Contraste medido, 16/32 px, escala e dois temas validados. Scanner sem aumento, lint, tipos e regressão. | Médio |
| 3 · Componentes e navegação | C12, C16, C18, C21, C23, C29–30. DateNavigator, HeaderUtilityActions, Modal, Drawer, ConfirmDialog, TimeRangeControl, ProfileView e HubFollowup. | Estados definidos em 1 e tokens em 2. | Jornada dia → intervalo → detalhe → voltar conserva data, filtro e foco. Testar consentimento parcial e cancelamento, inclusive teclado. | Alto |
| 4 · Visão Geral e hierarquia | C10–13. App, OverviewSection, DailyCheckinCard, MetricCard, DataConfidenceBadge, dashboard/*. Aplicar C como piloto reversível. | Fases 1–3, mesma fonte e data nas vistas. | Dobra conforme C11, paridade entre modelos e check-in único. Testar carga lenta, permuta de módulos e retorno. Comparação de compreensão com clássico. | Alto |
| 5 · Módulos científicos e fisiológicos | C20, C25–28 e revisita dos P0. labs/*, PhenoAgeWidget, EnergyCircadianWidget, TrainingLoadWidget, workouts/*, supplements/*, NOf1Tracker e ai/*. | Vocabulário aprovado e métodos atuais. | Repetir 20 cliques e quatro buscas, testar marcadores diretos, categoria extra, elegibilidade, privacidade, unidades e versões incompatíveis. | Alto |
| 6 · Visualização avançada de dados | C08, C19, C24. DashboardSeries, ReadinessPanel, BodyCompositionChart, StepsTrendChart, SleepStagesChart, ZeppRecoveryPanel e WorkoutSessionCard. | Dados disponíveis e comparabilidade confirmada. | Série vazia, um ponto, zero, lacuna, extremo, métodos distintos e datas desiguais. Comparar tabela, toque, teclado e tooltip. Não desenhar curva de CGM com agregados. | Alto |
| 7 · Mobile e acessibilidade | C14–18. Header, TermHelp, IconButton, ResponsiveDataTable, DailyStepsView, ProfileSystemSection, PersonalTrainerView e diálogos. | Pilotos 3–6, dispositivos e tecnologias assistivas. | Repetir 420 combinações, sem excesso documental, medir 44×44, verificar zoom real, leitores de tela, foco, movimento reduzido e giro. | Médio |
| 8 · Relatórios clínicos e acabamento | C22. DoctorBriefingModal, reports/doctor_briefing.py, doctor_briefing_pdf.py, briefing_context.py e testes de relatório. | Hierarquia A, campos opcionais e tipografia disponível. | Provas em Carta e A4, tabelas curtas e longas, acentuação, cinza e paridade textual. Testar com mocks sem dados reais. | Médio |
| 9 · Validação, regressão visual e homologação | frontend/e2e, testes de componentes, scripts/audit-design-system.mjs e docs de validação. Conferir C01–32. | 1–8, ambiente isolado e revisão humana das diferenças. | Lint, typecheck, Vitest, scanner, build, E2E e visual com saída limpa. Testes backend isolados quando autorizados e aplicáveis. Windows e Linux. Nenhuma troca automática de referência. | Alto |

**Homologação proposta.** Comparar clássico e piloto, alternando a ordem entre participantes. Primeira exposição de cinco segundos, seguida de perguntas sobre condição do dia, confiança e dado faltante. Depois localizar data de glicemia, origem da VFC, motivo de uma ausência, resultado de HbA1c, permissão de IA e resumo para consulta. Medir acerto, tempo, erros e necessidade de ajuda. Meta proposta para piloto formativo com cinco pessoas, ao menos quatro identificando estado e confiança na primeira leitura e nenhuma confundindo ausência com zero ou inferência com medição nas tarefas críticas. Esse estudo não foi executado e não tem pretensão de validação clínica ou estatística.

<a id="testes"></a>
### Protocolo, resultados e limites

- O cenário da matriz usou o build local verificado, Chromium e rotas Playwright interceptadas em origem sintética, incluindo respostas de API. Relógio de referência em 28/11/2026, America/Sao_Paulo. Fixtures adaptadas em memória a partir de `e2e/visual-regression.spec.ts`, `phase4-ux.spec.ts`, testes de navegação de biomarcadores e de Passos. As vistas são cenários de interface, não um prontuário longitudinal único. As comparações C01 e C06 usam vetores controlados descritos no inventário.
- Para repetir C01, simular uma coleta com HbA1c de 5,2% e triglicerídeos de 90 mg/dL e um resumo do sensor para o dia. Abrir cada vista diretamente em contexto novo e conferir `/api/labs` e `/api/cgm/summary`. Para C06 manter apenas o resumo de 10/11, escolher 28/11 e abrir Análises. Para C03 fornecer nota 48 com três sinais aceitos e um fator negativo. São testes do renderizador, sem reivindicação de que o algoritmo necessariamente emitiria a mesma combinação.
- Para o resumo, executar os formatadores existentes com repositório simulado, bloqueio de conexão SQLite e dados opcionais ausentes. PDF gerado em memória com ReportLab 5.1.2, renderizado com pypdfium2. Apenas as páginas rasterizadas e o Markdown são evidências. A emissão segue a data da auditoria.
- Os fluxos oficiais de frontend usaram as fixtures e mocks dos testes. Não executei `scripts/serve_synthetic_e2e.py` porque inicializa o banco e aplica migrações, vedadas nesta etapa. Sem pytest, sincronização, OAuth real, credenciais, serviço externo de IA, upload clínico ou escrita operacional. Não houve instalação, rebuild, mudança de fonte, commit, push ou implantação. As sondas específicas rodaram em memória. Os JSON registram resultados, sem adicionar scripts ao projeto.

| Verificação em frontend/ | Resultado observado |
|---|---|
| `node scripts/build-freshness.mjs --check` | Build compatível com o checkout. Nenhum arquivo de implementação foi modificado. |
| `npm run typecheck` | Passou. |
| `npm run lint` | 0 erros, 133 avisos. |
| `npm run test:run -- --maxWorkers=2 --no-cache` | Primeira execução concorrente com 537 aprovados e duas falhas em App.test. Repetição isolada idêntica com **539/539** em cerca de 91 s. Aviso de canvas em JSDOM. A causa da instabilidade não foi isolada. |
| Equivalente de leitura de `npm run audit:design-system` | Executadas as funções de varredura e resumo do scanner em memória. Evitada a gravação sobre frontend/test-results/design-system-audit.json. WARN, sem aumento. |
| `npm run test:visual -- --output=../docs/auditoria-visual/evidencias/pw-visual` | 24 resultados favoráveis em Windows. Seis vistas × duas larguras × dois temas. Tolerância de 1% e primeira viewport. Não cobre páginas inteiras. |
| `npm run test:e2e -- --grep-invert "Comparação visual" --output=../docs/auditoria-visual/evidencias/funcional` | 167 resultados favoráveis e um arraste de desktop ignorado no perfil móvel pela própria suíte. SCREENSHOT_DIR direcionado a [mobile-e2e](auditoria-visual/evidencias/mobile-e2e/). |
| Matriz adicional | 21 cenários × 10 larguras × 2 temas. 420 registros sem erro de página reportado. Seis com excesso horizontal. 14 provas auxiliares de refluxo, 10 de zoom CSS e 21 árvores de acessibilidade. |

**Ressalva sobre Playwright.** Houve tentativas com a porta 3030 ocupada e bloqueio no encerramento do servidor Vite. Após os últimos resultados individuais, as sessões de teste da auditoria foram interrompidas com Ctrl+C, com código de saída 1. Os totais são os resultados observados por caso, não uma execução integral com saída limpa. Os arquivos ocultos de estado do runner em pastas de tentativa não substituem esse registro. Repetir em ambiente limpo e Linux antes de homologar.

**Integridade.** A comparação antes/depois do conjunto de 206 arquivos de `docs/screenshots/` e `frontend/audit-baseline.json` usa SHA-256 da concatenação ASCII dos hashes SHA-256 em hexadecimal maiúsculo, em ordem de caminho. Resultado `2728EF98F407A41CE3B2F544DF5BB9332C6589B6B659C8FD7B03140C409A541D`. Nenhuma referência foi atualizada. [Pasta de evidências](auditoria-visual/evidencias/) com capturas, anotações, estudos e medições.

**Ponto de parada.** A implementação depende de aprovação explícita. Recomendo começar pela fase 1, com o clássico como controle. Nenhuma alteração clínica, regra de cálculo, permissão ou integração faz parte desta entrega.
