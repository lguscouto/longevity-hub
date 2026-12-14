# FASE 06 — VISUALIZAÇÃO CIENTÍFICA DE DADOS

**RESOLVIDO** · Referência `f9f155f` com Fase 05 local · [Matriz](MATRIZ_RASTREABILIDADE.md)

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

P1 · Fase 06 · RESOLVIDO · `f9f155f` com Fase 05 local

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/trends-1280-light.png) · Risco pelo código. Remover nulos comprime datas, posicionar a curva por índice pode ocultar intervalos irregulares e a contagem de séries ausente pode virar zero. H2/5

**Reprodução e causa** — A prontidão filtrava valores antes de definir as coordenadas. Sono e passos usavam a posição do registro. A composição podia mostrar todo o histórico ao faltar dado na janela.

**Arquivos de referência** — `dashboard/ReadinessPanel:140–154,262–264` · `steps/StepsTrendChart:73–96` · `workouts/WorkoutSessionCard:303–323,543` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Preservar domínio temporal e lacunas. Descrever a janela efetivamente calculada e exibir séries não informadas como indisponíveis.

**Aceite** — Testar intervalos irregulares, ausência no meio e contagem zero legítima. Nenhuma linha liga ponto desconhecido. Janela corresponde à legenda.

**Solução aplicada** — chartTime.ts usa dias civis e separa pontos ausentes. Janelas em dias terminam no último registro. Sono mantém a opção explícita de 20 registros. A média móvel de passos usa até sete registros como no backend. Em treinos, amostras inválidas interrompem o traçado e contagem ausente difere de zero.

**Testes e evidência posterior** — chartTime.test.ts e charts-phase06.spec.ts. [Antes e depois](evidencias/06/index.html).

**Resultado e pendências** — Critérios verificados com séries sintéticas. Revalidar em 09.

**Esforço e risco** — M·A. Dependência — Contrato temporal e coordenadas válidas.

<a id="c24"></a>

## C24 · Escalas e eixos

P2 · Fase 06 · RESOLVIDO · `f9f155f` com Fase 05 local

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/teste-trends.png) · Eixos de 10 e 11 px escapam da inspeção de classes. Passos tem piso visual de 10 mil e curva limitada a 2–98%. Picos e zeros perdem fidelidade. H2/6

**Reprodução e causa** — A escala de passos tinha piso de 10 mil, barras com altura mínima de 3% e curva limitada a 2–98%. Eixos de tendências e composição usavam 10 ou 11 px.

**Arquivos de referência** — `dashboard/DashboardSeries:118,155–172` · `BodyCompositionChart` · `steps/StepsTrendChart:73–96` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Ticks de 12–14 px e menos datas. Domínio contém zero, meta e extremo reais, com margem de desenho fora da escala.

**Aceite** — Zero na base, pico com valor integral e datas sem colisão em 7, 30 e 90 dias. Testar valores muito baixos e atípicos.

**Solução aplicada** — Escala de passos inclui zero, meta, pico e média sem cortes artificiais. Marcador na base diferencia zero. Datas extremas e eixos de 12 px. Recharts e SVG mantidos. Tendências e composição oferecem listas de valores.

**Testes e evidência posterior** — chartTime.test.ts e charts-phase06.spec.ts. [Antes e depois](evidencias/06/index.html).

**Resultado e pendências** — Critérios verificados com séries sintéticas. Revalidar em 09.

**Esforço e risco** — M·M. Dependência — Biblioteca e SVG.

## Validação executada

| Verificação | Saída | Resultado |
|---|---|---|
| Vitest | 0 | 584 testes em 94 arquivos |
| Tipos, lint e auditoria | 0 | Sem erros, 133 avisos de lint e dívida visual estável |
| Playwright funcional | 1 | 192 passaram, um ignorado e uma falha intermitente no modal de medição manual, com 438 px em 375 px |
| Repetição isolada do iPhone SE | 0 | Quatro aprovações. Reavaliar C17 na fase 07 |
| Gráficos | 0 | Oito cenários de mouse, teclado, toque, detalhe e tabela. Janelas 7, 30 e 90 dias, zero e pico de 50 mil passos |
| Visual Windows | 1 | 24 divergências em 24 comparações. Referências preservadas |
| Build e atualização | 0 | Arquivo principal de 541,51 kB acima do aviso de 500 kB |

C08 revalidado sem nova contagem. Em composição, o intervalo de um dia ocupou 1/61 da distância total nos dois temas. Peso e gordura mantiveram eixos separados em kg e %. A medição ausente de gordura ficou sem ponto. A [galeria](evidencias/06/index.html) contém 24 capturas comparativas de Passos e quatro de composição, todas decodificadas pelo Chromium. Dados sintéticos, toque emulado e nenhuma intervenção no backend, CGM, dados pessoais ou métodos científicos. Não foram executados testes físicos de dispositivos, Ruff ou pytest.

**Parada obrigatória** — Pedir autorização explícita antes de iniciar a fase 07.
