# CODE_STYLE.md — Longevidade Hub (`v2.5.0`)

> Como o código Python e TypeScript/React é escrito e testado neste projeto.

---

## 1. Princípios Gerais

- **Simples antes de esperto:** seguir o padrão já usado no módulo antes de inventar abstrações novas.
- **Alteração mínima:** mexer somente no necessário para o pedido; não refatorar arquivos não relacionados sem necessidade.
- **Sem duplicação gratuita:** se duas rotas ou componentes compartilham a mesma lógica (ex.: `POST` e `PUT` em `/api/supplements/update`), extrair helper interno compartilhado.
- **Nunca mascarar falhas:** proibido `except: pass` ou `catch {}` silencioso; falhas precisam retornar erro estruturado ou registro sanitizado.
- **Idioma:** identificadores de código em **inglês** (`LongevityRepository`, `requestJson`, `isValidSleepRecord`); textos visíveis ao usuário, mensagens de validação e documentação em **português do Brasil (`pt-BR`)**.

---

## 2. Python (`src/longevidade/` e `backend/app/`)

- **Cabeçalho e tipagem:** usar `from __future__ import annotations` em novos módulos e anotar assinaturas com `typing` / `Optional` / `| None`.
- **Nomenclatura:**
  - Módulos, funções e variáveis: `snake_case` (`calculate_phenoage`, `get_db_path`).
  - Classes, dataclasses e schemas Pydantic: `PascalCase` (`LongevityRepository`, `LabRecordInput`).
  - Constantes: `UPPER_SNAKE_CASE` (`MAX_PAGES`, `OWNER_COOKIE`).
- **Organização:**
  - Routers em `backend/app/routers/` usam Pydantic v2 (`BaseModel`, `Field`), definem `operation_id` distintos se dois métodos HTTP apontarem para a mesma rota e delegam lógica clínica/persistência para `src/longevidade/`.
  - Acesso ao SQLite passa por `LongevityRepository` usando `_get_connection()` (`@contextmanager` com `PRAGMA foreign_keys = ON` e fechamento explícito para evitar file locks no Windows).
  - Algoritmos clínicos retornam estados explícitos (`missing_inputs`, `blocked_reference`, `invalid_biomarker_domain`) em vez de imputar defaults silenciosos.
  - Inserções em `lab_results` sempre preenchem `raw_value`/`raw_unit` originais além de `value`/`unit` normalizados via `longevidade.metrics.unit_conversion`.
- **Logs:** registrar apenas classes de exceção/estágios sanitizados; nunca registrar tokens, senhas ou dados clínicos brutos.

---

## 3. TypeScript & React (`frontend/src/`)

- **TypeScript estrito:** `strict: true` habilitado em [tsconfig.json](file:///e:/hermes/longevidade/frontend/tsconfig.json). Evitar `any`; se inevitável em fronteira externa, documentar o motivo.
- **Nomenclatura:**
  - Componentes React: `PascalCase` (`DerivedBiomarkersPanel.tsx`, `MetricCard.tsx`).
  - Hooks e utilitários: `camelCase` (`usePhysicalAssessments.ts`, `formatDataFreshness`).
  - Booleanos leem como pergunta (`isLoading`, `isSyncing`, `requiresPasswordChange`).
- **Componentes e UI:**
  - Reutilizar primitives de `components/ui/` (`Button`, `IconButton`, `Input`, `Select`, `Modal`, `Drawer`, `EmptyState`, `ErrorState`, `LoadingIndicator`, `ResponsiveDataTable`, `SourceTag`) e respeitar [DESIGN_SYSTEM.md](file:///e:/hermes/longevidade/docs/DESIGN_SYSTEM.md).
  - Tratar sempre os 4 estados (carregando, vazio, erro, dados) e preservar `no_data` vs `0` (`dataSemantics.ts`).
  - Toda view e componente novo deve ser validado nos temas `dark` e `light` e em `375px` e `1280px`.
  - Chamadas HTTP passam por `requestJson` em [api.ts](file:///e:/hermes/longevidade/frontend/src/lib/api.ts); nunca fazer `fetch` solto ignorando `!response.ok`.
  - Manter invariante contador KPI vs. itens exibidos ao filtrar em dashboards clínicos.

---

## 4. Comentários

- Comentam o **porquê** (restrição clínica, nuance de compatibilidade, proteção de concorrência), não o **quê**.
- Exceções ao Design System usam exclusivamente `// ds-exception: DSX-NNN` na linha ou imediatamente acima, registradas em [DESIGN_SYSTEM_EXCEPTIONS.md](file:///e:/hermes/longevidade/docs/DESIGN_SYSTEM_EXCEPTIONS.md).

---

## 5. Testes e Ferramentas de Qualidade

- **Backend (`pytest`):**
  - Sempre receber a fixture `client: TestClient` por parâmetro; **proibido** instanciar `TestClient(app)` no nível de módulo ([conftest.py](file:///e:/hermes/longevidade/tests/conftest.py)).
  - Toda correção de bug e regra de autorização/cálculo clínico exige teste isolado com dados sintéticos.
- **Frontend (`vitest` + `playwright`):**
  - Testes unitários ao lado do componente (`*.test.tsx` / `*.test.ts`).
  - Testes E2E e visuais em `frontend/e2e/` (baselines separados em `win32` e `linux`; nunca sobrescrever baselines sem revisão visual explícita).
- **Tooling ativo hoje:** `ruff check src backend tests` (`pyproject.toml`), `pytest`, `eslint` (`npm run lint` via [eslint.config.js](file:///e:/hermes/longevidade/frontend/eslint.config.js)), `tsc --noEmit`, `npm run audit:design-system`, `npm run test:run` e `npm run build` — todos integrados em [ci.yml](file:///e:/hermes/longevidade/.github/workflows/ci.yml).
- **Por decidir (próximos ciclos):** adoção opcional de `mypy` no backend, Prettier e redução progressiva das regras legadas ignoradas/em warning no baseline inicial de Ruff/ESLint e `audit-baseline.json`.

---

## 6. Checklist Antes de Concluir uma Tarefa

Na validação de instalação limpa, execute as [jornadas integradas](../frontend/e2e/integrated.journey.ts) com o ambiente dos locks, sem depender de instalação editável prévia. O [servidor sintético](../scripts/serve_synthetic_e2e.py) limpa o ambiente e define o `PYTHONPATH` do processo de leitura de PDF com o diretório `src` dessa mesma cópia. Confira também os [cinco filtros de biomarcadores](../frontend/e2e/biomarkers-navigation.spec.ts) em ambos os temas e larguras. [Resultados da Fase 8](evolucao-fase-8.md)

- [ ] `ruff check src backend tests` e `pytest` passando sem tocar `data/longevity.sqlite3` nem `keyring` real.
- [ ] `npm run lint`, `npm run typecheck`, `npm run test:run`, `npm run audit:design-system` (sem `FAIL`) e `npm run build` passando quando houver alterações no frontend.
- [ ] Sem arquivos alterados fora do escopo, sem `console.log` de depuração e com documentação canônica atualizada se houve mudança de contrato.
