# AGENTS.md — Diretrizes do Projeto Longevidade (`v2.5.0`)

> Regras operacionais obrigatórias para qualquer agente de IA ou desenvolvedor trabalhando neste repositório.

---

## 1. Antes de Escrever Código

### Leitura obrigatória base
Antes de analisar, planejar, modificar ou validar o projeto, leia integralmente:
- [README.md](README.md)
- [docs/development-and-validation.md](docs/development-and-validation.md)
- [docs/validacao-final-fase-7.md](docs/validacao-final-fase-7.md)

*(O relatório de análise inicial de 08/11/2026 foi removido em 12/11/2026; confirmações devem sempre ser feitas no código atual.)*

### Mapa de leitura por tipo de tarefa (Os 8 Ficheiros Canônicos)
- **Funcionalidade nova / escopo:** [docs/PRD.md](docs/PRD.md) e [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- **Telas, componentes e estilos:** [docs/DESIGN_SYSTEM.md](docs/DESIGN_SYSTEM.md) e [docs/DESIGN_SYSTEM_EXCEPTIONS.md](docs/DESIGN_SYSTEM_EXCEPTIONS.md)
- **Banco de dados, migrações e backup:** [docs/DATABASE.md](docs/DATABASE.md) e [docs/SECURITY.md](docs/SECURITY.md)
- **Endpoints, integrações e auth:** [docs/API.md](docs/API.md) e [docs/SECURITY.md](docs/SECURITY.md)
- **Padrão de código e testes (sempre):** [docs/CODE_STYLE.md](docs/CODE_STYLE.md)

---

## 2. Como Trabalhar

1. Dizer em poucas linhas o que vai mudar, em quais arquivos e como o projeto já resolve algo parecido.
2. Se mexer em esquema SQLite, migrações, autenticação/sessões, credenciais ou dados reais, confirmar antes com o usuário.
3. Fazer a alteração mínima que resolve o pedido, mantendo os padrões do módulo.
4. Executar as verificações aplicáveis da Seção 5.
5. Reportar com precisão o que mudou, o que foi testado e o que ficou pendente.

---

## 3. Regras Invioláveis (Nunca)

### Produto, Dados e Segurança
- **Preservar estado local e dados pessoais:** preserve alterações locais preexistentes e nunca apague ou altere `data/longevity.sqlite3`, fotos, `.env` ou entradas reais do cofre sem autorização explícita.
- **Anti-escopo:** não inventar funcionalidades listadas como proibidas em [docs/PRD.md](docs/PRD.md) (ex.: diagnóstico/prescrição médica automática, dados fictícios em produção).
- **Isolamento 100% interno:** nunca importar, ler ou depender de caminhos fora da raiz `e:\hermes\longevidade`.
- **Segurança:** nunca desligar `authorization_middleware`, testes, validações ou mascaramento de chaves, nem gravar segredos/dados clínicos reais em código, testes ou documentação.
- **Dependências:** não instalar novos pacotes sem informar quais e por quê.

### Testes e Isolamento Pytest / FastAPI
- **Fixture `client` obrigatória:** em `tests/`, sempre injete `client: TestClient` como parâmetro das funções que fazem requisições HTTP.
- **Proibido `TestClient(app)` global:** nunca instancie `client = TestClient(app)` no nível de módulo. O [tests/conftest.py](tests/conftest.py) gerencia o ciclo dos módulos (`_drop_backend_app_modules()`) e isola `LONGEVIDADE_DB_PATH`, `HERMES_HOME` e `keyring` em memória; instâncias globais quebram patches e podem vazar para arquivos reais.

### Salvaguardas Operacionais, Concorrência e Ingestão
- **Backup antes de ingestões em lote/reconciliações:** execute sempre antes:
  ```powershell
  .venv\Scripts\python.exe -m src.longevidade.backup create
  ```
- **Preservação de `raw_value` e `raw_unit`:** em qualquer inserção na tabela `lab_results`, nunca sobrescreva nem descarte a unidade original do laudo; preencha `raw_value`/`raw_unit` com a medição original e `value`/`unit` com a normalização via `longevidade.metrics.unit_conversion`.
- **Concorrência com o Agendador Windows:** a tarefa `Longevidade_DailySync` dispara `scripts/run_scheduled_sync.py` diariamente às 07:00 e 21:00; qualquer rotina de sincronização deve coordenar o acesso via `src.longevidade.sync_lock.file_sync_lock`.

### Frontend, KPIs e Build Obrigatório
- **Invariante Contador vs. Exibição:** em qualquer painel ou dashboard com cards de resumo / Hero Bar (ex.: Ótimo, Normal, Atenção, Alerta, Pendentes), filtrar por um status **deve** renderizar exatamente a mesma quantidade `N` exibida no contador.
- **Uniformidade de Categorias & Visibilidade:** nenhuma categoria em `metrics_by_category` pode ser silenciada por condicional hardcoded de status; séries longitudinais (`direct_biomarkers_series`) enriquecem cartões clínicos padronizados (`DerivedMetricCard`) sem rebaixar marcadores primários (como PCR-us, HbA1c, Testosterona) nem iniciar colapsadas sem justificativa técnica.
- **Temas e Viewports:** validar alterações visuais nos temas `dark` e `light` e nas larguras `375px` e `1280px`.
- **Rebuild obrigatório após alterações em `frontend/`:** sempre que qualquer arquivo em `frontend/` for criado, editado ou removido, execute antes de concluir:
  ```powershell
  cd frontend
  npm run build
  ```
  *(O servidor integrado na porta `8887` serve `frontend/dist` e só recompila automaticamente quando `dist` não existe.)*

---

## 4. Quando Parar e Perguntar

- O pedido contradiz algum dos 8 ficheiros canônicos.
- Há duas abordagens razoáveis com impacto relevante no produto, segurança ou estrutura de dados.
- Falta uma regra de negócio ou clínica (não inventar — registrar como **"Por decidir"**).

---

## 5. Comandos e Verificações

> No ambiente Windows local, limpe `PYTHONPATH` ou defina exatamente `.;src` no `pytest` para evitar colisão com pacotes externos do ambiente Hermes.

- **Aplicação integrada (`:8887`) / Dev (`:8886` + `:8887`):** `run_app.bat` / `run_app.bat --dev`
- **Configurar senha ou PIN do proprietário (local e remoto):** `.venv\Scripts\python.exe -m backend.app.access` (`--local-pin`)
- **Gerenciar contas do Portal do Personal:** `.venv\Scripts\python.exe -m backend.app.personal_access` (`list`, `create`, `reset-password`, `enable`, `disable`, `delete`)
- **Backup atômico:** `.venv\Scripts\python.exe -m src.longevidade.backup create`
- **Backend (Ruff + Pytest completo):**
  ```powershell
  $env:PYTHONPATH='.;src'
  .venv\Scripts\ruff.exe check src backend tests
  .venv\Scripts\python.exe -m pytest -q --tb=short
  ```
- **Frontend (executar em `frontend/`):**
  ```powershell
  npm run lint
  npm run typecheck
  npm run test:run
  npm run audit:design-system
  npm run build
  ```
- **E2E e Regressão Visual (executar em `frontend/`):**
  ```powershell
  npm run test:e2e -- --grep-invert "Comparação visual"
  npm run test:visual
  ```

---

## 6. Manter a Documentação Viva

Se uma mudança alterar tabelas/migrações, endpoints/auth, arquitetura, tokens/primitives ou convenções, atualize o ficheiro correspondente em `docs/` (`PRD.md`, `DESIGN_SYSTEM.md`, `ARCHITECTURE.md`, `DATABASE.md`, `API.md`, `SECURITY.md`, `CODE_STYLE.md`) **na mesma tarefa**.

---

## 7. Registro Obrigatório de Tempo

Ao concluir **qualquer** trabalho neste repositório (implementação, correção, auditoria, planejamento, testes, build ou documentação), é **obrigatório** registrar o tempo gasto em [docs/registro-de-tempo.md](docs/registro-de-tempo.md) **antes de encerrar a tarefa**:

1. Adicionar uma nova linha sequencial na tabela **"Entradas registradas"** da Seção 7 com `Data`, `Início`, `Fim` (`-03:00`), `Duração ativa` (descontando pausas `> 15 min`), `Ferramenta`, `Tipo`, `Escopo / Entregáveis`, `Commit / Refs`, `Acumulado Hub` e `Notas / Evidência`.
2. Atualizar o quadro **"Acumulado atual"** no topo do arquivo (sem dupla contagem com sessões paralelas).
3. Nunca apagar ou alterar linhas históricas já registradas; nunca gravar segredos ou dados clínicos no registro.
