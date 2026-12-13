# FASE 07 — MOBILE E ACESSIBILIDADE

**AGUARDANDO AUTORIZAÇÃO** · Referência 0303590837ac69981c083e1dce5c6f02f8a6119f · [Matriz](MATRIZ_RASTREABILIDADE.md)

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

P1 · Fase 07 · AGUARDANDO AUTORIZAÇÃO · 0303590837ac69981c083e1dce5c6f02f8a6119f

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/estreito-system-light.png) · Em 320, excesso horizontal global de 3, 23 e 9 px em ambos os temas. [Passos](../../auditoria-visual/evidencias/estreito-steps-light.png) e [Personal](../../auditoria-visual/evidencias/estreito-personal-light.png). H4/7

**Reprodução e causa** — Registro da auditoria. Reproduzir no checkout da fase e confirmar causa antes de editar.

**Arquivos de referência** — `steps/DailyStepsView` · `profile/ProfileSystemSection` · `PersonalTrainerView` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Permitir quebra de ações e nomes, min-width zero em filhos flex e grid. Conter tabelas dentro de regiões nomeadas.

**Aceite** — scrollWidth do documento ≤ clientWidth a 320. Sem esconder excesso por recorte. Repetir com zoom real.

**Solução aplicada** — Nenhuma nesta etapa.

**Testes e evidência posterior** — Aguardam execução da fase.

**Resultado e pendências** — Sem conclusão técnica nesta etapa. Revalidar em 09.

**Esforço e risco** — M·M. Dependência — Revisão dos filhos e fontes.

**Parada obrigatória** — Pedir autorização explícita antes de iniciar a fase 08.
