# Fase 6 — Polimento e homologação da Forma Viva

**15/12/2026 · Fase aprovada e publicada**

[Abrir a galeria de homologação](../design-lab/fase-6/index.html)

## Polimento entregue

- **Prontidão.** Os limites 0 e 100 ficam visíveis na tendência no mobile. O texto de cobertura e confiança ganhou corpo de 14 px. O contorno orgânico, a composição Bento e os domínios de saúde foram conferidos contra a referência B3-B.
- **Sono.** O acionador de fases ganhou um ícone que indica a expansão e um contorno visível ao receber foco. A rotação respeita a preferência do sistema por movimento reduzido.
- **Insights.** Uma resposta sem a lista esperada mostra um aviso no painel. Uma lista válida e vazia continua indicando que nenhum padrão foi identificado.
- **Gráficos.** As tendências em linha constroem apenas a representação em linha. As barras são preparadas quando o gráfico usa barras.

O polimento alterou a apresentação e o tratamento de uma resposta incompleta no frontend. A validação usou dados demonstrativos e respostas simuladas. O checkout recebeu o commit 6fd5f83 durante a rodada, com outras mudanças além do redesenho. A homologação foi repetida no checkout atualizado.

## Validação

| Verificação | Cobertura |
| --- | --- |
| Build de produção | TypeScript, compilação Vite e verificação do fingerprint aprovados |
| Suíte do frontend | 594 testes passaram em 96 arquivos |
| Jornadas selecionadas no Chromium | 27 casos passaram, cobrindo navegação, foco, movimento reduzido, responsividade e recuperação de falhas |
| Dashboard compilado | 40 cenários em 375×667, 390×844, 1280×800 e 1920×1080, nos dois temas |
| Calendário e Insights | Quatro combinações de tela e tema, com visões mensal e anual, cobertura parcial e completa, zero registrado, padrões e falha simulada |
| Revisão visual no Windows | 24 candidatas conferidas em nova execução do comparador, com tolerância de 1% por captura |
| Lint e auditoria do design system | Zero erros de lint e 125 avisos. A auditoria preservou os limites registrados para raios e controles nativos |

Os cenários do dashboard cobrem dados completos, parciais, ausentes, extremos e falha. As interações conferidas incluem escala e faixas de tendência, fases do sono por teclado, troca entre mês e ano, navegação semanal e acesso ao check-in com a barra inferior presente.

Dois testes de navegação da suíte unitária excederam o tempo de espera durante uma execução concorrente. Ambos passaram isoladamente, e a suíte completa passou com dois processos de teste em paralelo.

[Suíte do frontend](../design-lab/fase-6/frontend-testes.log) · [Jornadas no navegador](../design-lab/fase-6/funcional-confirmado.log) · [Reexecução visual](../design-lab/fase-6/visual-confirmado.log)

## Contraste e desempenho local

O menor contraste amostrado no Bento foi de 4,82:1 no claro e 7,77:1 no escuro. Todos os pares de texto e fundo avaliados passaram no limite usado pelo verificador. A medição está restrita aos fundos que o script consegue identificar.

O dashboard completo carregou sete recursos estáticos, somando 879.003 bytes sem compressão no servidor de teste. A medição local variou entre 875 e 1.006 ms nos oito cenários completos. Ela inclui a espera por estabilização de rede do Playwright e usa APIs simuladas.

[Medições do dashboard](../design-lab/fase-6/dashboard/depois/validacao.json) · [Alturas de Calendário e Insights](../design-lab/fase-6/acompanhamento/validacao-homologacao.json)

O Vite mantém o aviso de tamanho do bundle principal, com cerca de 560 kB minificados.

A auditoria do npm encontrou dois avisos em dependências de desenvolvimento, um deles crítico. A auditoria restrita às dependências de produção retornou zero avisos.

## Aprovação das referências e validação para publicação

A Fase 6 foi aprovada. As 24 capturas Windows foram promovidas. As 24 capturas Linux foram geradas na imagem Playwright da CI, revisadas e promovidas. A galeria preserva a comparação com as imagens Windows anteriores.

Na matriz responsiva, o teste passou a medir o cabeçalho global pelo papel acessível de banner. A verificação também aguarda a renderização da tela antes de medir o conteúdo.

No Linux, passaram os 594 testes do frontend, os 16 casos da matriz responsiva e a comparação com as 24 novas referências. O backend Linux passou em 712 testes, com dois casos pulados. No Windows, passaram as quatro jornadas integradas com FastAPI e dados sintéticos.

O frontend compilado está em **frontend/dist**. O serviço local respondeu HTTP 200 para o HTML e para o bundle atual que a página referencia. O commit 10fce2d foi publicado no branch principal após essas verificações. A CI confirmou sucesso nos três jobs, incluindo a regressão visual Linux e as jornadas integradas no Windows. [Execução da CI no GitHub](https://github.com/lguscouto/longevity-hub/actions/runs/49624528830)

## Arquivos da rodada

- **frontend/src/components/dashboard/** — FormaViva.tsx, Hub3BioIntelligence.css e HubFollowup.tsx.
- **frontend/e2e/** — overview-phase04.spec.ts e reliability.spec.ts.
- **design-lab/** — os validadores das Fases 3 e 4 gravam as evidências novas em uma pasta própria da Fase 6.
- **design-lab/fase-6/** — galeria, registros dos cenários e capturas candidatas.
