# Relatório das fases 0 a 9 — evolução visual e UX do Longevidade Hub

**Data de consolidação:** 14/12/2026  
**Trilha documentada:** auditoria visual e UX em `docs/PLANS/UX_REAUDIT`  
**Versão do produto:** 2.5.0

## Escopo e leitura da numeração

Este relatório cobre o ciclo da auditoria visual/UX: diagnóstico inicial (Fase 0) e planos 01 a 09. O repositório contém uma segunda trilha, em `docs/plano-implementacao-fases.md`, com numeração e objetivo distintos, voltada à evolução funcional e operacional. Para evitar misturar os dois históricos, este documento usa a numeração da auditoria UX, que corresponde às mudanças visuais recentes.

Fontes principais: [plano mestre](PLANS/UX_REAUDIT/00_MASTER_PLAN.md), [auditoria original](AUDITORIA_VISUAL_UX_LONGEVIDADE_HUB.md), [matriz de rastreabilidade](PLANS/UX_REAUDIT/MATRIZ_RASTREABILIDADE.md), [changelog UX](PLANS/UX_REAUDIT/CHANGELOG_UX.md) e [relatório da homologação](PLANS/UX_REAUDIT/RELATORIO_FINAL.md).

## Resumo executivo

A auditoria partiu de **32 problemas únicos** distribuídos em 15 dimensões. A avaliação especializada inicial foi **5,6/10**. As fases 01–08 trataram os 32 itens; a fase 09 revalidou-os. O complemento posterior da Fase 05 concluiu o C26, inicialmente parcial, levando a **32/32 itens resolvidos** e nenhum dos oito P0 confirmado em aberto.

A implementação melhorou a identidade visual e o Design System, a hierarquia da Visão Geral, a navegação e os controles móveis, a leitura de gráficos, a comunicação de dados ausentes e de incerteza e a apresentação de relatórios. O painel clássico permaneceu como padrão; o Hub 3.0 continuou opcional e experimental.

A Fase 09 está **validada tecnicamente, mas ainda sem homologação final**. As diferenças Linux foram revisadas e as referências Linux foram atualizadas depois da rodada original; a CI passou. As referências Windows continuam preservadas, sem promoção da nova captura. Pesquisa com usuários, revisão clínica independente e alguns testes de acessibilidade em dispositivos reais continuam pendentes.

## Fases

### Fase 0 — diagnóstico e linha de base

A auditoria do estado inicial registrou **8 itens P0, 14 P1, 9 P2 e 1 P3**. Entre as dimensões avaliadas estavam identidade, hierarquia, consistência, responsividade, acessibilidade, visualização científica, comunicação de incerteza, confiança e qualidade dos relatórios. A nota geral foi **5,6/10**, por julgamento especializado, sem pesquisa com usuários.

O diagnóstico identificou telas em que dado ausente podia parecer zero ou resultado válido, descrições contraditórias, problemas de contraste e de nomes acessíveis, lacunas indevidamente conectadas em gráficos, cabeçalhos truncados e relatórios com apresentação inconsistente. A auditoria e seus anexos preservam as capturas do antes e os cenários de reprodução.

Referência: [auditoria visual e UX](AUDITORIA_VISUAL_UX_LONGEVIDADE_HUB.md).

### Fase 01 — confiabilidade e informação científica

Resolveu C01–C09, C14 e C15 (**11 itens**). Os ajustes cobriram dados metabólicos ausentes, evidências artificiais atribuídas à IA, contradições de prontidão, indicadores de sono sem insumos, identificação de HbA1c, estado e temporalidade do CGM, linguagem de rejuvenescimento, linhas que atravessavam medições ausentes, estados de carregamento/erro/vazio, contraste e nomes acessíveis.

Na validação visual, foram examinadas 13 escolhas de tela, três estados de carregamento e 52 combinações de tela, largura e tema, com dados sintéticos e relógio controlado. As mudanças informativas também tiveram efeito visual: os estados passaram a comunicar ausência, erro e confiança de forma mais honesta, em vez de exibir números ou rótulos que sugerissem uma medição inexistente.

Referência: [Fase 01 e comparador](PLANS/UX_REAUDIT/01_CONFIABILIDADE.md) · [evidências](PLANS/UX_REAUDIT/evidencias/01/index.html).

