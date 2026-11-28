# Integração Zepp: implementação e operação

Este documento registra a implementação iniciada a partir da análise de 12/11/2026. A integração preserva o cliente Python existente e os snapshots locais; não instala outro aplicativo, não inicia OAuth e não acessa BLE.

## Fluxo de dados

```text
Zepp Cloud → Zepp Health CLI → snapshots JSON + manifestos por hash
           → normalizador → daily_metrics / health_data_points / zepp_events
           → API FastAPI → painel de sono/recuperação, treinos e alimentação
```

O importador usa IDs determinísticos para séries e eventos. Atualizar o mesmo snapshot reprocessa a mesma identidade; dispositivos distintos continuam separados quando o payload fornece `deviceId`. Payloads arquivados não contêm cabeçalhos HTTP nem tokens: `manifest.json` identifica o SHA-256 e os arquivos de resposta correspondentes ficam em `integrations/zepp/data/snapshots/<prefixo>/<sha256>.json`.

## Contratos e persistência

- Migrações aditivas v21–v24: acrescentam campos diários para score/despertares do sono, delta de temperatura, estatísticas SpO₂/ODI/OSA, BioCharge, PAI, componentes de prontidão e método/origem de HRV. Criam `zepp_events`, `zepp_sync_state` e `zepp_reconciliation_log`, índice temporal das séries e `last_success_at` por fluxo. A v24 amplia `daily_metric_quality` com método, dispositivo, referência original e versão do parser.
- `health_data_points` guarda curvas numéricas com `provider='zepp'`, tipo de série, dispositivo na origem e ID determinístico. FC de `band_data.data_hr` e FC de `heart_rateData` ficam em tipos diferentes, sem agregação duplicada.
- `zepp_events` guarda sono estruturado, alimentação, detalhes de treino, ODI/OSA, limiar de lactato e insights de Charge, com versão do parser e hash da origem.
- `daily_metrics` continua como projeção dos resumos existentes. Uma amostra Zepp ausente não remove nem reclassifica proveniência de Google Health, Hevy ou entrada manual. Valores e proveniência diária são gravados na mesma transação.
- `zepp_sync_state` expõe estado (`available`, `no_data`, `partial`, `disabled`, `unavailable` ou `error`), janela coberta pelo manifesto, horário da tentativa, último sucesso, versão do parser e contadores por fluxo. A coleta contabiliza envelopes recebidos, aceitos, rejeitados e duplicatas removidas entre janelas; uma tentativa falha ou fluxo desativado mantém o último sucesso e a cobertura anterior. O coletor não informa cursor quando a rota não oferece um cursor utilizável.

## Normalização

- HRV RMSSD usa `startTime + samples[].s` em milissegundos, converte para fuso local antes de agrupar por data e rejeita timestamps, offsets e valores inválidos. O fallback de prontidão permanece disponível com `hrv_method` e `hrv_source` explícitos.
- BioCharge lê `samples[].total`, `physical` e `mental`; mantém zero e filtra sentinelas por componente.
- FC decodifica `heartRateData` e a grade `data_hr`; cada origem permanece separada.
- `all_day_stress` distingue envelope, estatística resumida e amostras válidas da curva.
- A grade respiratória de 1.440 bytes representa minutos do dia local; zero é ausência de amostra, valores implausíveis são descartados e não há interpolação de lacunas.
- Temperatura Zepp é persistida como `skin_temp_delta_c`, permitindo valores negativos. Não é convertida em temperatura absoluta nem gravada em `skin_temp_c`.
- PAI diário e total são separados; VO₂ guarda a data da medição; ODI aceita zero; SpO₂ de rotina não é confundida com eventos ODI/OSA.
- Dias com qualquer métrica suportada ou série válida podem ser importados sem exigir passos, sono ou FC de repouso.

## Coleta e retomada

