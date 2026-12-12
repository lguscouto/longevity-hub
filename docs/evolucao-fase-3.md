# Fase 3 — Sincronização, backup e restauração

O histórico de pipeline sustenta o estado da sincronização no HTTP, no agendador e nas coletas do webhook. **Perfil → Integrações** mostra a última tentativa, o último sucesso e o dia mais recente em que há um dado atribuível à fonte. A tentativa e a data do dado são informações independentes.

| Ensaio com dados sintéticos | Evidência |
| --- | --- |
| Hevy retorna uma falha estruturada após as demais fontes processarem dados | O agendador registra resultado parcial, detalha a falha e retorna código diferente de zero. |
| O servidor mantém em memória uma execução HTTP anterior e o agendador grava uma tentativa nova | A API usa a tentativa persistida mais recente e conserva a informação do sucesso anterior por fonte. Uma execução sem encerramento registrado aparece como interrompida quando o lock está livre. |
| O lock está ocupado durante uma solicitação de sync ou uma tentativa de reconciliação | A operação concorrente é recusada. No webhook, o sinal de nova tentativa continua disponível para o agendador. |
| A verificação do backup falha antes da reconciliação histórica de laudos | Os valores e unidades permanecem intactos. Com a verificação aprovada, o script atualiza a projeção normalizada preservando os campos originais. Uma segunda simulação chega a zero alterações. |
| O empacotamento ou a preparação da restauração é interrompida | A validação permite repetir a operação no mesmo destino. Um backup anterior válido continua disponível quando a nova cópia contém uma foto divergente. |
| O backup é restaurado com `--into` em um diretório novo | O teste confere o hash do SQLite, o `integrity_check` e os bytes da foto vinculada à avaliação. Uma segunda restauração recusa o destino existente. |

Os ensaios usam [testes da API](../tests/test_sync_all_api.py), [do agendador](../tests/test_evolution_baseline.py), [da reconciliação de laudos](../tests/test_reconcile_historical_labs.py) e [de recuperação](../tests/test_backup_restore.py). O painel de integrações é exercitado nos temas claro e escuro, em 375 e 1280 px. A frequência proposta de ensaio, o procedimento de recuperação isolada e a cópia protegida estão no [guia operacional](operacao-backup-e-fontes.md).

A fase reutiliza as tabelas existentes. Reverter o commit restaura o código anterior, preservando os registros do pipeline e os arquivos de backup. A aprovação de uma restauração operacional ou expurgo continua sendo uma decisão sobre os dados e o destino concretos.
