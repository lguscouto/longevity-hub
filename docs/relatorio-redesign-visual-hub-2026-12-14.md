# Relatório do redesign visual do Longevidade Hub

**Data:** 14/12/2026  
**Status:** Fases 01–05 concluídas; Fase 06 parcialmente homologada.  
**Direção visual escolhida:** B · Bio Intelligence.

## Resumo executivo

O redesign partiu de pesquisa visual e três moodboards, passou por protótipos comparáveis e refinamento de B, e chegou à integração do conceito no Hub 3.0 e à expansão por módulos. Foram preservados os dados, cálculos, critérios clínicos, endpoints e ações existentes. Os protótipos e as capturas de comparação usaram cenários sintéticos.

A legibilidade dos cartões de Biomarcadores foi aumentada para no mínimo 14 px em textos auxiliares. Na homologação seguinte, foi corrigido o contraste da escala neutra no tema escuro. A homologação visual completa ainda não foi encerrada porque as suítes Playwright não finalizaram com um resumo conclusivo.

## Fase 01 — pesquisa e moodboards

Foram reunidas referências de produtos de saúde e interfaces digitais e apresentados três moodboards originais:

- **A · Longevity Bento:** direção clara e modular, com prontidão em destaque, componentes de diferentes proporções e leitura diária inspirada por Oura e Garmin, combinada com hierarquia de navegação de Linear e Vercel.
- **B · Bio Intelligence:** direção fisiológica, com contribuintes e contexto pessoal em torno da prontidão. Referências conceituais: WHOOP, Ultrahuman e Apple.
- **C · Clinical Luxury:** direção editorial e científica, com tipografia de contraste, faixas de referência e espaço para contextualizar indicadores. Referências: Function, InsideTracker, Superpower e Apple.

Gustavo aprovou a Fase 01 e definiu o **Hub 3.0 como referência principal**, mantendo a **Visão atual como contexto** da comparação.

## Fase 02 — protótipos e comparação

Os três conceitos A, B e C foram montados como protótipos navegáveis. A comparação incluía alternância claro/escuro, navegação por data, calendário, gráficos, estados sem dados e demonstração de check-in sem persistência. O Hub 3.0 e a Visão atual apareciam como referências.

Foram geradas 120 capturas da primeira viewport e da página completa, nos temas claro e escuro, para seis tamanhos: 375 × 667, 390 × 844, 1280 × 800, 1440 × 900, 1920 × 1080 e 2560 × 1440. Os protótipos usaram cenário sintético e não chamaram APIs da aplicação. As imagens ficaram fora dos baselines de regressão.

**Resultado:** Fase 02 concluída e aprovada. O material permanece em [`design-lab/`](../design-lab/) e a galeria original em [`design-lab/screenshots/index.html`](../design-lab/screenshots/index.html).

## Fase 03 — refinamento de B

B · Bio Intelligence foi escolhido e aprovado para refinamento. Os ajustes registrados foram:

- A prontidão aparece uma vez no hero; o painel lateral apresenta sinais contribuintes, cobertura e origem.
- Contagem de observações e confiança acompanham a data selecionada.
- Lacunas são apresentadas como “sem registro”, sem convertê-las em zero.
- Hierarquia, tamanhos de texto, proporção e espaçamento foram ajustados.
- A composição mantém temas claro e escuro e adaptação para telas pequenas.

As capturas de comparação foram regeneradas. O refinamento foi inspecionado em desktop e mobile, nos dois temas; a checagem de sintaxe JavaScript passou. Uma nova captura de B foi salva na Área de Trabalho, preservando a versão anterior.

## Integração ao dashboard

Após aprovação, a direção B foi integrada ao dashboard Hub 3.0. A Visão atual e o comportamento existente foram preservados. A integração manteve cálculos, endpoints e dados; o escopo foi visual.

## Fase 05 — expansão por módulo

Com autorização para avançar sobre os módulos restantes, a direção B foi aplicada, em escopos isolados, a:

- Saúde/Exames e Biomarcadores;
- Sono;
- Treinos e Avaliações físicas;
- Rotina, incluindo suplementos e N-of-1;
- Copiloto, Perfil e Configurações.

As cores semânticas dos estados clínicos e dos estágios do sono foram preservadas. O Design System documenta a paleta, os escopos de estilo e o mínimo de 14 px para rótulos e notas dos cartões de Biomarcadores e resumos do Sono.

