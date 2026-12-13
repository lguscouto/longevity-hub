# FASE 03 — COMPONENTES E NAVEGAÇÃO

**RESOLVIDO** · Referência `75cae09` · [Matriz](MATRIZ_RASTREABILIDADE.md)

C12, C16, C18, C21, C23, C29–30. DateNavigator, HeaderUtilityActions, Modal, Drawer, ConfirmDialog, TimeRangeControl, ProfileView e HubFollowup.

**Dependências** — Estados definidos em 1 e tokens em 2.

**Validação** — Jornada dia → intervalo → detalhe → voltar conserva data, filtro e foco. Testar consentimento parcial e cancelamento, inclusive teclado. Confirmar continuidade de data e filtros, alvos de 44 px, mouse, toque, consentimento e retorno de foco. Não alterar autenticação ou integração.

**Risco** — Alto. Reverter apenas os arquivos do lote afetado a partir do diff revisado, sem tocar em dados, configurações ou alterações alheias.

## Sequência de validação

1. Mapear escopo temporal e estado compartilhado. Testar a jornada da data ao detalhe e o retorno com filtro e foco.
2. Exercitar toque e ajuda sem hover obrigatório. Medir cabeçalhos com textos extensos. Conferir estados parciais, erro, cancelamento e consentimento na sincronização simulada.
3. Identificar lacunas em metas e protocolos. Separar planejamento, registro e percepção na agenda semanal. Organizar privacidade, integrações, dados e acesso sem novas operações destrutivas. Repetir navegação em teclado e mobile.

<a id="c12"></a>

## C12 · Escopo temporal

P1 · Fase 03 · RESOLVIDO · `75cae09`

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/sete-light.png) · 30→7 altera a seleção, porém o clássico não atualiza a série por rede e o texto do Hub 3.0 fica igual. Em Tendências o intervalo é explícito. Escopo incerto. H1/4

**Reprodução e causa** — O seletor aparecia até no clássico, que solicita apenas o dia. As séries e a cobertura dependem dos widgets do painel personalizado.

**Arquivos de referência** — `DateNavigator` · `App:386–419,1288` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Associar controle ao bloco afetado. Nomear “Dia selecionado”, “Últimos 7 dias” e “Último disponível” separadamente.

**Aceite** — Cada troca indica qual intervalo mudou, mantém data e não promete atualizar medições pontuais.

**Solução aplicada** — DateNavigator identifica o dia e informa os limites inclusivos da janela. CustomDashboard só oferece período com gráficos, cobertura ou comparação. App mantém período ao mudar de aba.

**Testes e evidência posterior** — App e CustomDashboard, navegação por data e seletor. [Comparar](evidencias/03/index.html#periodo).

**Resultado e pendências** — Resolvido no escopo da fase. Revalidar em 04 e 09.

**Esforço e risco** — P·M. Dependência — [Comparação de períodos](../../auditoria-visual/evidencias/periodos.json).

<a id="c16"></a>

## C16 · Toque e ajuda

P1 · Fase 03 · RESOLVIDO · `75cae09`

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/ajuda-375-light.png) · Registrar e Resumo têm 36×44, sincronizar 34×44. Ajuda 18×18. Clique após foco pode fechar imediatamente a explicação. H3/5/10

**Reprodução e causa** — A expansão invisível cruzava limites dos vizinhos. O clique invertia o estado recém-aberto por foco ou hover.

**Arquivos de referência** — `HeaderUtilityActions` · `ui/IconButton` · `ui/TermHelp:178–225` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Aumentar área efetiva sem sobrepor vizinhos. Separar hover, foco e abertura persistente por toque.

**Aceite** — Alvos móveis 44×44 testados nas bordas. Primeiro toque abre, segundo fecha, Escape dispensa e foco permanece utilizável.

**Solução aplicada** — Button, IconButton e controles compactos reservam espaço real no fluxo. Header permite outra linha. TermHelp diferencia prévia e abertura persistente, ajusta a posição e devolve o foco.

**Testes e evidência posterior** — TermHelp e controles em Vitest. Chromium com toque, mouse e Escape. Sete ações do topo, quatro bordas por alvo em 320, 375 e 390 px, dois temas. [Comparar](evidencias/03/index.html#ajuda).

**Resultado e pendências** — Resolvido no escopo da fase. Revalidar em 07 e 09.

**Esforço e risco** — M·M. Dependência — [Interações](../../auditoria-visual/evidencias/interacao.json) e espaço da barra.

<a id="c18"></a>

## C18 · Cabeçalhos truncados

P1 · Fase 03 · RESOLVIDO · `75cae09`

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/hub3-375-light.png) · Controle Calcular disputa largura com modelo. [Título do resumo](../../auditoria-visual/evidencias/resumo-375-light.png) truncado e descrição limitada. Risco de perder contexto. H5/6

