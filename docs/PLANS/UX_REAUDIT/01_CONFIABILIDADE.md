# FASE 01 — CORREÇÕES CRÍTICAS E CONFIABILIDADE CIENTÍFICA

**RESOLVIDO** · Referência 0303590837ac69981c083e1dce5c6f02f8a6119f · [Matriz](MATRIZ_RASTREABILIDADE.md)

Corrigir interpretação de dados e estados, sem alterar cálculos, contratos ou comportamento do armazenamento.

**Dependências** — Contratos existentes, caso sintético por falha e aprovação do plano.

**Validação** — Reproduzir primeiro, depois passar em todos os critérios P0. Testar entrada fria, vazio, atraso, 503, dado futuro e fonte ausente. Vitest e Playwright. Valores científicos de entrada e saída idênticos. Conferir os oito P0 e C09, C14 e C15 em cenários sintéticos. Nenhum P0 em aberto para encerrar. Clássico permanece padrão.

**Risco** — Alto. Reverter apenas os arquivos do lote afetado a partir do diff revisado, sem tocar em dados, configurações ou alterações alheias.

## Relatório de conclusão · 13/12/2026

**Escopo autorizado** — Planejamento das nove fases e execução exclusiva da primeira. Conferência local da versão 2.5.0. HEAD igual ao da auditoria, sem commits posteriores na base. O checkout já continha a auditoria, suas evidências, `=` e `test-results/`. Foram preservados. Não houve commit, push ou implantação.

[Comparador offline](evidencias/01/index.html) · [Inspeção anterior](evidencias/01/antes/inspecao.json) · [Inspeção posterior](evidencias/01/depois/inspecao.json) · [CGM anterior](evidencias/01/antes/cgm.json) · [CGM posterior](evidencias/01/depois/cgm.json)

Dados sintéticos, respostas locais interceptadas, relógio controlado e Chromium. O comparador abre 13 escolhas, incluindo três estados de C09. C01 e C03 compartilham uma tela. Foram decodificadas as duas imagens em cada uma das 52 combinações de escolha, largura e tema. Há 48 capturas únicas de cada lado. Nas 44 observações gerais posteriores não houve erro de página nem transbordamento horizontal do documento. As quatro capturas complementares isolam Análises e CGM.

