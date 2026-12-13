# FASE 03 — COMPONENTES E NAVEGAÇÃO

**AGUARDANDO AUTORIZAÇÃO** · Referência 0303590837ac69981c083e1dce5c6f02f8a6119f · [Matriz](MATRIZ_RASTREABILIDADE.md)

C12, C16, C18, C21, C23, C29–30. DateNavigator, HeaderUtilityActions, Modal, Drawer, ConfirmDialog, TimeRangeControl, ProfileView e HubFollowup.

**Dependências** — Estados definidos em 1 e tokens em 2.

**Validação** — Jornada dia → intervalo → detalhe → voltar conserva data, filtro e foco. Testar consentimento parcial e cancelamento, inclusive teclado. Confirmar continuidade de data e filtros, alvos de 44 px, mouse, toque, consentimento e retorno de foco. Não alterar autenticação ou integração.

**Risco** — Alto. Reverter apenas os arquivos do lote afetado a partir do diff revisado, sem tocar em dados, configurações ou alterações alheias.

## Sequência proposta

1. Mapear escopo temporal e estado compartilhado. Testar a jornada da data ao detalhe e o retorno com filtro e foco.
2. Exercitar toque e ajuda sem hover obrigatório. Medir cabeçalhos com textos extensos. Conferir estados parciais, erro, cancelamento e consentimento na sincronização simulada.
3. Identificar lacunas em metas e protocolos. Separar planejamento, registro e percepção na agenda semanal. Organizar privacidade, integrações, dados e acesso sem novas operações destrutivas. Repetir navegação em teclado e mobile.

<a id="c12"></a>

## C12 · Escopo temporal

P1 · Fase 03 · AGUARDANDO AUTORIZAÇÃO · 0303590837ac69981c083e1dce5c6f02f8a6119f

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/sete-light.png) · 30→7 altera a seleção, porém o clássico não atualiza a série por rede e o texto do Hub 3.0 fica igual. Em Tendências o intervalo é explícito. Escopo incerto. H1/4

**Reprodução e causa** — Registro da auditoria. Reproduzir no checkout da fase e confirmar causa antes de editar.

**Arquivos de referência** — `DateNavigator` · `App:386–419,1288` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Associar controle ao bloco afetado. Nomear “Dia selecionado”, “Últimos 7 dias” e “Último disponível” separadamente.

**Aceite** — Cada troca indica qual intervalo mudou, mantém data e não promete atualizar medições pontuais.

**Solução aplicada** — Nenhuma nesta etapa.

**Testes e evidência posterior** — Aguardam execução da fase.

**Resultado e pendências** — Sem conclusão técnica nesta etapa. Revalidar em 04 e 09.

**Esforço e risco** — P·M. Dependência — [Comparação de períodos](../../auditoria-visual/evidencias/periodos.json).

<a id="c16"></a>

## C16 · Toque e ajuda

P1 · Fase 03 · AGUARDANDO AUTORIZAÇÃO · 0303590837ac69981c083e1dce5c6f02f8a6119f

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/ajuda-375-light.png) · Registrar e Resumo têm 36×44, sincronizar 34×44. Ajuda 18×18. Clique após foco pode fechar imediatamente a explicação. H3/5/10

**Reprodução e causa** — Registro da auditoria. Reproduzir no checkout da fase e confirmar causa antes de editar.

**Arquivos de referência** — `HeaderUtilityActions` · `ui/IconButton` · `ui/TermHelp:178–225` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Aumentar área efetiva sem sobrepor vizinhos. Separar hover, foco e abertura persistente por toque.

**Aceite** — Alvos móveis 44×44 testados nas bordas. Primeiro toque abre, segundo fecha, Escape dispensa e foco permanece utilizável.

**Solução aplicada** — Nenhuma nesta etapa.

**Testes e evidência posterior** — Aguardam execução da fase.

**Resultado e pendências** — Sem conclusão técnica nesta etapa. Revalidar em 07 e 09.

**Esforço e risco** — M·M. Dependência — [Interações](../../auditoria-visual/evidencias/interacao.json) e espaço da barra.

<a id="c18"></a>

## C18 · Cabeçalhos truncados

P1 · Fase 03 · AGUARDANDO AUTORIZAÇÃO · 0303590837ac69981c083e1dce5c6f02f8a6119f

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/hub3-375-light.png) · Controle Calcular disputa largura com modelo. [Título do resumo](../../auditoria-visual/evidencias/resumo-375-light.png) truncado e descrição limitada. Risco de perder contexto. H5/6

**Reprodução e causa** — Registro da auditoria. Reproduzir no checkout da fase e confirmar causa antes de editar.

**Arquivos de referência** — `PhenoAgeWidget:312–336` · `ui/Modal:103` · `DoctorBriefingModal` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Empilhar ação e título em largura curta. Permitir quebra do texto essencial e manter fechar acessível.

**Aceite** — Nome completo, modelo e ação sem colisão a 320–390 e 200%. Primeiro foco dentro do diálogo e retorno ao acionador.

**Solução aplicada** — Nenhuma nesta etapa.

**Testes e evidência posterior** — Aguardam execução da fase.

