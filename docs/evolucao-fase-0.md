# Fase 0 — Preparação e linha de base

Referência de partida em 11/12/2026 · `4174abc`, versão `2.5.0`. A implementação das fases seguintes tem agora um [inventário de escritas e saídas de IA](evolucao-fase-0-inventario.md), cenários sintéticos repetíveis e medições para comparar o resultado antes e depois. A árvore de trabalho inicial tinha edições locais em `backend/app/main.py` e `docs/development-and-validation.md` e um arquivo não rastreado. Esses itens pertencem ao trabalho preexistente.

## Ensaios isolados

- **API e exportação.** [O benchmark](../scripts/benchmark_evolution_baseline.py) carrega a aplicação com FastAPI TestClient, configura o SQLite e os conectores em diretório temporário, desativa o arquivo de ambiente e substitui o cofre. O processo bloqueia resolução de nomes e subprocessos, além de bloquear conexões durante a medição.
- **Tela Hoje.** [O medidor de navegador](../scripts/evolution_browser_baseline.py) copia o código rastreado da aplicação, o catálogo de exercícios e o build local verificado para uma pasta descartável. Uvicorn usa uma porta reservada pelo sistema em loopback, com banco e sessão sintéticos, cofre em memória e sem credenciais herdadas. [O script Playwright](../scripts/evolution_browser_baseline.cjs) usa o JavaScript do build, lê a API real dessa instância e bloqueia páginas e recursos de outras origens.
- **Suíte Python.** A validação roda em um snapshot dos arquivos rastreados com os novos casos da fase. A fixture `client` isola SQLite e cofre. A cópia rastreada também mantém de fora o arquivo de ambiente e os snapshots operacionais que alguns caminhos dos conectores podem localizar na árvore ativa.

Os medidores removem seus diretórios temporários ao encerrar normalmente. A pasta `build/` é ignorada pelo Git. A reversão desta fase envolve apenas os scripts, os testes e estes documentos, pois os ensaios usam armazenamento descartável.

## Cenários de referência

| Cenário sintético | O que a Fase 0 verifica |
| --- | --- |
| Dia vazio, zero e pressão isolada | A API omite o dia sem registro, mantém zero observado e devolve os dois campos e a proveniência da pressão sem inventar passos. A exibição do dia só com pressão no painel Clássico continua caso de aceite da Fase 2. |
| Relógio e balança na mesma data | Os pontos brutos mantêm as duas fontes. A atribuição do relógio ao campo de peso na projeção diária é uma falha esperada e identificada para a Fase 4. |
| Hevy falha em uma execução agendada | O cenário simula sucesso nos demais provedores e retorno estruturado de erro do Hevy. O sucesso agregado indevido é uma falha esperada e identificada para a Fase 3. |
| Interrupção ao empacotar a foto no backup | Nenhum ZIP final aparece, a medição sintética continua intacta e uma nova tentativa gera um ZIP verificável. |

Os casos estão em [tests/test_evolution_baseline.py](../tests/test_evolution_baseline.py). Os dois `xfail` só são usados quando o defeito conhecido exato ocorre. Quando cada comportamento for corrigido, retire a condição de `xfail` e mantenha sua validação.

A suíte completa no snapshot terminou com **671 aprovados e 2 falhas esperadas**. O FastAPI TestClient emitiu um aviso de depreciação do transporte `httpx`. Ruff, a verificação de sintaxe do executor JavaScript e os seis carregamentos do ensaio no navegador também passaram.

## Medições de referência

### FastAPI e exportação

Python 3.14.6 no Windows, em processo, com autenticação e serialização reais. A amostra principal tem 91 dias sintéticos, 5.000 pontos brutos, 28 noites, um aquecimento por rota e 10 requisições medidas. As três rotas devolveram HTTP 200.

| Operação | Mediana | P95 por posição | Resposta |
| --- | ---: | ---: | ---: |
| `GET /api/metrics` para um dia | 14,317 ms | 15,378 ms | 2.315 bytes |
| `GET /api/dashboard/day` | 78,794 ms | 84,160 ms | 13.639 bytes |
| `GET /api/reports/measurements-export` | 53,991 ms | 69,064 ms | 45.791 bytes |

