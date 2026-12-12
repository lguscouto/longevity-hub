# Fase 6 · CI, acesso, desempenho e portabilidade

O job Windows de `.github/workflows/ci.yml` usa Python 3.14 e Node 24, instala os locks e verifica a versão do projeto. As três jornadas integradas rodam o FastAPI compilado em loopback com SQLite descartável, cofre em memória e diretórios de snapshots sintéticos. Elas cobrem login, registro e releitura de peso em Hoje, leitura e confirmação de um PDF sintético mantendo `5 mmol/L` como unidade original e download do resumo em PDF com seleção explícita. Os jobs Linux foram preservados.

O modo adotado para esta homologação é HTTP direto em loopback. Os testes existentes de autorização verificam cookies, reconhecimento de proxy confiável e restrições do proprietário e do personal. Respostas privadas autorizadas usam `no-store`. A fase não configura acesso remoto nem usa um proxy de produção. As metas e os pareceres do Personal ficam no perfil do navegador e iniciam vazios. A interface descarta exemplos antigos por ID e conserva os registros criados pelo usuário.

## Hoje

O painel exibe as métricas do dia assim que o perfil e a leitura diária chegam. As abas e os widgets carregam os dados complementares que exibem. No painel clássico, exames e experimentos saíram das chamadas iniciais. Glicemia e estimativas de idade seguem disponíveis nos widgets que precisam delas.

O benchmark automatizado usa o mesmo peso sintético, Chromium em loopback, três recargas por largura e 150 ms de atraso simulado para as rotas opcionais, nas duas versões. A primeira informação útil é o peso visível. As contagens incluem as chamadas da API até o navegador ficar ocioso.

| Largura | Chamadas antes → depois | Primeira leitura, mediana antes → depois |
| --- | ---: | ---: |
| 375 px | 14 → 12 | 489 → 549 ms |
| 1280 px | 14 → 12 | 396 → 352 ms |

Houve variação entre amostras e execução concorrente de outras suítes no host. O ganho de tempo no celular ficou inconclusivo. O teste demonstra a redução de chamadas e que a primeira leitura deixou de aguardar as rotas opcionais. O experimento não mede rede externa e não motivou um novo fracionamento dos bundles.

## Exportação de medições

O ZIP v1 preserva nomes dos arquivos, conteúdo JSON, campos do manifesto e a ordem dos registros. Uma transação de leitura cobre as contagens e a serialização. A geração usa um arquivo temporário fechado e removido após o envio. O servidor oferece `Content-Length` e só envia o ZIP depois de finalizá-lo. Se a transferência for interrompida, o ZIP parcial não passa na verificação de integridade. O teste de concorrência grava registros pela segunda conexão depois da contagem e confirma que o ZIP conserva os dados do primeiro snapshot. [Isolamento no SQLite](https://sqlite.org/isolation.html)

| Ensaio sintético com 12 mil pontos brutos, 91 linhas diárias e três amostras | Antes | Depois |
| --- | ---: | ---: |
| Pico de alocações Python por `tracemalloc` | 27,2 MiB | 0,62 MiB |
| Tempo mediano da requisição | 105,1 ms | 186,5 ms |
| ZIP transferido | 109.139 bytes | 103.211 bytes |

O tempo inclui geração e transferência no TestClient. O pico mede alocações rastreadas do Python, incluindo o transporte de teste. O uso de disco temporário e o tempo maior de geração são o custo observado da redução de memória. O teste de equivalência compara o JSON decodificado de todas as tabelas com a seleção usada no formato anterior.

## Reprodução

Com o backend e o frontend instalados pelos locks, execute a partir da raiz. Ative a venv antes de iniciar o Playwright para que o subprocesso encontre o Python instalado.

```powershell
. .venv/Scripts/Activate.ps1
$env:PYTHONPATH='.;src'
python -m scripts.check_app_version
python scripts/benchmark_evolution_baseline.py --samples 3 --raw-points 12000
Push-Location frontend
npm run build
npx playwright install chromium
npx playwright test --config=e2e/integrated.config.ts --grep-invert benchmark
npx playwright test --config=e2e/integrated.config.ts --grep benchmark --repeat-each 3
Pop-Location
```

Para reproduzir o antes no navegador, use o `dist` compilado no commit `f57394d`. Inicie `python -m scripts.serve_synthetic_e2e --frontend caminho-do-dist` em outra sessão e execute a medição com `LONGEVIDADE_E2E_EXTERNAL_SERVER=1`. Use o mesmo processo com o `dist` atual para o depois e evite outras cargas no host.

As jornadas integradas foram aprovadas no Windows local. A execução em runner GitHub hospedado depende da publicação do commit.
