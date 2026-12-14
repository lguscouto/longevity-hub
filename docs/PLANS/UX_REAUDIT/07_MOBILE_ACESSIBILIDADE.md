# FASE 07 — MOBILE E ACESSIBILIDADE

**RESOLVIDO** · Referência 0d19658 · [Matriz](MATRIZ_RASTREABILIDADE.md)

C14–18. Header, TermHelp, IconButton, ResponsiveDataTable, DailyStepsView, ProfileSystemSection, PersonalTrainerView e diálogos.

**Dependências** — Pilotos 3–6, dispositivos e tecnologias assistivas.

**Validação** — Repetir 420 combinações, sem excesso documental, medir 44×44, verificar zoom real, leitores de tela, foco, movimento reduzido e giro. Revalidar C14, C15, C16 e C18. Repetir a matriz de 420 combinações, zoom nativo a 200%, orientação, teclado virtual, movimento reduzido, áreas seguras e tecnologias assistivas disponíveis. Documentar limites da verificação manual.

**Risco** — Médio. Reverter apenas os arquivos do lote afetado a partir do diff revisado, sem tocar em dados, configurações ou alterações alheias.

## Sequência proposta

1. Revalidar C14 e C15 da fase 01, C16 e C18 da fase 03 e inspecionar C17. Localizar a origem da rolagem indevida e isolar a rolagem legítima das tabelas.
2. Repetir 21 vistas × 2 temas × 10 tamanhos. Usar 320×568, 360×800, 375×667, 390×844, 768×1024, 1280×800, 1366×768, 1920×1080, 2560×1440 e 3440×1440.
3. Testar foco, Escape, diálogos empilhados, ampliação de texto e ações por toque. Documentar NVDA, VoiceOver e TalkBack individualmente conforme disponibilidade. Entregar comparativo e pendências manuais sem inferir conformidade integral da automação.

<a id="c17"></a>

## C17 · Rolagem horizontal

P1 · Fase 07 · RESOLVIDO · 0d19658

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/estreito-system-light.png) · Em 320, excesso horizontal global de 3, 23 e 9 px em ambos os temas. [Passos](../../auditoria-visual/evidencias/estreito-steps-light.png) e [Personal](../../auditoria-visual/evidencias/estreito-personal-light.png). H4/7

**Reprodução e causa** — Em 320 px, controles de data e ações do Sistema exigiam 28 px adicionais e a barra do Personal, 9 px. Em Passos, os 3 px históricos não reapareceram. A ampliação dos alvos trouxe 6 px extras na paginação durante o desenvolvimento, corrigidos com quebra de linha.

**Arquivos de referência** — `steps/DailyStepsView` · `profile/ProfileSystemSection` · `PersonalTrainerView` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Permitir quebra de ações e nomes, min-width zero em filhos flex e grid. Conter tabelas dentro de regiões nomeadas.

**Aceite** — scrollWidth do documento ≤ clientWidth a 320. Sem esconder excesso por recorte. Repetir com zoom real.

**Solução aplicada** — Reorganização das datas e ações, largura flexível e quebra na paginação, no cabeçalho e na linha do tempo. Diálogo de medição em uma coluna nas menores larguras, altura dinâmica e margem de navegação para área segura. Ajuda dos biomarcadores via TermHelp limitada à largura visível, corrigindo excesso de 24 px com VO₂ aberto.

**Testes e evidência posterior** — [Galeria](evidencias/07/index.html) · [Antes](evidencias/07/antes.json) · [Depois](evidencias/07/depois.json). Chromium com respostas sintéticas, movimento reduzido e as dez dimensões acima. Cada linha compara scrollWidth e clientWidth do documento (overflow, em px). Os 420 cenários distintos passaram de quatro excessos a zero. Zoom nativo de 200% por chrome.tabs.setZoom em perfil temporário reduziu innerWidth de 764 a 382 e duplicou devicePixelRatio. Nenhum excesso em Passos, Sistema e Personal nos dois temas.

| Revisita | Evidência |
|---|---|
| C14 | Contraste calculado de texto primário, secundário, terciário e ação sobre painel, respectivamente 14,38 / 6,96 / 5,54 / 6,45 no claro e 14,81 / 9,18 / 7,35 / 9,43 no escuro. Amostra de tokens sólidos, sem inferência sobre imagens ou transparências. |
| C15 | Nome da ação de dose com item e estado, identificação da data, foco e busca em Passos. |
| C16 | Em 320–390 px, a soma de ocorrências abaixo de 44 × 44 (small) caiu de 716 a zero. Contagem por cenário de controles HTML com dimensões, incluindo rótulo acionável de checkbox. Não mede gráficos SVG nem todos os estados interativos. |
| C18 | Revisão dos cabeçalhos e ações nas três telas da galeria. Rolagem local das tabelas preservada. |

O arquivo frontend/e2e/mobile-phase07.spec.ts cobre toque, Escape, retorno de foco, giro, altura reduzida e ajuda aberta. Duas rodadas nos dois perfis, 12/12 aprovados. 584 testes unitários e 199 E2E funcionais passaram. O teste de arrastar widget no desktop foi ignorado no perfil móvel. Typecheck, build e verificação de atualização do dist passaram. Há aviso de pacote acima de 500 kB. Lint com 133 avisos e nenhum erro. Auditoria de design WARN (303 raios, 112 botões, 6 inputs). As 24 comparações visuais Windows divergiram das referências históricas, mantidas para revisão.

**Resultado e pendências** — C17 resolvido nos cenários avaliados. NVDA indisponível localmente, VoiceOver e TalkBack sem dispositivo para validação. A redução da janela simula perda de altura, sem teclado virtual real ou recorte real. Revalidar em 09, sem declaração de conformidade integral.

**Esforço e risco** — M·M. Dependência — Revisão dos filhos e fontes.

**Parada obrigatória** — Pedir autorização explícita antes de iniciar a fase 08.
