# FASE 05 — MÓDULOS CIENTÍFICOS E FISIOLÓGICOS

**RESOLVIDO** · [Antes e depois](evidencias/05/index.html) · Referência `f9f155f` · [Matriz](MATRIZ_RASTREABILIDADE.md)

C20, C25–28 e revisita dos P0. labs/*, PhenoAgeWidget, EnergyCircadianWidget, TrainingLoadWidget, workouts/*, supplements/*, NOf1Tracker e ai/*.

**Dependências** — Vocabulário aprovado e métodos atuais.

**Validação** — Repetir 20 cliques e quatro buscas, testar marcadores diretos, categoria extra, elegibilidade, privacidade, unidades e versões incompatíveis. Revalidar C01 a C07. Verificar identidade dos cartões além dos contadores, categorias extras e origem. Proibir inferência causal, alterações de protocolo e de métodos.

**Risco** — Alto. Reverter apenas os arquivos do lote afetado a partir do diff revisado, sem tocar em dados, configurações ou alterações alheias.

## Sequência de validação

1. Reproduzir a matriz de buscas em Biomarcadores. Comparar o conjunto de chaves além do total. Conferir pendências e razões independentes.
2. Separar unidade, carga e frequência em treinos. Conferir identidade do exercício e origem da sessão. Na rotina, distinguir planejamento, ação registrada, pausa e falta de registro.
3. Para N-of-1, apresentar períodos e cobertura comparáveis com incerteza. No Copiloto, testar contexto, cancelamento, privacidade e metadados persistentes quando fornecidos.
4. Repetir testes transversais de sono, prontidão, idade, CGM, composição, biomarcadores e IA. Conferir cálculos, elegibilidade, proveniência e referências.

<a id="c20"></a>

## C20 · Biomarcadores e contadores

P1 · Fase 05 · RESOLVIDO · `f9f155f`

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/biomarkers-375-light.png) · Três razões antes do painel, com “Calculado (Sem dados)” e “Alvo Ótimo”, ficam fora dos contadores. A lista parece discordar do total. H1/4

**Reprodução e causa** — Os três cálculos usavam a última coleta elegível, antes da busca, enquanto o resumo percorria metrics_by_category. O selo Calculado também aparecia sem valor.

**Arquivos de referência** — `labs/CardiovascularRatios:39–131` · `labs/DerivedBiomarkersPanel:298–355,702` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Delimitar o universo dos filtros, trazer busca e total ao topo. Nas razões indicar pendência e insumo necessário.

**Aceite** — Repetir matriz dos cinco estados e busca. Razões independentes explicitamente fora do total. Nenhuma categoria oculta.

**Solução aplicada** — Busca, total da busca e filtros antecedem o bloco independente. As três fórmulas informam a coleta própria e os insumos que faltam ou exigem validação. As categorias mantêm subtotais, exames diretos e indicadores derivados. As referências ficam legíveis sem truncamento.

**Testes e evidência posterior** — biomarkers-navigation.spec.ts compara quantidade, nomes e conjunto de IDs. Ótima phenoage, normal homa_ir, atenção hs_crp, alerta bmi, pendentes mcauley_index e unavailable. Cinco cliques e uma busca McAuley por combinação de largura e tema. A seção independente aberta mantém um único resultado. BiomarkersView.test e CardiovascularRatios.test verificam origem e valores ausentes.

**Resultado e pendências** — Critérios funcionais verificados. Revalidar em 09.

**Esforço e risco** — P·M. Dependência — Mesma coleção de itens elegíveis.

<a id="c25"></a>

## C25 · Treinos e catálogo

P2 · Fase 05 · RESOLVIDO · `f9f155f`

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/catalogo.png) · Encontrar exercício e interpretar carga são tarefas separadas. “Sobrecarga Aguda” pode soar diagnóstica fora da faixa estimada. H2/6

**Reprodução e causa** — A consulta do resumo usa origem e período, enquanto a lista também recebe categoria e texto. A mesma descrição de exercício não garante identidade. O rótulo de carga acima da faixa sugeria uma classificação clínica.

**Arquivos de referência** — `WorkoutsView` · `WorkoutsTable` · `ExerciseCatalogView` · `TrainingLoadWidget:74–131` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Apresentar sessão, origem e unidade junto de cada total. Vincular histórico compatível ao exercício e indicar o modelo da carga.

**Aceite** — Reabrir sessão anterior mantendo busca e período. Carga Zepp, volume em kg e frequência não são somados.

**Solução aplicada** — A interface explicita o escopo e a origem. A comparação usa apenas sessões abertas, com a mesma origem, identificador de exercício e metadados compatíveis de catálogo e equipamento. Mostra séries normais registradas em kg e repetições positivas sem inferir progresso. O catálogo mostra o código. A faixa de carga Zepp é estimada.

**Testes e evidência posterior** — science-phase05.spec.ts abre três sessões, rejeita homônimo e aquecimento, entra no catálogo e retorna ao período de 30 dias com busca e sessões preservadas. TrainingLoadWidget.test e WorkoutSessionCard.test cobrem carga e detalhes.

**Resultado e pendências** — Critérios funcionais verificados. Revalidar em 09.

**Esforço e risco** — M·M. Dependência — Identidade do exercício e origem.

<a id="c26"></a>

## C26 · Rotina e intervenções

P2 · Fase 05 · RESOLVIDO · `f9f155f`

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/compostos.png) · Catálogo, frequência planejada e tomada têm muitos campos. Uma frequência cadastrada pode ser lida como adesão ou indicação profissional. Risco de leitura. H5/6

**Reprodução e causa** — A interface usava todos os IDs do diário sobre o total de itens ativos. O endpoint de suplementos usa only_active=True e o histórico distingue REMOVIDO, sem evento próprio de pausa.

**Arquivos de referência** — `supplements/RoutineTodayView` · `supplements/SupplementModals` · `supplements/AuditHistoryView` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Separar registro pessoal, orientação documentada e conteúdo educativo. Exibir planejado e registrado com horários, inclusive ausência.

**Aceite** — É possível distinguir agendado, registrado, pausado e sem registro. Editar cadastro não comunica tomada nem altera o histórico no protótipo.

**Solução aplicada** — A cobertura conta uma vez cada item ativo com registro no dia. A frequência planejada não determina o denominador. A tela distingue uso registrado e uso desconhecido, explica cadastro, notas profissionais e catálogo educativo. O horário é o do plano. O diário fornece IDs por dia, sem hora real de uso.

**Testes e evidência posterior** — SupplementsView.test inclui ID de fora do plano, marcação, edição e histórico. A edição mantém o fluxo existente. Sem mutação de protocolo real.

**Pausa e retomada** — Em Minha rotina, o proprietário pode pausar a partir do dia atual no fuso do perfil e escolher a data do retorno automático ou a retomada manual. A data escolhida é o primeiro dia de volta à contagem. Retomar manualmente também encerra uma pausa programada antes da data.

**Validação da pausa** — API exercitada com pausa por data e por retomada manual, tentativa duplicada, retomada antecipada, leitura histórica e proteção de tomadas registradas. Jornada integrada com FastAPI, navegador e dados sintéticos validou os dois modos e a contagem nos temas claro e escuro a 375 e 1280 px. Suítes completas com 707 testes Python, 584 Vitest e 199 E2E funcionais aprovados. Quatro jornadas integradas aprovadas. Build e verificação de atualização aprovados. As quatro capturas da Rotina continuam divergindo das referências históricas. Referências preservadas.

**Resultado** — Durante a pausa, o item aparece separado na Rotina e fica fora do total de ativos e do percentual de registros. Pausa e retomada manual entram na auditoria existente. As tomadas anteriores são preservadas, inclusive uma tomada registrada no dia em que a pausa começou. Ao consultar datas anteriores, a lista aplica a pausa à data selecionada. O horário real de uso continua fora do escopo do diário por dia. [Contrato da API](../../API.md).

**Esforço e risco** — M·M. Dependência — Status existente e origem declarada.

<a id="c27"></a>

## C27 · Experimentos N-of-1

P2 · Fase 05 · RESOLVIDO · `f9f155f`

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/n-of-1-1280-light.png) · Diferença +13 depende do título para unidade. Períodos 6/7 e 5/7 têm bases diferentes. Comparação pode sugerir causa. H2/10

**Reprodução e causa** — A unidade estava restrita ao título. A diferença aparecia isolada dos limites da comparação.

**Arquivos de referência** — `NOf1Tracker:80–134` · `contextInsights/InsightDrawer` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Exibir unidade e n/N por coluna, direção temporal e ressalva junto da diferença. Explicar d e Welch somente quando elegíveis.

**Aceite** — O resultado lido isoladamente comunica unidade, janelas, cobertura e caráter exploratório. Sem estimativa válida não há zero estatístico.

**Solução aplicada** — A diferença entre intervenção e controle, as duas médias e as séries diárias exibem unidade. A ressalva local acompanha cada resultado. Os períodos mantêm datas, observações, cobertura, lacunas e exclusões. Welch e d de Cohen continuam condicionados à elegibilidade retornada.

**Testes e evidência posterior** — NOf1Tracker.test e task-flows.spec.ts validam zero observado, diferença com unidade, lacuna e estimativa indisponível em série constante.

**Resultado e pendências** — Critérios funcionais verificados. Revalidar em 09.

**Esforço e risco** — P·B. Dependência — Estatísticas já expostas.

<a id="c28"></a>

## C28 · Experiência do Copiloto

P2 · Fase 05 · RESOLVIDO · `f9f155f`

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/previa-light.png) · Respostas, contexto e histórico competem na largura estreita. Perde-se a conexão entre resposta, provedor e janela ao rolar. Risco ergonômico. H1/3/8

**Reprodução e causa** — O cabeçalho exibia a configuração atual e a mensagem guardava apenas texto e hora. A prévia já informava o modelo, o provedor, a janela e a privacidade.

**Arquivos de referência** — `AICopilotView` · `ai/ReportHistoryList` · `ai/useAIContextReview.ts` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Carimbo persistente por resposta, parágrafos curtos, fontes expandidas sob demanda. Preservar prévia e cancelamento.

**Aceite** — Em 375 localizar provedor, período e exclusões, cancelar sem envio e voltar à conversa mantendo posição.

**Solução aplicada** — A prévia mostra a janela. A mensagem recebe somente os metadados da prévia confirmada, junto à resposta, durante a sessão. Não armazena a prévia integral nem a chave de conferência na mensagem. Histórico de análises exibe provedor e modelo completo quando disponíveis. O log controla a própria rolagem. Janela não comprova cobertura ou evidência.

**Testes e evidência posterior** — AICopilotView.test e science-phase05.spec.ts verificam consentimento e metadados. Em 375 px a segunda prévia foi cancelada sem outro envio, preservando rascunho e posição da conversa. Somente rotas simuladas.

**Resultado e pendências** — Critérios funcionais verificados. Revalidar em 09.

**Esforço e risco** — M·A. Dependência — Relação entre contexto aprovado e histórico.

## Verificação em 13/12/2026

| Verificação | Saída | Resultado |
|---|---|---|
| Vitest | 0 | 579 testes em 93 arquivos. Repetição final com limite de 15 segundos por teste |
| Playwright funcional | 0 | 185 aprovados, arraste exclusivo do desktop ignorado no mobile. Os 20 cenários direcionados passaram após corrigir seletores e exigir a unidade |
| Visual Windows | 1 | 24 divergências no Chromium e 24 no perfil móvel adicional. Referências preservadas, diferenças pendentes de revisão |
| Lint, tipos e auditoria | 0 | 133 avisos de lint, zero erros. Dívida visual estável em 303 ocorrências de raio, 112 botões e 6 inputs |
| Build e atualização | 0 | Arquivo principal de 540,73 kB, acima do aviso de 500 kB |
| Galeria | 0 | 40 capturas decodificadas, claro e escuro a 375 e 1280 px |

As suítes completas antecederam os últimos ajustes nos rótulos de volume e registros. Depois, 18 testes de Treinos e Rotina passaram, além de lint, tipos, auditoria, build e conferência da galeria. A simulação de Treinos separou o resumo da lista de sessões nas duas versões. A barra fixa pode sobrepor parte das capturas de página inteira.

Revisita C01–C07 pela suíte frontend de dados metabólicos, composição, Copiloto, prontidão, sono, biomarcadores, CGM e idade biológica. Sem validação clínica nova ou estudo com usuários. Dados sintéticos e APIs simuladas. Sem alterações de algoritmos, banco, protocolos ou consentimento. Ruff e pytest não executados, pois o backend permaneceu intacto.

**Parada obrigatória** — Pedir autorização explícita antes de iniciar a fase 06.
