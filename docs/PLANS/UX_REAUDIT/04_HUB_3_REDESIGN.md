# FASE 04 — VISÃO GERAL E REDESIGN DO HUB 3.0

**AGUARDANDO AUTORIZAÇÃO** · Referência 0303590837ac69981c083e1dce5c6f02f8a6119f · [Matriz](MATRIZ_RASTREABILIDADE.md)

C10–13. App, OverviewSection, DailyCheckinCard, MetricCard, DataConfidenceBadge, dashboard/*. Aplicar C como piloto reversível.

**Dependências** — Fases 1–3, mesma fonte e data nas vistas.

**Validação** — Dobra conforme C11, paridade entre modelos e check-in único. Testar carga lenta, permuta de módulos e retorno. Comparação de compreensão com clássico. Revalidar C12 nos cinco modelos. Preservar rascunho único e ações. Em 375×667 mostrar condição, confiança, primeiro motivo e sinais. Em 320, condição e motivo acima da barra.

**Risco** — Alto. Reverter apenas os arquivos do lote afetado a partir do diff revisado, sem tocar em dados, configurações ou alterações alheias.

## Sequência proposta

1. Rastrear montagem e rascunho do check-in. Mapear paridade de sinais, confiança e unidades em Clássico, Dia em foco, Tendências, Modular e Hub 3.0.
2. Revalidar [C12](03_COMPONENTES_NAVEGACAO.md#c12) em cada modelo. Aplicar somente a direção visual aprovada. Separar confiança da fonte e do modelo e identificar origem e data das metas.
3. Comparar densidade de controles, primeira dobra, continuidade e acesso aos detalhes em quatro combinações. Demonstrar reversão sem perda de informação. Manter padrão clássico.

<a id="c10"></a>

## C10 · Montagem do check-in

P1 · Fase 04 · AGUARDANDO AUTORIZAÇÃO · 0303590837ac69981c083e1dce5c6f02f8a6119f

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/checkin-375-light.png) · Em quatro aberturas o espaço inicial ficou vazio. Alternar para 7 dias mostrou o formulário sem nova consulta. Hipótese de montagem tardia do portal. H1/6

**Reprodução e causa** — Registro da auditoria. Reproduzir no checkout da fase e confirmar causa antes de editar.

**Arquivos de referência** — `App:226–250,1207,1230,1426` · `DailyCheckinCard` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Fixar o vínculo quando o destino montar. Preservar uma instância e rascunho ao trocar aba.

**Aceite** — Carga fria e quente exibem o mesmo formulário sem interação adicional. Nenhuma duplicação e nenhum salvamento em troca de período.

**Solução aplicada** — Nenhuma nesta etapa.

**Testes e evidência posterior** — Aguardam execução da fase.

**Resultado e pendências** — Sem conclusão técnica nesta etapa. Revalidar em 09.

**Esforço e risco** — M·A. Dependência — Suspense e ref do destino.

<a id="c11"></a>

## C11 · Hierarquia da Visão Geral

P1 · Fase 04 · AGUARDANDO AUTORIZAÇÃO · 0303590837ac69981c083e1dce5c6f02f8a6119f

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/overview-375-light.png) · Ações, data, janela e título antecedem recuperação. Indicadores começam fora da dobra. Leitura rápida exige rolagem. H6/8

**Reprodução e causa** — Registro da auditoria. Reproduzir no checkout da fase e confirmar causa antes de editar.

**Arquivos de referência** — `Header` · `HeaderUtilityActions` · `OverviewSection` · `App:1288` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Agrupar utilidades em Mais e manter acesso direto a data e Registrar. Logo abaixo, estado, confiança, sinais e pendências.

**Aceite** — Em 375×667, estado, confiança, primeiro fator e sinais legíveis sem rolar. Em 320, estado e motivo acima da barra. Todas as ações encontráveis por teclado.

**Solução aplicada** — Nenhuma nesta etapa.

**Testes e evidência posterior** — Aguardam execução da fase.

**Resultado e pendências** — Sem conclusão técnica nesta etapa. Revalidar em 09.

**Esforço e risco** — M·A. Dependência — Protótipo C e navegação atual.

<a id="c13"></a>

## C13 · Unidades e confiança

P1 · Fase 04 · AGUARDANDO AUTORIZAÇÃO · 0303590837ac69981c083e1dce5c6f02f8a6119f

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/overview-1280-light.png) · bpm, ms, rpm e % aparecem duas vezes. “Alta confiança (95.5%)” concorre com confiança baixa da prontidão. Metas fixas parecem pessoais. H2/4

**Reprodução e causa** — Registro da auditoria. Reproduzir no checkout da fase e confirmar causa antes de editar.

**Arquivos de referência** — `App:480–536` · `MetricCard:81` · `DataConfidenceBadge:70–86` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Um único formatador por valor. Nomear cobertura do dia e confiança do modelo. Identificar a espécie e a fonte da referência.

**Aceite** — Casos com e sem unidade geram uma unidade. Leitor identifica denominador, data, fonte e alcance de cada qualificador.

**Solução aplicada** — Nenhuma nesta etapa.

**Testes e evidência posterior** — Aguardam execução da fase.

**Resultado e pendências** — Sem conclusão técnica nesta etapa. Revalidar em 09.

**Esforço e risco** — M·M. Dependência — Unidades das propriedades e referência já aprovada.

**Parada obrigatória** — Pedir autorização explícita antes de iniciar a fase 05.
