# Fase 4 — Proveniência por medição e histórico

## Evidência por fonte

| Entrada | Evidência preservada |
| --- | --- |
| Google Health v4 | Ponto bruto e identidade do provedor quando disponível. O método e o dispositivo são associados aos pontos que contribuíram para cada campo. Um agregado com fontes de dispositivo distintas ou sem atribuição única conserva dispositivo desconhecido. A data civil informada pela fonte prevalece. O instante de medição é registrado quando há informação de tempo físico verificável. |
| Arquivos locais do Google Health | Valor projetável e hash do arquivo que forneceu o campo. Cobertura e identificação por dispositivo permanecem desconhecidas quando o arquivo só oferece valores diários. |
| Zepp | Amostras granulares disponíveis, método, dispositivo, versão do parser e referência ao snapshot. Quando o agregado não comprova a cobertura ou o instante, esses campos ficam desconhecidos. |
| Registro manual | Valor, data civil, origem Manual e protocolo quando presente. A regra de atualização parcial e o vínculo dos dois componentes de pressão são preservados. |
| Hevy, laudos e avaliações físicas | Cada domínio mantém seu contrato de origem e de identificação. Hevy fornece treinos. Laudos conservam valor e unidade originais. Avaliações conservam os próprios registros de composição. |

O Google Health distingue agregados por data civil de pontos por tempo físico e fornece metadados de dispositivo quando disponíveis. Um nome de dispositivo informado é um rótulo de origem. [Agregações do Google Health](https://developers.google.com/health/aggregate-data) · [Estrutura de DataSource](https://developers.google.com/health/reference/rest/v4/users.dataTypes.dataPoints#DataSource)

## Seleção das novas observações

1. Um valor preenchido antes desta política continua protegido. Uma correção manual prevalece sobre os candidatos automáticos. Um retry com a mesma identidade mantém o resultado e o horário de primeira ingestão.
2. Entre novos candidatos, uma observação sem indicação de baixa qualidade, invalidez ou indisponibilidade precede uma de qualidade baixa. Cobertura desconhecida continua explícita.
3. Para peso, gordura corporal, cintura, IMC e pressão arterial, a prioridade é Google Health v4, Zepp e arquivos legados. Para passos, sono, VFC, frequência cardíaca e demais métricas diárias importadas, a ordem é Zepp, Google Health v4 e arquivos legados. A prioridade resolve a projeção operacional. Comparações clínicas entre métodos continuam sujeitas às regras próprias de cada série.
4. A escolha dentro da fonte considera o método conhecido, a quantidade de pontos usados e o horário de medição disponível. Os empates restantes usam o identificador estável da observação. Nos passos do Google Health, o agregado do provedor é preferido. Quando só há pontos brutos, o fallback seleciona o grupo de origem com mais pontos distintos e aplica desempate estável.
5. O repositório arquiva candidatos e salva valor e proveniência selecionados na mesma transação. O valor zero observado é preservado. A falta de preenchimento permanece ausente. Os identificadores de pontos brutos ficam no armazenamento interno.

## Simulação isolada do histórico

Dois provedores foram simulados em 90 dias para cada métrica. O controle aplica a sobrescrita anterior na ordem Zepp → Google Health. A proposta aplica a precedência por campo aos candidatos sintéticos, incluindo dias com correções manuais e registros legados. Os conflitos foram construídos intencionalmente para exercitar a seleção.

| Métrica | Conflitos simulados | Mudanças de valor e de origem | Escolha por prioridade | Cobertura desconhecida | Manual protegido | Legado preservado |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Passos | 90 | 90 | 90 | 90 | 0 | 0 |
| Peso | 90 | 18 | 72 | 90 | 18 | 0 |
| VFC | 90 | 90 | 77 | 90 | 0 | 13 |

A proposta arquivou 514 candidatos. Inverter a ordem produziu os mesmos valores, origens, coberturas e contagem. A reimportação dos mesmos lotes produziu zero novas projeções. A suíte também cobre balança e relógio no mesmo dia, zero observado, diferença entre dia civil e dia UTC, pontos brutos já existentes e rollback após falha de proveniência. Os conflitos do histórico operacional continuam sujeitos a uma revisão separada.

Uma execução local mediu 236,4 ms no processamento do controle e 278,5 ms na proposta. A mediana de dez leituras de até 90 dias foi de 6,77 ms e 7,68 ms, respectivamente, usando a mesma API de leitura do repositório. As medidas incluem SQLite e preparação da projeção sintética. Elas representam uma amostra local, sem chamadas a provedores.

```powershell
$env:PYTHONPATH = '.;src'
$env:LONGEVIDADE_ENV_FILE = '0'
.venv\Scripts\python.exe -m scripts.simulate_daily_provenance --days 90
```

O ensaio usa bases temporárias próprias e não acessa dados operacionais. A fase reutiliza as tabelas existentes. A reversão do commit restaura a regra de código anterior, preservando os registros já gravados. Qualquer reconciliação real exige autorização específica, backup verificado e lock compartilhado.
