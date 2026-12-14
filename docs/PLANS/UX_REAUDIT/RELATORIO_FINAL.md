# Homologação final · fase 09

**Validação executada. Homologação pendente de revisão visual e aceite.** A auditoria registra 31 de 32 problemas resolvidos (96,88%), com C26 parcial por falta de regra de negócio para pausa de intervenções. Os oito P0 seguem resolvidos nas evidências revisadas. A fase 09 reavalia os itens existentes. [Revisão C01–C32](evidencias/09/revisao-c01-c32.md) · [Matriz](MATRIZ_RASTREABILIDADE.md).

## Validação técnica

| Verificação | Saída | Resultado |
|---|---:|---|
| Backend · Ruff e pytest | 0 | 705 testes passaram. Um aviso de depreciação no cliente de testes. |
| Frontend · ESLint e TypeScript | 0 | 133 avisos de lint, zero erros. Typecheck aprovado. |
| Frontend · Vitest | 0 | 584 testes em 94 arquivos. |
| Scanner do Design System | 0 | WARN. 303 raios fora de token, 112 botões e 6 inputs nativos sinalizados. |
| Build Windows e Linux | 0 | Windows também passou na verificação do fingerprint. Pacote principal de 541,94 kB, acima do limite de aviso de 500 kB. |
| Playwright funcional Windows | 0 | 199 aprovados e 1 ignorado. Arraste de widget é exclusivo do desktop. Vite isolado. |
| Jornadas integradas Windows | 0 | 3 aprovadas. Login e peso, ingestão sintética com unidade original e exportação de PDF com seleção explícita. |
| Matriz Windows do build | 0 | 420 combinações, 21 vistas × 10 tamanhos × 2 temas, sem excesso horizontal global. [Medições](evidencias/09/matriz-windows.json). |
| Playwright viewport-matrix Linux | 0 | 16 testes (oito tamanhos, seis vistas e dois perfis de navegador). |
| Regressão visual Windows | 1 | 24 divergências. Diferença aproximada de 5% a 14% dos pixels por tela. |
| Regressão visual Linux | 1 | 24 divergências. Diferença aproximada de 5% a 13% dos pixels por tela. |

Na rodada integrada, a configuração inicial procurava `scripts.serve_synthetic_e2e` na pasta do frontend. O caminho foi corrigido para a raiz. O servidor FastAPI com banco descartável e o Playwright também foram executados como processos separados para validar as jornadas e isolar a inicialização e o encerramento no Windows. A primeira execução com porta padrão encontrou conflito local. Em porta livre, as três jornadas passaram também pelo comando padrão. Dentro do sandbox, o runner ficou na etapa de encerramento do servidor. Fora do sandbox, a mesma configuração concluiu o encerramento e retornou 0. A opção `LONGEVIDADE_E2E_PORT` permite selecionar uma porta local. A CI segue com o padrão 3046.

