# FASE 02 — IDENTIDADE VISUAL E DESIGN SYSTEM

**RESOLVIDO** · Referência 849ba0f994354a9ff30de5181f07194cdc8c59a7 · [Matriz](MATRIZ_RASTREABILIDADE.md)

C31–32. Pilotar C em index.css, tailwind.config.js, Header, ui/Button, ui/Card e documentação. Preservar o SVG até prova de redução.

**Dependências** — Fase 1 e aprovação visual dos pares.

**Validação** — Contraste medido, 16/32 px, escala e dois temas validados. Scanner sem aumento, lint, tipos e regressão. Antes de aplicar mudanças globais, apresentar protótipos da direção C em 375 e 1280 nos dois temas, biblioteca de componentes, comparações e ícone em 16 e 32 px. Exigir aprovação visual separada. Preservar pulso, fontes, tokens de origem e teto de dívida.

**Risco** — Médio. Reverter apenas os arquivos do lote afetado a partir do diff revisado, sem tocar em dados, configurações ou alterações alheias.

## Entrega no produto · 13/12/2026

Gustavo autorizou a fase após o commit local 849ba0f e aprovou separadamente a direção visual da proposta C. A aplicação global abrange o sistema visual, a marca e os consumidores compartilhados. O painel clássico permanece padrão, com Hub 3.0 opcional. O estudo de composição do protótipo é referência para a fase 04. Continuam disponíveis as ações existentes, os cinco modelos e a navegação inferior móvel.

**[Comparar o produto antes e depois](evidencias/02/aplicacao/index.html)** · [Inspeção das telas](evidencias/02/aplicacao/medicoes.json) · [Regressão visual](evidencias/02/aplicacao/regressao/index.html)

| ID | Problema | Estado | Evidência |
|---|---|---|---|
| C31 | Inconsistências do sistema visual | RESOLVIDO | [Painel claro](evidencias/02/aplicacao/hub3-1280-light.png), [clássico móvel](evidencias/02/aplicacao/overview-375-dark.png), [exames](evidencias/02/aplicacao/labs-1280-dark.png) |
| C32 | Marca e legibilidade reduzida | RESOLVIDO | [Prova de redução](evidencias/02/capturas/marca-1280-light.png), [acesso](evidencias/02/aplicacao/login-375-light.png), [cabeçalho](evidencias/02/aplicacao/overview-1280-dark.png) |

### Mudanças e medições

- Consolidada a paleta no CSS e no Tailwind. A escala neutra dá continuidade aos utilitários existentes. Marca, ação, estados e natureza dos dados têm tokens próprios. Tipografia variável mantida. A ênfase visual prioriza registros e prontidão.
- As cinco variantes de Button e IconButton usam a mesma definição. Ajustados painéis e campos, destaques de foco e seleção, textos de ausência, contrastes de ícones e assinatura vertical. O ícone de pulso é compartilhado pelo acesso do proprietário, cabeçalho e favicon.
- No Hub 3.0, a contagem de descendentes de main com sombra passou de oito para dois. Os sete alertas da amostra inicial, três no claro e quatro no escuro, foram corrigidos nas duas larguras. A inspeção ampliada inclui acesso, clássico, Hub 3.0, exames, sono e Copiloto. Nenhuma falha nos pares analisados, erro de página ou rolagem horizontal global nos 24 casos de 375 e 1280 px. Não foram classificados fundos compostos, opacidades e elementos ocultos. Não é certificação integral de acessibilidade.
- Na auditoria estática, raios fora dos tokens passaram de 314 a 303 e botões nativos de 114 a 112. Permanecem seis inputs. A soma caiu de 434 a 421. Encerradas DSX-003, 004, 011 e 018 a 021. Restam dez usos justificados. O comando oficial de redução do teto técnico baixou os limites de 319/117/6 para 303/112/6. Os 205 arquivos de docs/screenshots continuam intactos. As imagens de referência e tolerâncias do Playwright não foram alteradas.

### Validações da aplicação

