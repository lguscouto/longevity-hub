# Operação, backup e fontes de dados

## Instalação e inicialização

O lock Python `backend/requirements-lock.txt` foi gerado para Windows x86_64 e Python 3.14. `run_app.bat --update` instala esse lock, registra o pacote sem resolver novas dependências e executa `npm ci` com `frontend/package-lock.json`; a opção substitui o conteúdo de `node_modules`. A instalação limpa desses locks e o build foram exercitados em diretórios temporários. O servidor dessa instalação foi iniciado com banco e diretório Hermes temporários e respondeu por HTTP.

O iniciador compara um fingerprint das fontes, configuração e lock do frontend e recompila quando necessário. A verificação cobre o `index.html` e os assets nele referenciados; não é uma auditoria de integridade de todos os chunks. Em `--dev`, o Vite serve as fontes diretamente. Veja [acesso e credenciais](acesso-e-credenciais.md) para a configuração obrigatória de senha e HTTPS.

## Backup e restauração isolada

O backup contém um snapshot consistente do SQLite, fotos encontradas em `data/physical_assessments` ou `data/photos`, e manifesto com hashes. Configurações persistidas no SQLite entram no banco. Não entram credenciais do cofre do sistema, variáveis de ambiente, configurações ou tokens em arquivos externos, código, dependências e configurações do roteador/proxy. Faça cópias próprias desses itens conforme necessário, protegendo seus segredos. O pacote não é criptografado.

```powershell
.venv\Scripts\python.exe -m src.longevidade.backup create
.venv\Scripts\python.exe -m src.longevidade.backup verify CAMINHO_DO_ZIP
.venv\Scripts\python.exe -m src.longevidade.backup restore CAMINHO_DO_ZIP --into CAMINHO_ISOLADO
```