O coletor subdivide janelas saturadas para eventos, SpO₂/ODI/OSA, HR, `band_data`, peso e histórico de treinos. ODI/OSA começa com três dias e demais eventos com até sete; se uma janela de um dia continua no limite, o fluxo fica `partial`. Treinos usam janelas de `trackid`; detalhes pendentes ficam em fila local e são tentados novamente em execuções posteriores. Chamadas transitórias têm até três tentativas, espera progressiva e respeito a `Retry-After`; 401/403 interrompem a coleta. O merge atômico não substitui um snapshot válido por uma resposta de erro.

Na chamada direta ao `zepp_cron.py`, os fluxos opcionais ficam desativados por padrão. O sincronizador do Longevidade define `spo2_all`, `workout_details`, `food`, `lactate_threshold` e `charge_insight` como padrão quando `ZEPP_ENABLED_OPTIONAL_STREAMS` não foi configurada; uma configuração explícita do ambiente prevalece. Ao desativar um fluxo, snapshots anteriores não são substituídos; fluxos ativados e concluídos sem registros aparecem como `no_data`.

Ative cada fluxo somente após validar o retorno da conta. A chamada pontual pode receber uma ou mais flags:

```powershell
.venv\Scripts\python.exe integrations\zepp\scripts\zepp_cron.py --enable-stream food
.venv\Scripts\python.exe integrations\zepp\scripts\zepp_cron.py --enable-stream spo2_all --enable-stream workout_details
```

Para definir os fluxos opcionais nas execuções do sincronizador que herdam o ambiente, configure `ZEPP_ENABLED_OPTIONAL_STREAMS` com nomes separados por vírgula. Sem configuração, o sincronizador principal usa os cinco fluxos listados acima e o cron direto continua com sua seleção padrão. `hrv_sdnn`, `DailyHealth`, `Emotion` e manifesto `second-hr` continuam fora da rotina padrão; não são interpretados como dados validados.

O sincronizador SQLite chama o coletor com `--fetch-only`: a coleta de snapshots não depende da atualização da planilha legada nem da montagem de relatórios. Se a etapa falhar, `data/sync.log` registra o estágio e a classe da exceção por um marcador sanitizado; stderr bruto, respostas do provedor e mensagens arbitrárias não são copiados para o log.

Diagnóstico local em 13/11/2026: a falha ocorria após a coleta dos snapshots no caminho de importação que também atualizava a planilha legada. O sincronizador passou a chamar o coletor com `--fetch-only`, e a sincronização autenticada subsequente concluiu a coleta e importação. A causa foi isolada no pós-processamento/relatório da planilha, não na autenticação Zepp. O log do pipeline registra estágio e classe da exceção por marcador sanitizado; stderr bruto, respostas do provedor e mensagens arbitrárias não são copiados para o log.

As rotas HTTP e o sincronizador agendado já usam o lock compartilhado. O utilitário histórico mantém esse lock e faz backup consistente antes de ingerir o lote. O cronograma da tarefa `Longevidade_DailySync` não foi alterado.

## API

As rotas atuais permanecem disponíveis. As novas respostas incluem:

| Rota | Conteúdo |
|---|---|
| `GET /api/zepp/capabilities` | Estado e contadores por fluxo, janela e horário da última coleta |
| `GET /api/zepp/daily?date=YYYY-MM-DD` | Métricas diárias, proveniência, episódios de sono, ODI/OSA, limiar de lactato e insights de Charge |
| `GET /api/zepp/series?data_type=...&start=...&end=...` | Pontos brutos paginados ou agregação horária/diária com mínimo, média, máximo e contagem |
| `GET /api/zepp/nutrition?start=...&end=...` | Refeições e totais de energia/macros somente quando os campos/unidades explícitos estão no payload |
| `GET /api/workouts/{id}` | Extensão aditiva de detalhes Zepp; conteúdo bruto e localização precisa são retornados apenas ao proprietário autenticado |

