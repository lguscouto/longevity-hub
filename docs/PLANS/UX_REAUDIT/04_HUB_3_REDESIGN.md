# FASE 04 — VISÃO GERAL E REDESIGN DO HUB 3.0

**RESOLVIDO** · Referência `d066431` · [Matriz](MATRIZ_RASTREABILIDADE.md)

C10–13. App, OverviewSection, DailyCheckinCard, MetricCard, DataConfidenceBadge, dashboard/*. Aplicar C como piloto reversível.

**Dependências** — Fases 1–3, mesma fonte e data nas vistas.

**Validação** — Dobra conforme C11, paridade entre modelos e check-in único. Testar carga lenta, permuta de módulos e retorno. Comparação de compreensão com clássico. Revalidar C12 nos cinco modelos. Preservar rascunho único e ações. Em 375×667 mostrar condição, confiança, primeiro motivo e sinais. Em 320, condição e motivo acima da barra.

**Risco** — Alto. Reverter apenas os arquivos do lote afetado a partir do diff revisado, sem tocar em dados, configurações ou alterações alheias.

## Sequência de validação

1. Rastrear montagem e rascunho do check-in. Mapear paridade de sinais, confiança e unidades em Clássico, Dia em foco, Tendências, Modular e Hub 3.0.
2. Revalidar [C12](03_COMPONENTES_NAVEGACAO.md#c12) em cada modelo. Aplicar somente a direção visual aprovada. Separar confiança da fonte e do modelo e identificar origem e data das metas.
3. Comparar densidade de controles, primeira dobra, continuidade e acesso aos detalhes em quatro combinações. Demonstrar reversão sem perda de informação. Manter padrão clássico.

<a id="c10"></a>

## C10 · Montagem do check-in

P1 · Fase 04 · RESOLVIDO · `d066431`

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/checkin-375-light.png) · Em quatro aberturas o espaço inicial ficou vazio. Alternar para 7 dias mostrou o formulário sem nova consulta. Hipótese de montagem tardia do portal. H1/6

**Reprodução e causa** — Na base d066431, as oito aberturas frias simuladas do clássico exibiram zero formulários no destino. A ref só guardava o nó. O efeito de layout de App podia terminar antes de Suspense revelar a seção.

**Arquivos de referência** — `App:226–250,1207,1230,1426` · `DailyCheckinCard` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Fixar o vínculo quando o destino montar. Preservar uma instância e rascunho ao trocar aba.

**Aceite** — Carga fria e quente exibem o mesmo formulário sem interação adicional. Nenhuma duplicação e nenhum salvamento em troca de período.

**Solução aplicada** — O callback de ref de App conecta o contêiner estável no instante em que o destino monta e o destaca ao sair. A instância de DailyCheckinCard e a fila de gravação permanecem as mesmas.

**Testes e evidência posterior** — Oito aberturas do clássico passaram a exibir exatamente um formulário. Em overview-phase04.spec.ts, abertura, recarga, data anterior, troca dos cinco modelos, diálogo, retorno e alteração voluntária exercitam o ciclo completo. Zero mutações sem edição e uma após editar. O Hub mantém o formulário no diálogo Registrar check-in.

**Resultado e pendências** — Resolvido no escopo da fase. Revalidar em 09.

**Esforço e risco** — M·A. Dependência — Suspense e ref do destino.

<a id="c11"></a>

## C11 · Hierarquia da Visão Geral

P1 · Fase 04 · RESOLVIDO · `d066431`

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/overview-375-light.png) · Ações, data, janela e título antecedem recuperação. Indicadores começam fora da dobra. Leitura rápida exige rolagem. H6/8

**Reprodução e causa** — Em 375 × 667, no mesmo cenário, a condição começava em 446 px no clássico e 694 px no Hub. Os títulos redundantes e o empilhamento do seletor, introdução e anel ocupavam a primeira tela.

**Arquivos de referência** — `Header` · `HeaderUtilityActions` · `OverviewSection` · `App:1288` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Agrupar utilidades em Mais e manter acesso direto a data e Registrar. Logo abaixo, estado, confiança, sinais e pendências.

**Aceite** — Em 375×667, estado, confiança, primeiro fator e sinais legíveis sem rolar. Em 320, estado e motivo acima da barra. Todas as ações encontráveis por teclado.

**Solução aplicada** — App, DateNavigator e CustomDashboard compactam a data e a escolha de modelo. A data permanece diretamente editável. DailyGuidanceCard e ReadinessPanel usam DailySignals, com três sinais em paralelo. Em telas largas, a prontidão do Hub ocupa duas colunas, separando o estado e a composição da nota. A personalização e a ordem dos widgets salvos foram mantidas.

**Testes e evidência posterior** — Na largura de 375 px, a condição passou a começar em 243 px no clássico e 325 px no Hub. Em 320 px os motivos começam em 371 e 411 px. Ver a galeria e as medições abaixo.

**Resultado e pendências** — Resolvido no escopo da fase. Revalidar em 09.

**Esforço e risco** — M·A. Dependência — Protótipo C e navegação atual.

<a id="c13"></a>

## C13 · Unidades e confiança

P1 · Fase 04 · RESOLVIDO · `d066431`

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/overview-1280-light.png) · bpm, ms, rpm e % aparecem duas vezes. “Alta confiança (95.5%)” concorre com confiança baixa da prontidão. Metas fixas parecem pessoais. H2/4

**Reprodução e causa** — App enviava alguns valores formatados com uma unidade já presente em MetricCard. As referências constantes apareciam como metas ou faixas ótimas. A cobertura média não equivale à proporção de métricas disponíveis.

**Arquivos de referência** — `App:480–536` · `MetricCard:81` · `DataConfidenceBadge:70–86` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Um único formatador por valor. Nomear cobertura do dia e confiança do modelo. Identificar a espécie e a fonte da referência.

**Aceite** — Casos com e sem unidade geram uma unidade. Leitor identifica denominador, data, fonte e alcance de cada qualificador.

**Solução aplicada** — O formatador elimina somente o sufixo numérico repetido. App separa magnitude, unidade e origem, com vírgula decimal. MetricCard identifica referências fixas do painel. DataConfidenceBadge separa qualidade, cobertura média e quantidade disponível. A confiança da prontidão tem rótulo de modelo. ReadinessPanel mantém observações sem nota no detalhe e indica qualidade não verificável no resumo.

**Testes e evidência posterior** — Vitest cobre unidades com e sem sufixo, percentual, zero, dados ausentes, confiança, cobertura e VFC sem verificação. O teste de fumaça confere resumo e cartão separadamente. Os valores de referência e algoritmos permanecem os mesmos.

**Resultado e pendências** — Resolvido no escopo da fase. Revalidar em 09.

**Esforço e risco** — M·M. Dependência — Unidades das propriedades e referência já aprovada.

## Comparação medida em 13/12/2026

[Abrir a galeria de 44 capturas](evidencias/04/index.html). O cenário isolado usa a mesma data civil, sinais e nota de teste. As imagens anteriores foram capturadas sobre d066431 e as posteriores no código da Fase 04. O servidor Vite local e o Chromium usaram dados sintéticos e APIs interceptadas. As posições abaixo são distâncias em pixels CSS desde o topo da janela. Claro e escuro produziram as mesmas medidas.

| Tela | Painel | Condição antes | Condição depois | Primeiro fator depois | Fim dos três sinais |
|---|---|---:|---:|---:|---:|
| 320 × 667 | Clássico | 584 | 291 | 371 | 499 |
| 320 × 667 | Hub 3.0 | 814 | 379 | 411 | 535 |
| 375 × 667 | Clássico | 446 | 243 | 323 | 435 |
| 375 × 667 | Hub 3.0 | 694 | 325 | 357 | 455 |
| 390 × 667 | Clássico | 446 | 243 | 307 | 419 |
| 390 × 667 | Hub 3.0 | 694 | 325 | 357 | 455 |
| 1280 × 800 | Clássico | 387 | 226 | 294 | 390 |
| 1280 × 800 | Hub 3.0 | 434 | 302 | 342 | 464 |

Em 375 × 667, o estado ganhou 203 px no clássico e 369 px no Hub. A faixa dos sinais termina antes da navegação inferior em ambos. O teste confirmou os mesmos valores de sono, VFC e FC nos dois painéis, a mesma nota no cenário e a orientação no conteúdo. Os controles de data e modelo, acesso aos detalhes e opções de personalização continuam disponíveis. O seletor de modelo substitui um título repetido no Hub. A barra mantém ações diretas com os alvos da Fase 03. A comparação de compreensão é uma inspeção visual e funcional. Não houve estudo com participantes.

## C12 · Escopo revalidado

| Modelo | O que acompanha o dia selecionado | Escopo independente |
|---|---|---|
| Visão atual | Orientação, indicadores e check-in | Estimativas mais recentes com data própria |
| Dia em foco | Orientação, indicadores, treino e check-in | Componentes adicionais conforme personalização |
| Tendências | Fim da janela de comparação | Período de gráficos e cobertura |
| Painel modular | Leitura dos cartões e check-in | Janela das comparações quando aplicável |
| Hub 3.0 | Prontidão, sinais, pilares e semana do dia escolhido | Comparações anteriores, calendário e histórico de cada indicador |

O teste de navegação começa no dia anterior, troca os cinco modelos, verifica o seletor de intervalo dos layouts padrão e retorna ao período escolhido. C12 conta uma vez na Fase 03. A preferência salva é respeitada e a ausência de preferência abre o clássico. Para reverter a escolha, selecionar Visão atual no controle Modelo.

## Integridade

Não houve alteração de APIs, autenticação, integrações, dados operacionais, fórmulas ou critérios de pontuação. As referências fixas já existentes foram identificadas como referências do painel, sem validação clínica nova. O cenário de paridade compara entradas compatíveis. Medidas noturnas e diárias de métodos diferentes continuam distintas. A interface de check-in mantém o salvamento automático já existente após edição. Sem execução de pytest ou Ruff, pois a alteração ficou no frontend e na documentação.

## Validação executada

| Verificação | Saída | Resultado |
|---|---|---|
| Lint e typecheck | 0 e 0 | 133 avisos, zero erros |
| Vitest | 0 | 579 testes em 93 arquivos após repetir um timeout de medição manual |
| Playwright funcional | 0 | 181 passaram, um caso de arrastar exclusivo de desktop ignorado no mobile. Vite isolado. Seletor de smoke atualizado para verificar paridade |
| Regressão visual Windows | 1 | 24 de 24 divergiram. A fase anterior também tinha 24 divergências. Sem atribuir todas à mesma causa ou substituir referências |
| Auditoria visual do design system | 0 | WARN sem aumento de dívida, 303 ocorrências de raio, 112 botões e 6 inputs |
| Galeria | 0 | 44 imagens decodificadas no Chromium |
| Build e verificação de atualização | 0 e 0 | Arquivo principal de 540,65 kB, acima do aviso de 500 kB |
| Teste adicional do build | 0 | Prontidão noturna com texto longo nos dois temas a 320, 375, 390 e 1280 px. Sem rolagem horizontal com detalhes de sono fechados ou abertos pelo teclado e série vazia simulada. Um check-in no clássico após recarga e zero gravações |

As suítes completas antecederam o último ajuste de CSS no cartão noturno de sono, que alargava a página de 320 para 357 px. Após o ajuste foram repetidos os cinco testes de ReadinessPanel, a auditoria do design system, o build e a verificação em navegador. Dados sintéticos. A comparação visual automática continua pendente de revisão.

**Parada obrigatória** — Pedir autorização explícita antes de iniciar a fase 05.
