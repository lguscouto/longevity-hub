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
| **Superfícies** | `bg-surface-canvas`, `bg-surface-panel`, `bg-surface-card`, `bg-surface-elevated`, `bg-surface-overlay` | `--surface-canvas` (`#f8fafc` / `#0B0F17`), `--surface-panel` (`#ffffff` / `#0F172A`), `--surface-card` (`#ffffff` / `#131C2E`), `--surface-elevated` (`#ffffff` / `#1E293B`), `--surface-overlay` | Fundo raiz, barras/painéis, cards, popovers/tooltips e backdrops modais |
| **Bordas** | `border-border-subtle`, `border-border-default`, `border-border-strong`, `border-border-focus`, `border-border-danger` | `--border-subtle`, `--border-default`, `--border-strong`, `--border-focus` (`#10b981` / `#34d399`), `--border-danger` (`#f43f5e` / `#fb7185`) | Divisores, contornos de cards/inputs, foco e erro |
| **Texto** | `text-content-primary`, `text-content-secondary`, `text-content-tertiary`, `text-content-disabled`, `text-content-inverse` | `--text-primary` (`#0f172a` / `#f8fafc`), `--text-secondary` (`#475569` / `#cbd5e1`), `--text-tertiary` (`#64748b` / `#94a3b8`), `--text-disabled`, `--text-inverse` | Hierarquia textual com contraste mínimo **4.5:1** (texto normal) e **3:1** (grande) |
| **Semântica de dados** | `data-observed`, `data-derived`, `data-model`, `data-inference`, `data-reference` | `--data-observed` (`#10b981`/`#34d399`), `--data-derived` (`#06b6d4`/`#22d3ee`), `--data-model` (`#8b5cf6`/`#a78bfa`), `--data-inference` (`#f59e0b`/`#fbbf24`), `--data-reference` (`#64748b`/`#94a3b8`) | Natureza epistemológica das métricas e análises |
| **Estados clínicos** | `emerald` (ótimo/observado), `cyan`/`sky` (clínico/derivado), `indigo`/`violet` (IA/modelos), `amber` (atenção/pendente), `rose` (alerta/erro/destrutivo) | Paleta Tailwind semântica | Badges, status de exames, alertas e ações destrutivas |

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
- **Sombras (`tailwind.config.js`):** `shadow-subtle`, `shadow-card`, `shadow-dialog`, `shadow-elevation-1`, `shadow-elevation-2`, `shadow-elevation-3`. Sombras arbitrárias `shadow-[...]` são proibidas.
- **Camadas `z-index`:** `base (0)` < `sticky (20)` < `dropdown (30)` < `drawer (40)` < `modal (50)` < `confirm (60)` < `toast (70)`.

---

## 5. Primitives Reutilizáveis (`frontend/src/components/ui/`)

Antes de criar controles nativos (`<button>`, `<input>`, `<select>`, `<textarea>`) ou cartões manuais, reutilize os primitives exportados em [index.ts](file:///e:/hermes/longevidade/frontend/src/components/ui/index.ts):

- **Ações:** `Button` (`primary`, `secondary`, `outline`, `ghost`, `danger`; tamanhos `sm`/`md`/`lg`), `IconButton` (exige `aria-label` e alvo mínimo `44×44px` em mobile), `TimeRangeControl`.
- **Formulários:** `FormField`, `Input`, `Checkbox`, `Select`, `Textarea`, `CompoundCombobox`.
- **Contêineres e Feedback:** `Card` (`CardHeader`, `CardTitle`, `CardDescription`, `CardContent`, `CardFooter`), `Modal`, `Drawer`, `ConfirmDialog`, `Toast` (`useToast`).
- **Estados e Dados:** `EmptyState` (o que falta + próxima ação), `LoadingIndicator` (`role="status"` + respeito a `prefers-reduced-motion`), `ErrorState` (erro explícito + ação de recuperação), `StatusBadge`, `SyncStatusBadge` (8 estados: `never`, `syncing`, `success`, `partial`, `error`, `expired`, `disconnected`, `stale`), `SourceTag`, `TermHelp`, `ResponsiveDataTable`.

---

## 6. Estados Obrigatórios, Acessibilidade e Responsividade

- **4 estados de tela:** toda view assíncrona deve tratar **carregamento**, **vazio** (com ação clara), **erro** (com tentativa/recuperação, sem fallback falso) e **com dados**.
- **Taxonomia de ausência (`dataSemantics.ts`):** distinguir `no_data`, `unmonitored`, `uncomputable`, `unsynced`, `stale` (≥ 7 dias) e `error`.
- **Acessibilidade (WCAG 2.1 AA):**
  - Foco visível em `:focus-visible` (`--focus-ring` / `focus-visible:ring-2`); proibido `focus:outline-none` isolado (`FAIL`).
  - Modais/drawers com focus trap, fechamento por `Escape` e retorno de foco.
  - Alvos de toque mínimos de `44×44px` em mobile.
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
- **Baseline atual registrado (`frontend/audit-baseline.json`, gerado em 2026-11-24):**
  - Teto máximo aberto permitido: `radius.non-token: 319`, `native.button: 117`, `native.input: 6` (0 nas demais regras; dívida aberta atual observada já em queda).
  - Exceções formais registradas: `DSX-001` a `DSX-021` em [DESIGN_SYSTEM_EXCEPTIONS.md](file:///e:/hermes/longevidade/docs/DESIGN_SYSTEM_EXCEPTIONS.md).
  - Nunca aumentar `audit-baseline.json` manualmente; após reduzir ocorrências, executar `npm run audit:design-system:baseline` (*ratchet down*).

## Confiabilidade da apresentação · revisão 01

- Em `Button` primário, aplicar texto branco sobre `emerald-700`, com `emerald-800` no hover e `emerald-900` no pressionamento. Na navegação principal selecionada, usar branco sobre `emerald-700` no claro e `slate-950` sobre `emerald-500` no escuro. Confirmar a combinação na superfície real. Manter fórmulas, datas e ausências legíveis, inclusive o traço com `text-content-secondary`.
- O nome acessível começa pelo rótulo visível. Usar **Rotina** nos dois formatos e anunciar a seção ativa por `aria-current="page"`. Em uma nova tentativa, manter o foco em uma região identificada que permaneça montada.
- Aguardar a resposta válida antes de anunciar vazio. Distinguir carga inicial, atualização, erro por fonte e recuperação. Em resumos, contar somente valores disponíveis, conservar zero medido e indicar data, unidade e origem quando conhecidas. Preservar o nome do marcador e permitir quebra de linha.
- Informar a cobertura de cada indicador. Lacunas interrompem linhas e pontos isolados permanecem visíveis. Exibir kg e percentual em planos separados. Manter as referências identificadas. Uma estimativa isolada deve identificar modelo, data e referência disponível, sem sugerir trajetória.
- Distinguir síntese gerada de observação documentada. Sem evidência estruturada, explicitar a ausência de fontes. Mostrar andamento indeterminado quando apenas início e fim são confirmados.

[Relatório e limites da validação](PLANS/UX_REAUDIT/01_CONFIABILIDADE.md) · [Comparador local](PLANS/UX_REAUDIT/evidencias/01/index.html)