Validações registradas para esta fase: build e fingerprint passaram; lint terminou com 0 erros e 131 avisos; a auditoria do Design System permaneceu em WARN sem aumento sobre o baseline (radius 303/303, botões 112/112 e inputs 6/6); `git diff --check` passou. O bundle principal estava em 543,66 kB, acima do aviso de 500 kB.

## Fase 06 — homologação visual

### Ajuste de contraste

A inspeção de capturas em tema escuro revelou perda de contraste na escala neutra utilitária. O mapeamento de tons slate em [`BioIntelligenceTheme.css`](../frontend/src/components/BioIntelligenceTheme.css) foi corrigido para manter superfícies escuras e textos claros nos módulos Bio Intelligence. O princípio ficou registrado em [`DESIGN_SYSTEM.md`](DESIGN_SYSTEM.md).

### Capturas e verificações

Foram geradas 24 capturas das telas Overview, Labs, AI, Profile, Supplements e Workouts, nas combinações de 375 × 667 e 1280 × 800 com temas claro e escuro. Uma especificação adicional gerou quatro capturas da tela de Biomarcadores nas mesmas combinações. A galeria contém 28 arquivos PNG e usa dados sintéticos com APIs interceptadas.

Os logs indicaram resultado individual `ok` para os 24 casos da suíte principal e para os quatro casos de Biomarcadores. Estes verificaram presença dos cartões, ausência de overflow horizontal e tamanho computado de pelo menos 14 px para textos auxiliares `.text-xs` dos cartões de métricas. A suíte principal ficou presa depois dos casos e foi interrompida sem resumo final.

A especificação transversal `visual-qa.spec.ts` também ficou inconclusiva. A primeira tentativa encontrou o FFmpeg esperado pelo Playwright ausente. Na repetição com o Brave instalado e gravação de vídeo/traces desativada, os quatro cenários iniciaram, mas a execução não encerrou nem reportou resultados antes de ser interrompida. Por isso, a homologação completa permanece pendente.

As 28 capturas candidatas estão na [galeria Bio Intelligence](C:/Users/gustavo/.codex/visualizations/2026/12/14/01a27487-9d19-7b52-bb16-83fe838f0f32/bio-intelligence/index.html). Elas não foram usadas para promover baselines oficiais. O estado local do checkout já apresentava alterações não commitadas, inclusive exclusões de imagens antigas em `docs/screenshots/baselines`; essas alterações foram preservadas e precisam ser revisadas antes de um eventual commit.

## Rebuild mais recente do frontend

Após a homologação parcial, `npm run build` foi executado em `frontend/`. TypeScript e Vite concluíram com código de saída 0; 2.684 módulos foram processados, `frontend/dist` foi regenerado e o fingerprint da versão foi registrado. A verificação `node scripts/build-freshness.mjs --check` passou. As três referências JS/CSS do `dist/index.html` foram conferidas e existem.

O build continua emitindo aviso para o bundle principal de 543,66 kB, acima do limite de 500 kB. Nenhuma implantação foi feita.

## Pendências e limites

1. Obter encerramento conclusivo da suíte visual transversal e da homologação nos temas e tamanhos previstos.
2. Revisar o estado local de `docs/screenshots/baselines` antes de decidir qualquer atualização de snapshots ou commit.
3. Tratar o aviso de tamanho do bundle principal, se fizer parte do próximo escopo.
4. Fazer publicação ou implantação somente após homologação completa e autorização própria.

## Entregáveis principais

- [Plano do redesign no ChatGPT Space](https://chatgpt.com/space/page_b3046a32d4e4819199a91bb1fd1b048b)
- [Conceitos e racional visual](../design-lab/DESIGN_CONCEPTS.md)
- [Galeria comparativa de A, B e C](../design-lab/screenshots/index.html)
- [Galeria com as 28 capturas candidatas da Fase 06](C:/Users/gustavo/.codex/visualizations/2026/12/14/01a27487-9d19-7b52-bb16-83fe838f0f32/bio-intelligence/index.html)
- [Estilos Bio Intelligence](../frontend/src/components/BioIntelligenceTheme.css)
- [Frontend compilado](../frontend/dist/index.html)

**Commits, push e implantação:** não foram realizados nesta etapa.
