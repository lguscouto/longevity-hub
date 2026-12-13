# FASE 02 — IDENTIDADE VISUAL E DESIGN SYSTEM

**AGUARDANDO AUTORIZAÇÃO** · Referência 0303590837ac69981c083e1dce5c6f02f8a6119f · [Matriz](MATRIZ_RASTREABILIDADE.md)

C31–32. Pilotar C em index.css, tailwind.config.js, Header, ui/Button, ui/Card e documentação. Preservar o SVG até prova de redução.

**Dependências** — Fase 1 e aprovação visual dos pares.

**Validação** — Contraste medido, 16/32 px, escala e dois temas validados. Scanner sem aumento, lint, tipos e regressão. Antes de aplicar mudanças globais, apresentar protótipos da direção C em 375 e 1280 nos dois temas, biblioteca de componentes, comparações e ícone em 16 e 32 px. Exigir aprovação visual separada. Preservar pulso, fontes, tokens de origem e teto de dívida.

**Risco** — Médio. Reverter apenas os arquivos do lote afetado a partir do diff revisado, sem tocar em dados, configurações ou alterações alheias.

## Sequência proposta · sem aplicação nesta fase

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

P2 · Fase 02 · AGUARDANDO AUTORIZAÇÃO · 0303590837ac69981c083e1dce5c6f02f8a6119f

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/painel-desktop.png) · Múltiplas formas de moldura e botão. Auditoria deixa passar detalhes de gráficos. Custo de manutenção e inconsistência. H4/8

**Reprodução e causa** — Registro da auditoria. Reproduzir no checkout da fase e confirmar causa antes de editar.

**Arquivos de referência** — `ui/Button` · `ui/Card` · `ui/ResponsiveDataTable` · `index.css` · `frontend/tailwind.config.js` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Convergir por consumo e equivalência semântica. Documentar variante destructive e mapear exceções verificadas.

**Aceite** — Nenhuma regra piora. Um módulo piloto reduz dívida e mantém estados, responsividade e foco.

**Solução aplicada** — Nenhuma nesta etapa.

**Testes e evidência posterior** — Aguardam execução da fase.

**Resultado e pendências** — Sem conclusão técnica nesta etapa. Revalidar em 09.

**Esforço e risco** — M·M. Dependência — [Auditoria](../../auditoria-visual/evidencias/design.json) e baselines.

<a id="c32"></a>

## C32 · Identidade da marca

P3 · Fase 02 · AGUARDANDO AUTORIZAÇÃO · 0303590837ac69981c083e1dce5c6f02f8a6119f

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/painel-movel.png) · Traço de pulso é legível em tamanho comum, mas genérico. Muitos selos e caixas diluem a distinção entre marca, ação e estado. H8

**Reprodução e causa** — Registro da auditoria. Reproduzir no checkout da fase e confirmar causa antes de editar.

**Arquivos de referência** — `Header` · `frontend/public/longevidade-icon.svg` · `index.css` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Manter o pulso. Unificar espessuras ópticas, reservar cor para ação e informação, usar divisores em subgrupos.

**Aceite** — Marca identificável em 16 e 32 px nos dois fundos. Nenhum estado depende da cor da marca.

**Solução aplicada** — Nenhuma nesta etapa.

**Testes e evidência posterior** — Aguardam execução da fase.

**Resultado e pendências** — Sem conclusão técnica nesta etapa. Revalidar em 09.

**Esforço e risco** — P·B. Dependência — Prova de redução e paleta aprovada.

**Parada obrigatória** — Pedir autorização explícita antes de iniciar a fase 03.
