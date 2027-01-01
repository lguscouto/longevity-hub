# Acesso e credenciais

O painel e o portal do personal têm sessões diferentes. O servidor exige sessão do proprietário nas APIs do painel e permite ao personal autenticado somente as leituras usadas pelo seu portal, incluindo fotos e ZIP. As sessões são persistidas no banco SQLite local (`auth_sessions`) por hash `SHA-256` — sobrevivem a reinícios do servidor, expiram ao fim do TTL e são revogadas em logout, desativação, exclusão ou troca/redefinição de senha. A interface volta à entrada se não conseguir revalidar a sessão, verificando periodicamente e ao retornar à aba.

## Preparar o acesso do proprietário

No computador que executa o servidor e com o mesmo usuário Windows que executará a aplicação, configure a senha no cofre do sistema:

```powershell
.venv\Scripts\python.exe -m backend.app.access
```

Digite e confirme uma senha de pelo menos 12 caracteres no terminal. A digitação não é exibida. A aplicação não cria essa senha automaticamente. Para substituí-la, execute o comando novamente; a alteração é uma ação administrativa local. O nome de usuário padrão é `owner` (ou o valor definido em `LONGEVIDADE_OWNER_USERNAME` no `.env`; confira o usuário ativo com `.venv\Scripts\python.exe -m backend.app.access --show-user`). Após iniciar, abra o endereço local informado pelo aplicativo e entre com o usuário configurado e a senha. O portal do personal continua acessível pelo link da tela de entrada.

Para configurar ou trocar o PIN de quatro dígitos no computador servidor, use:

```powershell
.venv\Scripts\python.exe -m backend.app.access --local-pin
```

O PIN de quatro dígitos é aceito tanto em acesso local (loopback, ex.: `http://127.0.0.1:8887`) quanto em acesso pela rede local ou remoto (HTTP/HTTPS), e a sessão aberta com PIN permanece válida em ambos os contextos. O cofre mantém a senha principal (≥ 12 caracteres) e o PIN em entradas separadas. **Nota de segurança:** por ter apenas 4 dígitos (`10.000` combinações), o uso do PIN em acesso externo oferece proteção menor do que a senha forte (apoiando-se no limite de 8 tentativas/minuto por IP e PBKDF2); ao expor remotamente, prefira VPN/rede confiável e/ou HTTPS.

O iniciador compara as fontes com a identificação gravada no build e recompila o frontend quando necessário. Para reinstalar as dependências a partir dos locks, use explicitamente `run_app.bat --update`; essa opção executa `npm ci` e pode substituir a pasta `node_modules`.

## Contas do Portal do Personal Trainer

O Portal inicia com metas e pareceres vazios. Os exemplos antigos gerados pela interface são descartados pelos IDs originais e os registros do usuário são preservados. O navegador guarda esses dados por origem e perfil, sem sincronização entre dispositivos nem separação por conta dentro do mesmo perfil do navegador.

Novas instalações não criam nenhuma conta de personal automaticamente. O proprietário gerencia as contas pela interface (**Perfil → Acessos**) ou pela CLI administrativa local:

```powershell
.venv\Scripts\python.exe -m backend.app.personal_access list
.venv\Scripts\python.exe -m backend.app.personal_access create --username coach.silva --name "Coach Silva" --force-change
.venv\Scripts\python.exe -m backend.app.personal_access reset-password --username coach.silva --force-change
.venv\Scripts\python.exe -m backend.app.personal_access disable --username coach.silva
.venv\Scripts\python.exe -m backend.app.personal_access enable --username coach.silva
.venv\Scripts\python.exe -m backend.app.personal_access delete --username coach.silva
```

Quando uma conta estiver marcada para troca obrigatória (`must_change_password`), o primeiro login exige escolher uma senha nova de pelo menos 12 caracteres antes de liberar os dados. Essa troca inicial só é aceita em loopback ou com sessão do proprietário autenticada. Trocar ou redefinir a senha revoga imediatamente as sessões ativas do personal; desativar ou excluir a conta também revoga todas as sessões.

## Acesso remoto, URL pública e proxy