**Reprodução e causa** — A largura reservada para a ação comprimia o título. Modal e Drawer limitavam linhas e o foco podia ir para um grupo oculto.

**Arquivos de referência** — `PhenoAgeWidget:312–336` · `ui/Modal:103` · `DoctorBriefingModal` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Empilhar ação e título em largura curta. Permitir quebra do texto essencial e manter fechar acessível.

**Aceite** — Nome completo, modelo e ação sem colisão a 320–390 e 200%. Primeiro foco dentro do diálogo e retorno ao acionador.

**Solução aplicada** — Títulos e descrições quebram, ações mudam de linha e o resumo rola no celular. useFocusTrap descarta elementos sem caixa visível. PhenoAgeWidget oferece espaço independente para Calcular.

**Testes e evidência posterior** — Foco dentro e retorno com Escape em oito combinações. Texto a 200% em 320 px, sem recorte horizontal no diálogo. [Cálculo](evidencias/03/index.html#calculo). [Comparar](evidencias/03/index.html#modal).

**Resultado e pendências** — Resolvido no escopo da fase. Revalidar em 07 e 09.

**Esforço e risco** — P·M. Dependência — Layout de diálogos.

<a id="c21"></a>

## C21 · Estados de sincronização

P1 · Fase 03 · RESOLVIDO · `75cae09`

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/teste-integrations.png) · Na simulação, sucesso global coexiste com Zepp parcial, Google desconectado e Hevy sem novos dados. O topo não explica o escopo. H1/9

**Reprodução e causa** — O horário do sucesso anterior substituía o texto de falha. O histórico de importação não explica as permissões atuais.

**Arquivos de referência** — `HeaderUtilityActions` · `ui/SyncStatusBadge` · `profile/ProfileIntegrationsSection:26–57` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Nomear status do processo e mostrar exceções por origem, instante da medição e última tentativa no detalhe.

**Aceite** — Simular sucesso com fonte parcial, permissão ausente, credencial expirada, sem novidade e erro. Cada caso tem mensagem e ação próprias.

**Solução aplicada** — O selo distingue recência de sincronização e estado. Abre Integrações em repouso e progresso durante execução. O painel consulta os endpoints existentes de histórico e permissões Google. Mostra tentativa, sucesso e medição por fonte. Nutrição opcional não determina consentimento parcial.

**Testes e evidência posterior** — ProfileIntegrationsSection, GoogleHealthAuthModal, SyncStatusBadge e SyncProgressModal. Cenários simulados de expiração, permissão insuficiente, desconexão, falha, sucesso global com parcial por fonte e ausência de novos registros. [Comparar](evidencias/03/index.html#integrations).

**Resultado e pendências** — Resolvido no escopo da fase. Revalidar em 09.

**Esforço e risco** — M·A. Dependência — Respostas de estado independentes.

<a id="c23"></a>

## C23 · Metas e protocolos incompletos

P2 · Fase 03 · RESOLVIDO · `75cae09`

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/profile-375-light.png) · “— kg” com “Meta pessoal configurada” e rótulo padrão de protocolo ativo. Confiança indevida em cadastros incompletos. H1/2

**Reprodução e causa** — A unidade e a mensagem eram incondicionais. A resposta de perfil pode informar protocolo ativo sem início.

**Arquivos de referência** — `profile/ProfilePersonalSection:116` · `profile/ProfileHeroCard:39,78` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Renderizar valor, unidade e status do mesmo registro. Ação Configurar quando ausente.

**Aceite** — Sem peso alvo não há kg nem confirmação. Sem protocolo vigente não há ativo.

**Solução aplicada** — ProfilePersonalSection só confirma peso alvo positivo e finito. O botão Configurar meta abre a edição existente. ProfileHeroCard exige início não futuro e contagem disponível no mesmo registro.

**Testes e evidência posterior** — Perfil preenchido, incompleto, abertura e cancelamento da edição em Vitest. [Comparar](evidencias/03/index.html#profile).

**Resultado e pendências** — Resolvido no escopo da fase. Revalidar em 09.

**Esforço e risco** — P·B. Dependência — Estado do perfil.

<a id="c29"></a>

## C29 · Agenda e revisão semanal

P2 · Fase 03 · RESOLVIDO · `75cae09`

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/timeline-375-light.png) · Dia, semana do calendário, resumo do Hub e janela móvel têm objetivos próximos em lugares diferentes. Custo de reorientação. H4/6

**Reprodução e causa** — A lista diária começava sempre em hoje, sem usar o dia do Hub. Filtros eram descartados ao desmontar a aba.

