# Fase 3 · Integração do Forma Viva

**Direção aprovada** · B3-B — Forma Viva. **Ponto de revisão** · A Fase 4 depende de autorização expressa.

[Comparar com o B3-B aprovado](../design-lab/fase-3/index.html) · [Resultados por cenário](../design-lab/fase-3/validacao.json)

## Entrega e diferenças visuais

Em **Hoje**, selecione o modelo **Longevidade Hub 3.0**. No celular, o ícone **Opções do painel** abre o seletor de modelo e a personalização. A prontidão cresceu como primeiro ponto de leitura. O cartão usa o contorno orgânico aprovado e mostra confiança mais o número real de sinais elegíveis. A grade mantém a composição 7/5 no desktop, com sono e atenção à direita e a curva de evolução dividindo espaço com os quatro sinais na segunda área de leitura.

A referência do Design Lab usa identificador de demonstração no cabeçalho. A integração usa navegação, sincronização e ações reais do aplicativo. Quando o modelo clínico fornece confiança, faixa pessoal ou explicações, a integração as apresenta próximas ao indicador. O significado do arco fica restrito à nota experimental. Os contornos e o gradiente internos são decorativos.

No mobile, a ordem é prontidão, sono/atenção, VFC/FC, tendência e os demais sinais. A reserva de rolagem compensa a barra inferior. Energia e ritmo circadiano ficam em uma seção expansível. A metodologia completa permanece em “Detalhes da prontidão e dos sinais”.

## Integração dos dados

| Área | Origem e tratamento |
|---|---|
| Prontidão, cobertura, confiança e fatores | `/api/dashboard/day`. A pontuação vem do serviço, inclusive zero. Ausência e cobertura parcial preservam a distinção de “sem nota”. |
| Tendência | `/api/dashboard/series`. Prontidão usa escala 0–100. Medições observadas usam escala compatível com o domínio da série e conservam lacunas. O seletor alterna leitura de prontidão, sono, VFC, FC e passos. |
| Faixas e atenção | Mediana e percentis P16/P84 vêm do resumo pessoal. Para VFC e FC, a faixa é apresentada com as séries que o backend filtra por origem, método e dispositivo. A atenção usa fatores e estados do motor, com o valor observado e a referência quando disponível. |
| Sono | Usa duração e componentes disponíveis. A faixa segmentada respeita as cores de fases da área Sono. A abertura expõe minutos e origem do episódio ou do registro diário. Fase ausente fica explícita. |
| Composição e atividade | Usa as medições do intervalo já carregado pela tela. Peso, gordura corporal e passos têm unidades próprias. Pontos, barras e meta de passos usam valores disponíveis. |
| Longevidade | Mantém os cartões e o fluxo de cálculo de PhenoAge e KDM. O gráfico apresenta PhenoAge registrada em datas diferentes quando existem ao menos dois cálculos válidos até o dia selecionado. |
| Resumo semanal | Usa a semana retornada pela API. A faixa de dias abre a data no painel e preserva nota, indisponibilidade e marcações de comparabilidade. Exportação Markdown e evidências por dia continuam disponíveis. |

## Inventário de funcionalidades

- **Hoje.** Navegação de datas, troca de modelo, personalização dos widgets e favoritos.
- **Prontidão.** Nota, confiança, cobertura, fatores, perspectiva do dia, comparações, metodologia, origem, histórico por período e disposição subjetiva.
- **Outros widgets.** Pilares, calendário, insights, histórico, resumo semanal e download, idade biológica, energia, ritmo circadiano e check-in.
- **Fluxos globais.** Registro de medição, integração e sincronização, navegação entre módulos e resumo para consulta continuam no cabeçalho e barras existentes.
- **Contratos e escrita.** Operações de registro, exportação e cálculo seguem os componentes e endpoints que já existem. A validação usa respostas sintéticas isoladas. A tela operacional consome os endpoints reais quando esses dados estão presentes no perfil.

## Arquivos desta fase

