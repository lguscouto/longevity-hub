# FASE 06 — VISUALIZAÇÃO CIENTÍFICA DE DADOS

**AGUARDANDO AUTORIZAÇÃO** · Referência 0303590837ac69981c083e1dce5c6f02f8a6119f · [Matriz](MATRIZ_RASTREABILIDADE.md)

C08, C19, C24. DashboardSeries, ReadinessPanel, BodyCompositionChart, StepsTrendChart, SleepStagesChart, ZeppRecoveryPanel e WorkoutSessionCard.

**Dependências** — Dados disponíveis e comparabilidade confirmada.

**Validação** — Série vazia, um ponto, zero, lacuna, extremo, métodos distintos e datas desiguais. Comparar tabela, toque, teclado e tooltip. Não desenhar curva de CGM com agregados. Revalidar C08. Comparar zero, nulo, lacuna, extremo, ponto único e intervalos irregulares por mouse, teclado, toque e tabela. Manter Recharts e SVG.

**Risco** — Alto. Reverter apenas os arquivos do lote afetado a partir do diff revisado, sem tocar em dados, configurações ou alterações alheias.

## Sequência proposta

1. Revalidar [C08](01_CONFIABILIDADE.md#c08) nos consumidores compartilhados. Examinar visitas com intervalo irregular, separação de grandezas e a conveniência de pequenos múltiplos sincronizados.
2. Inspecionar série original e coordenadas SVG. Comparar datas reais, domínio, extremos e nulos com a tabela. Separar referências e observações sem comprimir intervalos.
3. Medir legibilidade e interação em toque, foco e ponteiro. Validar ponto isolado e ausência total, legendas e unidades. Conservar as medições originais.

<a id="c19"></a>

## C19 · Domínio temporal

P1 · Fase 06 · AGUARDANDO AUTORIZAÇÃO · 0303590837ac69981c083e1dce5c6f02f8a6119f

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/trends-1280-light.png) · Risco pelo código. Remover nulos comprime datas, posicionar a curva por índice pode ocultar intervalos irregulares e a contagem de séries ausente pode virar zero. H2/5

**Reprodução e causa** — Registro da auditoria. Reproduzir no checkout da fase e confirmar causa antes de editar.

**Arquivos de referência** — `dashboard/ReadinessPanel:140–154,262–264` · `steps/StepsTrendChart:73–96` · `workouts/WorkoutSessionCard:303–323,543` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Preservar domínio temporal e lacunas. Descrever a janela efetivamente calculada e exibir séries não informadas como indisponíveis.

**Aceite** — Testar intervalos irregulares, ausência no meio e contagem zero legítima. Nenhuma linha liga ponto desconhecido. Janela corresponde à legenda.

**Solução aplicada** — Nenhuma nesta etapa.

**Testes e evidência posterior** — Aguardam execução da fase.

**Resultado e pendências** — Sem conclusão técnica nesta etapa. Revalidar em 09.

**Esforço e risco** — M·A. Dependência — Contrato temporal e coordenadas válidas.

<a id="c24"></a>

## C24 · Escalas e eixos

P2 · Fase 06 · AGUARDANDO AUTORIZAÇÃO · 0303590837ac69981c083e1dce5c6f02f8a6119f

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/teste-trends.png) · Eixos de 10 e 11 px escapam da inspeção de classes. Passos tem piso visual de 10 mil e curva limitada a 2–98%. Picos e zeros perdem fidelidade. H2/6

**Reprodução e causa** — Registro da auditoria. Reproduzir no checkout da fase e confirmar causa antes de editar.

**Arquivos de referência** — `dashboard/DashboardSeries:118,155–172` · `BodyCompositionChart` · `steps/StepsTrendChart:73–96` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Ticks de 12–14 px e menos datas. Domínio contém zero, meta e extremo reais, com margem de desenho fora da escala.

**Aceite** — Zero na base, pico com valor integral e datas sem colisão em 7, 30 e 90 dias. Testar valores muito baixos e atípicos.

**Solução aplicada** — Nenhuma nesta etapa.

**Testes e evidência posterior** — Aguardam execução da fase.

**Resultado e pendências** — Sem conclusão técnica nesta etapa. Revalidar em 09.

**Esforço e risco** — M·M. Dependência — Biblioteca e SVG.

**Parada obrigatória** — Pedir autorização explícita antes de iniciar a fase 07.
