# FASE 08 — RELATÓRIOS CLÍNICOS E ACABAMENTO

**RESOLVIDO** · Referência e2b81cc · [Matriz](MATRIZ_RASTREABILIDADE.md)

C22. DoctorBriefingModal, reports/doctor_briefing.py, doctor_briefing_pdf.py, briefing_context.py e testes de relatório.

**Dependências** — Hierarquia A, campos opcionais e tipografia disponível.

**Validação** — Provas em Carta e A4, tabelas curtas e longas, acentuação, cinza e paridade textual. Testar com mocks sem dados reais. Direção A. Conferir Carta e A4, cinza, paginação, valores ausentes, séries longas, igualdade textual com a fonte e privacidade.

**Risco** — Médio. Reverter apenas os arquivos do lote afetado a partir do diff revisado, sem tocar em dados, configurações ou alterações alheias.

## Sequência proposta

1. Criar casos sintéticos de unidade ausente, campo nulo, valores longos, caracteres acentuados e relatório de várias páginas. Conferir período, emissão, proveniência e privacidade.
2. Inspecionar PDF em Carta, A4 e tons de cinza. Conferir glifos, margens, cabeçalhos repetidos, referências e linhas quebradas.
3. Extrair texto e confrontar significado e campos com a origem e o Markdown. Arquivar saídas sintéticas comparáveis sem mudar conteúdo clínico.

<a id="c22"></a>

## C22 · PDF e Markdown

P1 · Fase 08 · RESOLVIDO · e2b81cc

**Descrição e evidência anterior** — [Ver](../../auditoria-visual/evidencias/consulta-1.png) · Glifo quadrado, referência “None - 40” no PDF, “—-40” no Markdown e unidade sem número. [Segunda página](../../auditoria-visual/evidencias/consulta-2.png) sem cabeçalho repetido. Leitura isolada insegura. H2/4/5

**Reprodução e causa** — O PDF concatenava unidades após a ausência, interpolava limites nulos e usava um emoji fora da Helvetica. As tabelas não repetiam o cabeçalho. VO2 Max era média no PDF e máximo no Markdown.

**Arquivos de referência** — `src/longevidade/reports/doctor_briefing_pdf.py:89–195` · `doctor_briefing.py:126` · `briefing_context.py:177–204` (linhas anteriores, caminhos relativos a frontend/src/components, App em frontend/src).

**Proposta** — Formatar ausências antes dos dois formatos. Fonte com cobertura verificada. Repetir rótulos, número de página, escopo e ressalva.

**Aceite** — 18 exames e 11 dias quebram em páginas legíveis. Sem None, unidade órfã ou glifo ausente. Mesma informação em tela, Markdown e PDF.

**Solução aplicada** — As funções briefing_metrics e briefing_lab_row atendem ao Markdown da prévia e ao PDF. Média e máximo de VO2 Max têm linhas distintas. Limites isolados recebem rótulos, zero permanece válido e a ausência de resultado não carrega a unidade. Mantidos os filtros de proveniência e a restrição anterior do PDF que deixa de fora a ficha de contatos do Markdown. Cabeçalhos, emissão, página e ressalva se repetem. Carta segue como padrão. A4 é opção interna do gerador.

**Testes e evidência posterior** — [Markdown sintético](evidencias/08/consulta.md) · [A4 em cinza](evidencias/08/a4.png) · [Carta em cinza](evidencias/08/carta.png). Três páginas por formato. Os PDFs de prova ficam locais conforme a regra de privacidade do Git. Extração via PDFium em tests/test_briefing_print.py com 18 exames, 11 dias, pergunta longa, valores ausentes e limites unilaterais. Ruff e 14 testes direcionados aprovados.

**Resultado e pendências** — C22 resolvido nos casos auditados. A prévia já consome Markdown. Sem alteração de interface ou de dados reais. Paridade conferida para métricas, referências e cobertura. Caracteres sem equivalente WinAnsi recebem código Unicode explícito. Revalidar em 09.

**Esforço e risco** — M·M. Dependência — Renderizador e [Markdown](../../auditoria-visual/evidencias/consulta-sintetica.md).

**Parada obrigatória** — Pedir autorização explícita antes de iniciar a fase 09.
