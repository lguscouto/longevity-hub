# Revisão dos 32 itens da auditoria

A revisão cruza as fichas de cada fase com os testes que cobrem o comportamento e com as amostras visuais documentadas. “Mantido” conserva a resolução da matriz. As evidências amostrais, em especial contraste, acessibilidade e integrações simuladas, têm os limites descritos na [homologação](../../RELATORIO_FINAL.md).

| ID | Prioridade | Ficha de origem | Evidência e critério revisado | Estado |
|---|---|---|---|---|
| C01 | P0 | [Dados metabólicos ausentes](../../01_CONFIABILIDADE.md#c01) | reliability.spec.ts e reliability.test.tsx · Dados metabólicos carregam por fonte. Uma falha não apaga a outra fonte. | Mantido |
| C02 | P0 | [Evidências artificiais da IA](../../01_CONFIABILIDADE.md#c02) | reliability.spec.ts e AICopilotView.test.tsx · Prévia, consentimento e apresentação de fonte verificáveis com respostas simuladas. | Mantido |
| C03 | P0 | [Contradições na prontidão](../../01_CONFIABILIDADE.md#c03) | reliability.test.tsx e test_health_scoring.py · Casos sem nota, faixas e consistência de 48 pontos cobertos. | Mantido |
| C04 | P0 | [Indicadores de sono sem insumos](../../01_CONFIABILIDADE.md#c04) | reliability.test.tsx · Eficiência só aparece quando há insumos, incluindo zero minutos acordado. | Mantido |
| C05 | P0 | [Identificação incorreta de HbA1c](../../01_CONFIABILIDADE.md#c05) | reliability.spec.ts e task-flows.spec.ts · HbA1c em % e hemoglobina em g/dL permanecem separadas. | Mantido |
| C06 | P0 | [Temporalidade e estado do CGM](../../01_CONFIABILIDADE.md#c06) | CGMDashboard.test.tsx e reliability.spec.ts · Data selecionada, janela histórica e leituras futuras exercitadas. | Mantido |
| C07 | P0 | [Linguagem de rejuvenescimento](../../01_CONFIABILIDADE.md#c07) | reliability.test.tsx e testes de PhenoAge/KDM · Valores e limites dos modelos aparecem sem atribuir rejuvenescimento. | Mantido |
| C08 | P0 | [Continuidade artificial em gráficos](../../01_CONFIABILIDADE.md#c08) | BodyCompositionChart.test.tsx e charts-phase06.spec.ts · Amostras isoladas e ausências interrompem a linha. | Mantido |
| C09 | P1 | [Carregamento, vazio e erro](../../01_CONFIABILIDADE.md#c09) | reliability.spec.ts e smoke.spec.ts · Carga, erro de rede, estado vazio e nova tentativa exercitados. | Mantido |
| C10 | P1 | [Montagem do check-in](../../04_HUB_3_REDESIGN.md#c10) | overview-phase04.spec.ts · Um check-in, ciclo de montagem e persistência somente após edição. | Mantido |
| C11 | P1 | [Hierarquia da Visão Geral](../../04_HUB_3_REDESIGN.md#c11) | overview-phase04.spec.ts e galeria 04 · Sinais do dia reposicionados. A posição antes da dobra foi medida na fase 04. | Mantido |
| C12 | P1 | [Escopo temporal](../../03_COMPONENTES_NAVEGACAO.md#c12) | overview-phase04.spec.ts e smoke.spec.ts · Escopo de dia e período, seleção por modelo e estado preservado. | Mantido |
| C13 | P1 | [Unidades e confiança](../../04_HUB_3_REDESIGN.md#c13) | Vitest e galeria 04 · Unidade, cobertura, confiança e zero têm representação distinta. | Mantido |
| C14 | P1 | [Contraste](../../01_CONFIABILIDADE.md#c14) | design-system-rendered.spec.ts e amostras 01 e 07 · Amostras de contraste verificadas. Gradientes e estados fora da amostra seguem limitados. | Mantido |
| C15 | P1 | [Nome acessível](../../01_CONFIABILIDADE.md#c15) | phase4-ux.spec.ts e mobile-phase07.spec.ts · Texto visível, nome acessível, navegação e ações de dose. | Mantido |
| C16 | P1 | [Toque e ajuda](../../03_COMPONENTES_NAVEGACAO.md#c16) | mobile-phase07.spec.ts e keyboard-navigation.spec.ts · Toque, ajuda aberta, Escape e retorno de foco em 320 px. | Mantido |
| C17 | P1 | [Rolagem horizontal](../../07_MOBILE_ACESSIBILIDADE.md#c17) | mobile-audit.spec.ts e matriz 09 · Medição do documento nos dois temas. Rolagem interna de tabelas permanece disponível. | Mantido |
| C18 | P1 | [Cabeçalhos truncados](../../03_COMPONENTES_NAVEGACAO.md#c18) | focus-stacking.spec.ts, mobile-phase07.spec.ts e galeria 03 · Diálogo, foco, giro, altura reduzida e cabeçalhos. Texto a 200% na evidência 03. | Mantido |
| C19 | P1 | [Domínio temporal](../../06_DATA_VISUALIZATION.md#c19) | charts-phase06.spec.ts e chartTime.test.ts · Posição temporal proporcional, datas ausentes e janelas. | Mantido |
| C20 | P1 | [Biomarcadores e contadores](../../05_MODULOS_CIENTIFICOS.md#c20) | biomarkers-navigation.spec.ts · Totais, IDs únicos e visibilidade nos filtros de status. | Mantido |
| C21 | P1 | [Estados de sincronização](../../03_COMPONENTES_NAVEGACAO.md#c21) | smoke.spec.ts e Vitest de integrações · Falha de sincronização e sucesso parcial cobertos por simulação. | Mantido |
| C22 | P1 | [PDF e Markdown](../../08_RELATORIOS_POLIMENTO.md#c22) | test_briefing_print.py e jornada integrada · A4/Carta, acentuação, 18 exames, 11 dias, tabela repetida e download. | Mantido |
| C23 | P2 | [Metas e protocolos incompletos](../../03_COMPONENTES_NAVEGACAO.md#c23) | Vitest de Perfil e galeria 03 · Perfil incompleto, abertura e cancelamento de edição. | Mantido |
| C24 | P2 | [Escalas e eixos](../../06_DATA_VISUALIZATION.md#c24) | charts-phase06.spec.ts e chartTime.test.ts · Escalas separam unidades. Zero e leitura alternativa preservados. | Mantido |
| C25 | P2 | [Treinos e catálogo](../../05_MODULOS_CIENTIFICOS.md#c25) | science-phase05.spec.ts · Treinos e catálogo com retorno e filtros preservados. | Mantido |
| C26 | P2 | [Rotina e intervenções](../../05_MODULOS_CIENTIFICOS.md#c26) | SupplementsView.test.tsx e task-flows.spec.ts · Rotina do plano ativo coberta. Pausa continua parcial e depende de regra do produto. | Parcial |
| C27 | P2 | [Experimentos N-of-1](../../05_MODULOS_CIENTIFICOS.md#c27) | NOf1Tracker.test.tsx e task-flows.spec.ts · Zero, diferença observada, lacuna e estimativa indisponível. | Mantido |
| C28 | P2 | [Experiência do Copiloto](../../05_MODULOS_CIENTIFICOS.md#c28) | AICopilotView.test.tsx e science-phase05.spec.ts · Confirmação de contexto, cancelamento e rascunho preservado. | Mantido |
| C29 | P2 | [Agenda e revisão semanal](../../03_COMPONENTES_NAVEGACAO.md#c29) | TimelineView.test.tsx e galeria 03 · Janela semanal inclusiva e retorno pelo teclado. | Mantido |
| C30 | P2 | [Configurações e acesso](../../03_COMPONENTES_NAVEGACAO.md#c30) | Vitest de acesso e galeria 03 · Ações sensíveis simuladas e cancelamento sem requisição. | Mantido |
| C31 | P2 | [Consistência do Design System](../../02_DESIGN_SYSTEM.md#c31) | DesignTokens.test.tsx, design-system-rendered.spec.ts e scanner · Tokens e estados verificados. O scanner ainda aponta dívida de adoção. | Mantido |
| C32 | P3 | [Identidade da marca](../../02_DESIGN_SYSTEM.md#c32) | DesignTokens.test.tsx e galeria 02 · Identidade aprovada reaparece nos dois temas. Comparações atuais acompanham a marca nas telas. | Mantido |

O complemento posterior da fase 05 resolveu C26. [Pausa e retomada](../../05_MODULOS_CIENTIFICOS.md#c26).
