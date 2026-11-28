# Análise da integração Zepp e oportunidades de extração

Data: 12/11/2026, horário de São Paulo. Código local examinado a partir do commit `d01a5dc1452865050082cf02685a8151ef3b7d4c`, preservando as alterações locais preexistentes.

## 1. Conclusão

**Sim, podemos obter e aproveitar substancialmente mais informações do Zepp. O maior ganho imediato está em dados que o Longevidade já baixou, mas ainda não decodifica, não persiste ou não distingue corretamente.**

As prioridades recomendadas são:

1. Corrigir a interpretação temporal da HRV e os formatos reais de BioCharge e frequência cardíaca.
2. Aproveitar séries e campos já armazenados: estresse, HRV, FC por minuto, BioCharge, detalhes do sono, componentes de prontidão, PAI e informações adicionais dos treinos.
3. Ampliar a coleta com detalhes de treinos, SpO2 sem restrição artificial ao subtipo `click`, alimentação e limiar de lactato, conforme disponibilidade na conta.
4. Avaliar OAuth oficial como canal complementar; manter a distinção entre suas permissões e os dados disponíveis pela API privada.
5. Reservar BLE, Gadgetbridge e aplicativos no relógio para necessidades que a nuvem não atenda e que o modelo do dispositivo suporte.

Esta análise não alterou código de execução, banco, credenciais, tarefas agendadas ou configurações. Não executou uma nova sincronização nem autenticou a conta em aplicativos de terceiros. Os problemas identificados permanecem pendentes de correção.

## 2. Escopo e força das evidências

Foram examinados o README, o guia de desenvolvimento e validação, a validação final da fase 7, as instruções do projeto, o coletor, a CLI, o normalizador, o importador, a estratégia de armazenamento, testes e arquivos locais da integração. A pesquisa externa incluiu os dois projetos indicados, mais de dez projetos adicionais, documentação oficial e oito discussões do Reddit. Nos projetos mais relevantes, a análise foi além do README e examinou implementações de endpoints e decodificadores.

Distingo três níveis ao longo do relatório:

- **Confirmado localmente:** código e formato dos arquivos existentes, incluindo reproduções isoladas de parsers.
- **Implementado em projeto externo:** capacidade observada no código de terceiros, ainda não validada com a sua conta/dispositivo.
- **Exploratório:** relato, campo sem contrato suficiente ou recurso dependente de hardware e permissões.

A auditoria local foi somente leitura. Os números abaixo refletem arquivos acumulados durante a inspeção; não são necessariamente dias únicos nem prova de histórico completo. O metadado de coleta consultado indicava `2026-11-13T01:24:48.932944+00:00`, equivalente a **12/11/2026 às 22:24:48 em São Paulo**, com atualização incremental de dois dias. A leitura de vários arquivos não constituiu um snapshot transacional e o agendador pode atualizá-los depois.

Nenhum valor individual de saúde, identificador de conta ou segredo é reproduzido neste documento.

## 3. O que a integração faz atualmente

O fluxo relevante está em:

```text
integrations/zepp/zepp-health-cli/zepp_health.py
    → integrations/zepp/scripts/fetch_zepp_data.py
    → integrations/zepp/data/*.json
    → integrations/zepp/scripts/health_metrics.py
    → src/longevidade/ingestion/zepp_importer.py
    → daily_metrics e registros de treinos
```

Há 18 fluxos de coleta, embora alguns compartilhem endpoint. `temperature` e `readiness`, por exemplo, consultam `readiness/watch_score`.

| Grupo | O que já é coletado | Aproveitamento atual relevante |
|---|---|---|
| Atividade e sono | `band_data`, incluindo resumo codificado e `data_hr` | Passos, calorias, duração e fases agregadas do sono, início/fim |
| FC e HRV | `heart_rate`, `HRVRMSSD/real_data`, indicadores em readiness | FC média/repouso e HRV diária, com problemas descritos abaixo |
| Recuperação | Readiness, temperatura e `Charge/real_data` | Readiness e desvio térmico; BioCharge não chega corretamente ao registro diário |
| Estresse | `Charge/stress_data` e `all_day_stress` | Contagem de envelopes do primeiro; o segundo não é carregado pelo normalizador |
| Respiração/oxigenação | Respiração, SpO2 `click`, ODI e eventos OSA | Média respiratória e SpO2 média/mínima; parte dos resultados não é persistida |
| Condicionamento | PAI, carga, VO2 máximo | Agregados selecionados |
| Peso | Histórico de peso | Peso e IMC |
| Treinos | Histórico resumido | Tipo, datas, duração, distância, calorias, FC e alguns campos; item original preservado em `raw_json` |