O período das séries e da alimentação é limitado a 90 dias; o limite padrão de séries é 2.000 pontos e há cursor para continuar resultados brutos. A agregação ocorre no SQLite e não liga lacunas longas dos gráficos. Dados sem unidade explícita não entram nos totais nutricionais.

## Interface

O painel expansível na tela de sono carrega os fluxos sob demanda. Exibe sono e sua proveniência, HRV, FC, BioCharge separado do Energy Bank, estresse, indicadores de SpO₂/PAI/VO₂/temperatura, frequência respiratória, disponibilidade dos fluxos, alimentação e informações adicionais de Charge/lactato sem classificação clínica. O hipnograma usa os modos conhecidos do formato de estágios; códigos desconhecidos permanecem em uma faixa própria com o código original. Não são gerados cochilos a partir de flags de suporte.

Detalhes de treino aproveitam a expansão existente, mostram os campos reconhecidos e mantêm a localização exata protegida pela API. Um payload real da conta foi decodificado para curvas de FC, velocidade, cadência, distância e passada. Nos snapshots disponíveis, GPS, voltas e séries de força não vieram preenchidos; seus formatos são preservados no evento original e não são apresentados como dados disponíveis. O decodificador usa também como referência a implementação pública do [ZeppBridge](https://github.com/lingcang728/ZeppBridge/blob/34dc9fd55fedc4ceff00b55984f40717e353750e/src-tauri/crates/core/src/decoder/workout_detail/mod.rs).

## Reprocessamento offline

O comando abaixo apenas gera uma prévia, por padrão, sem chamadas de rede ou alteração do banco:

```powershell
.venv\Scripts\python.exe scripts\reprocess_zepp_snapshots.py --start 2026-01-01 --end 2026-11-12
```

`--apply` preenche apenas campos atualmente vazios a partir dos snapshots. Antes, adquire o lock compartilhado, cria e verifica backup consistente e só então inicializa a migração/importação. Não substitui valores existentes; correções de HRV ficam no fluxo separado abaixo.

Em 13/11/2026, o reprocessamento operacional foi iniciado para 08/02/2022–13/11/2026 e interrompido a pedido do usuário para limitar o crescimento da base. Os lotes já confirmados foram mantidos; a transação aberta foi encerrada pelo SQLite. Após a interrupção e o checkpoint, `PRAGMA integrity_check` retornou `ok`, com esquema v24, 970 dias em `daily_metrics`, 1.129.440 pontos Zepp, 2.035 eventos e 8.694 registros de qualidade. A cobertura dos pontos granulares persistidos vai de 01/10/2025 a 13/11/2026 (344 datas); os resumos diários vão de 08/02/2022 a 13/11/2026. Doze rótulos de origem dos 414 dias preexistentes foram restaurados a partir do backup prévio; nenhum ponto histórico já confirmado foi removido. Não houve nova coleta nem continuação do backfill após a interrupção.

### Volume observado

O banco passou de 23.195.648 bytes no backup anterior ao reprocessamento para 763.785.216 bytes após o checkpoint (+740.589.568 bytes). A tabela granular `health_data_points` responde pela maior parte do aumento: uma linha indexada por amostra de FC, BioCharge, respiração, HRV e estresse. No ponto de parada, os maiores tipos eram BioCharge físico (312.386), FC de `band_data` (306.622), BioCharge mental (197.063), BioCharge total (181.134), respiração (72.205) e RMSSD (56.769). O conteúdo `raw_json` de proveniência dessas amostras soma cerca de 200 MB; o restante inclui colunas e índices temporais/identidade do SQLite. Os 970 resumos diários e 2.035 eventos são muito menores que a série granular. O tamanho operacional atual já está checkpointado; o WAL ficou vazio.

O banco operacional preexistente está na versão 24, mas não contém o índice composto `idx_zepp_series_window` definido na migração v21 atual. A consulta de diagnóstico usa `idx_hdp_provider_type` e cria ordenação temporária. Não criei outro índice nem alterei o esquema operacional após o pedido de limitar o crescimento; a decisão de adicionar esse índice deve considerar o espaço extra que ele ocupará.

## Reconciliação controlada de HRV

Prévia (padrão somente leitura):

```powershell
.venv\Scripts\python.exe scripts\reconcile_zepp_history.py --start 2026-01-01 --end 2026-11-12
```

A saída lista valor anterior/recalculado, método, origem, qualidade e datas deslocadas pelo parser antigo. A aplicação explícita exige origem `Zepp` comprovada pela qualidade individual; outras origens permanecem fora do escopo:

```powershell
.venv\Scripts\python.exe scripts\reconcile_zepp_history.py --start 2026-01-01 --end 2026-11-12 --apply
```

Cada alteração gera um ID em `zepp_reconciliation_log`. A reversão requer esse ID, lock e backup; ela recusa a reversão se valor, método, origem ou qualidade tiverem mudado depois:

```powershell
.venv\Scripts\python.exe scripts\reconcile_zepp_history.py --rollback <id>
```

Nenhuma correção de HRV foi aplicada no banco operacional. A prévia somente leitura encontrou 303 mudanças propostas entre 11/01/2026 e 12/11/2026: 248 recálculos e 55 remoções de valores que o snapshot não confirma. O relatório local, ignorado pelo Git, está em `data/reports/zepp-hrv-reconciliation-preview-2026-11-13.json`; a substituição ou remoção continua condicionada à revisão e aprovação. O backfill foi interrompido no ponto solicitado e não será retomado automaticamente.

## Verificação

Validações feitas em bancos temporários e fixtures sintéticas:

- Parser, importador, coleta, migração, API, tentativas HTTP, reconciliação/aplicação/reversão: suíte direcionada.
- `pytest` completo, com banco e diretório Hermes temporários: 556 testes passaram; um aviso Starlette/httpx de depreciação.
- Vitest: 484 testes passaram, incluindo o painel Zepp.
- TypeScript: typecheck passou após as extensões do painel.
- Build de produção: concluído.
- Playwright E2E: 173 testes passaram e 1 foi ignorado pela configuração existente. A matriz do painel Zepp passou nos 8 cenários de 320 px/1440 px, temas claro/escuro e projetos Chromium/móvel. O teste móvel do editor de painel agora aguarda foco verificável antes de enviar Enter.
- Comparação visual: 24 testes passaram sem atualizar baselines.
- Auditoria do design system: resultado global `WARN`; as contagens comparadas ao baseline não aumentaram.
- Carga sintética temporária de 1.000.000 pontos: inserção em 9,9 s; página bruta de 2.000 em 0,008 s; até 2.000 buckets horários em 0,946 s. `EXPLAIN QUERY PLAN` confirmou uso do índice `idx_zepp_series_window`. Valores dependem do hardware local.

O aviso do pytest é uma depreciação Starlette/httpx do ambiente de testes, sem falhas associadas. A carga sintética anterior de 1.000.000 pontos confirmou uso do índice temporal; o backfill operacional interrompido permanece no ponto de parada documentado acima.

## Limites de disponibilidade

Os endpoints privados do Zepp variam por conta, aparelho e firmware. A última sincronização autenticada confirmada nesta conta foi em 13/11/2026, às 09:20 (horário local): `spo2_all` disponível (189/189), `workout_details` parcial (4 recebidos; 1 decodificado e 3 pendentes), `charge_insight` disponível (3/3), `food` sem dados e `lactate_threshold` sem dados. Esses estados são o último resultado observado, não uma coleta feita após a interrupção do backfill. A decodificação validada mostrou curvas de FC, velocidade, cadência, distância e passada; os snapshots não trouxeram GPS, voltas nem séries de força. OAuth próprio, BLE/Gadgetbridge, PPG, RR e temperatura absoluta permanecem fora do escopo.