**Resultado e pendências** — Sem conclusão técnica nesta etapa. Revalidar em 07 e 09.

**Esforço e risco** — P·M. Dependência — Layout de diálogos.

<a id="c21"></a>

## C21 · Estados de sincronização

P1 · Fase 03 · AGUARDANDO AUTORIZAÇÃO · 0303590837ac69981c083e1dce5c6f02f8a6119f

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/teste-integrations.png) · Na simulação, sucesso global coexiste com Zepp parcial, Google desconectado e Hevy sem novos dados. O topo não explica o escopo. H1/9

**Reprodução e causa** — Registro da auditoria. Reproduzir no checkout da fase e confirmar causa antes de editar.

**Arquivos de referência** — `HeaderUtilityActions` · `ui/SyncStatusBadge` · `profile/ProfileIntegrationsSection:26–57` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Nomear status do processo e mostrar exceções por origem, instante da medição e última tentativa no detalhe.

**Aceite** — Simular sucesso com fonte parcial, permissão ausente, credencial expirada, sem novidade e erro. Cada caso tem mensagem e ação próprias.

**Solução aplicada** — Nenhuma nesta etapa.

**Testes e evidência posterior** — Aguardam execução da fase.

**Resultado e pendências** — Sem conclusão técnica nesta etapa. Revalidar em 09.

**Esforço e risco** — M·A. Dependência — Respostas de estado independentes.

<a id="c23"></a>

## C23 · Metas e protocolos incompletos

P2 · Fase 03 · AGUARDANDO AUTORIZAÇÃO · 0303590837ac69981c083e1dce5c6f02f8a6119f

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/profile-375-light.png) · “— kg” com “Meta pessoal configurada” e rótulo padrão de protocolo ativo. Confiança indevida em cadastros incompletos. H1/2

**Reprodução e causa** — Registro da auditoria. Reproduzir no checkout da fase e confirmar causa antes de editar.

**Arquivos de referência** — `profile/ProfilePersonalSection:116` · `profile/ProfileHeroCard:39,78` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Renderizar valor, unidade e status do mesmo registro. Ação Configurar quando ausente.

**Aceite** — Sem peso alvo não há kg nem confirmação. Sem protocolo vigente não há ativo.

**Solução aplicada** — Nenhuma nesta etapa.

**Testes e evidência posterior** — Aguardam execução da fase.

**Resultado e pendências** — Sem conclusão técnica nesta etapa. Revalidar em 09.

**Esforço e risco** — P·B. Dependência — Estado do perfil.

<a id="c29"></a>

## C29 · Agenda e revisão semanal

P2 · Fase 03 · AGUARDANDO AUTORIZAÇÃO · 0303590837ac69981c083e1dce5c6f02f8a6119f

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/timeline-375-light.png) · Dia, semana do calendário, resumo do Hub e janela móvel têm objetivos próximos em lugares diferentes. Custo de reorientação. H4/6

**Reprodução e causa** — Registro da auditoria. Reproduzir no checkout da fase e confirmar causa antes de editar.

**Arquivos de referência** — `timeline/TimelineView` · `dashboard/HubFollowup:282–305` · `CheckinEvents` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Mostrar intervalo explícito e atalho para a mesma semana, distinguindo evento, percepção e medição.

**Aceite** — Navegar de um evento ao resumo e voltar sem perder dia. Semana parcial informa dias decorridos, com medida e elegíveis.

**Solução aplicada** — Nenhuma nesta etapa.

**Testes e evidência posterior** — Aguardam execução da fase.

**Resultado e pendências** — Sem conclusão técnica nesta etapa. Revalidar em 09.

**Esforço e risco** — M·M. Dependência — Data compartilhada e limites semanais.

<a id="c30"></a>

## C30 · Configurações e acesso

P2 · Fase 03 · AGUARDANDO AUTORIZAÇÃO · 0303590837ac69981c083e1dce5c6f02f8a6119f

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/system-375-light.png) · Sistema explica armazenamento local, mas não orienta sobre backup e restauração. As ações de acesso exigem cuidado em dispositivo compartilhado. H3/5

**Reprodução e causa** — Registro da auditoria. Reproduzir no checkout da fase e confirmar causa antes de editar.

**Arquivos de referência** — `ProfileView` · `profile/ProfileSystemSection` · `profile/ProfileAccessSection` · `personalTrainer/PersonalTrainerNotes:146` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Agrupar por finalidade, isolar ações destrutivas e antecipar escopo, destino, reversibilidade e permissões. Manter avisos existentes.

**Aceite** — Orientação localiza o procedimento existente sem dispará-lo. Cancelar ação de acesso não envia mutação. Usuário distingue exportar de restaurar e proprietário de Personal, inclusive por teclado.

**Solução aplicada** — Nenhuma nesta etapa.

**Testes e evidência posterior** — Aguardam execução da fase.

**Resultado e pendências** — Sem conclusão técnica nesta etapa. Revalidar em 09.

**Esforço e risco** — M·A. Dependência — Autorização atual, diálogos e escopo do Personal.

**Parada obrigatória** — Pedir autorização explícita antes de iniciar a fase 04.
