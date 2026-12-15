# Forma Viva · Regressão visual e funcional da Fase 4.1

Comparativo disponível na [galeria da Fase 4.1](../design-lab/fase-4-1/index.html). São 44 capturas, com dashboard completo, calendário mensal e insights nas três fases, além do calendário anual e de insights com padrões na Fase 4.1. Cobertura de 1280 × 800 e 375 × 667 px nos temas claro e escuro.

## Medição de altura

Alturas em pixels CSS por caixa do componente, com a visão mensal em dezembro e a janela inicial de sete dias com zero noites elegíveis. Os temas produziram as mesmas alturas. A Fase 4 foi capturada antes da edição. A coluna Fase 3 recompila os dois widgets legados usados como referência do comparativo anterior no restante do dashboard atual, com a mesma amostra e o mesmo navegador. As [capturas históricas da Fase 3](../design-lab/fase-3/index.html) continuam disponíveis.

| Tela | Componente | Fase 3 | Fase 4 | Fase 4.1 | Variação frente à Fase 4 | Variação frente à Fase 3 |
|---|---|---:|---:|---:|---:|---:|
| Desktop | Calendário | 442,0 | 458,7 | 400,6 | −12,7% | −9,4% |
| Desktop | Insights | 326,0 | 389,7 | 311,0 | −20,2% | −4,6% |
| Mobile | Calendário | 496,0 | 572,8 | 408,1 | −28,8% | −17,7% |
| Mobile | Insights | 372,0 | 454,7 | 319,2 | −29,8% | −14,2% |

A altura varia com o mês, as evidências disponíveis e os detalhes expandidos. No cenário medido, o dashboard completo passou de 3.597 para 3.539 px no desktop e de 5.907 para 5.606 px no mobile.

## Validação

- **Visual.** Calendário com valores, estados sem observação e sem nota, seleção visível, faixas semânticas e legenda compacta. Textos dos widgets com pelo menos 14 px e alvos do calendário de pelo menos 44 × 44 px nos dois tamanhos testados. No recorte inicial fora dos widgets alterados, nenhuma diferença excedeu 16 níveis por canal em 255 na comparação dos JPEGs da Fase 4 e 4.1. Esse recorte verifica a continuidade da composição, com variações leves de renderização, e complementa as capturas completas.
- **Navegação.** Setas e Enter nas células, botões acessíveis de período, troca de métrica, seleção de data, navegação mensal e anual sem rolagem horizontal da página. Detalhes de método e evidências exercitados. As capturas afastam os elementos fixos apenas para não encobrir conteúdo durante a geração da imagem.
- **Estados.** Cobertura de 0/7, 3/7 e 7/7, janelas de 7, 14 e 30 dias, déficit de zero, meta indisponível, erro HTTP e ausência de padrões. A amostra com padrões verifica a comparação de déficits entre janelas de cobertura equivalente, a série de FC de repouso e o aviso de causalidade. Os testes de backend exercitam a geração de insights pelas regras existentes em banco isolado.
- **Execução.** Build e verificação de atualização do frontend aprovados. Vitest com 584 testes, suíte direcionada do backend com 13 testes e Playwright registrou os 16 testes aprovados em desktop e mobile. O processo precisou ser encerrado na etapa de desligamento do servidor de desenvolvimento. As quatro verificações de captura no Brave Chromium sobre o build final encerraram normalmente. ESLint do componente sem erros. Auditoria do design system com os avisos já presentes e sem aumento acima do baseline. A suíte visual histórica de outras áreas fica fora desta verificação direcionada.
- **Escopo.** A geração de pontuações, as faixas numéricas, os contratos de API, os algoritmos e o banco de dados foram preservados. O trabalho ficou no ambiente local.

## Arquivos

- [HubFollowup.tsx](../frontend/src/components/dashboard/HubFollowup.tsx) · controles, estados e gráficos.
- [Hub3BioIntelligence.css](../frontend/src/components/dashboard/Hub3BioIntelligence.css) · espaçamento, cores, legenda e gráficos.
- [phase4-ux.spec.ts](../frontend/e2e/phase4-ux.spec.ts) · seletores dos controles acessíveis.
- [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md) · critérios de calendário e gráficos de insights.
- [validar.mjs](../design-lab/fase-4/validar.mjs) · captura comparativa e testes sobre o build.
- [design-lab/fase-4-1](../design-lab/fase-4-1/index.html) · galeria, capturas e três arquivos JSON com medições.