A exportação principal teve pico de **12.350.462 bytes** de alocações Python rastreadas em uma requisição separada e validou no ZIP a contagem de 91 dias e 5.000 pontos. Em uma amostra adicional com 100.000 pontos, a exportação levou **908,368 ms**, produziu um ZIP de 899.391 bytes e registrou pico de **231.701.170 bytes** de alocações rastreadas. Essa amostra adicional serve para medir volume e memória, sem estimar percentis. O `tracemalloc` mede alocações Python, sem representar a memória residente total.

### Hoje no navegador

Chrome 158.0.8127.109 em loopback, três contextos independentes por viewport. O ensaio lê a árvore ativa, que incluía a edição preexistente em `backend/app/main.py`. O relógio do navegador foi fixado em uma data sintética. O tempo começa na navegação e termina quando o total sintético de passos fica visível. A contagem inclui requisições à API iniciadas até esse ponto, inclusive sessão e widgets.

| Viewport | Tempos em ordem de execução | Requisições em ordem de execução |
| --- | --- | --- |
| 1280 × 800 | 1.042 ms, 294 ms, 266 ms | 18, 14, 14 |
| 375 × 667 | 290 ms, 267 ms, 283 ms | 14, 14, 14 |

Nos seis carregamentos, o navegador observou zero solicitações externas. O primeiro carregamento, em desktop, ocorreu logo após a subida do servidor. Uma repetição com outros testes rodando no mesmo host mostrou maior dispersão. Compare as próximas rodadas com a mesma ordem, carga e ambiente e registre a concorrência no host.

## Como reproduzir

Use o Python do projeto e as dependências já instaladas. Para o navegador, use um build atualizado e o Chrome instalado, ou omita `--channel chrome` se o Chromium do Playwright já estiver instalado. Execute na raiz:

```powershell
$env:PYTHONPATH = '.;src'
.venv\Scripts\python.exe scripts\benchmark_evolution_baseline.py --samples 10 --raw-points 5000
.venv\Scripts\python.exe scripts\benchmark_evolution_baseline.py --samples 1 --raw-points 100000
.venv\Scripts\python.exe scripts\evolution_browser_baseline.py --channel chrome --samples 3
```

O navegador verifica o fingerprint antes de medir. Se o build estiver desatualizado, execute `npm run build` em `frontend/` antes de repetir. Conserve os mesmos argumentos ao comparar resultados.

Para reproduzir os casos com Pytest, execute o bloco abaixo na raiz com o commit da fase no `HEAD`. A pasta nova em `build/` guarda a cópia rastreada, sem os arquivos locais de configuração e dos conectores.

```powershell
$phaseRoot = (Get-Location).Path.Replace('\', '/')
$phasePython = (Resolve-Path .venv\Scripts\python.exe).ProviderPath
$phaseDirectory = New-Item -ItemType Directory -Path ('build/phase0-tests-' + [guid]::NewGuid().ToString('N'))
$phaseArchive = Join-Path $phaseDirectory.FullName 'source.tar'
git -c "safe.directory=$phaseRoot" archive --format=tar --output=$phaseArchive HEAD
if ($LASTEXITCODE -ne 0) { throw 'Falha ao exportar o commit de referência.' }
tar.exe -xf $phaseArchive -C $phaseDirectory.FullName
if ($LASTEXITCODE -ne 0) { throw 'Falha ao extrair o snapshot.' }
Push-Location -LiteralPath $phaseDirectory.FullName
try {
    $env:LONGEVIDADE_ENV_FILE = '0'
    $env:PYTHONPATH = '.;src'
    & $phasePython -m pytest -q -rx --tb=short --basetemp synthetic-pytest tests/test_evolution_baseline.py tests/test_metrics_date_range.py tests/test_sync_all_api.py
}
finally { Pop-Location }
```

## Pontos de avanço

A Fase 1 pode usar o inventário para validar a revisão de contexto e a persistência mínima com um provedor simulado. A passagem entre fases depende do commit e da aprovação de Gustavo. Para o histórico de saúde, a regra aprovada é aplicar a nova proveniência aos próximos registros e estimar o efeito sobre o legado em simulação. Qualquer aplicação a dados reais segue autorização própria, backup verificado e lock compartilhado.
