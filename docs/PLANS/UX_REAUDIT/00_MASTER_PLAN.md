# Plano mestre · Evolução da experiência do Longevidade Hub

13/12/2026 · v2.5.0 · 0303590837ac69981c083e1dce5c6f02f8a6119f · [Auditoria imutável](../../AUDITORIA_VISUAL_UX_LONGEVIDADE_HUB.md) · [Matriz](MATRIZ_RASTREABILIDADE.md) · [Histórico](CHANGELOG_UX.md) · [Relatório](RELATORIO_FINAL.md)

32 itens únicos. Oito P0, 14 P1, nove P2 e um P3. Nota de partida 5,6/10. Fases 01 a 04 concluídas. Fase 05 executada com C26 parcial. Fases 06 a 08 concluídas. Fase 09 executada com homologação pendente. A proposta C foi aprovada em 13/12/2026. A aprovação de uma etapa nunca autoriza a seguinte. Caminhos, prioridades e critérios seguem o mandato atual e prevalecem sobre o agrupamento preliminar da auditoria.

| Plano | Responsabilidade principal | Estado |
|---|---|---|
| [FASE 01 — CORREÇÕES CRÍTICAS E CONFIABILIDADE CIENTÍFICA](01_CONFIABILIDADE.md) | C01, C02, C03, C04, C05, C06, C07, C08, C09, C14, C15 | RESOLVIDO |
| [FASE 02 — IDENTIDADE VISUAL E DESIGN SYSTEM](02_DESIGN_SYSTEM.md) | C31, C32 | RESOLVIDO |
| [FASE 03 — COMPONENTES E NAVEGAÇÃO](03_COMPONENTES_NAVEGACAO.md) | C12, C16, C18, C21, C23, C29, C30 | RESOLVIDO |
| [FASE 04 — VISÃO GERAL E REDESIGN DO HUB 3.0](04_HUB_3_REDESIGN.md) | C10, C11, C13 | RESOLVIDO |
| [FASE 05 — MÓDULOS CIENTÍFICOS E FISIOLÓGICOS](05_MODULOS_CIENTIFICOS.md) | C20, C25, C26, C27, C28 | PARCIALMENTE RESOLVIDO |
| [FASE 06 — VISUALIZAÇÃO CIENTÍFICA DE DADOS](06_DATA_VISUALIZATION.md) | C19, C24 | RESOLVIDO |
| [FASE 07 — MOBILE E ACESSIBILIDADE](07_MOBILE_ACESSIBILIDADE.md) | C17 | RESOLVIDO |
| [FASE 08 — RELATÓRIOS CLÍNICOS E ACABAMENTO](08_RELATORIOS_POLIMENTO.md) | C22 | RESOLVIDO |
| [FASE 09 — VALIDAÇÃO, REGRESSÃO VISUAL E HOMOLOGAÇÃO FINAL](09_HOMOLOGACAO_FINAL.md) | Revisão integral | VALIDAÇÃO EXECUTADA · HOMOLOGAÇÃO PENDENTE |

## Método e controle

Antes de cada fase, conferir HEAD, documentos e trabalho local. Reproduzir em isolamento e registrar o antes em evidencias/NN. Confirmar causa e criar testes antes da correção. Trabalhar em lotes reversíveis. Preservar dados, consentimento, referências, metodologia, versão e contratos. Para qualquer bloqueador crítico externo, registrar e pedir exceção. Nenhum envio, commit, publicação ou nova dependência implícitos.

Validar lint, tipos, Vitest, scanner, build, fingerprint, E2E e visual em claro e escuro a 375 e 1280, ampliando conforme o plano. Backend apenas se aplicável e isolado. Conservar diferenças para revisão sem promover snapshots. Registrar códigos, falhas, evidências, cobertura e riscos. Atualizar matriz e histórico. Contar apenas IDs únicos. Encerrar e aguardar autorização.

Direção prevista para a fase 02 e seguintes em [comparações da auditoria](../../AUDITORIA_VISUAL_UX_LONGEVIDADE_HUB.md#d). As fases ainda não autorizadas são planos, sem implementação.

## Situação em 14/12/2026

31/32 resolvidos (96,88%) · 1 parcial · 9 fases executadas, sendo 7 encerradas integralmente, 1 parcial e 1 com homologação pendente. Zero P0 confirmados em aberto. A fase 02 alterou a identidade global. As 24 comparações de cada plataforma, Windows e Linux, divergem das referências históricas. [Evidências do produto](evidencias/02/aplicacao/index.html) · [Galeria de diferenças](evidencias/02/aplicacao/regressao/index.html). [Fase 03](03_COMPONENTES_NAVEGACAO.md) · [Antes e depois](evidencias/03/index.html). [Fase 04](04_HUB_3_REDESIGN.md) · [Comparação dos painéis](evidencias/04/index.html). [Fase 05](05_MODULOS_CIENTIFICOS.md) · [Comparações](evidencias/05/index.html). Pausa em C26 por decidir. [Fase 06](06_DATA_VISUALIZATION.md) · [Gráficos](evidencias/06/index.html). [Fase 07](07_MOBILE_ACESSIBILIDADE.md) · [Mobile](evidencias/07/index.html). [Fase 08](08_RELATORIOS_POLIMENTO.md). [Fase 09 executada](09_HOMOLOGACAO_FINAL.md) · [Relatório de homologação](RELATORIO_FINAL.md).

**Leitura das fichas** — Esforço P, M ou G indica pequeno, médio ou grande. Risco B, M ou A indica baixo, médio ou alto. H remete às heurísticas citadas na auditoria. Uma fase é responsável por cada ID. As revisitas de C12 em 04, de C08 em 06 e de C14, C15, C16 e C18 em 07 fazem parte do escopo dessas etapas. A fase 09 reavalia os 32.

**Decisões reservadas** — Aprovação visual da proposta C recebida em 02. Não atualizar as referências oficiais sem autorização específica. Não mudar autenticação, consentimentos, integrações, algoritmos, migrações, dados ou referências sem a autorização correspondente. Preservar a troca entre painéis. Registro de decisões e diferenças a cada etapa.
