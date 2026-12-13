# FASE 05 — MÓDULOS CIENTÍFICOS E FISIOLÓGICOS

**AGUARDANDO AUTORIZAÇÃO** · Referência 0303590837ac69981c083e1dce5c6f02f8a6119f · [Matriz](MATRIZ_RASTREABILIDADE.md)

C20, C25–28 e revisita dos P0. labs/*, PhenoAgeWidget, EnergyCircadianWidget, TrainingLoadWidget, workouts/*, supplements/*, NOf1Tracker e ai/*.

**Dependências** — Vocabulário aprovado e métodos atuais.

**Validação** — Repetir 20 cliques e quatro buscas, testar marcadores diretos, categoria extra, elegibilidade, privacidade, unidades e versões incompatíveis. Revalidar C01 a C07. Verificar identidade dos cartões além dos contadores, categorias extras e origem. Proibir inferência causal, alterações de protocolo e de métodos.

**Risco** — Alto. Reverter apenas os arquivos do lote afetado a partir do diff revisado, sem tocar em dados, configurações ou alterações alheias.

## Sequência proposta

1. Reproduzir a matriz de buscas em Biomarcadores. Comparar o conjunto de chaves além do total. Conferir pendências e razões independentes.
2. Separar unidade, carga e frequência em treinos. Conferir identidade do exercício e origem da sessão. Na rotina, distinguir planejamento, ação registrada, pausa e falta de registro.
3. Para N-of-1, apresentar períodos e cobertura comparáveis com incerteza. No Copiloto, testar contexto, cancelamento, privacidade e metadados persistentes quando fornecidos.
4. Repetir testes transversais de sono, prontidão, idade, CGM, composição, biomarcadores e IA. Conferir cálculos, elegibilidade, proveniência e referências.

<a id="c20"></a>

## C20 · Biomarcadores e contadores

P1 · Fase 05 · AGUARDANDO AUTORIZAÇÃO · 0303590837ac69981c083e1dce5c6f02f8a6119f

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/biomarkers-375-light.png) · Três razões antes do painel, com “Calculado (Sem dados)” e “Alvo Ótimo”, ficam fora dos contadores. A lista parece discordar do total. H1/4

**Reprodução e causa** — Registro da auditoria. Reproduzir no checkout da fase e confirmar causa antes de editar.

**Arquivos de referência** — `labs/CardiovascularRatios:39–131` · `labs/DerivedBiomarkersPanel:298–355,702` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Delimitar o universo dos filtros, trazer busca e total ao topo. Nas razões indicar pendência e insumo necessário.

**Aceite** — Repetir matriz dos cinco estados e busca. Razões independentes explicitamente fora do total. Nenhuma categoria oculta.

**Solução aplicada** — Nenhuma nesta etapa.

**Testes e evidência posterior** — Aguardam execução da fase.

**Resultado e pendências** — Sem conclusão técnica nesta etapa. Revalidar em 09.

**Esforço e risco** — P·M. Dependência — Mesma coleção de itens elegíveis.

<a id="c25"></a>

## C25 · Treinos e catálogo

P2 · Fase 05 · AGUARDANDO AUTORIZAÇÃO · 0303590837ac69981c083e1dce5c6f02f8a6119f

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/catalogo.png) · Encontrar exercício e interpretar carga são tarefas separadas. “Sobrecarga Aguda” pode soar diagnóstica fora da faixa estimada. H2/6

**Reprodução e causa** — Registro da auditoria. Reproduzir no checkout da fase e confirmar causa antes de editar.

**Arquivos de referência** — `WorkoutsView` · `WorkoutsTable` · `ExerciseCatalogView` · `TrainingLoadWidget:74–131` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Apresentar sessão, origem e unidade junto de cada total. Vincular histórico compatível ao exercício e indicar o modelo da carga.

**Aceite** — Reabrir sessão anterior mantendo busca e período. Carga Zepp, volume em kg e frequência não são somados.

**Solução aplicada** — Nenhuma nesta etapa.

**Testes e evidência posterior** — Aguardam execução da fase.

**Resultado e pendências** — Sem conclusão técnica nesta etapa. Revalidar em 09.

**Esforço e risco** — M·M. Dependência — Identidade do exercício e origem.

<a id="c26"></a>

## C26 · Rotina e intervenções

P2 · Fase 05 · AGUARDANDO AUTORIZAÇÃO · 0303590837ac69981c083e1dce5c6f02f8a6119f

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/compostos.png) · Catálogo, frequência planejada e tomada têm muitos campos. Uma frequência cadastrada pode ser lida como adesão ou indicação profissional. Risco de leitura. H5/6

**Reprodução e causa** — Registro da auditoria. Reproduzir no checkout da fase e confirmar causa antes de editar.

**Arquivos de referência** — `supplements/RoutineTodayView` · `supplements/SupplementModals` · `supplements/AuditHistoryView` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Separar registro pessoal, orientação documentada e conteúdo educativo. Exibir planejado e registrado com horários, inclusive ausência.

**Aceite** — É possível distinguir agendado, registrado, pausado e sem registro. Editar cadastro não comunica tomada nem altera o histórico no protótipo.

**Solução aplicada** — Nenhuma nesta etapa.

**Testes e evidência posterior** — Aguardam execução da fase.

**Resultado e pendências** — Sem conclusão técnica nesta etapa. Revalidar em 09.

**Esforço e risco** — M·M. Dependência — Status existente e origem declarada.

<a id="c27"></a>

## C27 · Experimentos N-of-1

P2 · Fase 05 · AGUARDANDO AUTORIZAÇÃO · 0303590837ac69981c083e1dce5c6f02f8a6119f

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/n-of-1-1280-light.png) · Diferença +13 depende do título para unidade. Períodos 6/7 e 5/7 têm bases diferentes. Comparação pode sugerir causa. H2/10

**Reprodução e causa** — Registro da auditoria. Reproduzir no checkout da fase e confirmar causa antes de editar.

**Arquivos de referência** — `NOf1Tracker:80–134` · `contextInsights/InsightDrawer` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Exibir unidade e n/N por coluna, direção temporal e ressalva junto da diferença. Explicar d e Welch somente quando elegíveis.

**Aceite** — O resultado lido isoladamente comunica unidade, janelas, cobertura e caráter exploratório. Sem estimativa válida não há zero estatístico.

**Solução aplicada** — Nenhuma nesta etapa.

**Testes e evidência posterior** — Aguardam execução da fase.

**Resultado e pendências** — Sem conclusão técnica nesta etapa. Revalidar em 09.

**Esforço e risco** — P·B. Dependência — Estatísticas já expostas.

<a id="c28"></a>

## C28 · Experiência do Copiloto

P2 · Fase 05 · AGUARDANDO AUTORIZAÇÃO · 0303590837ac69981c083e1dce5c6f02f8a6119f

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/previa-light.png) · Respostas, contexto e histórico competem na largura estreita. Perde-se a conexão entre resposta, provedor e janela ao rolar. Risco ergonômico. H1/3/8

**Reprodução e causa** — Registro da auditoria. Reproduzir no checkout da fase e confirmar causa antes de editar.

**Arquivos de referência** — `AICopilotView` · `ai/ReportHistoryList` · `ai/useAIContextReview.ts` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Carimbo persistente por resposta, parágrafos curtos, fontes expandidas sob demanda. Preservar prévia e cancelamento.

**Aceite** — Em 375 localizar provedor, período e exclusões, cancelar sem envio e voltar à conversa mantendo posição.

**Solução aplicada** — Nenhuma nesta etapa.

**Testes e evidência posterior** — Aguardam execução da fase.

**Resultado e pendências** — Sem conclusão técnica nesta etapa. Revalidar em 09.

**Esforço e risco** — M·A. Dependência — Relação entre contexto aprovado e histórico.

**Parada obrigatória** — Pedir autorização explícita antes de iniciar a fase 06.