| Caminho | Alteração |
|---|---|
| `frontend/src/components/dashboard/FormaViva.tsx` | Grade principal, gráficos, atenção, cobertura, sono e visualização de longevidade. |
| `frontend/src/components/dashboard/ReadinessPanel.tsx` | Seleção da apresentação e acesso à análise original. Usa as respostas existentes e inclui nova tentativa no estado de erro. |
| `frontend/src/components/dashboard/CustomDashboard.tsx` | Opções de modelo e personalização em um controle compacto no celular. |
| `frontend/src/components/dashboard/Hub3BioIntelligence.css` | Layout, formas e estados nos dois temas, com tokens Bio Intelligence. |
| `frontend/src/components/dashboard/HubFollowup.tsx` | Resumo visual semanal e seleção de data. |
| `frontend/src/App.tsx` | Conexão com as medições da tela Hoje e integração dos widgets. |
| `frontend/src/components/SleepView.test.tsx` | O teste do seletor usa o estado acessível em vez de depender de uma classe de cor. |
| `frontend/e2e/design-system-rendered.spec.ts`, `phase4-ux.spec.ts`, `overview-phase04.spec.ts` | Expectativas do anel e do detalhe científico, navegação entre modelos e abertura das opções mobile. |
| `docs/DESIGN_SYSTEM.md` | Especificação da apresentação Forma Viva. |
| `design-lab/fase-3/` | Galeria, capturas, roteiro de verificação e manifesto de resultados. |

## Testes e pendências

### Execução

| Verificação | Resultado |
|---|---|
| Build de produção e identificação dos assets | Concluídos localmente com `npm run build` e `node scripts/build-freshness.mjs --check`. |
| Vitest do frontend | 584 testes aprovados em 94 arquivos. |
| Playwright de navegação e conformidade direcionada | 22 verificações com resultado OK em Desktop Chrome e emulação mobile, usando o Brave instalado como executável. |
| Validação do build compilado | 40 combinações aprovadas, com quatro tamanhos, dois temas e cinco cenários. Incluiu estados completos, parciais, vazios, extremos, erro, nova tentativa, zero medido, foco, mudança de janela e calendário anual sem transbordamento da página. |
| Regressão específica do B3-B | O roteiro compara a forma do SVG com a referência aprovada e verifica posições dos módulos nos dois layouts. A galeria preserva os oito pares de capturas e as oito páginas completas da implementação. |
| Regressão visual histórica v2.5.0 | 24 diferenças de pixels registradas na execução local com Brave, inclusive em telas fora de Hoje. Os baselines históricos foram preservados. Esse resultado continua pendente de análise no ambiente de referência. |
| Auditoria do design system e lint | Auditoria em WARN sem aumento de dívida. ESLint sem erros, com advertências já presentes no projeto. |

O teste de integração foi executado sobre o frontend compilado, com APIs interceptadas e payloads sintéticos inspirados nos contratos operacionais. Ele verifica como a interface consome a informação. O ambiente de produção e o banco operacional ficaram fora da execução. A regressão B3-B mede estrutura e aparência por comparação visual. As imagens do laboratório e da aplicação diferem no cabeçalho e nos controles próprios do produto.

### Riscos e revisão

- As referências visuais históricas precisam de uma execução no mesmo ambiente Chromium usado para registrá-las antes de serem promovidas. A aprovação do B3-B não substitui essa checagem.
- O bundle principal continua acima do aviso de 500 kB do Vite. O rebuild concluiu com esse aviso.
- A leitura com pessoas, cobertura de leitores de tela e a experiência com fontes reais específicas permanecem pontos de revisão. O caso de falha de sincronização foi simulado com o contrato existente.
- O build local está disponível para revisão em **Hoje → Longevidade Hub 3.0**. A publicação e a próxima fase dependem de autorização.

### Texto e legibilidade

O cenário de comparação mantém a data e as medições sintéticas das revisões anteriores. A contagem usa a região principal e elimina itens recortados, opções recolhidas e detalhes fechados. Valores e rótulos visíveis entram na contagem.

| Primeira tela | Hub 3.0 anterior, Fase 2 | B3-B aprovado, Fase 2.1 | Forma Viva integrado | Redução estimada ante o Hub anterior |
|---|---:|---:|---:|---:|
| 390 × 844 | 65 | 27 | 26 | 60,0% |
| 1920 × 1080 | 193 | 48 | 91 | 52,8% |

As colunas históricas foram reaproveitadas dos relatórios anteriores. O desktop integrado também mostra controle operacional, cobertura, referência em atenção e início dos módulos seguintes. Nos oito painéis iniciais avaliados, o menor contraste textual medido foi de 4,82:1 no claro e 7,77:1 no escuro, com piso de 12 px. A verificação usa cores computadas nos cartões iniciais. Ela não cobre um laudo completo de acessibilidade do aplicativo.
