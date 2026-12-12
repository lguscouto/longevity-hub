# Fase 2 — Registro manual, pressão e fuso civil

O seletor, o calendário de Hoje e o formulário usam a data civil do perfil. É possível alterar o fuso em **Perfil → Meu Perfil → Editar → Estilo de Vida**. O formulário sugere o dia em consulta e identifica a data de destino. Ao salvar, Hoje abre ou relê o dia gravado. O painel mostra a origem por campo e apresenta o horário da sincronização separadamente.

## Simulação do efeito no histórico

O ensaio usa registros sintéticos. O vínculo entre sistólica e diastólica é criado somente nos novos envios em que ambos os componentes chegam na mesma operação manual. A leitura do histórico preserva os valores, as datas e a proveniência existente.

| Cenário exercitado | Resultado esperado e verificado |
| --- | --- |
| Dia legado com 121 mmHg de sistólica e 76 mmHg de diastólica, sem referência comum | Dois componentes separados, com a origem conhecida de cada um. Uma pressão com apenas um componente também aparece. |
| Dia com peso da Zepp que recebe 118/76 mmHg pelo formulário | O par aparece com origem Manual. O peso e sua proveniência Zepp permanecem os mesmos. |
| Substituição posterior de um componente | O vínculo anterior deixa de valer. A outra medição de pressão e o peso conservam suas origens. |
| Dia vazio e dia com zero passos observados | O painel distingue ausência de dados de um valor medido igual a zero. |
| Navegador e perfil em fusos diferentes na virada do dia | O seletor, o registro e a validação do servidor seguem o fuso do perfil. A data histórica escolhida continua sendo a sugerida pelo formulário. |

Os testes da [API](../tests/test_metrics_date_range.py) verificam a persistência e a leitura consistente durante uma atualização concorrente. Os [testes de navegador](../frontend/e2e/task-flows.spec.ts) exercitam os temas claro e escuro em 375 e 1280 px. O [contrato de métricas](API.md) e a [proveniência](DATABASE.md) descrevem a referência do par. A fase não requer migração. Uma reversão do commit restaura a apresentação anterior e deixa legíveis os valores gravados durante sua vigência.