**Arquivos de referência** — `timeline/TimelineView` · `dashboard/HubFollowup:282–305` · `CheckinEvents` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Mostrar intervalo explícito e atalho para a mesma semana, distinguindo evento, percepção e medição.

**Aceite** — Navegar de um evento ao resumo e voltar sem perder dia. Semana parcial informa dias decorridos, com medida e elegíveis.

**Solução aplicada** — App mantém os filtros na sessão da página. TimelineView ancora o histórico no dia compartilhado e descarta respostas antigas. Revisar semana abre WeeklySummary junto ao evento, com dias decorridos, elegibilidade, medidas e check-ins. A opção Abrir dia leva ao painel. Os agregados recentes de semana e mês continuam independentes.

**Testes e evidência posterior** — TimelineView verifica os limites inclusivos e o retorno. Chromium abriu e fechou a semana por teclado em 375 e 1280 px, nos dois temas, conservando sete dias. [Comparar](evidencias/03/index.html#semana).

**Resultado e pendências** — Resolvido no escopo da fase. Revalidar em 09.

**Esforço e risco** — M·M. Dependência — Data compartilhada e limites semanais.

<a id="c30"></a>

## C30 · Configurações e acesso

P2 · Fase 03 · RESOLVIDO · `75cae09`

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/system-375-light.png) · Sistema explica armazenamento local, mas não orienta sobre backup e restauração. As ações de acesso exigem cuidado em dispositivo compartilhado. H3/5

**Reprodução e causa** — Sistema não orientava a recuperação. Alternar o acesso enviava a mudança imediatamente.

**Arquivos de referência** — `ProfileView` · `profile/ProfileSystemSection` · `profile/ProfileAccessSection` · `personalTrainer/PersonalTrainerNotes:146` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Agrupar por finalidade, isolar ações destrutivas e antecipar escopo, destino, reversibilidade e permissões. Manter avisos existentes.

**Aceite** — Orientação localiza o procedimento existente sem dispará-lo. Cancelar ação de acesso não envia mutação. Usuário distingue exportar de restaurar e proprietário de Personal, inclusive por teclado.

**Solução aplicada** — Sistema agrupa exportação, backup e restauração isolada com o caminho do procedimento. Acessos diferencia proprietário, Personal e arquivos baixados. ConfirmDialog explica a consequência antes de desativar ou reativar. Exclusão permanece separada e permanente.

**Testes e evidência posterior** — ProfileAccessSection verifica cancelamento sem requisição e confirmação simulada. [Permissões](evidencias/03/index.html#access). [Cancelar pelo teclado](evidencias/03/index.html#cancelar) devolveu foco e preservou dia e período nos dois temas e tamanhos, sem mutações. [Comparar](evidencias/03/index.html#system).

**Resultado e pendências** — Resolvido no escopo da fase. Revalidar em 09.

**Esforço e risco** — M·A. Dependência — Autorização atual, diálogos e escopo do Personal.

## Entrega de 13/12/2026

[Galeria comparativa](evidencias/03/index.html) com 56 capturas de cenários sintéticos. Antes conforme auditoria vinculada nas fichas. As imagens originais usam outros cenários e não servem para atribuir cada diferença a uma única fase. Em capturas de página inteira, a barra móvel fixa aparece no limite da primeira janela.

| Verificação | Saída | Resultado |
|---|---|---|
| Lint e TypeScript | 0 | 133 avisos, zero erros |
| Vitest | 0 | 573 testes, 93 arquivos. Após refinamentos, mais 52 verificações dirigidas passaram |
| Design System | 0 | WARN, sem aumento de dívida. 112 botões e seis entradas nativas |
| Build e fingerprint | 0 | Frontend atualizado. Pacote principal acima de 500 kB |
| Playwright funcional | 0 | 179 passaram. Arraste exclusivo de desktop omitido no projeto móvel. Um timeout inicial de foco não se repetiu na suíte isolada nem na segunda execução completa |
| Chromium com dados simulados | 0 | Toque, clique, teclado, retorno de foco, data, janela e cancelamento. Temas claro e escuro em 375 e 1280 px, verificações adicionais em 320 e 390 px |
| Comparação visual Windows | 1 | 24 diferenças em 24 imagens. A fase 02 já divergia nas 24. Não houve substituição de referências nem homologação visual |

O Playwright utilizou a configuração do projeto com Vite local em porta isolada e dois workers. As verificações não acionaram sincronizações reais, restauração, OAuth real nem persistência de contas. Sem mudanças de backend, banco, autenticação, regras clínicas ou algoritmos. Não foram executados pytest e Ruff. Filtros da linha do tempo duram enquanto a página permanece montada. Duplicidade de unidades em indicadores permanece no escopo de C13.

**Parada obrigatória** — Pedir autorização explícita antes de iniciar a fase 04.
