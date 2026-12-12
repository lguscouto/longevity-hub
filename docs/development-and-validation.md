# Desenvolvimento, execução e validação

## Instalação e execução

No Windows, use Python 3.14 x64 e Node 24. O lock do backend fica em `backend/requirements-lock.txt` e o frontend usa `frontend/package-lock.json`.

```powershell
py -3.14 -m venv .venv
.venv/Scripts/python.exe -m pip install -r backend/requirements-lock.txt
$env:PYTHONPATH='.;src'
.venv/Scripts/python.exe -m scripts.check_app_version
Push-Location frontend
npm ci
npm run build
Pop-Location
```

`run_app.bat` inicia a aplicação integrada na porta 8887. O modo `--dev` usa Vite na porta 8886. O lançador verifica o fingerprint e recompila quando necessário. Após editar o frontend, execute `npm run build` antes de subir o FastAPI diretamente.

### Diretriz de Temas & Validação Visual

> [!IMPORTANT]
> **Regra Obrigatória para Novos Componentes**: Todo novo componente visual deve ser validado nos temas escuro e claro. A preferência é persistida em `localStorage` na chave `longevity-hub-theme` com suporte a `dark` e `light`.

### Executar testes automatizados

Use um checkout de teste e defina um destino SQLite descartável antes de importar a aplicação. A fixture `client` usa banco, cofre em memória e snapshots dos conectores próprios de cada teste. Execute `npm run test:run`, `npm run test:e2e -- --grep-invert "Comparação visual"` e `npm run test:visual` a partir de `frontend`.

O job Windows instala os dois locks, verifica a versão e executa as jornadas integradas com Chromium e FastAPI real em loopback. Os jobs Linux continuam com sua configuração. [Reprodução e medições da Fase 6](evolucao-fase-6.md)

## Validações executadas nesta revisão

| Comando | Resultado |
|---|---|
| `PYTHONPATH='' .venv/Scripts/python.exe -c "import fastapi, pydantic, numpy, pandas, scipy"` | Sucesso. |
| `cd frontend && npm run build` | Sucesso; 2.283 módulos transformados; aviso de bundle JS principal acima de 500 kB. |
| `PYTHONPATH='' .venv/Scripts/python.exe -m pytest -q tests/test_ai_provider.py tests/test_db.py tests/test_n_of_1.py tests/test_phenoage.py` | `6 passed in 4.00s`. |

## Benchmark da prontidão diária (2026-11-29)

O benchmark foi executado contra uma cópia SQLite consistente do banco operacional, sem alterar o banco original. A cópia contém 1.392.092 linhas em `health_data_points`; foi migrada de `user_version=28` para `29`, e `PRAGMA quick_check` retornou `ok`.

| Verificação | Resultado |
|---|---|
| `GET /api/dashboard/day?date_ref=2026-11-29`, via FastAPI `TestClient`, incluindo autenticação, execução da rota e serialização JSON | 30 requisições após aquecimento; mediana 0,226 s; p95 por nearest-rank 0,276 s; máximo 0,282 s; resposta HTTP 200 de 13.392 bytes. |
| Rota executada diretamente contra o banco operacional v29 após o reinício do servidor | 10 leituras; mediana 0,262 s; p95 por nearest-rank 0,311 s; esta medição inclui a rota e o acesso real ao SQLite, mas não a camada ASGI/autenticação. |
| Equivalência da resposta | O payload serializado foi igual ao da leitura ampla anterior, no mesmo banco copiado e na mesma data. |
| Linhas granulares consultadas | 122.558 na leitura ampla contra 18.048 com janelas de sono delimitadas (-85,3%); o histórico civil de 90 dias permanece intacto. |
| Plano SQLite | `SEARCH ... USING INDEX idx_zepp_series_window` com faixa em `provider`, `data_type` e `start_time`. |
| Custo físico medido no clone | +178.454.528 bytes (~170,2 MiB) para criar o índice. |

A meta p95 de até 1 s foi atendida neste benchmark local de API. Isso não mede renderização no navegador, rede física nem concorrência; o resultado é uma amostra controlada de 30 requisições na cópia local, não uma medição contínua de produção.

As verificações de implementação desta etapa passaram: `23 passed` nos testes direcionados de dashboard, janelas temporais e migrações; Ruff sem apontamentos nos arquivos alterados; `git diff --check` sem erros de whitespace. O build frontend também concluiu com 2.673 módulos transformados; permanece um aviso do Vite para o chunk principal de 526,93 kB.

## Cache do frontend integrado

O backend envia `Cache-Control: no-store` para `/` e `/index.html`, pois o HTML aponta para bundles Vite com nomes versionados por hash. Isso evita que o navegador reutilize um ponto de entrada antigo após um rebuild; os assets versionados continuam servidos normalmente. Se uma aba já estiver aberta durante a atualização, faça uma recarga completa uma vez para descartar os módulos antigos em memória.

## Estratégia de testes

Use `LONGEVIDADE_ENV_FILE=0`, `PYTHONPATH=.;src` e um diretório de teste para `LONGEVIDADE_DB_PATH` e `HERMES_HOME` antes de rodar a suíte completa no Windows. A fixture `connector_snapshots` redireciona as leituras dos conectores do cliente HTTP para diretórios vazios criados em `tmp_path`. Preencha apenas os snapshots que o teste precisa exercitar.

## Checklist antes de um commit

```bash
# 1. estado de trabalho
git status --short

# 2. backend seguro/isolado
PYTHONPATH='' .venv/Scripts/python.exe -m pytest -q \
  tests/test_ai_provider.py tests/test_db.py tests/test_n_of_1.py tests/test_phenoage.py

# 3. frontend
cd frontend && npm run build

# 4. retorne à raiz e valide diff
git diff --check
git diff --stat
```

Além dos testes automáticos, confirme manualmente em http://127.0.0.1:8011:

- leitura do dashboard sem valores fictícios relevantes;
- importação Zepp/Google somente com fontes disponíveis;
- criação e exclusão de lote de exames em banco de teste/cópia;
- persistência de suplemento, auditoria e conformidade;
- IA somente com uma chave de teste autorizada e sem registrar segredos em logs;
- geração do Doctor Briefing.

## Rebuild e tamanho do bundle

O build de produção de 2026-11-29 concluiu com:

```text
dist/assets/index-x7Ap0tEa.js   526.93 kB │ gzip: 147.00 kB
```

O Vite alertou que o chunk excede 500 kB. Não quebra o build, mas é um candidato futuro a code splitting por aba/modais pesados.

## Convenções práticas

- Não versione bancos SQLite, tokens ou arquivos `frontend/dist`.
- Não use dados reais em testes, screenshots ou fixtures.
- Preserve o comportamento offline/local: integrações com LLM só devem ser acionadas por intenção explícita do usuário.
- Atualize `HERMES.md` e os documentos técnicos quando alterar API, esquema, fluxo de dados ou processo de execução.