O mapeamento em `zepp_importer.py:496–532` deixa de fora, entre outros: BioCharge, ODI/OSA, máximo e quantidade de SpO2, série de HRV e sua contagem, detalhamento de PAI e curvas de estresse. Isso é uma lacuna entre coleta, normalização e persistência, não necessariamente indisponibilidade do Zepp.

Além disso, `zepp_importer.py:491–495` só admite o registro diário quando há passos, sono ou FC de repouso. Um dia contendo apenas outras métricas pode não chegar ao `upsert_daily_metric`. Essa condição precisa ser revista ao expandir a integração.

## 4. Achados locais que precisam preceder a expansão

### 4.1. HRV: multiplicação indevida do deslocamento temporal

Em `health_metrics.py:389–412`, o parser normaliza `startTime` para milissegundos, mas calcula:

```python
timestamp = start_number + (offset or 0) * 1000
```

Nos arquivos examinados, `samples[].s` já está em **milissegundos**. Os intervalos mais frequentes entre amostras são 60.000 e 120.000, correspondentes a um e dois minutos. O decodificador independente do ZeppBridge também trata esse deslocamento como milissegundos. [Implementação de referência](https://github.com/lingcang728/ZeppBridge/blob/34dc9fd55fedc4ceff00b55984f40717e353750e/src-tauri/crates/core/src/normalizer/metrics.rs).

Amostra auditada: 241 envelopes e 63.966 amostras internas. Comparando a data local produzida por `start + s` com a produzida por `start + s * 1000`, **63.590 amostras mudam de data**; o maior deslocamento observado nessa comparação é de 855 dias.

Também foi feita uma reprodução sintética, sem gravar dados: início em 01/11/2026 às 00:00 de São Paulo, deslocamento de 120.000 ms e uma amostra fictícia. O parser atual não a inclui em 01/11 e a inclui em 02/11.

**Consequência:** o cálculo diário pode perder amostras da noite correta ou incluir amostras deslocadas de outra coleta. O fallback `sleepHRV` pode esconder a ausência em alguns dias.

Esses números demonstram o defeito do parser sobre os arquivos; **não representam uma auditoria das linhas do SQLite nem provam que a mesma proporção dos indicadores exibidos esteja errada**. A correção deve definir o contrato por formato e, depois, comparar o histórico recalculado com o persistido antes de reconciliá-lo.

### 4.2. BioCharge: os dados existem, mas o parser espera outro formato

Os arquivos de `body_battery` continham 249 envelopes e **356.024 amostras internas**, com campos como `total`, `physical`, `mental`, `s` e `status`.

O parser em `health_metrics.py:532–557` procura `value.value`, `value.score` ou `value.bodyBattery`; não percorre `value.samples[]`. Ao aplicá-lo às datas desses envelopes, **nenhuma das 249 datas produziu resultado não nulo**.

Há valores numéricos entre 0 e 100 em 211.518 amostras de `total`, 355.816 de `physical` e 239.131 de `mental`. Isso indica material aproveitável, mas a faixa sozinha não certifica qualidade, significado ou equivalência entre componentes. Ausências e sentinelas precisam ser tratados por campo.

Mesmo depois de corrigido o parser, o importador atual não mapeia `body_battery_inicial/final`. É preciso completar o caminho até persistência/API. O ZeppBridge possui tratamento explícito de `samples[].total/physical/mental`. [Referência](https://github.com/lingcang728/ZeppBridge/blob/34dc9fd55fedc4ceff00b55984f40717e353750e/src-tauri/crates/core/src/normalizer/band_items.rs).

BioCharge deve permanecer identificado como índice proprietário do Zepp, separado de qualquer indicador de energia calculado pelo Longevidade.

### 4.3. Frequência cardíaca: formato não reconhecido e outra série ignorada

`health_metrics.py:262–273` espera `item.value`. Os 53 envelopes locais de `heart_rate`, distribuídos por 28 datas, usam `heartRateData` como string. O parser atual não retornou resultado não nulo para essas datas.

Separadamente, os **380 registros de `band_data` possuem `data_hr` decodificável em 1.440 bytes**, compatível estruturalmente com uma grade de um minuto por dia. Essa série não é consumida pelo normalizador atual. É necessário tratar sentinelas e lacunas; 1.440 posições não significam 1.440 medições válidas.

Isso não demonstra que toda FC apresentada no produto esteja vazia: readiness e outras integrações podem alimentar campos relacionados. Demonstra que esses dois formatos específicos estão subaproveitados.

### 4.4. Estresse: a fonte mais utilizável já está no disco

`fetch_zepp_data.py:422` coleta `all_day_stress`, mas esse nome não aparece na lista de arquivos carregados em `health_metrics.py:570–588`.

Foram encontrados **361 envelopes** com campos de média, mínimo, máximo, proporções por faixa e `data` contendo uma curva serializada em JSON. O indicador atual `amostras_estresse` conta envelopes de outro fluxo; não representa intensidade de estresse nem número de pontos válidos dessa curva.

Recomendo aproveitar primeiro `all_day_stress`. O conteúdo de `Charge/stress_data` é mais opaco; o próprio ZeppBridge mantém ressalvas sobre a interpretação desse formato. [Decodificadores de estresse](https://github.com/lingcang728/ZeppBridge/blob/34dc9fd55fedc4ceff00b55984f40717e353750e/src-tauri/crates/core/src/normalizer/metrics.rs).

### 4.5. Semântica, cobertura e deduplicação

Outros pontos confirmados no código ou que precisam de validação dirigida:

- **Temperatura:** `skinTempCalibrated / 100` é tratado como desvio da linha de base, mas também é exposto como `temperatura_c` e importado para `skin_temp_c`. Nome e unidade precisam deixar explícito que se trata de **delta**, não temperatura corporal absoluta. Não somar uma base arbitrária para fabricar uma medição absoluta.
- **HRV:** `hrv_ms` pode receber média de RMSSD ou `sleepHRV` por fallback. Preservar método, janela, agregação e origem; não pressupor equivalência com SDNN.
- **Zero versus ausência:** o agregador numérico genérico descarta valores não positivos. Isso merece tratamento específico para métricas nas quais zero é legítimo, como um índice ODI. Em outros pontos, o uso de `a or b` também pode trocar um zero válido pelo fallback.
- **PAI:** separar total e ganho diário. São grandezas diferentes, mesmo quando os dois campos compartilham a unidade de pontos.
- **VO2 máximo:** a seleção da última medição anterior ao dia precisa preservar a data da evidência. Repetir o valor não significa que houve uma nova avaliação diária.
- **Paginação:** há limites locais de 200 eventos, 300 registros de peso, 999 eventos por data e 1.000 registros de FC, conforme a rota. `cmd_run_history` faz uma chamada, sem laço cliente de paginação. Uma janela grande não comprova cobertura integral. O merge acumulado pode conservar dados de coletas anteriores, portanto esses limites não provam, sozinhos, perda no histórico atual.
- **Deduplicação:** `storage_utils.py:73–97` usa principalmente data ou timestamp, sem dispositivo/subtipo na chave. É uma hipótese concreta de colisão em uso multidispositivo, ainda não demonstrada nos dados examinados.
- **Proveniência:** a sincronização combina fontes. Um rótulo `source` da linha diária não substitui a origem individual de cada indicador, especialmente quando o mesmo wearable chega também por Google/Health Connect.

## 5. Informações adicionais que já podem ser recuperadas dos arquivos

| Informação | Evidência local | Entrega possível | Prioridade |
|---|---|---|---|
| HRV intranoite | 63.966 amostras internas | Curva temporal, cobertura, média/mediana e distribuição, mantendo RMSSD separado | Corrigir antes de usar |
| FC por minuto | 380 grades de 1.440 posições em `data_hr` | Série diária, distribuição e cobertura | Alta |
| BioCharge | 356.024 amostras internas | Curvas total/física/mental, início/fim e recuperação, quando válidos | Alta |
| Estresse | 361 envelopes `all_day_stress` | Curva, média, máximo e proporções por faixa | Alta |
| Sono detalhado | Campos `stage`, `odd_stage`, `ss`, `wc` | Hipnograma, score, despertares e eventos adicionais de sono | Alta; validar enumerações |
| Prontidão detalhada | Baselines de HRV/FC e componentes em readiness | Histórico da linha de base e composição do score | Alta, respeitando lacunas |
| PAI | 382 envelopes | Total, ganho diário e tempo/contribuição por zona | Média |
| Respiração | 241 envelopes com série codificada | Série noturna e cobertura, além da média atual | Média |
| Oxigenação noturna | ODI em 240 envelopes; 1.403 eventos OSA | Índices/eventos separados de SpO2 rotineira, com qualidade e duração | Média; sem inferir diagnóstico |
| Treinos resumidos enriquecidos | 1.068 itens, com `raw_json` preservado | Desnível, carga, efeito anaeróbico, potência e dinâmica, quando presentes | Alta |

No sono, havia `stage` não vazio e score não zero em 249 registros, contagem de despertares não zero em 222 e `odd_stage` não vazio em 30. Flags de suporte a cochilo não provam que um cochilo ocorreu. É necessário validar o mapeamento de estágios, a referência à meia-noite e a atribuição do episódio à data de despertar. O ZeppBridge oferece uma implementação concreta dessas estruturas. [Sono e FC de `band_data`](https://github.com/lingcang728/ZeppBridge/blob/34dc9fd55fedc4ceff00b55984f40717e353750e/src-tauri/crates/core/src/normalizer/band_items.rs).

Em readiness, componentes físico/mental válidos apareceram em apenas 11 envelopes cada. `afibScore` estava presente, mas sem valores não sentinela na amostra. **A presença de uma chave não comprova uma medição disponível.**

Nos resumos de treino, foram observados valores numéricos positivos de potência média, desnível acumulado, efeito anaeróbico, carga e comprimento de passada. Campos estruturados ou strings, como grupos de força, precisam de decodificação própria: uma contagem apenas numérica não permite classificá-los como ausentes.

## 6. O que exige ampliar as requisições

### Detalhes completos de treinos

O salto mais útil depois de aproveitar os arquivos atuais é buscar `/v1/sport/run/detail.json`, associado ao identificador/origem do treino. O ZeppBridge implementa GPS, FC, velocidade, distância, altitude, cadência, passada, potência e indicadores de dinâmica, além de voltas e parciais. Há também decodificação de séries de força, repetições e cargas, quando o payload contém essas estruturas. [Conector](https://github.com/lingcang728/ZeppBridge/blob/34dc9fd55fedc4ceff00b55984f40717e353750e/src-tauri/crates/core/src/connectors/zepp/mod.rs), [decodificador de detalhes](https://github.com/lingcang728/ZeppBridge/blob/34dc9fd55fedc4ceff00b55984f40717e353750e/src-tauri/crates/core/src/decoder/workout_detail/mod.rs), [força](https://github.com/lingcang728/ZeppBridge/blob/34dc9fd55fedc4ceff00b55984f40717e353750e/src-tauri/crates/core/src/decoder/workout_detail/strength.rs).

Não significa que todos os seus treinos tenham todos esses campos. A proposta é primeiro testar uma amostra por modalidade e depois completar o histórico em lotes, com fila de tentativas e cache por treino. Voltas registradas e parciais calculadas devem permanecer distintas.

### SpO2 além de `click`

A CLI local restringe o preset a `blood_oxygen/click`. O ZeppBridge consulta esse fluxo sem subtipo para incluir outras variantes e divide a coleta em janelas menores, com detecção de limite atingido. Isso justifica um teste comparativo entre o resultado atual e a consulta sem subtipo; ainda não foi executado na sua conta. [Implementação](https://github.com/lingcang728/ZeppBridge/blob/34dc9fd55fedc4ceff00b55984f40717e353750e/src-tauri/crates/core/src/fetcher/wellness.rs).

### Alimentação e nutrientes

O evento `Food`, sem `subType`, permite recuperar registros de alimentação quando existem no Zepp. O projeto `zepp-food-extractor` trabalha com itens/refeições, horários, quantidades, energia e macronutrientes, incluindo fibra quando presente. Isso abriria uma integração alimentar, não uma medição automática de consumo. [Projeto e modelo de extração](https://github.com/lcanis/zepp-food-extractor).

A superfície `events` local atualmente exige um subtipo; seria necessário permitir omiti-lo na rota apropriada. A consulta sem subtipo não deve ser confundida com enviar um subtipo inventado ou uma string vazia sem verificar como o cliente serializa os parâmetros. [Uso de `Food` no ZeppBridge](https://github.com/lingcang728/ZeppBridge/blob/34dc9fd55fedc4ceff00b55984f40717e353750e/src-tauri/crates/core/src/fetcher/wellness.rs).

### Recursos já previstos na CLI, mas não no coletor

`zepp_health.py:720–731` já contém presets para `LactateThreshold/summary`, `hrv_sdnn/real_data`, `DailyHealth/summary` e `Emotion/real_data`. O primeiro tem aplicação evidente em treinos, se o dispositivo gerar estimativas. Os demais devem começar como sondagens controladas: existência do preset não comprova conteúdo útil ou semântica suficientemente conhecida.

O comando `second-hr` apenas consulta o **manifesto de arquivos** de `second_heart_rate`. Para obter a série, faltam baixar os objetos e implementar seu formato. Mesmo uma série de BPM por segundo não equivale a intervalos RR ou ao sinal PPG bruto.

Outras extensões presentes no ZeppBridge incluem dispositivos associados e `Charge/insight_data`. São úteis para proveniência e interpretação do índice, mas devem ser incorporadas depois das séries principais. [Coleta complementar](https://github.com/lingcang728/ZeppBridge/blob/34dc9fd55fedc4ceff00b55984f40717e353750e/src-tauri/crates/core/src/fetcher/wellness.rs).

## 7. Comparação dos projetos pesquisados

| Projeto | O que agrega à análise | Aplicação recomendada e limite |
|---|---|---|
| [m4ary/zepp-health-cli](https://github.com/m4ary/zepp-health-cli) | Cliente Python da API privada; origem da abordagem local | Manter a base adaptada, incorporando recursos de forma seletiva; não substituir as salvaguardas locais pelo upstream bruto |
| [lingcang728/ZeppBridge](https://github.com/lingcang728/ZeppBridge) | Coleta oficial/privada, normalização, paginação, SQLite, exportação e decodificadores de treinos | Melhor referência técnica encontrada para evoluir a integração; validar cada contrato antes de portar |
| [Thejuampi/icu](https://github.com/Thejuampi/icu) | Cliente em Go com integração Zepp, séries de saúde e treinos | Referência independente de formatos e paginação; não exige migrar o backend para Go |
| [H3llK33p3r/zepp-fit-extractor](https://github.com/H3llK33p3r/zepp-fit-extractor) | Exportação de detalhes para FIT em Java/Kotlin | Boa referência de exportação esportiva; o README declara ausência de suporte a voltas e testes em um conjunto limitado de aparelhos |
| [rolandsz/Mi-Fit-and-Zepp-workout-exporter](https://github.com/rolandsz/Mi-Fit-and-Zepp-workout-exporter) | Exportação esportiva em GPX, GeoJSON e outros formatos | Alternativa de comparação para rotas e séries, sem prometer cobertura de bem-estar |
| [lcanis/zepp-food-extractor](https://github.com/lcanis/zepp-food-extractor) | Alimentação e nutrientes, snapshots e deduplicação | Melhor pista para uma nova categoria de dados; depende de registros alimentares existentes |
| [Baitinq/amazfit-cli](https://github.com/Baitinq/amazfit-cli) | CLI Python com métricas e resumos legíveis | Referência complementar; menor ganho marginal que completar os parsers atuais |
| [kikienrico/zepp-bridge](https://github.com/kikienrico/zepp-bridge) | Série densa de HRV, SQLite e integração com atalhos iOS | Confirma utilidade prática da série; não reproduzir o armazenamento de RMSSD como SDNN adotado pelo projeto |
| [n0Pnyk/zepp-health-analytics](https://github.com/n0Pnyk/zepp-health-analytics) | Indicadores e análises derivados | Ideias de apresentação; não é prova de novos sensores nem valida suas heurísticas fisiológicas |
| [kubulashvili/zepp-life-mcp](https://github.com/kubulashvili/zepp-life-mcp) | Consulta e organização de dados Zepp Life por ferramentas | Inspiração de arquitetura; Zepp Life não é intercambiável com Zepp/Amazfit em todos os fluxos |
| [sayed0am/unstrap](https://github.com/sayed0am/unstrap) | Aplicativo Android com comunicação BLE para Helio Strap | Alternativa local específica de hardware; seus scores próprios não devem ser equiparados aos do Zepp |
| [szajbergyerek/SmartWatchDataCollector](https://github.com/szajbergyerek/SmartWatchDataCollector) | Aplicativo/watchface e coleta periódica de sensores | Referência para coleta prospectiva; compatibilidade e permissões dependem do relógio/Zepp OS |
| [T4ASICK/amazfit-biodata-exporter](https://github.com/T4ASICK/amazfit-biodata-exporter) | Aplicativo Zepp OS e envio de métricas por HTTP | Opção para dados correntes; não resolve por si só histórico completo ou fila offline |
| [davidepalleschi/zepp2hass](https://github.com/davidepalleschi/zepp2hass) | Aplicativo no relógio e webhook para Home Assistant | Demonstra fluxo relógio → serviço local; instalar Home Assistant não é necessário para o objetivo atual |
| [Gadgetbridge — suporte Zepp OS](https://gadgetbridge.org/basics/topics/zeppos/) | Sincronização local de atividade, HRV, sono, SpO2, estresse e treinos, conforme aparelho | Opção para reduzir dependência da nuvem; verificar matriz do modelo e possíveis diferenças de índices proprietários |

O ZeppBridge foi examinado com referência ao commit `34dc9fd55fedc4ceff00b55984f40717e353750e`. No `Thejuampi/icu`, a referência observada foi `2c64862a0b1012beeeb696eac942867d39454895`. Os demais links apontam para projetos que podem evoluir após esta análise. A profundidade de revisão foi maior nos componentes do ZeppBridge e da integração local; a tabela não constitui auditoria completa de cada aplicativo.

## 8. API oficial, API privada e acesso direto ao dispositivo

### Canal oficial: útil, mas não substitui automaticamente o atual

O código atual do ZeppBridge implementa rotas oficiais de sono, FC, atividade diária/horária, esportes, detalhes esportivos, PAI e corpo/peso. Portanto, afirmações antigas de que essa integração oficial nunca oferece PAI ou peso já não descrevem essa implementação. [Código do canal oficial](https://github.com/lingcang728/ZeppBridge/blob/34dc9fd55fedc4ceff00b55984f40717e353750e/src-tauri/crates/core/src/official/fetch.rs).

Ao mesmo tempo, a documentação atual do projeto distingue o canal avançado para HRV, SpO2, estresse, readiness, Charge e carga de treino. Isso descreve as permissões e capacidades da integração examinada; não é uma matriz universal de todos os contratos possíveis da Zepp Open Platform. [FAQ atual](https://github.com/lingcang728/ZeppBridge/blob/34dc9fd55fedc4ceff00b55984f40717e353750e/docs/guides/faq.md).

O fluxo OAuth do aplicativo usa um intermediário do projeto para autorização/troca de tokens, enquanto os registros de saúde são buscados diretamente no Zepp pelo cliente, conforme FAQ e implementação examinadas. Criar OAuth próprio para o Longevidade exige verificar cadastro e escopos disponíveis; não se deve presumir que a aprovação de outro aplicativo seja transferível. [Cliente oficial](https://github.com/lingcang728/ZeppBridge/blob/34dc9fd55fedc4ceff00b55984f40717e353750e/src-tauri/crates/core/src/official/client.rs).

### Zepp OS e BLE: outras fontes, com outro custo operacional

A API oficial de `HeartRate` do Zepp OS documenta valor atual, FC de repouso, histórico diário por minuto e callbacks; recursos como AFib dependem da versão e do suporte do aparelho. Esses contratos não oferecem automaticamente PPG bruto ou intervalos RR. [Documentação oficial](https://docs.zepp.com/docs/reference/device-app-api/newAPI/sensor/HeartRate/).

O material oficial de exemplo mostra o caminho aplicativo no relógio → serviço no telefone → servidor HTTP. É uma arquitetura viável para coleta futura de sensores, porém não substitui um mecanismo de recuperação do histórico da nuvem. [Workshop oficial sobre dados de sono](https://github.com/orgs/zepp-health/discussions/276).

Gadgetbridge e Unstrap mostram caminhos BLE, mas a decisão depende do modelo, firmware, disponibilidade de pareamento e recursos efetivamente suportados. Não há motivo para trocar o aplicativo que sincroniza seu relógio antes de resolver as lacunas da integração atual.

## 9. O que o Reddit acrescentou — e o que não comprova

Os relatos foram usados para descobrir projetos, falhas e diferenças de comportamento, depois confrontados com código quando possível.

- **CLI e dados adicionais:** a discussão do `zepp-health-cli` aponta extração JSON, formas de obter autenticação e o projeto de alimentação. Ajuda na descoberta, mas não garante que um método de login funcione em toda região. [Discussão](https://www.reddit.com/r/amazfit/comments/1sp8bpz/export_your_zepp_amazfit_health_data_as_json_no/).
- **OAuth oficial:** o anúncio do ZeppBridge confirma a motivação para reduzir atrito de autenticação. Comentários antigos sobre cobertura e tráfego intermediado devem ser lidos junto do código/FAQ atuais, que evoluíram. [Discussão](https://www.reddit.com/r/amazfit/comments/1w8vw6w/zeppbridge_is_now_an_official_zepp_open_platform/).
- **Health Connect não tem comportamento uniforme:** em uma discussão sobre HRV do Helio Strap, o autor inicialmente relata ausência e depois edita a postagem informando solução após reconectar. Não é correto concluir que HRV nunca sai do Zepp por esse caminho. [Relato com atualização](https://www.reddit.com/r/amazfit/comments/1ry0xpz/exportingsyncing_hrv_data_from_helio_strap_to/).
- **Apple Health pode receber apenas uma amostra reduzida:** usuários relatam sincronização desigual de HRV entre aparelhos e aplicativos. Esse é um motivo para comparar a série da nuvem, não para afirmar compatibilidade universal. [Discussão](https://www.reddit.com/r/amazfit/comments/1uku596/zepp_app_now_finally_syncs_hrv_heart_rate/).
- **Exportação pela interface de privacidade oscila:** há falhas relatadas e respostas de outros usuários que conseguiram exportar. É um recurso auxiliar, não uma garantia operacional para a rotina automática. [Relato recente](https://www.reddit.com/r/amazfit/comments/1uw9pc5/issue_exporting_data_from_the_zepp_app/), [discussão histórica](https://www.reddit.com/r/amazfit/comments/mi1nj4/export_extra_data_heartrate_sleep_from_zepp/).
- **Série densa de HRV é viável, mas a semântica importa:** um projeto recente recupera a curva noturna do Helio Strap, porém declara gravar RMSSD no campo SDNN do Apple Health. Isso não deve ser reproduzido aqui. Na mesma conversa, uma interpretação de temperatura absoluta por BLE foi posteriormente qualificada pelo próprio participante como uma escala presumida, sem referência absoluta para conferência. [Discussão](https://www.reddit.com/r/AmazfitHelioStrap/comments/1waizkz/got_my_amazfit_helio_straps_full_overnight_hrv/), [README do projeto](https://github.com/kikienrico/zepp-bridge).
- **PPG bruto continua sem caminho comprovado nesta pesquisa:** a discussão encontrada não traz uma solução validada. Isso não prova impossibilidade; apenas não sustenta prometer essa extração. [Discussão](https://www.reddit.com/r/amazfit/comments/1k201fm/ppg_raw_data_available/).

## 10. Implementação recomendada para o Longevidade

### Etapa 1 — Integridade e contratos

Corrigir HRV temporal, formatos de FC/BioCharge, carregamento de estresse, zeros/sentinelas e nomenclatura térmica. Acrescentar fixtures sintéticas que preservem o formato real sem carregar identificadores ou medições pessoais. Cada fluxo deve declarar unidade, base temporal, método de agregação e marcadores de ausência.

Critérios de aceitação: amostras permanecem na data/hora correta; dia sem uso do aparelho não vira zero fisiológico; um score zero válido não vira ausência; formatos desconhecidos geram diagnóstico de qualidade sem inventar valor; os fallbacks ficam identificados.

### Etapa 2 — Persistência das séries e aproveitamento offline

Usar `health_data_points`, já existente em `src/longevidade/db/migrations.py:514–529`, como base candidata para pontos temporais. A tabela possui provider, tipo, origem, início/fim, registro, valor, unidade e `raw_json`. Revisar índices e custos antes de inserir centenas de milhares de pontos; estruturas como episódios de sono, rotas e séries de força podem exigir tabelas próprias.

Guardar por medição: dispositivo, fluxo/subtipo, horário original e normalizado, unidade, método, revisão do payload e qualidade. IDs devem ser determinísticos e deduplicar o mesmo dado que chega por rotas diferentes. `daily_metrics` continua útil como projeção agregada, preservando a proveniência de cada campo.

Completar a persistência de BioCharge, ODI, estatísticas de SpO2 e dados de sono, além de importar curvas. Na UI, distinguir contagem de envelopes, número de amostras válidas e cobertura temporal. Aplicar a invariante do projeto entre contadores, filtros e itens exibidos.

### Etapa 3 — Coleta complementar e completude

Adicionar detalhes de treinos, comparação de SpO2 sem `click`, alimentação e limiar de lactato. Fazer janelas pequenas, paginação/continuação e detecção explícita de resposta no limite. Separar capacidades: suportado com dados, suportado sem dados, indisponível, falha de autenticação e coleta incompleta.

Preservar snapshots suficientes para reprocessamento e manter retomada por fluxo. O ZeppBridge oferece referências para continuação de páginas e uma fila específica de detalhes esportivos; portar os conceitos para o Python existente é mais simples que adicionar um segundo aplicativo completo ao fluxo. [Paginação](https://github.com/lingcang728/ZeppBridge/blob/34dc9fd55fedc4ceff00b55984f40717e353750e/src-tauri/crates/core/src/fetcher/wellness.rs), [fila de detalhes](https://github.com/lingcang728/ZeppBridge/blob/34dc9fd55fedc4ceff00b55984f40717e353750e/src-tauri/crates/core/src/sync/details.rs).

### Etapa 4 — Reconciliação histórica controlada

Antes de qualquer ingestão massiva ou reconciliação real, executar o backup consistente exigido pelo projeto:

```powershell
.venv\Scripts\python.exe -m src.longevidade.backup create
```

Coordenar o processo com `src.longevidade.sync_lock.file_sync_lock` e a tarefa `Longevidade_DailySync`. Produzir primeiro uma comparação entre os valores recalculados e persistidos, incluindo origem por campo. Preservar outras integrações e não sobrescrever dados importantes sem a autorização aplicável.

Essa etapa não foi executada nesta análise. É especialmente importante para HRV: corrigir o código sozinho não demonstra que registros históricos previamente calculados ficaram corretos.

### Etapa 5 — Canais alternativos somente quando necessários

Avaliar OAuth próprio em paralelo às necessidades da API privada. Considerar BLE ou miniaplicativo quando houver um requisito concreto sem cobertura na nuvem. Manter o armazenamento de credenciais em keyring e a validação local de hosts; não copiar instruções de terceiros que reduzam essas proteções.

## 11. Validação realizada e limitações

Foram executados os testes focados existentes:

```powershell
$env:PYTHONPATH = ''
.venv\Scripts\python.exe -m pytest -q tests/test_zepp_normalization.py tests/test_zepp_data_integrity.py --tb=short
```

Resultado: **17 testes passaram**, com um aviso de depreciação relacionado ao TestClient/Starlette. Os fixtures de BioCharge examinados cobrem um formato diferente do payload real; portanto, o sucesso dessa suíte não invalida os defeitos reproduzidos nesta análise.

Também foram feitas inspeções estruturais dos JSONs e chamadas somente leitura de parsers, incluindo a reprodução sintética do deslocamento de HRV. Não foram executados todos os testes do projeto, comparação visual da interface, nova coleta na conta, instalação de aplicativos externos ou auditoria dos valores persistidos no SQLite.

Pontos que permanecem abertos:

- Disponibilidade real dos novos endpoints, escopos oficiais, firmware e campos por modalidade/dispositivo.
- Interpretação completa de formatos opacos, como parte de `Charge/stress_data` e arquivos de FC por segundo.
- Unidades e sentinelas de cada campo adicional de treino; não inferir por nome ou pela aparência do valor.
- Composição corporal: os 68 registros locais de peso examinados não demonstram gordura corporal ou massa muscular disponíveis. Não prometer esses dados apenas porque um projeto aceita campos semelhantes.
- AFib e outros indicadores especiais: campos vazios/sentinela não são medições clínicas. ODI, eventos OSA e scores de wearable também não estabelecem diagnóstico.
- Temperatura absoluta, PPG bruto e intervalos RR: nenhum caminho validado para a sua integração foi estabelecido nesta pesquisa.

**Recomendação final:** evoluir o coletor Python existente, usando o ZeppBridge como principal referência de formatos e completude. Corrigir e aproveitar o histórico bruto primeiro; ampliar endpoints depois. A quantidade de dados já presente justifica essa ordem sem exigir troca de aplicativo, dispositivo ou plataforma.