| Verificação | Resultado | Saída |
|---|---|---|
| ESLint e TypeScript | 0 erros, 133 avisos no lint | 0 |
| Vitest sem cache | 565 testes em 92 arquivos | 0 |
| Playwright funcional | 179 passaram. Arraste de desktop pulado no projeto móvel e aprovado no desktop | 0 |
| Playwright direcionado | 12 verificações de confiabilidade, SVG e estilos renderizados | 0 |
| Auditoria do Design System | WARN pela dívida remanescente, sem regressão nem exceção ativa obsoleta | 0 |
| Produção e fingerprint | Build atualizado. Aviso de pacote principal com 539,72 kB | 0 |
| Comparação histórica no Windows | **24 divergências em 24 casos** após repetir Perfil móvel claro isoladamente | **1** |

O Playwright usou Vite gerenciado separadamente, como em 01, com os projetos e critérios originais. Na primeira execução visual, 23 diferenças e um timeout ao aguardar a rede em Perfil. A repetição isolada produziu a 24ª diferença. A galeria separa os resultados das referências. A marca, os tons, a tipografia e os controles compartilhados afetam todas as vistas. As imagens de Exames também refletem as mudanças anteriores. A suíte visual continua reprovada até revisão das diferenças e decisão específica sobre as referências.

Sem regressão funcional detectada nos cenários exercitados. Mantidos versão 2.5.0, backend, algoritmos, autenticação, contratos, integrações, fotos e dados operacionais. Apenas dados sintéticos. Não houve instalação, commit desta fase, push, sincronização nem implantação. Sem nova execução de Pytest, Linux, dispositivos físicos ou estudo de usuários nesta fase de frontend. A fase 07 amplia a revisão manual e a 09 trata a homologação.

### Inventário de implementação

- [audit-baseline.json](../../../frontend/audit-baseline.json)
- [e2e/design-system-rendered.spec.ts](../../../frontend/e2e/design-system-rendered.spec.ts)
- [e2e/reliability.spec.ts](../../../frontend/e2e/reliability.spec.ts)
- [public/longevidade-icon.svg](../../../frontend/public/longevidade-icon.svg)
- [src/App.tsx](../../../frontend/src/App.tsx)
- [src/components/DailyGuidanceCard.tsx](../../../frontend/src/components/DailyGuidanceCard.tsx)
- [src/components/DateNavigator.tsx](../../../frontend/src/components/DateNavigator.tsx)
- [src/components/EnergyCircadianWidget.tsx](../../../frontend/src/components/EnergyCircadianWidget.tsx)
- [src/components/Header.test.tsx](../../../frontend/src/components/Header.test.tsx)
- [src/components/Header.tsx](../../../frontend/src/components/Header.tsx)
- [src/components/HeaderUtilityActions.tsx](../../../frontend/src/components/HeaderUtilityActions.tsx)
- [src/components/MetricCard.tsx](../../../frontend/src/components/MetricCard.tsx)
- [src/components/OwnerAccess.tsx](../../../frontend/src/components/OwnerAccess.tsx)
- [src/components/TrainingLoadWidget.tsx](../../../frontend/src/components/TrainingLoadWidget.tsx)
- [src/components/ZeppRecoveryPanel.tsx](../../../frontend/src/components/ZeppRecoveryPanel.tsx)
- [src/components/ai/AnalysisPanel.tsx](../../../frontend/src/components/ai/AnalysisPanel.tsx)
- [src/components/dashboard/CustomDashboard.tsx](../../../frontend/src/components/dashboard/CustomDashboard.tsx)
- [src/components/dashboard/ReadinessPanel.tsx](../../../frontend/src/components/dashboard/ReadinessPanel.tsx)
- [src/components/sleep/SleepFilters.tsx](../../../frontend/src/components/sleep/SleepFilters.tsx)
- [src/components/sleep/SleepMonthlyTable.tsx](../../../frontend/src/components/sleep/SleepMonthlyTable.tsx)
- [src/components/sleep/SleepSummaryCards.tsx](../../../frontend/src/components/sleep/SleepSummaryCards.tsx)
- [src/components/ui/Brand.tsx](../../../frontend/src/components/ui/Brand.tsx)
- [src/components/ui/Button.test.tsx](../../../frontend/src/components/ui/Button.test.tsx)
- [src/components/ui/Button.tsx](../../../frontend/src/components/ui/Button.tsx)
- [src/components/ui/Card.test.tsx](../../../frontend/src/components/ui/Card.test.tsx)
- [src/components/ui/Card.tsx](../../../frontend/src/components/ui/Card.tsx)
- [src/components/ui/DesignTokens.test.tsx](../../../frontend/src/components/ui/DesignTokens.test.tsx)
- [src/components/ui/IconButton.tsx](../../../frontend/src/components/ui/IconButton.tsx)
- [src/components/ui/Input.tsx](../../../frontend/src/components/ui/Input.tsx)
- [src/components/ui/ResponsiveDataTable.tsx](../../../frontend/src/components/ui/ResponsiveDataTable.tsx)
- [src/components/ui/Select.tsx](../../../frontend/src/components/ui/Select.tsx)
- [src/components/ui/StatusBadge.test.tsx](../../../frontend/src/components/ui/StatusBadge.test.tsx)
- [src/components/ui/StatusBadge.tsx](../../../frontend/src/components/ui/StatusBadge.tsx)
- [src/components/ui/TermHelp.tsx](../../../frontend/src/components/ui/TermHelp.tsx)
- [src/components/ui/Textarea.tsx](../../../frontend/src/components/ui/Textarea.tsx)
- [src/components/ui/TimeRangeControl.tsx](../../../frontend/src/components/ui/TimeRangeControl.tsx)
- [src/components/ui/buttonVariants.ts](../../../frontend/src/components/ui/buttonVariants.ts)
- [src/index.css](../../../frontend/src/index.css)
- [tailwind.config.js](../../../frontend/tailwind.config.js)