### Fase 02 — identidade visual e Design System

Resolveu C31 e C32 (**2 itens**) após aprovação separada da direção visual C. A identidade foi aplicada globalmente: paleta consolidada em CSS e Tailwind, assinatura e favicon com o ícone de pulso compartilhado, variantes de Button/IconButton alinhadas, superfícies e campos mais consistentes, foco e seleção mais visíveis e textos de ausência mais legíveis. A tipografia variável existente foi mantida; a ênfase visual passou a favorecer registros e prontidão.

O painel clássico continuou padrão e os cinco modelos e a navegação inferior foram preservados. Como a alteração da marca e das superfícies foi global, as 24 capturas de cada plataforma divergiram das referências históricas. Elas foram mantidas enquanto aguardavam revisão e atualização deliberadas.

O scanner reduziu raios fora de tokens de 314 para 303 e botões nativos de 114 para 112; seis inputs nativos continuaram sinalizados. A soma reportada caiu de 434 para 421 ocorrências, sem elevar o teto técnico. A auditoria permaneceu em WARN.

Referência: [Fase 02](PLANS/UX_REAUDIT/02_DESIGN_SYSTEM.md) · [proposta e aplicação visual](PLANS/UX_REAUDIT/evidencias/02/aplicacao/index.html).

### Fase 03 — componentes e navegação

Resolveu C12, C16, C18, C21, C23, C29 e C30 (**7 itens**). O seletor temporal passou a indicar claramente se altera o dia ou o intervalo; data e filtros permanecem ao navegar. Ajuda, toque e foco foram reorganizados para evitar sobreposição e permitir abertura persistente por toque. Títulos e descrições podem quebrar linha; ações se reorganizam em telas estreitas; tabelas conservam a rolagem local.

Também foram clarificados os estados de sincronização por fonte e o caminho para integrações, metas, protocolos, agenda semanal e configurações. Foram exercitados alvos móveis nas bordas de 320, 375 e 390 px, teclado, Escape, retorno de foco e texto a 200% de zoom.

Referência: [Fase 03 e galeria](PLANS/UX_REAUDIT/03_COMPONENTES_NAVEGACAO.md) · [evidências](PLANS/UX_REAUDIT/evidencias/03/index.html).

### Fase 04 — Visão Geral e redesign do Hub 3.0

Resolveu C10, C11 e C13 (**3 itens**) e revalidou C12. Foi corrigida a montagem tardia do check-in. A primeira dobra passou a priorizar condição, confiança, sinais e fatores que explicam a leitura, com controles de data e modelo mais compactos. O painel distingue melhor cobertura, confiança, unidades, origem e data dos indicadores; os sinais são apresentados em paralelo.

Na medição registrada a 375 px, a condição começava em 243 px no clássico (antes, 446 px) e em 325 px no Hub (antes, 694 px). A personalização e a ordem dos widgets foram mantidas. O Hub 3.0 continuou opcional; a reversão para “Visão atual” permaneceu disponível. A fase produziu 44 capturas para comparação.

Referência: [Fase 04](PLANS/UX_REAUDIT/04_HUB_3_REDESIGN.md) · [comparações](PLANS/UX_REAUDIT/evidencias/04/index.html).

### Fase 05 — módulos científicos e fisiológicos

Resolveu C20 e C25–C28 (**5 itens**) e revisitou problemas críticos. Em Biomarcadores, busca, categorias, resultados e contadores foram alinhados; categorias não previstas deixaram de ser escondidas e as fórmulas explicitam origem e insumos ausentes. Treinos passaram a exibir séries compatíveis com o plano ativo. Os experimentos N-of-1 são apresentados como exploratórios, sem atribuição causal automática. O Copiloto passou a revisar contexto por resposta aprovada.

**Complemento C26 — Rotina:** intervenções podem ser pausadas até uma data ou retomadas manualmente. A pausa e a retomada ficam na trilha de auditoria, o histórico de tomadas é preservado e o item pausado sai da contagem de ativos na data consultada. A validação cobriu histórico, retomada antecipada, duplicidade, proteção das tomadas e claro/escuro em 375 e 1280 px. Esse complemento foi publicado no commit `1d9639a`.