| ID | Problema | Estado | Claro 1280 | Escuro 375 |
|---|---|---|---|---|
| [C01](#c01) | Dados metabólicos ausentes | RESOLVIDO | [Antes](evidencias/01/antes/hub3-1280-light.png) · [Depois](evidencias/01/depois/hub3-1280-light.png) | [Antes](evidencias/01/antes/hub3-375-dark.png) · [Depois](evidencias/01/depois/hub3-375-dark.png) |
| [C02](#c02) | Evidências artificiais da IA | RESOLVIDO | [Antes](evidencias/01/antes/ai-1280-light.png) · [Depois](evidencias/01/depois/ai-1280-light.png) | [Antes](evidencias/01/antes/ai-375-dark.png) · [Depois](evidencias/01/depois/ai-375-dark.png) |
| [C03](#c03) | Contradições na prontidão | RESOLVIDO | [Antes](evidencias/01/antes/hub3-1280-light.png) · [Depois](evidencias/01/depois/hub3-1280-light.png) | [Antes](evidencias/01/antes/hub3-375-dark.png) · [Depois](evidencias/01/depois/hub3-375-dark.png) |
| [C04](#c04) | Indicadores de sono sem insumos | RESOLVIDO | [Antes](evidencias/01/antes/sleep-1280-light.png) · [Depois](evidencias/01/depois/sleep-1280-light.png) | [Antes](evidencias/01/antes/sleep-375-dark.png) · [Depois](evidencias/01/depois/sleep-375-dark.png) |
| [C05](#c05) | Identificação incorreta de HbA1c | RESOLVIDO | [Antes](evidencias/01/antes/labs-1280-light.png) · [Depois](evidencias/01/depois/labs-1280-light.png) | [Antes](evidencias/01/antes/labs-375-dark.png) · [Depois](evidencias/01/depois/labs-375-dark.png) |
| [C06](#c06) | Temporalidade e estado do CGM | RESOLVIDO | [Antes](evidencias/01/antes/cgm-1280-light.png) · [Depois](evidencias/01/depois/cgm-1280-light.png) | [Antes](evidencias/01/antes/cgm-375-dark.png) · [Depois](evidencias/01/depois/cgm-375-dark.png) |
| [C07](#c07) | Linguagem de rejuvenescimento | RESOLVIDO | [Antes](evidencias/01/antes/biomarkers-1280-light.png) · [Depois](evidencias/01/depois/biomarkers-1280-light.png) | [Antes](evidencias/01/antes/biomarkers-375-dark.png) · [Depois](evidencias/01/depois/biomarkers-375-dark.png) |
| [C08](#c08) | Continuidade artificial em gráficos | RESOLVIDO | [Antes](evidencias/01/antes/physical-assessments-1280-light.png) · [Depois](evidencias/01/depois/physical-assessments-1280-light.png) | [Antes](evidencias/01/antes/physical-assessments-375-dark.png) · [Depois](evidencias/01/depois/physical-assessments-375-dark.png) |
| [C09](#c09) | Carregamento, vazio e erro | RESOLVIDO | [Antes](evidencias/01/antes/loading-1280-light.png) · [Depois](evidencias/01/depois/loading-1280-light.png) | [Antes](evidencias/01/antes/loading-375-dark.png) · [Depois](evidencias/01/depois/loading-375-dark.png) |
| [C14](#c14) | Contraste | RESOLVIDO | [Antes](evidencias/01/antes/overview-1280-light.png) · [Depois](evidencias/01/depois/overview-1280-light.png) | [Antes](evidencias/01/antes/overview-375-dark.png) · [Depois](evidencias/01/depois/overview-375-dark.png) |
| [C15](#c15) | Nome acessível | RESOLVIDO | [Antes](evidencias/01/antes/supplements-1280-light.png) · [Depois](evidencias/01/depois/supplements-1280-light.png) | [Antes](evidencias/01/antes/supplements-375-dark.png) · [Depois](evidencias/01/depois/supplements-375-dark.png) |

## Validação técnica

| Verificação | Resultado | Saída | Observação |
|---|---|---|---|
| npm run lint | Sem erro | 0 | 133 avisos |
| npm run typecheck | Aprovado | 0 | TypeScript |
| npm run test:run -- --maxWorkers=2 --no-cache | 564/564 | 0 | 92 arquivos. Há avisos de canvas em jsdom. Inspeção gráfica adicional em Chromium |
| npm run audit:design-system | WARN | 0 | Raio 314/319, button 114/117, input 6/6. Sem elevação do teto |
| npm run build | Concluído | 0 | Aviso de tamanho do pacote principal, 547,48 kB |
| node scripts/build-freshness.mjs --check | Atualizado | 0 | Fingerprint conferido |
| Pytest direcionado | 62 passaram | 0 | Nove arquivos, aviso de compatibilidade de Starlette/httpx |
| Playwright funcional | 175 passaram, 1 pulado | 0 | Dois projetos. Arraste exclusivo de desktop pulado no mobile e exercitado no desktop |
| Playwright visual Windows | **22 passaram, 2 divergiram** | **1** | Exames, desktop 1280 × 800, ambos os temas |
| Verificações adicionais em Chromium | 24 cenários de contraste e 12 de falhas independentes e hover | 0 | 375 × 667 e 1280 × 800 nas capturas, temas claro e escuro |

A execução inicial do lançador Playwright com servidor automático no Windows não encerrou normalmente. As execuções completas usaram o mesmo arquivo de configuração, projetos, testes e critérios com Vite iniciado externamente em 127.0.0.1:13030 e encerrado ao final. Filtros funcionais `--grep-invert "Comparação visual" --workers=2` e visuais `e2e/visual-regression.spec.ts --project=chromium`. A correção permanente do encerramento do lançador permanece em 09.

Os primeiros testes detectaram expectativas antigas de abreviação, de estilos de seleção e de estado de atualização, além de uma simulação incorreta de CGM. As asserções passaram a exigir identidade integral e o estado correto. A simulação de resumo de CGM devolve lista vazia de acordo com o contrato. Nenhum teste desabilitado. Mantida a tolerância visual.

### Divergências que exigem revisão

| Tema | Diferença | Captura | Mapa |
|---|---|---|---|
| Claro | 11.832 pixels | [Obtida](evidencias/01/regressao/v2.5.0_labs_1280x800_light_normal-actual.png) | [Diferença](evidencias/01/regressao/v2.5.0_labs_1280x800_light_normal-diff.png) |
| Escuro | 13.966 pixels | [Obtida](evidencias/01/regressao/v2.5.0_labs_1280x800_dark_normal-actual.png) | [Diferença](evidencias/01/regressao/v2.5.0_labs_1280x800_dark_normal-diff.png) |

A substituição de Intervenções por Rotina e os nomes completos nos destaques mudam pixels. A quebra na tabela reposiciona as ações e o rodapé. Não foi observada perda funcional. A regressão visual permanece com saída 1. Não há promoção automática. O hash SHA-256 do conjunto de 206 arquivos em `docs/screenshots` e `frontend/audit-baseline.json` permaneceu `2728EF98F407A41CE3B2F544DF5BB9332C6589B6B659C8FD7B03140C409A541D` antes e depois, calculado sobre a concatenação em ASCII dos hashes ordenados por caminho.

## Arquivos e rastreabilidade

Os caminhos abaixo identificam o lote local desta fase. As linhas nas fichas apontam a evidência anterior. Para a versão atual, usar os links do inventário.

**Aplicação**

- [src/App.tsx](../../../frontend/src/App.tsx)
- [src/components/AICopilotView.tsx](../../../frontend/src/components/AICopilotView.tsx)
- [src/components/BodyCompositionChart.tsx](../../../frontend/src/components/BodyCompositionChart.tsx)
- [src/components/CGMDashboard.tsx](../../../frontend/src/components/CGMDashboard.tsx)
- [src/components/DailyComplianceWidget.tsx](../../../frontend/src/components/DailyComplianceWidget.tsx)
- [src/components/EnergyCircadianWidget.tsx](../../../frontend/src/components/EnergyCircadianWidget.tsx)
- [src/components/Header.tsx](../../../frontend/src/components/Header.tsx)
- [src/components/LabResultsTable.tsx](../../../frontend/src/components/LabResultsTable.tsx)
- [src/components/PhenoAgeWidget.tsx](../../../frontend/src/components/PhenoAgeWidget.tsx)
- [src/components/PhysicalAssessmentsView.tsx](../../../frontend/src/components/PhysicalAssessmentsView.tsx)
- [src/components/SleepView.tsx](../../../frontend/src/components/SleepView.tsx)
- [src/components/TrainingLoadWidget.tsx](../../../frontend/src/components/TrainingLoadWidget.tsx)
- [src/components/ai/AnalysisPanel.tsx](../../../frontend/src/components/ai/AnalysisPanel.tsx)
- [src/components/ai/EvidenceBlock.tsx](../../../frontend/src/components/ai/EvidenceBlock.tsx)
- [src/components/ai/ReportHistoryList.tsx](../../../frontend/src/components/ai/ReportHistoryList.tsx)
- [src/components/dashboard/HealthPillars.tsx](../../../frontend/src/components/dashboard/HealthPillars.tsx)
- [src/components/dashboard/ReadinessPanel.tsx](../../../frontend/src/components/dashboard/ReadinessPanel.tsx)
- [src/components/labs/CardiovascularRatios.tsx](../../../frontend/src/components/labs/CardiovascularRatios.tsx)
- [src/components/labs/DerivedBiomarkersPanel.tsx](../../../frontend/src/components/labs/DerivedBiomarkersPanel.tsx)
- [src/components/labs/derivedBiomarkerReferences.ts](../../../frontend/src/components/labs/derivedBiomarkerReferences.ts)
- [src/components/physicalAssessments/AssessmentHistory.tsx](../../../frontend/src/components/physicalAssessments/AssessmentHistory.tsx)
- [src/components/sleep/SleepFilters.tsx](../../../frontend/src/components/sleep/SleepFilters.tsx)
- [src/components/sleep/SleepMonthlyTable.tsx](../../../frontend/src/components/sleep/SleepMonthlyTable.tsx)
- [src/components/sleep/SleepStagesChart.tsx](../../../frontend/src/components/sleep/SleepStagesChart.tsx)
- [src/components/sleep/SleepSummaryCards.tsx](../../../frontend/src/components/sleep/SleepSummaryCards.tsx)
- [src/components/sleep/types.ts](../../../frontend/src/components/sleep/types.ts)
- [src/components/ui/Button.tsx](../../../frontend/src/components/ui/Button.tsx)
- [src/components/ui/TermHelp.tsx](../../../frontend/src/components/ui/TermHelp.tsx)
- [src/components/ui/TimeRangeControl.tsx](../../../frontend/src/components/ui/TimeRangeControl.tsx)
- [src/lib/useDashboardRecords.ts](../../../frontend/src/lib/useDashboardRecords.ts)

**Testes**

- [e2e/phase4-ux.spec.ts](../../../frontend/e2e/phase4-ux.spec.ts)
- [e2e/reliability.spec.ts](../../../frontend/e2e/reliability.spec.ts)
- [e2e/smoke.spec.ts](../../../frontend/e2e/smoke.spec.ts)
- [e2e/task-flows.spec.ts](../../../frontend/e2e/task-flows.spec.ts)
- [e2e/viewport-matrix.spec.ts](../../../frontend/e2e/viewport-matrix.spec.ts)
- [e2e/visual-regression.spec.ts](../../../frontend/e2e/visual-regression.spec.ts)
- [src/App.test.tsx](../../../frontend/src/App.test.tsx)
- [src/components/AICopilotView.test.tsx](../../../frontend/src/components/AICopilotView.test.tsx)
- [src/components/BodyCompositionChart.test.tsx](../../../frontend/src/components/BodyCompositionChart.test.tsx)
- [src/components/CGMDashboard.test.tsx](../../../frontend/src/components/CGMDashboard.test.tsx)
- [src/components/Header.test.tsx](../../../frontend/src/components/Header.test.tsx)
- [src/components/ai/EvidenceBlock.test.tsx](../../../frontend/src/components/ai/EvidenceBlock.test.tsx)
- [src/components/labs/derivedBiomarkerReferences.test.ts](../../../frontend/src/components/labs/derivedBiomarkerReferences.test.ts)
- [src/components/reliability.test.tsx](../../../frontend/src/components/reliability.test.tsx)
- [src/components/ui/Button.test.tsx](../../../frontend/src/components/ui/Button.test.tsx)

**Documentos** — [Design System](../../DESIGN_SYSTEM.md), [glossário](../../GLOSSARY.md), [planos](00_MASTER_PLAN.md), matriz, histórico, relatório de homologação reservado e evidências desta fase.

**Regressão científica direcionada** — `tests/test_ai_context_builder_timeline.py`, `test_ai_context_preview.py`, `test_ai_context_privacy.py`, `test_nightly_readiness.py`, `test_health_scoring.py`, `test_phenoage.py`, `test_kdm_router.py`, `test_energy_circadian.py` e `test_cgm_ingestion.py` no mesmo diretório. Execução com `PYTHONPATH=.;src` e `LONGEVIDADE_ENV_FILE=0`, via Python do projeto, `-m pytest -q --tb=short`.

## Integridade e progresso

- Mantidos algoritmos científicos, fórmulas para entradas elegíveis, limites, dados operacionais, fotos, credenciais, armazenamento, backend, contratos e integrações. Mudou a apresentação e a elegibilidade dos insumos ausentes no resumo de sono. Sem nova dependência, sincronização ou envio real a provedores.
- Sem regressão funcional detectada nos cenários exercitados. A comparação visual oficial ainda diverge em dois casos. Não foram realizados Pytest integral, integração com serviços reais, Linux, dispositivos físicos, estudo formativo nem certificação de acessibilidade. Homologação geral continua pendente.
- **11 de 32 resolvidos (34,38%)**. Zero parciais, bloqueados ou não reproduzidos. Os outros 21 aguardam autorização. Zero P0 confirmados em aberto no escopo reproduzido. **1 de 9 fases (11,11%)**. Clássico padrão e Hub 3.0 experimental.
- **Próxima decisão** — [02 · Identidade visual e Design System](02_DESIGN_SYSTEM.md), C31 e C32. Após autorização, revisar tokens e marca, prototipar a proposta C, medir contraste e ícone, comparar biblioteca e quatro layouts. Risco de perda de identidade, contraste ou aumento de dívida. Aprovar a direção visual separadamente antes de qualquer aplicação global.

## Fichas de resolução

<a id="c01"></a>

## C01 · Dados metabólicos ausentes

P0 · Fase 01 · RESOLVIDO · 0303590837ac69981c083e1dce5c6f02f8a6119f

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/teste-hub3.png) · Pilar mostra 0/3 sem consultar exames ou CGM. [Tráfego](../../auditoria-visual/evidencias/requisicoes.json), [Exames](../../auditoria-visual/evidencias/teste-labs.png) e [controle modular](../../auditoria-visual/evidencias/teste-modular.png) têm o mesmo cenário. Uma omissão do cliente parece ausência de medição. H1/5

**Reprodução e causa** — Reproduzido na entrada direta. A seleção de módulos não incluía os dois recursos do pilar e o último exame não tinha corte pela data da tela.

**Arquivos de referência** — `App:603–617,638,1042–48` · `dashboard/HealthPillars:8–12,29,55` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Incluir as dependências do pilar ativo. Expor erro por fonte e respeitar data de corte, pois latestLab ordena sem corte próprio.

**Aceite** — Entrada direta retorna os três resultados do dia. Uma fonte em 503 fica indisponível. Dado posterior não aparece como observado naquele dia.

**Solução aplicada** — App e useDashboardRecords consultam exames e CGM de forma independente. Cada recurso ignora respostas superadas. HealthPillars seleciona o resultado finito mais recente até a data, exibe a origem disponível e exige CGM do próprio dia.

**Testes e evidência posterior** — reliability.test.tsx, reliability.spec.ts e [falhas independentes](evidencias/01/depois/independencia-e-hover.json). Entrada 0/3 → 3/3. O erro 503 de exames conserva 1/3 e o de CGM conserva 2/3. A coleta posterior é ignorada.

**Resultado e pendências** — Aceite atendido. O contador expressa disponibilidade. O código da origem é o fornecido pelo registro. Revalidar em 05 e 09.

**Esforço e risco** — M·A. Dependência — Contrato de data e fontes.

<a id="c02"></a>

## C02 · Evidências artificiais da IA

P0 · Fase 01 · RESOLVIDO · 0303590837ac69981c083e1dce5c6f02f8a6119f

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/anotada-teste-ai.png) · Quantidades fixas, CGM e modelos sugeridos por padrão. Texto gerado pode virar “Dado medido”. Etapas variam com segundos. Falsa rastreabilidade. H1/2/5

**Reprodução e causa** — Reproduzido com relatório sintético sem fontes. A apresentação preenchia metadados ausentes com exemplos e avançava por tempo decorrido.

**Arquivos de referência** — `ai/AnalysisPanel:44–94,175–219,330` · `ai/EvidenceBlock:16–24,66–73,117` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Renderizar só evidência estruturada do relatório autorizado. Na ausência, “Fontes não informadas”. Progresso indeterminado quando faltar evento.

**Aceite** — Sem metadados, zero contagens ou fontes inventadas. Revogar um domínio o remove dos próximos contextos. Nunca classificar prosa do modelo como medição.

**Solução aplicada** — AnalysisPanel e EvidenceBlock removem fontes, volumes e avanços presumidos. Janela solicitada e síntese gerada têm rótulos distintos. A revisão existente exige confirmação da prévia. O histórico não presume a janela.

**Testes e evidência posterior** — AICopilotView, EvidenceBlock e reliability. Os testes Python de contexto, privacidade e prévia conferem a passagem de full para minimal, omissão de texto livre e identificação, além de confirmação do contexto. [Inspeção](evidencias/01/depois/inspecao.json) registra “Fontes não disponibilizadas”.

**Resultado e pendências** — Removida a falsa rastreabilidade. O contrato atual permite contexto reduzido ou ampliado. Não há seleção arbitrária por domínio para exercitar. Validamos as exclusões oferecidas pelo produto. Uma permissão granular exigiria decisão específica de contrato e privacidade. Revalidar em 05 e 09.

**Esforço e risco** — M·A. Dependência — Metadados do relatório e consentimento.

<a id="c03"></a>

## C03 · Contradições na prontidão

P0 · Fase 01 · RESOLVIDO · 0303590837ac69981c083e1dce5c6f02f8a6119f

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/prontidao-375-light.png) · Com 48, faixa baixa e fator desfavorável, a explicação inclui “A nota está em uma faixa favorável do Hub”. Risco de inverter a orientação. H2/4

**Reprodução e causa** — Reproduzido em 48/100 com confiança baixa. A explicação de um fator qualificava a nota global de favorável.

**Arquivos de referência** — `dashboard/ReadinessPanel:389–398,448–451` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Resolver a frase pela faixa e elegibilidade já recebidas. Separar o efeito do fator da faixa geral. Manter a nota intacta.

**Aceite** — Matriz de faixa, confiança, fator positivo, negativo, neutro e calibração sem frases conflitantes. Exercitar limites abaixo, em e acima de 60.

**Solução aplicada** — ReadinessPanel descreve a recuperação pela faixa da nota. Fatores, confiança, sinal elegível e calibração são apresentados separadamente. A classificação original continua vindo do modelo.

**Testes e evidência posterior** — reliability.test.tsx cobre nulo, extremos, 48 e os dois vizinhos de 40, 60, 75 e 90, além dos próprios limites. Testes de prontidão e pontuação no backend. [Caso de 48](evidencias/01/depois/hub3-375-light.png).

**Resultado e pendências** — Sem recomendação favorável conflitante. A explicação é descritiva e não recalcula a nota. Revalidar em 05 e 09.

**Esforço e risco** — P·M. Dependência — Contrato atual em src/longevidade/metrics/nightly_scoring.py:407,464.

<a id="c04"></a>

## C04 · Indicadores de sono sem insumos

P0 · Fase 01 · RESOLVIDO · 0303590837ac69981c083e1dce5c6f02f8a6119f

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/anotada-teste-sleep.png) · Quatorze noites com duração e sem horários suficientes. A última tem 420 min, sem fases. A tela atribui 0%, eficiência de 100% e regularidade de 100% “Consistente”. Ausência parece qualidade máxima. H2/5

**Reprodução e causa** — Reproduzido com duração isolada e horários ausentes. Conversão de nulos em zero e padrão de 100% ocultavam as lacunas.

**Arquivos de referência** — `sleep/types.ts:195–203` · `sleep/SleepMonthlyTable:73–89` · `SleepView:166–192` · `sleep/SleepStagesChart:48–52,377` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Condicionar a apresentação à disponibilidade dos insumos. Exibir duração válida, indicar quais sinais faltam e quantas noites permitem comparação.

**Aceite** — Duração isolada não produz fases, eficiência ou regularidade aparentes. Diferenciar zero observado, uma noite com horário e duas noites utilizáveis.

**Solução aplicada** — Sono trata duração, tempo acordado e fases de forma independente. Regularidade requer ao menos dois inícios com horário. Eficiência usa somente pares válidos. Quadro, resumo, gráfico e exportação distinguem zero de ausência.

**Testes e evidência posterior** — reliability.test.tsx inclui 420 min, zero acordado, 35 min acordado, data sem horário e dois horários válidos. [Sono](evidencias/01/depois/sleep-375-dark.png) mantém 7h, eficiência de 92% em 13/14 e horários insuficientes em 0/14.

**Resultado e pendências** — Valores válidos preservados. A cobertura descreve somente o conjunto observável. Um campo ausente permanece sem valor. Revalidar em 05 e 09.

**Esforço e risco** — M·A. Dependência — Nulabilidade e elegibilidade de cada indicador.

<a id="c05"></a>

## C05 · Identificação incorreta de HbA1c

P0 · Fase 01 · RESOLVIDO · 0303590837ac69981c083e1dce5c6f02f8a6119f

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/teste-labs.png) · “Hemoglobina glicada” vira “Hemoglobina” ao dividir o nome no primeiro espaço. HbA1c pode ser confundida com outro exame. H2/5

**Reprodução e causa** — Reproduzido no mesmo painel com os dois marcadores. A divisão pelo primeiro espaço descartava o qualificador.

**Arquivos de referência** — `LabResultsTable:155` · `labs/labMarkers.ts` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Usar o nome íntegro ou sigla inequívoca vinculada à chave normalizada. Quebrar linha.

**Aceite** — Hemoglobina e HbA1c simultâneas continuam distintas no destaque, laudo, nome acessível e cartão móvel.

**Solução aplicada** — LabResultsTable usa o nome da chave normalizada e permite quebra do nome completo no destaque. O pilar também identifica HbA1c.

**Testes e evidência posterior** — reliability, task-flows e [Exames](evidencias/01/depois/labs-1280-light.png) distinguem Hemoglobina Glicada (HbA1c) em % e Hemoglobina em g/dL. Asserções também exigem Glicose de Jejum e Apolipoproteína B completas.

**Resultado e pendências** — Identidade preservada. A linha ocupa mais altura no desktop e gerou duas diferenças de imagem documentadas. Revalidar em 05 e 09.

**Esforço e risco** — P·M. Dependência — Vocabulário em src/longevidade/ingestion/lab_normalization.py:220.

<a id="c06"></a>

## C06 · Temporalidade e estado do CGM

P0 · Fase 01 · RESOLVIDO · 0303590837ac69981c083e1dce5c6f02f8a6119f

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/analises-1280-light.png) · Em 28/11 um resumo de 10/11 com nove leituras e média 108 aparece como 24h e “Sensor ativo”. Meta sugerida >95% e cor sem contexto. Confusão temporal e de referência. H1/2/5

**Reprodução e causa** — Reproduzido em 28/11 com o último resumo em 10/11. A primeira posição da lista era usada como sinal de atividade recente.

**Arquivos de referência** — `App:1139,1468` · `CGMDashboard:25,82,138–167` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Exibir data real, unidade, quantidade, cobertura conhecida e origem da faixa. Reservar atividade do sensor para telemetria confirmada. Distinguir último resumo de dia selecionado.

**Aceite** — Sem dados hoje, último resumo datado separadamente. Sem telemetria, nenhum estado ativo. Sem cobertura, nenhuma conclusão de dia completo.

**Solução aplicada** — A data limita a seleção e a listagem. O histórico identifica a data efetiva, a origem CGM, a quantidade de leituras e a falta de cobertura horária. A interface contextualiza as metas do Hub e dispensa suposições sobre o sensor.

**Testes e evidência posterior** — CGMDashboard.test.tsx e reliability verificam seleção, histórico e registro futuro. [Análises](evidencias/01/depois/cgm-1280-dark.png) mantém as nove leituras e a média de 108 mg/dL do dia 10 separadas do dia 28.

**Resultado e pendências** — Sem afirmação de monitoramento atual. Um resumo diário não determina horas de uso. Limites e cálculos preservados. Revalidar em 05 e 09.

**Esforço e risco** — M·A. Dependência — date_ref e ordem em src/longevidade/db/repository.py:1257.

<a id="c07"></a>

## C07 · Linguagem de rejuvenescimento

P0 · Fase 01 · RESOLVIDO · 0303590837ac69981c083e1dce5c6f02f8a6119f

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/idade-light.png) · 41,00 frente a 45 gera “rejuvenescimento biológico estimado acentuado”. Ajuda fala em ritmo real. Uma diferença aritmética vira alegação de mudança biológica. H2/4/5

**Reprodução e causa** — Reproduzido com estimativa de 41 frente a 45. A descrição de uma diferença transversal sugeria ganho longitudinal.

**Arquivos de referência** — `labs/derivedBiomarkerReferences.ts:68,185` · `ui/TermHelp:15` · `PhenoAgeWidget:406` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Alinhar cartão, ajuda e glossário a HEALTH_SCORING § PhenoAge. Mostrar modelo, data, diferença assinada e limite de interpretação.

**Aceite** — Exemplo vira “PhenoAge estimada em 41 anos, 4 abaixo da idade cronológica”. Nenhuma conclusão longitudinal com um ponto. Conferir também KDM e dados insuficientes.

**Solução aplicada** — Revisados cartões, referências textuais, ajuda e glossário. PhenoAge e KDM mantêm identificações e referências próprias, data ou indisponibilidade, comparação em anos e ressalva sobre observação isolada.

**Testes e evidência posterior** — derivedBiomarkerReferences, reliability, testes Python de PhenoAge e KDM. [Exemplo](evidencias/01/depois/biomarkers-1280-light.png) mostra 41, 45, diferença de quatro anos, data de referência e limitação.

**Resultado e pendências** — Mesmos valores e classificação. Comparações no tempo demandam estimativas compatíveis do mesmo modelo. Revalidar em 05 e 09.

**Esforço e risco** — P·M. Dependência — Revisão editorial de docs/GLOSSARY.md e docs/HEALTH_SCORING.md.

<a id="c08"></a>

## C08 · Continuidade artificial em gráficos

P0 · Fase 01 · RESOLVIDO · 0303590837ac69981c083e1dce5c6f02f8a6119f

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/teste-physical-assessments.png) · Sete usos de connectNulls e dois eixos automáticos. Na série de gordura, a linha atravessa uma medição ausente entre visitas. Sugere continuidade e equivalência de escalas. H2/5

**Reprodução e causa** — Reproduzido no SVG com três visitas e gordura ausente na segunda. As linhas atravessavam nulos e kg e % compartilhavam o plano.

**Arquivos de referência** — `BodyCompositionChart:498–671` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Interromper a linha na lacuna e marcar visitas. Distinguir observação de eventual linha de referência. Separar kg e % em painéis alinhados.

**Aceite** — Três visitas com nulo central mostram dois pontos separados naquela série. Data e unidade continuam legíveis. Não mudar série válida.

**Solução aplicada** — BodyCompositionChart separa peso e percentual, mantém as datas, identifica unidades, observações e referências. Interrompe traçados nas lacunas nas sete séries.

**Testes e evidência posterior** — BodyCompositionChart.test.tsx monta AssessmentHistory e PersonalTrainerComposition. [Gráfico](evidencias/01/depois/physical-assessments-1280-light.png) e caminhos SVG nos JSON mostram peso 3/3 contínuo e gordura 2/3 com dois pontos isolados.

**Resultado e pendências** — Sem interpolação através do nulo. Revisão dos intervalos temporais e demais eixos fica na fase 06. Revalidar em 06 e 09.

**Esforço e risco** — M·M. Dependência — Datas de visitas e séries opcionais.

<a id="c09"></a>

## C09 · Carregamento, vazio e erro

P1 · Fase 01 · RESOLVIDO · 0303590837ac69981c083e1dce5c6f02f8a6119f

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/exames-loading.png) · Chamada retida mostra “Nenhum exame cadastrado”, igual ao [vazio confirmado](../../auditoria-visual/evidencias/exames-empty.png). Em [503](../../auditoria-visual/evidencias/exames-error.png) há avisos redundantes. Usuário pode tentar importar de novo. H1/5/9

**Reprodução e causa** — Reproduzido com promessa pendente, 200 vazio e 503. Um array vazio representava estados diferentes e a falha também era exibida localmente.

**Arquivos de referência** — `App:586–617,1246,1548` · `LabResultsTable` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Estado por recurso com carregamento, sucesso vazio, sucesso, erro e atualização. Uma mensagem acionável por falha.

**Aceite** — Com rede lenta não aparece vazio. Com 200 sem itens aparece vazio. Com 503 há um retry com foco preservado.

**Solução aplicada** — O recurso expõe carga, atualização, resultado e erro independentes. O histórico aguarda sucesso antes do vazio. Há uma única ação para repetir e uma região persistente para o foco.

**Testes e evidência posterior** — reliability.spec.ts testa entrada direta e atualização com linhas anteriores, retém a resposta, devolve 503 e repete com Enter. [Carga](evidencias/01/depois/loading-375-light.png), [erro](evidencias/01/depois/error-375-light.png) e [vazio](evidencias/01/depois/empty-375-light.png).

**Resultado e pendências** — O foco permanece na região de resultados após a recuperação. Falhas de fonte continuam visíveis. Revalidar em 09.

**Esforço e risco** — M·M. Dependência — Ciclo de consultas opcionais.

<a id="c14"></a>

## C14 · Contraste

P1 · Fase 01 · RESOLVIDO · 0303590837ac69981c083e1dce5c6f02f8a6119f

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/anotada-foco-light.png) · Texto normal branco sobre verde ou ciano abaixo de 4,5:1. Legendas e ausências também perdem contraste. H4/6

**Reprodução e causa** — Reproduzido nos controles ativos e nos textos auxiliares. Os fundos claros saturados com texto branco e as legendas de baixa intensidade reduziam a leitura.

**Arquivos de referência** — `DateNavigator` · `LabResultsTable` · `SleepView` · `MetricCard` · `index.css` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Par semântico de fundo e texto por estado, incluindo seleção e foco. Ver medições em C.3.

**Aceite** — Texto normal ≥4,5:1, grande ≥3:1 e informação gráfica necessária ≥3:1 nos dois temas, inclusive hover.

**Solução aplicada** — Ajustados pares de cor em Button, navegação, seletores de intervalo, filtros, fórmulas, gráficos e ausências. Reutilizadas as cores do projeto, sem trocar a identidade global.

**Testes e evidência posterior** — Button, Header, BodyCompositionChart e [24 medições de tela](evidencias/01/contraste.json). Hoje 5,36 no claro e 8,15 no escuro. Novo painel 5,36 e 7,61 no hover. Todos em Sono 7,22. Fórmula ApoB ÷ ApoA1 7,25 no claro. Sem registro 7,58 e 11,47.

**Resultado e pendências** — Pares confirmados corrigidos. Amostra de texto visível sobre fundo opaco. Transparências, composição de camadas e tecnologias assistivas exigem avaliação ampliada na fase 07. Revalidar em 07 e 09.

**Esforço e risco** — M·M. Dependência — Tokens e auditoria de contraste.

<a id="c15"></a>

## C15 · Nome acessível

P1 · Fase 01 · RESOLVIDO · 0303590837ac69981c083e1dce5c6f02f8a6119f

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/supplements-375-light.png) · Nome visível Rotina e nome acessível Intervenções. Comando por voz pode não localizar o destino. H2/4

**Reprodução e causa** — Reproduzido no menu móvel com rótulo curto e aria-label divergentes.

**Arquivos de referência** — `Header:69,230` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Começar o nome acessível por Rotina. Manter Intervenções na descrição.

**Aceite** — Nome contém Rotina em desktop e celular. Seleção anunciada e atalhos existentes preservados.

**Solução aplicada** — Header usa Rotina como nome visível e acessível nos dois formatos, conserva o destino e aria-current. O título auxiliar preserva a associação com Intervenções.

**Testes e evidência posterior** — Header.test.tsx, smoke, phase4-ux, viewport-matrix e reliability.spec.ts. [Rotina](evidencias/01/depois/supplements-375-dark.png) com acionamento por Enter no E2E e nome, texto e page no JSON.

**Resultado e pendências** — Navegação preservada. Reconhecimento de voz em aparelho físico não foi ensaiado. Revalidar em 07 e 09.

**Esforço e risco** — P·B. Dependência — [Árvore](../../auditoria-visual/evidencias/acessibilidade.json).

**Parada obrigatória** — Pedir autorização explícita antes de iniciar a fase 02.