[Design System](../../DESIGN_SYSTEM.md) · [Exceções](../../DESIGN_SYSTEM_EXCEPTIONS.md) · [Matriz](MATRIZ_RASTREABILIDADE.md) · [Histórico](CHANGELOG_UX.md).

**Progresso** — 13 de 32 resolvidos (40,63%), 19 aguardando autorização, zero parciais, bloqueados, não reproduzidos ou P0 remanescentes. 2 de 9 fases (22,22%).

**Próxima decisão** — [Fase 03](03_COMPONENTES_NAVEGACAO.md), C12, C16, C18, C21, C23, C29 e C30. A base é o sistema aprovado e os estados da fase 01. Priorizar filtros e data, toque, foco, cabeçalhos, consentimento e recuperação em sincronização, agenda, metas e configurações. Validar continuidade com teclado, mouse e toque, alvos de 44 px sem sobreposição e cancelamento sem perder contexto. Riscos de regressão de atalhos, filtros e permissões.

## Registro histórico do piloto aprovado · 13/12/2026

**Etapa anterior à implementação** — O piloto é um recorte visual local do painel com dados sintéticos, sem gravações, sincronização ou troca de dashboard. Os controles de registro demonstram a apresentação do diálogo.

[Abrir o piloto interativo](evidencias/02/index.html) · [Código](evidencias/02/piloto.jsx) · [Estilos](evidencias/02/piloto.css) · [Teste](evidencias/02/validar.mjs)

| Tela | Antes · fase 01 | Proposta C | Biblioteca |
|---|---|---|---|
| Desktop · 1280 · claro | [Antes](evidencias/01/depois/hub3-1280-light.png) | [Piloto](evidencias/02/capturas/painel-1280-light.png) | [Componentes](evidencias/02/capturas/biblioteca-1280-light.png) |
| Desktop · 1280 · escuro | [Antes](evidencias/01/depois/hub3-1280-dark.png) | [Piloto](evidencias/02/capturas/painel-1280-dark.png) | [Componentes](evidencias/02/capturas/biblioteca-1280-dark.png) |
| Celular · 375 · claro | [Antes](evidencias/01/depois/hub3-375-light.png) | [Piloto](evidencias/02/capturas/painel-375-light.png) | [Componentes](evidencias/02/capturas/biblioteca-375-light.png) |
| Celular · 375 · escuro | [Antes](evidencias/01/depois/hub3-375-dark.png) | [Piloto](evidencias/02/capturas/painel-375-dark.png) | [Componentes](evidencias/02/capturas/biblioteca-375-dark.png) |

### Como avaliar

