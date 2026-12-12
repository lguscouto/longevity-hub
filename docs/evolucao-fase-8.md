# Fase 8 — Fechamento técnico, implantação e reversão

12/12/2026 · Windows x64 · aplicação 2.5.0 · SQLite 29

A homologação local cobre o ciclo iniciado em `4174abc`. A versão da aplicação permaneceu igual durante o ciclo. Identifique a entrega pelo commit e pelo SHA-256 do arquivo de fontes. O escopo termina na preparação para implantação. O ambiente operacional, o agendador, o histórico e o padrão do Hub foram preservados.

## Entregas verificáveis

| Fase | Commit | Mudança e evidência |
| --- | --- | --- |
| 0 | `5450b12` | [Linha de base e inventário](evolucao-fase-0.md) de escritas e saídas de IA. |
| 1 | `2e3cc12` | [Privacidade](SECURITY.md) e testes de [prévia](../tests/test_ai_context_preview.py) e [contexto](../tests/test_ai_context_privacy.py). |
| 2 | `339f48a` | [Dia civil e pressão](evolucao-fase-2.md). Salvar só a pressão preserva peso e origem. |
| 3 | `b287ac2` | [Estado por fonte e restauração](evolucao-fase-3.md) com verificação de integridade e fotos. |
| 4 | `4b97a90` | [Origem por medição](evolucao-fase-4.md) para novas entradas. Efeito histórico apenas simulado. |
| 5 | `f57394d` | [N-of-1 exploratório](importacao-laudos-e-exportacao.md#histórico-e-experimentos), [planejamento](../tests/test_n_of_1_planning.py) e [comparações](../tests/test_n_of_1.py). |
| 6 | `db9c92b` | [CI Windows, acesso local, desempenho e ZIP](evolucao-fase-6.md). |
| 7 | `bbf6fb2` | [Revisão semanal, seleção do resumo e critérios do piloto](evolucao-fase-7.md). |
| 8 | Este documento | [Contadores por status](../frontend/e2e/biomarkers-navigation.spec.ts), [servidor isolado](../scripts/serve_synthetic_e2e.py) e ensaio de reversão. |

## Validação local

Uma cópia de `git archive` da Fase 7 recebeu os dois arquivos executáveis alterados nesta fase. Instalação em ambiente virtual novo com Python 3.14.6 e `backend/requirements-lock.txt`, mais `npm ci` com o lock do frontend. `pip check` e `scripts.check_app_version` passaram. Os testes Python usaram o ambiente de desenvolvimento com `PYTHONPATH=.;src`, arquivo de ambiente desativado e destinos descartáveis. As jornadas integradas usaram o ambiente novo sem instalação editável.

| Verificação | Resultado |
| --- | --- |
| Ruff e Pytest | 703 aprovados. Aviso de depreciação do TestClient. |
| Lint e TypeScript | Zero erros, 133 avisos de lint. |
| Vitest | 539 aprovados com `npm run test:run -- --maxWorkers=2`. Na execução simultânea com outras suítes, dois testes de App ultrapassaram 5 s. A repetição manteve o limite. |
| Design e build | Auditoria WARN dentro da referência. Build e fingerprint aprovados. Bundle principal de 534,02 kB acima do aviso de 500 kB. |
| Playwright funcional | 159 aprovados, um arraste exclusivo de desktop ignorado no projeto móvel. Mais 8 aprovados na execução separada dos novos filtros. |
| Contadores | Faixa ótima, normal, atenção, alerta e pendentes. Cada clique conferiu número e identidade dos cartões em 375 e 1280 px, claro e escuro, nos projetos Chromium e mobile. Inclui biomarcador direto e categoria adicional. |
| Visual | 24/24 no Windows, sem atualizar referências. |
| FastAPI integrado | HTML e JS servidos em loopback. Saúde autenticada com estado `ok`, banco conectado, versão 2.5.0 e esquema 29. Login, registro e releitura de peso, PDF com unidade original e download do resumo filtrado passaram. Duas medições de Hoje completaram as cinco verificações. |

O build e as cinco verificações integradas passaram com Node 26.13.0 e novamente com Node 24.24.0, a linha usada na CI. A instalação npm inicial usou Node 26.

A primeira instalação limpa retornou 503 na prévia de PDF. Ao limpar o ambiente, o servidor sintético retirava o caminho de importação do pacote do subprocesso. O servidor agora fornece apenas o diretório local `src` em `PYTHONPATH`. A prévia voltou a responder 200. O serviço operacional não foi iniciado.

Para reproduzir, use os [comandos de instalação e validação](development-and-validation.md) em uma cópia isolada. Em seguida, com o Python do ambiente virtual no PATH, rode em `frontend` os comandos `node scripts/build-freshness.mjs --check` e `npx playwright test --config=e2e/integrated.config.ts`. Use Chromium instalado e porta 3046 livre. O [fluxo integrado](../frontend/e2e/integrated.journey.ts) usa credenciais e dados sintéticos.

## Ensaio de reversão executado

1. Sob `file_sync_lock` em diretório temporário, inicializamos o esquema 29 e gravamos uma medição com origem e método. Criamos, verificamos e restauramos o pacote A em destino novo.
2. Gravamos uma segunda medição em outro dia e repetimos o ciclo no pacote B. A restauração A continha um dia e B continha os dois.
3. Em outro processo, carregamos o pacote Python de `4174abc` extraído pelo Git. Confirmamos a origem do módulo, inicializamos a restauração B com esse código e lemos os dois dias e origens pelo repositório anterior.
4. A versão continuou em 29, `PRAGMA integrity_check` devolveu `ok` e `PRAGMA foreign_key_check` não devolveu linhas. Conferimos valores, origem e método na restauração e na base sintética de origem. O ciclo não introduziu migração. O ensaio cobre leitura pelo código anterior, sem simular toda a interface antiga nem reativar integrações.

## Janela operacional após autorização

1. **Gustavo** decide o destino, a janela e a autorização de implantação. Publicação, alteração de banco e restauração operacional exigem decisões explícitas. Registrar commit em uso, candidato, hashes, configuração e versão do esquema antes da troca. Conservar instalação anterior e configurações protegidas. Usar diretórios separados para evitar misturar alterações locais.
2. **Operador** prepara dependências e build pelo lock fora da instalação ativa. Conferir versão e fingerprint. Agendar fora das execuções das 07h e 21h. Registrar o estado da tarefa `Longevidade_DailySync`, suspender disparos na janela autorizada, drenar gravações e parar o serviço. Conferir o caminho real do banco. Adquirir `file_sync_lock` junto desse banco com espera zero durante backup e troca. Se houver contenção, parar sem remover a trava.
3. Criar backup, verificar o ZIP e restaurar em destino isolado conforme o [guia operacional](operacao-backup-e-fontes.md). Conferir esquema 29, integridade, chaves estrangeiras, fotos, contagens e medições recentes. Guardar cópia protegida, inclusive das configurações externas ao ZIP. Qualquer divergência interrompe a troca. Outra versão de esquema exige avaliação e ensaio próprios.
4. Trocar apenas a instalação aprovada. Liberar o lock antes de iniciar em modo local com `run_app.bat --local`. Conferir HTML, JS, login, `/api/health`, versão, esquema, Hoje, origens e resumo. Restringir escritas aos fluxos autorizados. Registrar resultado e restaurar o estado original do agendador após validação. Conferir a próxima tentativa em Perfil → Integrações.
5. **Se falhar**, interromper novas escritas e repetir a coordenação da janela. Criar e verificar um segundo pacote com os dados mais recentes. Priorizar retorno ao código e build anteriores sobre dados compatíveis testados em cópia. Manter IA e sincronizações suspensas até revisar as proteções que a reversão retiraria. Repetir a validação antes de liberar o serviço.
6. **Se o banco estiver comprometido**, preservar original e pacotes. Comparar restaurações isoladas por data, campo, origem, método, unidades originais, anexos e alterações posteriores. Reconciliar inclusões, edições e exclusões em cópia com revisão de conflitos e autorização específica. Bloquear substituição enquanto houver perda potencial. Registrar destino, hashes, responsável e resultado da reversão.

## Decisões abertas

- **Gustavo** mantém o Hub 3.0 opcional até reunir quatro a seis semanas de evidências do [piloto](evolucao-fase-7.md), concluir a sessão manual com leitor de tela e decidir sobre a promoção.
- **Mantenedor** acompanha avisos de design, lint, bundle, TestClient e sensibilidade dos testes à concorrência. Estes limites são tolerados na homologação local. Reavaliar se houver regressão, crescimento do baseline ou falha reproduzível.
- **Gustavo e mantenedor** decidem sobre publicação e operação. Verificar CI hospedada, incluindo Linux, após envio autorizado. Acesso remoto, proxy, agendador real e integrações externas continuam fora da validação local. Qualquer reconciliação histórica permanece condicionada a autorização separada.