Referência: [Fase 05 e evidências](PLANS/UX_REAUDIT/05_MODULOS_CIENTIFICOS.md) · [galeria](PLANS/UX_REAUDIT/evidencias/05/index.html).

### Fase 06 — visualização científica de dados

Resolveu C19 e C24 (**2 itens**) e revalidou C08. Os gráficos passaram a representar melhor o espaçamento entre datas e lacunas, a distinguir zero de dado ausente e a manter unidades e escalas separadas quando são grandezas diferentes. Foram considerados estados vazios, um ponto, extremos e intervalos irregulares, além de leitura por mouse, teclado, toque e tabela. Não se desenha curva de CGM com dados agregados que não sustentam essa forma.

A galeria incluiu 24 capturas de Passos e quatro de composição corporal, com dados sintéticos.

Referência: [Fase 06 e galeria](PLANS/UX_REAUDIT/06_DATA_VISUALIZATION.md) · [comparações](PLANS/UX_REAUDIT/evidencias/06/index.html).

### Fase 07 — mobile e acessibilidade

Resolveu C17 (**1 item**) e revalidou C14–C16 e C18. Foram ajustados navegação, quebra de ações, ajuda de biomarcadores, cabeçalhos, foco de diálogos e excesso de rolagem horizontal. O movimento reduzido e o retorno de foco foram exercitados.

A matriz documentada cobriu **420 combinações** (21 vistas × 10 larguras × dois temas) sem excesso horizontal do documento. Na faixa móvel avaliada de 320–390 px, a contagem de alvos abaixo de 44×44 px caiu de 716 para zero. A galeria registra as comparações antes/depois.

Referência: [Fase 07](PLANS/UX_REAUDIT/07_MOBILE_ACESSIBILIDADE.md) · [galeria mobile](PLANS/UX_REAUDIT/evidencias/07/index.html).

### Fase 08 — relatórios clínicos e acabamento

Resolveu C22 (**1 item**). O relatório para consulta foi ajustado para Markdown e PDF, com provas em A4 e Carta, escala de cinza, tabelas curtas e longas, repetição de cabeçalhos, paginação, acentuação, valores ausentes e limites unilaterais. A paridade textual com os dados de origem foi conferida com cenários sintéticos; não foram alterados dados reais.

Referência: [Fase 08](PLANS/UX_REAUDIT/08_RELATORIOS_POLIMENTO.md) · [prova A4](PLANS/UX_REAUDIT/evidencias/08/a4.png) · [prova Carta](PLANS/UX_REAUDIT/evidencias/08/carta.png).

### Fase 09 — validação e homologação

Reavaliou C01–C32 e as mesmas 15 dimensões. O relatório original foi produzido antes do complemento C26: por isso dizia 31/32; após a implementação da pausa, o total corrente passou a **32/32**. A nota especializada passou de **5,6 para 7,4/10**.

Na rodada técnica registrada, passaram 705 testes Python, 584 Vitest, 199 testes E2E funcionais (um caso de arraste exclusivo de desktop foi ignorado no perfil móvel), três jornadas integradas, 16 testes de matriz de viewports Linux e 420 combinações responsivas Windows. Após C26, a validação local foi registrada com 707 testes Python e quatro jornadas integradas. O build passou em Windows e Linux. A auditoria do Design System permaneceu em WARN, sem regressão acima do baseline.