Com `--into`, indique um diretório novo. Banco e fotos são preparados no próprio volume de destino e publicados juntos após conferir manifesto, hashes, integridade SQLite e o vínculo de cada foto cadastrada no banco. O resultado contém `longevity.sqlite3` e, quando houver arquivos, `physical_assessments/`. O modo com `--db` e `--photos` continua aceitando destinos explícitos e publica o banco após as fotos. Prefira `--into` para recuperar o conjunto em uma única operação. [Documentação do Python sobre renomeação no sistema de arquivos](https://docs.python.org/3/library/os.html#os.rename)

Se o processo de backup ou de restauração com `--into` for interrompido antes da publicação, confira que o destino definitivo está ausente ou, para uma cópia já existente, verifique que a versão anterior continua íntegra. Repita o mesmo comando. Um encerramento forçado pode deixar diretórios ocultos com prefixo `.longevidade_backup_` ou `.longevidade_restore_` no volume de destino. Inspecione e remova apenas os temporários de uma operação encerrada. Uma saída que já foi publicada deve ser verificada antes de ser usada.

Para ensaiar a recuperação, use a restauração isolada e confira a consulta de registros e fotos antes de qualquer troca operacional. Mantenha o servidor e a tarefa agendada parados durante uma troca manual aprovada. Após validar o conjunto recuperado, reconecte as integrações nas respectivas configurações com as credenciais guardadas separadamente. É possível criar uma segunda cópia diretamente no volume protegido escolhido com `create --output CAMINHO_PROTEGIDO\longevity_backup.zip` e verificar esse ZIP no próprio destino. Restrinja o acesso ao armazenamento e use proteção de volume apropriada aos dados.

O backup é obrigatório antes de ingestões em lote e reconciliação histórica. A reconciliação da linha do tempo, a correção ou reversão de HRV Zepp, o reprocessamento de snapshots Zepp e a opção `--apply` dos laudos históricos exigem o lock compartilhado e backup verificado antes de escrever. Lock ocupado ou backup inválido encerra a operação antes de modificar as medições. A simulação de laudos abre o SQLite somente para leitura. A reconciliação preserva valores e unidades originais já registrados.

## Retenção

Como ponto de partida, mantenha os dez backups locais mais recentes e uma cópia verificada em volume separado com acesso restrito. Ensaie a restauração a cada trimestre e antes de uma migração importante. Revise o espaço, a idade da última cópia verificável e a lista de arquivos elegíveis antes de aprovar qualquer exclusão:

```powershell
.venv\Scripts\python.exe -m src.longevidade.backup retention --dir data\backups --keep 10
```

O parâmetro `--keep` deve ser no mínimo 1; o comando considera apenas nomes gerados pelo projeto e ignora links simbólicos. Adicione `--apply` somente quando quiser remover as cópias listadas. Escolha a retenção considerando também cópias externas e espaço disponível.

## Fontes e limites de proveniência

Na sincronização integrada, o Zepp é processado primeiro e o Google Health depois. A seleção das novas observações usa prioridade por campo, independentemente da ordem de chegada. Correções manuais e valores legados preenchidos ficam protegidos. A qualidade por métrica indica método, dispositivo quando identificável, cobertura e horários disponíveis. Um total diário sem evidência de cobertura mantém cobertura desconhecida. O campo `source` da linha diária resume a origem da linha. Consulte a proveniência de cada campo para confirmar sua fonte. Hevy e avaliações físicas conservam seus fluxos de treino e composição. [Política e simulação da Fase 4](evolucao-fase-4.md)

O lock `sync.lock` coordena a sincronização HTTP, agendada, histórica e por webhook e a reconciliação da linha do tempo. A rotina histórica Zepp também cria e verifica backup antes de coletar ou importar. Em caso de contenção ou falha da coleta do webhook, um sinal vazio é salvo ao lado do banco. A próxima sincronização agendada e autenticada tenta coletar a janela habitual de 30 dias. O sinal é retirado após sucesso, e avisos recebidos durante a coleta ficam para a próxima execução. O mecanismo agrupa tentativas sem guardar conteúdo do evento e depende de uma execução agendada futura. A entrega ainda usa processamento em segundo plano. Os sinais locais ficam fora do backup. Os testes verificam exclusão mútua entre processos e não substituem a validação operacional das tarefas agendadas do usuário.

Exclusões Google têm uma fila própria ao lado do banco, no diretório com extensão `.google-deletions`. Ela contém identificadores e intervalos de saúde e deve receber a mesma proteção do banco. A fila é gravada antes da tentativa de obter o lock e é reprocessada em sincronizações autenticadas. Notificações de sessão sem identificador, intervalos civis e registros sem identidade verificável permanecem pendentes. A verificação de séries sem identificador usa a listagem completa paginada do tipo e pode ser demorada. Falhas ou escopo de leitura insuficiente mantêm a pendência. A fila fica fora do backup SQLite; preserve-a separadamente em uma recuperação. Marcas de exclusão permanecem no banco para bloquear respostas antigas. Uma eventual recriação com o mesmo identificador exige revisão explícita.

A sincronização por webhook mantém a janela habitual de até 30 dias. Atualizações antigas e agregados diários afetados por exclusões sem identificador podem exigir reconciliação histórica específica. Projeções legadas sem vínculo com pontos brutos não podem ser removidas automaticamente com segurança.

Consulte **Perfil → Integrações** para verificar a última tentativa, o último sucesso e a data do dado mais recente de cada fonte, e **Perfil → Diagnóstico e Sistema** para consultar o histórico de execuções (incluindo interrupções e `lock_busy`) e pesquisar nos logs sanitizados (`data/sync.log` via `GET /api/pipeline-runs/logs`). Sincronizações manuais HTTP, webhooks, rotina agendada e reconciliação inicial gravam eventos estruturados em `data/sync.log` sem segredos nem caminhos locais; quando o `sync.lock` está ocupado, a operação detentora do lock é identificada no log e no HTTP 409. Na inicialização do servidor, a reconciliação com backup prévio é executada somente quando há registros novos ou pendentes em relação à projeção `health_events`. Uma falha do Hevy com outras fontes concluídas aparece como parcial. A tarefa agendada devolve código 1 quando uma fonte falha, fica parcial ou a tentativa perde o lock, e código 2 em falha crítica do runner. A chamada HTTP retorna 409 quando existe outra operação com o lock. A leitura do estado acompanha o registro persistido mais recente mesmo após reiniciar o servidor.

## Licenças e mídia

O repositório tem licença MIT em `LICENSE`. O código de exercícios aponta para [exercises-dataset](https://github.com/hasaneyldrm/exercises-dataset); o próprio projeto distingue o código e os dados das imagens e GIFs © Gym visual e informa que a reutilização da mídia está sujeita a termos e licença próprios. O Git não empacota as imagens ou GIFs de exercícios, que são consultados por URL externa. O catálogo local não identifica uma revisão exata da origem; licença específica para a mídia e direitos de redistribuição desta aplicação não foram comprovados. Não presumir que a licença MIT do projeto cubra essas mídias. Consulte a [licença e os avisos do projeto de origem](https://github.com/hasaneyldrm/exercises-dataset/blob/main/LICENSE) antes de redistribuir.
