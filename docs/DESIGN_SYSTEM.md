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
- **Estados e Dados:** `EmptyState` (o que falta + próxima ação), `LoadingIndicator` (`role="status"` + respeito a `prefers-reduced-motion`), `ErrorState` (erro explícito + ação de recuperação), `StatusBadge`, `SyncStatusBadge` (9 estados: `unavailable`, `never`, `syncing`, `success`, `partial`, `error`, `expired`, `disconnected`, `stale`), `SourceTag`, `TermHelp`, `ResponsiveDataTable`.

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