Na CI, o push anterior falhou no YAML do passo de instalação do Windows. A sintaxe corrigida foi validada localmente com dois parsers. A execução remota ainda aponta para o commit anterior à correção. [Execução remota](https://github.com/lguscouto/longevity-hub/actions/runs/49192371881).

## Regressão visual

O limite das comparações é 1% dos pixels por captura. Foram usados os arquivos históricos da respectiva plataforma. A galeria mostra referência, candidato e mapa de diferenças por tema e tamanho. Na amostra de Visão Geral móvel, a marca e os controles da navegação mudam, e os sinais aparecem junto à condição do dia. Em Exames no desktop, as mudanças visíveis incluem a paleta, o cabeçalho e o espaçamento. Esses exemplos explicam diferenças esperadas e deixam a revisão das demais regiões aberta. [Galeria](evidencias/09/index.html).

O Git confirma que `docs/screenshots/` mantém os mesmos arquivos rastreados e conteúdo da referência `0303590`. O arquivo `frontend/audit-baseline.json` registra a redução de raios e botões da fase 02 e está igual ao commit publicado `e2b81cc`. Nenhuma referência foi promovida nesta fase.

## Avaliação nas 15 dimensões

Julgamento especializado com a escala original de 0 a 10 e peso igual. Nova média de **7,4/10**, ante **5,6/10** arredondados na auditoria inicial. As notas se apoiam nas evidências das fases e na amostra atual. Nenhuma medição com participantes ocorreu, portanto ficam sem verificação os tempos de tarefa, erros de interpretação e necessidade de ajuda. [Escala e notas iniciais](../../AUDITORIA_VISUAL_UX_LONGEVIDADE_HUB.md).

| Dimensão | Antes | Agora | Variação | Base da avaliação |
|---|---:|---:|---:|---|
| Identidade visual | 6,5 | 7,5 | +1,0 | Marca e paleta da proposta C aparecem nos dois temas. C32. |
| Qualidade estética | 6,5 | 7,5 | +1,0 | Superfícies e ênfases simplificadas nas amostras canônicas. Galeria 09. |
| Hierarquia visual | 5,0 | 7,5 | +2,5 | Condição e sinais sobem na Visão Geral. C10–13 e galeria 04. |
| Consistência | 6,0 | 7,5 | +1,5 | Menu, unidades e estados mais coerentes. Scanner ainda sinaliza dívida. C13 e C31. |
| Usabilidade | 6,0 | 7,0 | +1,0 | Data, ajuda e retorno de foco exercitados. Tempos de tarefa com usuários pendentes. C12 e C16. |
| Arquitetura da informação | 6,0 | 7,0 | +1,0 | Dia, período e detalhe distinguíveis nos cinco modelos. C12. |
| Responsividade | 7,0 | 8,0 | +1,0 | 420 combinações Windows sem excesso documental. C17. |
| Acessibilidade | 5,0 | 7,0 | +2,0 | Foco, rótulos, contraste amostral e tamanho de toque validados. Leitores de tela pendentes. C14–18. |
| Visualização científica de dados | 5,0 | 7,5 | +2,5 | Lacunas, tempo proporcional, zero e unidades exercitados. C08, C19 e C24. |
| Comunicação de incerteza | 4,0 | 7,0 | +3,0 | Cobertura, confiança e métodos disponíveis sem valores presumidos nos casos de teste. C03, C07 e C13. |
| Maturidade do Design System | 7,5 | 8,0 | +0,5 | Tokens, componentes e auditoria em uso. Persistem avisos de raios e controles. C31. |
| Acabamento profissional | 5,5 | 7,0 | +1,5 | Cabeçalhos e diálogo mais estáveis. A comparação com a referência histórica segue aberta. C18 e C22. |
| Experiência mobile | 5,5 | 7,5 | +2,0 | Alvos, ajuda, navegação e formulários utilizáveis na amostra. Falta validação em dispositivo físico. C16–18. |
| Transparência e confiança | 4,0 | 7,5 | +3,5 | Origem e data de medição separadas, prévia da IA e relatório com ressalvas. C01, C02, C06 e C28. |
| Qualidade dos relatórios | 4,5 | 7,5 | +3,0 | A4 e Carta com campos opcionais, repetição de cabeçalhos e paridade dos valores testados. C22. |

## Clássico e Hub 3.0

O clássico abre na ausência de preferência e disponibiliza o check-in no conteúdo. O Hub 3.0 mantém o check-in no diálogo e reúne prontidão, pilares e leitura semanal. A fase 04 demonstrou paridade de sono, VFC, FC e nota em entradas compatíveis. A fase 09 repetiu as jornadas e a matriz. A cobertura nativa com tecnologias assistivas, as referências canônicas e a compreensão dos estados em uso real continuam abertas. **Recomendação de homologação** — manter o clássico como padrão e o Hub 3.0 optativo até revisar as capturas e medir os fluxos com usuários. A reversão da preferência é feita pelo seletor Modelo, escolhendo Visão atual. [Comparação dos modelos](04_HUB_3_REDESIGN.md).

## Pendências de aceite

- Revisar as diferenças visuais por plataforma antes de aceitar novas referências.
- Validar recortes e teclado em aparelho físico e navegação com NVDA, VoiceOver e TalkBack.
- Em estudo autorizado, cronometrar identificação de condição, confiança, sinais ausentes e origem. Testar busca de exame, revisão de contexto de IA e exportação para consulta. Registrar acerto, tempo e ajuda por tarefa.
- Decidir a regra de pausa de intervenções de C26 e manter separadas as decisões de promoção do Hub, versão, commit, publicação e implantação.
