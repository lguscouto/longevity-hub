# DESIGN_SYSTEM.md — Longevidade Hub (`v2.5.0`)

> **Guia canônico visual, tokens, primitives, acessibilidade e conformidade estática.**
>
> **Fonte real dos tokens:** [tailwind.config.js](file:///e:/hermes/longevidade/frontend/tailwind.config.js) e [index.css](file:///e:/hermes/longevidade/frontend/src/index.css).
>
> **Auditoria automática:** [audit-design-system.mjs](file:///e:/hermes/longevidade/frontend/scripts/audit-design-system.mjs) | **Exceções:** [DESIGN_SYSTEM_EXCEPTIONS.md](file:///e:/hermes/longevidade/docs/DESIGN_SYSTEM_EXCEPTIONS.md).

---

## 1. Direção Visual

- **Deve parecer:** sóbrio, clínico, preciso, legível em telas densas e coerente em modos Claro (`light`) e Escuro (`dark`, chave `localStorage`: `longevity-hub-theme`).
- **Não deve parecer:** página de marketing com gradientes roxos, gamificação excessiva, sombras pesadas ou cores saturadas sem semântica clínica.
- **Princípios obrigatórios:**
  1. **Epistemologia visível:** distinguir sempre dado observado, modelo matemático e inferência de IA (`SourceTag` + `EvidenceBlock`), nunca usando cor isolada como único canal.
  2. **Zero dados fictícios:** ausência de dado nunca é renderizada como `0` nem como placeholder numérico falso.
  3. **Invariante KPI vs. Exibição:** se um card de resumo exibe contador `N`, filtrar por esse status deve renderizar exatamente `N` cartões, sem ocultar categorias por condicionais hardcoded.

### 1.1 Hub 3.0 · Bio Intelligence

O modelo opcional Hub 3.0 e as telas Saúde/Exames, Biomarcadores, Sono, Treinos, Avaliações físicas, Rotina, Copiloto, Perfil e Configurações usam a variação aprovada Bio Intelligence, com tokens semânticos e neutros definidos em `frontend/src/components/BioIntelligenceTheme.css`. Escopos por módulo mantêm a identidade restrita às superfícies refinadas; as demais áreas continuam usando os tokens globais. As alterações são visuais e preservam dados, cálculos, critérios e ações atuais. Cores que identificam estados clínicos ou estágios do sono permanecem distintas.

No tema escuro, a escala neutra utilitária mantém as superfícies em tons escuros e os textos em tons claros; esse mapeamento deve preservar o contraste sem inverter a hierarquia de leitura entre temas.

Nos cartões de biomarcadores e nos cartões de resumo do sono, rótulos, badges e notas usam no mínimo `14px` para permanecerem legíveis; os valores principais preservam sua escala maior. A tabela e o gráfico do sono mantêm suas escalas próprias para acomodar dados densos.

A leitura de prontidão do Hub 3.0 apresenta uma única nota, cobertura dos três sinais objetivos e valor/origem registrados, mantendo fatores, componentes do modelo, orientações e comparações disponíveis.

| Tema | Fundo | Superfície | Hero | Ação | Realce secundário | Texto principal | Borda |
|---|---|---|---|---|---|---|---|
| Claro | `#EAF1EE` | `#F8FBF8` | `#D8E9E4` | `#0E6E69` | `#B07C34` | `#172526` | `#D3E0DC` |
| Escuro | `#111719` | `#172124` | `#152629` | `#55C6BB` | `#D9A963` | `#E6EEEA` | `#2A3B3D` |

A apresentação Forma Viva integra a tela Hoje no modelo Hub 3.0. O primeiro painel usa a grade Bento do B3-B. O arco da prontidão representa a nota retornada pelo serviço, enquanto os contornos orgânicos são decorativos. A cobertura dos três sinais e a confiança aparecem ao lado da nota. Favoritos, fontes, método, fatores e contexto detalhado continuam acessíveis no painel. A versão de 375 px reorganiza as unidades em pares e mantém o espaço de rolagem da navegação fixa.

O gráfico de prontidão usa a escala 0–100. Medições observadas têm escala conforme a série e a unidade. Faixas P16–P84 e medianas vêm do contrato da referência pessoal, com VFC e frequência cardíaca comparadas nas séries filtradas por método, origem e dispositivo. Metas não são faixas clínicas. Fases de sono mantêm as cores existentes e o texto de apoio separa período acordado, fases observadas e registros ausentes. As capturas aprovadas do B3-B em design-lab são referência visual para o Forma Viva.

O calendário expande os sete dias na visão mensal e mantém a rolagem contida no painel anual. Além das cores, as células mostram a nota, um ponto quando há dado sem nota e um traço quando não há observação. O painel de insights separa cobertura da estimativa de sono e padrões detectados. Método e evidências ficam em seções expansíveis. Os painéis usam texto visível de no mínimo 14 px. O [comparativo da Fase 4](../design-lab/fase-4/index.html) reúne desktop e mobile em ambos os temas.

Na Fase 4.1, a navegação do calendário usa ícones com nomes acessíveis e alvos de 44 px. A legenda usa amostras das cores semânticas ao lado das faixas. Nos insights, séries de um episódio podem ser exibidas com uma linha e a faixa observada. A comparação em barras entre janelas de déficit exige que ambas tenham totais válidos e o mesmo número de noites elegíveis. A seleção da janela, a cobertura, as evidências e o aviso sobre causalidade continuam visíveis ou acessíveis no painel. Consulte o [comparativo da Fase 4.1](../design-lab/fase-4-1/index.html).

Na expansão Forma Viva para Saúde → Exames, o histórico agrupa ações de coleta e exportações. Na comparação, cada marcador mostra as coletas lado a lado com data, valor, unidade, referência registrada e origem. Os textos desses cartões usam pelo menos 14 px, com espaço para quebra de linha no mobile. As referências pertencem a cada coleta e não são compartilhadas entre as duas datas.

Em Biomarcadores, o cartão dá prioridade ao nome, ao valor, à faixa e ao status textual. O acento lateral acompanha o estado semântico. A nota clínica, os insumos ausentes e o resumo da série histórica permanecem visíveis quando existem. Limitações, fonte e versão ficam em “Detalhes e fonte”, com texto integral e acesso por teclado. O padrão usa pelo menos 14 px nos cartões e preserva a correspondência entre contadores e resultados dos filtros. Consulte o [comparativo de Biomarcadores](../design-lab/fase-5-biomarcadores/index.html).

Em Sono, a duração se destaca no resumo e a cobertura de cada medição fica em uma seção expansível. O detalhe da noite selecionada aparece abaixo do gráfico nos dois tamanhos de tela, com as cores de fase preservadas e acesso por teclado. Zero registrado e dados ausentes conservam apresentações distintas. A tabela alternativa permanece disponível. Consulte o [comparativo de Sono](../design-lab/fase-5-sono/index.html).

Em Treinos, os controles de período e origem afetam o resumo e a lista. A busca fica junto à lista de sessões. Os cartões destacam frequência, volume de força, tempo e energia em blocos próprios. A distribuição por fonte só aparece quando Hevy e Zepp juntos representam o total exibido. Cada sessão conserva o rótulo de origem, seus indicadores e a expansão existente. A comparação de séries compatíveis agrupa os valores por sessão. Consulte o [comparativo de Treinos](../design-lab/fase-5-treinos/index.html).

Em Avaliações físicas, os cartões priorizam data, título e medições registradas. Uma avaliação sem fotos usa um rótulo compacto. Miniaturas preservam o enquadramento da imagem. Os detalhes incluem perímetros existentes com o mesmo padrão visual e separador decimal em português. O acesso ao Portal do Personal fica junto ao aviso de privacidade. Consulte o [comparativo de Avaliações físicas](../design-lab/fase-5-avaliacoes/index.html).

Em Rotina, a barra de registros usa a quantidade registrada sobre os itens ativos na data. Itens pausados ficam fora do denominador e sem registro significa uso desconhecido. Em Experimentos pessoais, as barras de controle e intervenção mostram a cobertura informada para cada período, com as médias e a diferença observada em texto. O aviso de interpretação exploratória e as séries diárias continuam disponíveis. Consulte o [comparativo de Rotina](../design-lab/fase-5-rotina/index.html).

No Copiloto, os períodos de análise ficam junto ao aviso de envio externo e os modos mostram a seleção com texto, fundo e sublinhado. O aviso mantém provedor, modelo e privacidade à vista. As orientações ficam em uma seção expansível e a confirmação exibe os dados a revisar antes do envio. Consulte o [comparativo do Copiloto](../design-lab/fase-5-copiloto/index.html).

Em Perfil, a identidade e as ações de consulta ficam no cabeçalho, acima de uma grade de medidas e metas pessoais com duas colunas em telas estreitas. Em Integrações, cada fonte apresenta seu resultado e separa a última tentativa, o último sucesso e a data da medição mais recente. Consulte o [comparativo do Perfil](../design-lab/fase-5-perfil/index.html).

Em Configurações, a navegação mantém acessíveis as áreas de IA, Integrações e Geral durante a rolagem. O formulário de IA organiza provedor, privacidade e credenciais e mantém as ações de salvar e cancelar no rodapé. Tema e assistente guiado ficam em Geral. A chave do Hevy permanece mascarada durante a edição. Consulte o [comparativo de Configurações](../design-lab/fase-5-configuracoes/index.html).

Os widgets complementares mantêm calendário e insights lado a lado no desktop, além de resumo semanal, longevidade e check-in. Em telas menores, os widgets voltam a uma coluna. Verificar `375×667` e `1280×800`, nos temas claro e escuro. Não inserir valores ausentes, novas métricas ou escalas clínicas para reproduzir o conceito.

No refinamento **Forma Viva 2.0**, a linguagem gráfica Bio Intelligence se estende por toda a rolagem do Hub 3.0 sem cartões aninhados nem tabelas administrativas: (1) o cartão de **Sono** exibe barra proporcional de fases registradas (Profundo, REM, Leve e Acordado separado) e legenda legível; (2) **Atenção** reflete apenas fatores negativos do motor de prontidão, sem classificar VFC acima da faixa pessoal neutra como alerta; (3) **VFC noturna** (mediana no sono) e **FC no sono** (média na janela) identificam seus métodos em contraste com as medições diárias dos pilares; (4) **Composição** preserva lacunas reais em pontos isolados e compartilha o último peso datado com o pilar **Composição corporal**; (5) **Pilares da saúde** adotam quatro superfícies tonais em grade 2×2 com barras de cobertura e gauge segmentado de referência clínica para HbA1c; (6) **Longevidade** ocupa largura total com três anéis duplos gráficos (Cronológica, PhenoAge, KDM) e rodapé de VO₂ máximo; (7) **Resumo semanal** combina colunas diárias de prontidão, comparativo semanal, barras de sono e cápsulas de **Adesão semanal** (`Seg`–`Dom`); e (8) **Check-in** é integrado como faixa compacta na rotina diária.

---

## 2. Cores e Tokens Semânticos

Usar sempre os tokens CSS/Tailwind definidos em `index.css` e `tailwind.config.js` — evitar cores hex soltas no JSX.

| Grupo | Classes Tailwind | Variáveis CSS (`light` / `dark`) | Uso |
| :--- | :--- | :--- | :--- |
| **Superfícies** | `bg-surface-canvas`, `bg-surface-panel`, `bg-surface-card`, `bg-surface-elevated`, `bg-surface-overlay` | Fundo `#F4F8F7` / `#0B171C`, painel e cartão `#FFFFFF` / `#11242A` | A elevação de elementos flutuantes usa sombra. `glass-panel` e `glass-card` são aliases opacos |
| **Bordas** | `border-border-default`, `border-border-strong`, `border-border-focus`, `border-border-danger` | Divisor `#CEDFDC` / `#2B454A`, contorno forte `#67807D` / `#729692` | Divisores agrupam conteúdo. Usar o contorno forte nos campos e o token de foco na navegação por teclado |
| **Texto** | `text-content-primary`, `text-content-secondary`, `text-content-tertiary`, `text-content-disabled`, `text-content-inverse` | Principal `#112E32` / `#EEF8F6`, secundário `#435E62` / `#B0C9C7` | Contraste mínimo de 4,5 para texto normal e 3 para texto grande |
| **Semântica de dados** | `data-observed`, `data-derived`, `data-model`, `data-inference`, `data-reference` | `#007564` / `#68DEC9`, `#156283` / `#89CFF4`, `#5A45AC` / `#C2B5FF`, `#923C70` / `#FFB8DE`, `#435E62` / `#B0C9C7` | Observação, cálculo, modelo, inferência e referência, sempre com identificação textual |
| **Estados** | `state-favorable`, `state-attention`, `state-alert`, `state-missing` | `#146343` / `#80E3B2`, `#874407` / `#FFD08A`, `#A01C36` / `#FF9BAA`, `#435E62` / `#B0C9C7` | Favorável, atenção, alerta e indisponível. `state-caution` preserva a faixa intermediária inferior na prontidão |
| **Marca e ação** | `text-brand`, `bg-action-primary`, `hover:bg-action-hover`, `active:bg-action-pressed` | `#006B5B` / `#5ADBC3` | Canais independentes. Usar `text-content-inverse` sobre a ação primária |

---

## 3. Tipografia

Fontes empacotadas localmente via Fontsource em `tailwind.config.js`:

- **Sans principal:** `"Plus Jakarta Sans Variable", ui-sans-serif, system-ui, sans-serif`
- **Monospace (números e tabelas):** `"JetBrains Mono Variable", ui-monospace, SFMono-Regular, monospace` com `tabular-nums` (`.tabular-nums`, `.font-mono` em `index.css`) para alinhamento estável de cifras clínicas.
- **Escala permitida:**
  - `text-xs` (`12px`, piso mínimo funcional): referências laboratoriais, unidades, metadados e datas.
  - `text-sm` (`14px`): labels de formulário, corpo secundário, itens de tabela e botões `md`.
  - `text-base` (`16px`): leitura principal e inputs.
  - `text-lg` (`18px`) a `text-2xl` (`24px`): títulos de cards, modais e seções.
  - `text-metric` (`2rem` / `32px`, peso `800`, `-0.02em`): valores principais de métricas.

> [!CAUTION]
> Microtipografias abaixo de `12px` (`text-[9px]`, `text-[10px]`, `text-[10.5px]`, `text-[11px]`) geram **`FAIL`** automático na auditoria estática.

---

## 4. Forma, Elevação e Camadas (`z-index`)

- **Escala canônica de Border Radius (`tailwind.config.js`):**
  - `rounded-surface-xs` / `rounded-radius-sm` = `0.5rem` (`8px`): badges, tags, chips.
  - `rounded-surface-sm` / `rounded-radius-md` = `0.75rem` (`12px`): botões, inputs, selects, tooltips.
  - `rounded-surface-md` / `rounded-radius-lg` = `1rem` (`16px`): cards, widgets, painéis.
  - `rounded-surface-lg` / `rounded-radius-xl` / `rounded-dialog` = `1rem` (`16px`): modais e drawers.
  - `rounded-pill` / `rounded-radius-full` = `9999px`: pílulas, avatares, toggles.
  - **Proibidos:** `rounded-3xl` e valores arbitrários `rounded-[...]` (`FAIL`). Evitar classes Tailwind padrão (`rounded-md`, `rounded-lg`, `rounded-xl`, `rounded-2xl`) em favor dos tokens `rounded-radius-*` / `rounded-surface-*`.
- `shadow-subtle` e `shadow-card` são compatibilidade sem sombra. Painéis comuns usam borda, agrupamentos usam espaço e divisores. Reservar `shadow-dialog` e elevação para conteúdo flutuante. Sombras arbitrárias continuam proibidas.
- **Camadas `z-index`:** `base (0)` < `sticky (20)` < `dropdown (30)` < `drawer (40)` < `modal (50)` < `confirm (60)` < `toast (70)`.

---

## 5. Primitives Reutilizáveis (`frontend/src/components/ui/`)

Antes de criar controles nativos (`<button>`, `<input>`, `<select>`, `<textarea>`) ou cartões manuais, reutilize os primitives exportados em [index.ts](file:///e:/hermes/longevidade/frontend/src/components/ui/index.ts):

- **Ações:** `Button` (`primary`, `secondary`, `outline`, `ghost`, `destructive`; tamanhos `sm`/`md`/`lg`), `IconButton` (exige `aria-label` e alvo mínimo `44×44px` em mobile), `TimeRangeControl`.
- **Formulários:** `FormField`, `Input`, `Checkbox`, `Select`, `Textarea`, `CompoundCombobox`.
- **Contêineres e Feedback:** `Card` (`CardHeader`, `CardTitle`, `CardDescription`, `CardContent`, `CardFooter`), `Modal`, `Drawer`, `ConfirmDialog`, `Toast` (`useToast`).
- **Estados e Dados:** `EmptyState` (o que falta + próxima ação), `LoadingIndicator` (`role="status"` + respeito a `prefers-reduced-motion`), `ErrorState` (erro explícito + ação de recuperação), `StatusBadge`, `SyncStatusBadge` (10 estados: `unavailable`, `never`, `syncing`, `success`, `partial`, `interrupted`, `error`, `expired`, `disconnected`, `stale`), `SourceTag`, `TermHelp`, `ResponsiveDataTable`.

---

## 6. Estados Obrigatórios, Acessibilidade e Responsividade

- **4 estados de tela:** toda view assíncrona deve tratar **carregamento**, **vazio** (com ação clara), **erro** (com tentativa/recuperação, sem fallback falso) e **com dados**.
- **Taxonomia de ausência (`dataSemantics.ts`):** distinguir `no_data`, `unmonitored`, `uncomputable`, `unsynced`, `stale` (≥ 7 dias) e `error`.
- **Acessibilidade (WCAG 2.1 AA):**
  - Foco visível em `:focus-visible` (`--focus-ring` / `focus-visible:ring-2`); proibido `focus:outline-none` isolado (`FAIL`).
  - Modais/drawers com focus trap, fechamento por `Escape` e retorno de foco.
  - Em mobile, reservar pelo menos 44 × 44 px no layout de Button, IconButton, TermHelp e seletores compactos. Evitar áreas transparentes que interceptem alvos vizinhos. Quando faltar largura, quebrar o grupo de ações.
  - TermHelp abre em foco ou hover. A primeira ativação fixa a explicação, a segunda fecha. Escape fecha e retorna ao acionador. Manter o texto dentro da janela.
  - Modal e Drawer exibem o título e a descrição completos. Ações podem mudar de linha. Elementos em grupos ocultos ficam fora do ciclo de foco. Com texto ampliado, manter a rolagem acessível.
  - Em Hoje, reservar a primeira tela para condição, confiança do modelo, primeiro fator e sinais. DailySignals agrupa sono, VFC e frequência cardíaca com os dados do modelo ativo. Não converter uma leitura não verificável em nota ou zero. No Hub, usar duas colunas a partir de lg, mantendo a leitura sequencial no celular.
  - MetricCard recebe a magnitude e a unidade em propriedades separadas. Usar vírgula decimal, data e origem. Identificar referências fixas do painel sem atribuí-las ao usuário. A cobertura média diária e a contagem de métricas disponíveis são medidas distintas. A confiança do modelo pertence à prontidão.
  - DateNavigator separa o dia da janela de comparação. Só apresentar período quando houver série, cobertura ou comparação vinculada. Identificar o registro mais recente pela própria data.
  - SyncStatusBadge preserva falha ou resultado parcial mesmo com horário de sucesso anterior. Distinguir histórico global, tentativa por fonte, permissão de leitura e data da medição.
  - `@media (prefers-reduced-motion: reduce)` obrigatório em `index.css`; proibido `animate-ping` / `animate-bounce` decorativos (`FAIL`).
- **Viewports de referência:** `375×667` (iPhone SE — tabelas viram *Row Cards*, zero scroll horizontal), `390×844` (iPhone 14), `768×1024` (iPad — transição `md:table`), `1280×800` (Desktop).
- **Validação de temas:** todo componente novo ou editado **deve** ser verificado em `dark` e `light`.

---

## 7. Texto da Interface (`pt-BR`)

- Português do Brasil direto, clínico e sem jargões exagerados.
- Vocabulário canônico:
  - Usar **Exames Laboratoriais** (não alternar entre "labs/laudos/testes").
  - Usar **Meta Pessoal** apenas para objetivos do usuário; nunca chamar faixa de referência de "Alvo" — usar **Referência Clínica** ou **Referência Ótima (Longevidade)**.
  - Rótulos temporais padronizados: `Hoje`, `Ontem`, `Últimos 7 dias`, `Últimos 30 dias`, `Últimos 90 dias`, `Período personalizado`.
- Aviso clínico obrigatório em relatórios, IA e rodapé informando que a plataforma não substitui diagnóstico ou prescrição médica.

---

## 8. Governança e Auditoria Automatizada

Executar em `frontend/`:

```powershell
npm run audit:design-system
```

- **16 regras em 7 categorias:** Tipografia, Raio (`radius.*`), Gradientes (`gradients.bg`), Efeitos (`effects.glow`, `effects.backdrop-blur`, `effects.arbitrary-shadow`), Foco (`focus.outline-none`), Movimento (`motion.decorative`) e Controles nativos (`native.*` fora de `components/ui/`).
- **Estados:** `PASS` (0 abertos) | `EXCEPTION` (marcado com `ds-exception: DSX-NNN` e registrado em `DESIGN_SYSTEM_EXCEPTIONS.md`) | `WARN` (dívida legada ≤ `audit-baseline.json`) | `FAIL` (regressão acima do baseline ou exceção órfã — bloqueia CI).
- **Teto de dívida técnica** em `frontend/audit-baseline.json`, reduzido em 13/12/2026
  - `radius.non-token` 303, `native.button` 112, `native.input` 6 e demais regras em zero.
  - Registro em [DESIGN_SYSTEM_EXCEPTIONS.md](DESIGN_SYSTEM_EXCEPTIONS.md). Permanecem dez ocorrências justificadas.
  - Nunca aumentar `audit-baseline.json` manualmente; após reduzir ocorrências, executar `npm run audit:design-system:baseline` (*ratchet down*).

## Confiabilidade da apresentação · revisão 01

- A ação primária usa o par `bg-action-primary` e `text-content-inverse`. Na navegação selecionada, combinar destaque cromático com peso e sublinhado no desktop e fundo tonal no celular. Verificar a superfície efetiva também para fórmulas, datas e sinais ausentes.
- O nome acessível começa pelo rótulo visível. Usar **Rotina** nos dois formatos e anunciar a seção ativa por `aria-current="page"`. Em uma nova tentativa, manter o foco em uma região identificada que permaneça montada.
- Aguardar a resposta válida antes de anunciar vazio. Distinguir carga inicial, atualização, erro por fonte e recuperação. Em resumos, contar somente valores disponíveis, conservar zero medido e indicar data, unidade e origem quando conhecidas. Preservar o nome do marcador e permitir quebra de linha.
- Informar a cobertura de cada indicador. Lacunas interrompem linhas e pontos isolados permanecem visíveis. Exibir kg e percentual em planos separados. Manter as referências identificadas. Uma estimativa isolada deve identificar modelo, data e referência disponível, sem sugerir trajetória.
- Distinguir síntese gerada de observação documentada. Sem evidência estruturada, explicitar a ausência de fontes. Mostrar andamento indeterminado quando apenas início e fim são confirmados.

[Relatório e limites da validação](PLANS/UX_REAUDIT/01_CONFIABILIDADE.md) · [Comparador local](PLANS/UX_REAUDIT/evidencias/01/index.html)

## Proposta C · identidade aprovada e aplicada

A assinatura combina o símbolo de pulso em campo sólido com o nome Longevidade Hub. [Brand e PulseMark](../frontend/src/components/ui/Brand.tsx) compartilham o [mesmo SVG do favicon](../frontend/public/longevidade-icon.svg). A marca possui traço de 1,25 px a 16 px e 2,5 px a 32 px. A linha vertical do cartão de prontidão identifica a marca, independentemente da faixa da nota.

- Adotar incrementos de 4, 8, 12, 16, 24, 32 e 48 px. A fonte de leitura permanece Plus Jakarta Sans Variable. Usar algarismos tabulares e reservar JetBrains Mono Variable para medidas alinhadas, eixos e dados técnicos.
- Button e IconButton consomem [as cinco variantes compartilhadas](../frontend/src/components/ui/buttonVariants.ts). Preservar os nomes de tamanho e a semântica de ativação. No controle por ícone, manter nome acessível.
- [A verificação em Chromium](../frontend/e2e/design-system-rendered.spec.ts) cobre cores efetivas nos dois temas, geometria e traço de SVG, foco, favicon e largura. A auditoria de código permanece independente.
- [Protótipo histórico](PLANS/UX_REAUDIT/evidencias/02/index.html) · [Comparação do produto](PLANS/UX_REAUDIT/evidencias/02/aplicacao/index.html) · [Relatório](PLANS/UX_REAUDIT/02_DESIGN_SYSTEM.md). O protótipo contém dados sintéticos. A estrutura de navegação e o painel padrão continuam os da aplicação.

## Controles em telas estreitas · fase 07

Até 767 px, reservar 44 × 44 px para ações e campos. Em checkboxes, ampliar o rótulo clicável que contém o input. Permitir quebra em filtros, datas e paginação. Usar `min-w-0` nos filhos flexíveis e manter rolagem horizontal de tabelas na região local. Campos focados usam ao menos 16 px. Até 639 px, compensar `safe-area-inset-bottom` na navegação fixa e no conteúdo. Usar `TermHelp` para definições e limitar sua largura à área visível. Testar em 320 px com a ajuda aberta e validar retorno do foco com Escape.