1. Abra Painel e confira prontidão, confiança e evidência. Use Entender e volte com Escape. Alterne entre 7 e 14 dias. As setas percorrem os dias do gráfico. A tabela mostra a mesma lacuna em 23/11.
2. Em Comparar, alterne desktop e celular. A rolagem vinculada acompanha a proporção de cada captura. As áreas têm alturas diferentes, pois o estudo cobre o início do painel. A reorganização funcional do Hub fica na fase 04.
3. Em Biblioteca, confira as cinco variantes, estados e foco. Filtre as classes de informação. Em Marca, compare o original e a proposta em 16, 32 e 64 px nos dois fundos.
4. Use o seletor de tema e repita a avaliação. Todos os recursos do estudo são locais.

### Diagnóstico de C31 e C32

- **Duplicação** — Button e IconButton mapeiam as mesmas cinco variantes separadamente. A ação primária parte de emerald-700 em Button e emerald-600 em IconButton. Ambos estão em uso. Convergir os pares de cores e os anéis de foco após aprovação. Manter as diferenças de dimensões e semântica acessível. A documentação agora usa o nome real destructive.
- **Superfícies** — Card adiciona uma sombra ao painel padrão. No [Hub de referência](evidencias/02/base-849ba0f.json), oito descendentes de main com sombra e cinco raios computados de botão. Na página inicial do piloto foram medidos zero com sombra e três raios nos controles, incluindo zero nos itens de navegação e linhas. O piloto cobre um recorte. Essa comparação não mede redução da dívida da aplicação.
- **Exceções** — DSX-001, 002 e 011 tratam desfoque. DSX-003–007 e 018–021 abrangem marca e máscaras. DSX-012 e 014–017 cobrem controles nativos. Não encontrei marcações de DSX-008, 009, 010 e 013 em frontend/src. Revisar esses quatro registros antes de decidir sua retirada. O scanner identifica 17 usos cobertos, com 9 gradientes, 3 desfoques e 5 botões. Nenhuma dispensa foi editada no piloto.
- **Falhas na base** — Três setas de seleção claras ficaram entre 2,51 e 2,63 de contraste. No escuro, “de 100” ficou em 3,57 e três textos de Longevidade em 3,74. Revisar Select, ReadinessPanel e os metadados de idade após aprovação. Preservar estes achados para a validação transversal de C14. A inspeção anterior da fase 01 limitou a amostra de contraste a outras vistas.
- **Marca** — O traço atual equivale a aproximadamente 0,58 px quando a imagem mede 16 px. A proposta eleva a espessura para 1,25 px e mantém a geometria de pulso em campo sólido. Branco sobre #006B5B tem razão 6,45. O símbolo do aplicativo não foi alterado.

### Verificação local

| Validação | Saída | Resultado |
|---|---|---|
| Vite isolado | 0 | Bundle local de demonstração. Avisos sobre a diretiva use client do Lucide no pacote de navegador |
| Auditoria oficial | 0 | WARN. Raio 314/319, botão 114/117 e input 6/6. Limites inalterados |
| [Inspeção em Chromium](evidencias/02/validacao.json) | 0 | 36 inspeções, quatro jornadas e 20 verificações de foco e hover. Sem falhas observadas |
| [Painel base](evidencias/02/base-849ba0f.json) | 0 | Quatro inspeções, com os achados de contraste indicados acima |

A matriz compara quatro telas do piloto em 320, 375, 768 e 1280 px, nos dois temas. Inclui quatro observações adicionais com a barra de revisão visível. No painel desktop em 1280, a menor razão de texto foi 5,63 no claro e 9,18 no escuro. Para gráficos e ícones considerados essenciais, os mínimos foram 5,43 e 9,18. As medições usam cores sólidas computadas, excluem grades auxiliares, imagens e sobreposições não resolvidas. A prova da marca foi revisada separadamente. Não equivale a certificação de acessibilidade.

Reprodução a partir de `docs/PLANS/UX_REAUDIT/evidencias/02` com as dependências já instaladas de frontend e Chromium do Playwright. Execute `node build.mjs` para gerar os arquivos de demonstração e `node validar.mjs` para repetir a inspeção e as jornadas. A base é uma captura histórica do build da fase 01 com respostas simuladas. Os testes do piloto só regravam suas próprias evidências. As duas divergências visuais em Exames da fase anterior seguem abertas. Sem atualização de baseline ou execução das fases posteriores.

## Sequência da fase