A regressão visual original encontrou 24 diferenças por plataforma em relação às referências históricas. Depois de revisar os candidatos Linux, as 24 referências Linux foram atualizadas no commit `88884ba`; o teste visual nesse ambiente passou 24/24 e a [CI run 492809](https://github.com/lguscouto/longevity-hub/actions/runs/49280903791) terminou com sucesso nos jobs de backend, frontend e Windows. As referências Windows ficaram preservadas e não foram promovidas.

Referência: [Fase 09](PLANS/UX_REAUDIT/09_HOMOLOGACAO_FINAL.md) · [relatório final](PLANS/UX_REAUDIT/RELATORIO_FINAL.md) · [galeria por plataforma](PLANS/UX_REAUDIT/evidencias/09/index.html) · [revisão C01–C32](PLANS/UX_REAUDIT/evidencias/09/revisao-c01-c32.md).

## Evolução nas 15 dimensões

As notas abaixo são avaliações especializadas com pesos iguais. Não equivalem a pesquisa com usuários nem comprovam compreensão em uso real.

| Dimensão | Antes | Depois | Variação |
|---|---:|---:|---:|
| Identidade visual | 6,5 | 7,5 | +1,0 |
| Qualidade estética | 6,5 | 7,5 | +1,0 |
| Hierarquia visual | 5,0 | 7,5 | +2,5 |
| Consistência | 6,0 | 7,5 | +1,5 |
| Usabilidade | 6,0 | 7,0 | +1,0 |
| Arquitetura da informação | 6,0 | 7,0 | +1,0 |
| Responsividade | 7,0 | 8,0 | +1,0 |
| Acessibilidade | 5,0 | 7,0 | +2,0 |
| Visualização científica de dados | 5,0 | 7,5 | +2,5 |
| Comunicação de incerteza | 4,0 | 7,0 | +3,0 |
| Maturidade do Design System | 7,5 | 8,0 | +0,5 |
| Acabamento profissional | 5,5 | 7,0 | +1,5 |
| Experiência mobile | 5,5 | 7,5 | +2,0 |
| Transparência e confiança | 4,0 | 7,5 | +3,5 |
| Qualidade dos relatórios | 4,5 | 7,5 | +3,0 |

## Estado visual e pendências

- A regressão visual usa limite de **1% de pixels diferentes por captura**. Há 24 referências canônicas por plataforma: seis telas × dois viewports (375×667 e 1280×800) × dois temas.
- As referências Linux atuais são as usadas pela CI. Foram atualizadas depois de revisão visual; as referências Windows continuam históricas e intactas.
- Permanecem avisos do scanner: 303 raios fora de token, 112 botões nativos e 6 inputs nativos. O bundle principal foi registrado em 541,94 kB, acima do aviso de 500 kB; o lint tinha 133 avisos e zero erros.
- A homologação visual final ainda depende de revisão e aceite do baseline Windows. Não houve estudo com usuários para medir tempo, erros ou necessidade de ajuda.
- NVDA não estava disponível; VoiceOver e TalkBack não foram exercitados em dispositivos reais. A verificação de contraste foi amostral e não cobre toda transparência, imagem ou estado.
- Revisão clínica independente permanece pendente. Hub 3.0 deve continuar opcional até essas avaliações e a decisão de promoção.

## Commits e CI

| Commit | Entrega |
|---|---|
| `849ba0f` | Fase 01 — confiabilidade e correções críticas |
| `75cae09` | Fase 02 — identidade visual e Design System |
| `d066431` | Fase 03 — componentes e navegação |
| `f9f155f` | Fase 04 — Visão Geral e Hub 3.0 |
| `0d19658` | Fases 05 e 06 — módulos e visualização de dados |
| `e2b81cc` | Fase 07 — mobile e acessibilidade |
| `a6f358e` | Fases 08 e 09 — relatórios e homologação técnica |
| `1d9639a` | Complemento C26 — pausa/retomada na Rotina |
| `88884ba` | Atualização dos baselines Linux para corrigir a CI visual |

O CI que falhava era o [run 49276611116](https://github.com/lguscouto/longevity-hub/actions/runs/49276611116), na comparação visual Linux. Após o commit `88884ba`, o [run 49280903791](https://github.com/lguscouto/longevity-hub/actions/runs/49280903791) concluiu com sucesso.

## Estado local ao gerar este arquivo

A branch `main` e `origin/main` estavam no commit `88884ba`. Após a CI passar, foi iniciada uma limpeza local de 24 PNGs antigos `v2.2.0` e do manifesto que ficavam soltos na raiz de `docs/screenshots/baselines`, removendo cerca de 1,73 MB. O README foi atualizado; baselines ativos Linux/Windows e o arquivo histórico em `docs/screenshots/legacy/v2.2.0/` foram preservados. Essa limpeza ainda não foi commitada e não faz parte da execução de CI citada.

O diretório de trabalho também continha artefatos não rastreados anteriores, preservados sem alteração. Este relatório é um novo arquivo local e não foi commitado.