O servidor aceita acesso remoto por HTTP ou HTTPS autenticado com usuário + senha forte (≥ 12 chars) ou com o PIN de 4 dígitos configurado via `--local-pin` (ciente do padrão de segurança reduzido ao usar PIN externamente). Para gerar corretamente o link compartilhável `#personal` e liberar a origem no CORS automaticamente, configure `LONGEVIDADE_PUBLIC_URL` no `.env` (por exemplo `http://seu-servidor:8887` ou `https://saude.seudominio.com`). Caso opte por terminação TLS em proxy reverso, inclua somente os IPs dos proxies confiáveis em `LONGEVIDADE_TRUSTED_PROXIES`, separados por vírgulas; o proxy deve encaminhar `Host` e definir `X-Forwarded-Proto`. A aplicação ignora cabeçalhos encaminhados para os demais IPs.

Execute Uvicorn com `--no-proxy-headers`, como no `run_app.bat`, para impedir que um intermediário não configurado reescreva o esquema ou endereço antes da verificação da aplicação. A configuração de proxy, certificado, roteador e produção não é alterada pelo projeto. Teste o acesso HTTPS real no ambiente em que o servidor será usado antes de disponibilizá-lo remotamente.

O callback OAuth permanece público e valida o parâmetro de estado. O webhook Google exige segredo configurado em `GOOGLE_HEALTH_WEBHOOK_SECRET` ou `GOOGLE_HEALTH_ENDPOINT_AUTH`, ou assinatura criptográfica válida para notificações; o handshake exige o segredo. Sem esses controles o webhook rejeita a solicitação.

## `.env` na raiz do projeto

Para centralizar segredos e parâmetros de integrações seguindo o padrão 12-Factor, copie o modelo versionado na raiz do repositório:

```powershell
Copy-Item .env.example .env
```

O arquivo `.env` é carregado automaticamente na inicialização do backend, do pacote `longevidade` e dos scripts CLI/agendados (via `src/longevidade/env.py`) e permanece ignorado pelo Git (`.gitignore`).

- **Variáveis suportadas:** Zepp (`ZEPP_APP_TOKEN`, `ZEPP_USER_ID`, `ZEPP_HOST`, `ZEPP_TIMEZONE`), Hevy (`HEVY_API_KEY`), Copiloto de IA (`OPENROUTER_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`), Google Health OAuth/Webhooks (`GOOGLE_HEALTH_CLIENT_ID`, `GOOGLE_HEALTH_CLIENT_SECRET`, `GOOGLE_HEALTH_REDIRECT_URI`, `GOOGLE_HEALTH_WEBHOOK_SECRET`, `GOOGLE_HEALTH_ENDPOINT_AUTH`, entre outras) e rede/acesso (`APP_TIMEZONE`, `LONGEVIDADE_DB_PATH`, `LONGEVIDADE_OWNER_USERNAME`, `LONGEVIDADE_PUBLIC_URL`, `LONGEVIDADE_ALLOW_LAN`, `LONGEVIDADE_CORS_ORIGINS`, `LONGEVIDADE_TRUSTED_PROXIES`).
- **Ordem de precedência:** variáveis já definidas no ambiente do processo ou no `.env` → cofre do sistema (`keyring`) → arquivos legados (`config.json`, `*_token.json`). Gravações feitas pela interface web continuam indo para o cofre do sistema, sem gravar segredos em texto simples.
- **Senhas de acesso:** as senhas do proprietário e do personal não devem ser colocadas em `.env`; permanecem exclusivamente como hashes no cofre do sistema via `backend.app.access`.

## Cofre e arquivos legados

Novas credenciais Google Health, Zepp e Hevy são gravadas no cofre do sistema; falha no cofre não deve resultar em gravação de novas credenciais em texto simples. Os arquivos legados continuam disponíveis para leitura e não são removidos automaticamente. O cofre deve estar acessível ao mesmo usuário que executa a sincronização agendada.

Para preparar uma cópia reversível de um arquivo legado, primeiro inspecione o resultado sem aplicar:

```powershell
.venv\Scripts\python.exe -m scripts.migrate_legacy_credentials google CAMINHO_DO_ARQUIVO
.venv\Scripts\python.exe -m scripts.migrate_legacy_credentials zepp CAMINHO_DO_ARQUIVO
.venv\Scripts\python.exe -m scripts.migrate_legacy_credentials hevy CAMINHO_DO_ARQUIVO
```

Adicione `--apply` ao comando escolhido para copiar a credencial ao cofre. A ferramenta não sobrescreve uma entrada existente e preserva o arquivo original. Para Google, informe o caminho de token configurado para a aplicação, pois ele identifica a entrada no cofre. A reversão exige uma decisão explícita sobre a entrada no cofre; não apague arquivos sem verificar o acesso e o backup.