1. Inventariar componentes e variantes. Medir estilos computados, SVG, contraste em cada superfície, dívida e exceções documentadas. Separar semântica de dados observados, derivados, modelos, inferência e referências.
2. Preparar o piloto **Personal Longevity OS · proposta C** usando Plus Jakarta Sans Variable e JetBrains Mono Variable, algarismos tabulares, espaçamento 4/8/12/16/24/32/48 px e raios de referência 8/12/16 px para selos, controles e painéis. Reservar sombra para flutuantes. Comparar marca e pulso nos tamanhos mínimos.
3. Apresentar os quatro protótipos, a biblioteca, as medições de contraste e as comparações. Aguardar aprovação visual. Só então consolidar variantes, tokens e exceções e repetir as suítes.

| Token | Claro | Escuro |
|---|---|---|
| Canvas | #F4F8F7 | #0B171C |
| Painel | #FFFFFF | #11242A |
| Texto principal | #112E32 | #EEF8F6 |
| Texto secundário | #435E62 | #B0C9C7 |
| Ação primária | #006B5B | #5ADBC3 |
| Borda sutil | #CEDFDC | #2B454A |

### Estados propostos

| Estado | Claro | Escuro |
|---|---|---|
| Favorável | #146343 | #80E3B2 |
| Atenção | #874407 | #FFD08A |
| Alerta | #A01C36 | #FF9BAA |
| Indisponível | #435E62 | #B0C9C7 |

<a id="c31"></a>

## C31 · Consistência do Design System

P2 · Fase 02 · RESOLVIDO · 849ba0f994354a9ff30de5181f07194cdc8c59a7

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/painel-desktop.png) · Múltiplas formas de moldura e botão. Auditoria deixa passar detalhes de gráficos. Custo de manutenção e inconsistência. H4/8

**Reprodução e causa** — Confirmada no código e nas quatro inspeções da base. Estilos duplicados, sombras e raios variam por consumidor.

**Arquivos de referência** — `ui/Button` · `ui/Card` · `ui/ResponsiveDataTable` · `index.css` · `frontend/tailwind.config.js` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Convergir por consumo e equivalência semântica. Documentar variante destructive e mapear exceções verificadas.

**Aceite** — Nenhuma regra piora. Um módulo piloto reduz dívida e mantém estados, responsividade e foco.

**Solução aplicada** — Paleta e variantes no frontend, novos tokens semânticos, hierarquia de superfícies e estados, redução da dívida e auditoria de renderização.

**Testes e evidência posterior** — [Inspeção dos estados e SVG](evidencias/02/validacao.json) e biblioteca acima.

**Resultado e pendências** — Aplicado e verificado no produto. As novas referências ainda dependem de autorização. Revalidar em 09.

**Esforço e risco** — M·M. Dependência — [Auditoria](../../auditoria-visual/evidencias/design.json) e baselines.

<a id="c32"></a>

## C32 · Identidade da marca

P3 · Fase 02 · RESOLVIDO · 849ba0f994354a9ff30de5181f07194cdc8c59a7

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/painel-movel.png) · Traço de pulso é legível em tamanho comum, mas genérico. Muitos selos e caixas diluem a distinção entre marca, ação e estado. H8

**Reprodução e causa** — Confirmada na redução do símbolo original. O traço perde definição com menos de um pixel em 16 px.

**Arquivos de referência** — `Header` · `frontend/public/longevidade-icon.svg` · `index.css` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Manter o pulso. Unificar espessuras ópticas, reservar cor para ação e informação, usar divisores em subgrupos.

**Aceite** — Marca identificável em 16 e 32 px nos dois fundos. Nenhum estado depende da cor da marca.

**Solução aplicada** — [Variação de pulso](evidencias/02/pulso.svg) aplicada ao produto após a prova de redução.

**Testes e evidência posterior** — [Marca em desktop](evidencias/02/capturas/marca-1280-light.png) e [celular](evidencias/02/capturas/marca-375-light.png).

**Resultado e pendências** — Aplicado e verificado no produto. As novas referências ainda dependem de autorização. Revalidar em 09.

**Esforço e risco** — P·B. Dependência — Prova de redução e paleta aprovada.

**Parada obrigatória** — Fase 02 encerrada. Aguardar autorização explícita para a fase 03.
