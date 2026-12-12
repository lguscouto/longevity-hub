# Fase 7 · Revisão semanal e piloto do Hub 3.0

Em **Hoje → Modelo → Longevidade Hub 3.0**, o resumo destaca prontidão, sono e adesão registrada. As contagens usam os dias decorridos no fuso do perfil. A comparação de prontidão exige quatro dias compatíveis em cada semana. O sono usa noites de qualidade elegível. A adesão à meta de passos considera dias com medida e meta utilizáveis. Treinos de fontes diferentes podem representar a mesma sessão.

**Evidências por dia** mostra lacunas, notas fora da comparação e mudanças de dispositivo de sono quando a identidade está registrada. **Abrir dia** seleciona a data e leva o foco aos controles dos indicadores. O Markdown inclui as evidências. Uma mudança observada em torno da troca não permite atribuir a diferença ao dispositivo.

O calendário navega por mês ou ano independentemente do dia selecionado. A seleção muda com clique, toque ou Enter. Tab entra no calendário e as setas movem o foco entre os dias. Os botões anunciam a data, o estado do dado e a seleção. Cada dia tem alvo de 44 × 44 px. Nas telas históricas, os cartões de idade identificam que mostram as estimativas mais recentes e as datas de cálculo disponíveis. [Navegação por teclado do W3C](https://www.w3.org/WAI/ARIA/apg/practices/keyboard-interface/)

## Resumo para consulta

Habilite **Selecionar exames e eventos para o resumo**. Busque pelo nome ou pela chave do exame e filtre por intervalo inclusivo. Para uma coleta, use a mesma data no início e no fim. A prévia, a cópia e o PDF usam os itens selecionados e as perguntas informadas. Markdown e PDF exibem data de coleta, origem, cobertura e o método `doctor-briefing@2`. Uma alteração da seleção ou das perguntas invalida a prévia exibida.

Para uma futura revisão auditável, a proposta é anexar ao documento a versão das metas e um manifesto dos insumos. O manifesto teria data civil e fuso, identificadores dos registros incluídos, origem, versões registradas dos cálculos e valores usados. Registros legados podem ter lacunas de versão. Persistência, retenção, exclusão e eventual backfill ficam por decidir com o proprietário. Esta fase mantém o esquema SQLite.

## Protocolo do piloto

O Hub 3.0 fica opcional. A coleta começa na primeira semana completa em que o proprietário escolher usar o modelo. Revise ao fim de quatro semanas e estenda até seis se faltarem semanas completas por interrupção técnica ou ausência de uso. Registre evidências locais e voluntárias com os check-ins e o Markdown semanal existentes.

| Medida | Como registrar | Critério proposto antes da coleta |
| --- | --- | --- |
| Cobertura e lacunas | Dias decorridos, noites elegíveis e motivo da exclusão. Distinga ausência de medida, qualidade insuficiente e troca conhecida de dispositivo. | Quatro semanas completas registradas. Em pelo menos três, obter quatro ou mais noites elegíveis. Semanas com lacunas identificam seu denominador. |
| Troca de dispositivo | Marque a semana da troca e registre noites elegíveis e comparáveis antes e depois. Observe alterações na cobertura e no método. | Toda troca conhecida tem evidência ou limitação anotada. Quando faltam dados, o impacto fica indeterminado. |
| Tempo de check-in | Cronometre da abertura do formulário à confirmação da gravação, em pelo menos oito check-ins distribuídos pelo piloto. | Mediana de até 45 segundos. Registre pausas, retrabalho e falhas separadamente. |
| Utilidade e compreensão | Indique se a revisão ajudou a entender uma mudança. Escolha um destaque, explique seu denominador e abra um dos dias que o sustenta. | Resumo útil em pelo menos três das quatro primeiras revisões completas. Em pelo menos três revisões, explicar um destaque e localizar a origem sem ajuda. |

Considere promover o modelo somente com os critérios atingidos, revisão manual de acessibilidade no ambiente do usuário e aprovação explícita. Se as evidências forem inconclusivas, mantenha o Hub 3.0 opcional. Nesta fase a simulação valida os fluxos e os estados de dados. Os resultados de uso dependem da execução do piloto.
