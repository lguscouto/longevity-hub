# SECURITY.md — Longevidade Hub (`v2.5.0`)

> Controles reais de acesso, proteção de dados de saúde, cofre de segredos e dívidas de segurança mapeadas para o próximo nível.
>
> **Guia operacional complementar:** [acesso-e-credenciais.md](file:///e:/hermes/longevidade/docs/acesso-e-credenciais.md).

---

## 1. Contas e Sessões

- **Proprietário (`backend/app/access.py`):**
  - Usuário configurável via `LONGEVIDADE_OWNER_USERNAME` (padrão seguro: `owner`; verifique seu `.env` local caso utilize outro nome de login).
  - Credencial principal: senha ≥ 12 caracteres armazenada como hash `PBKDF2-HMAC-SHA256` (`600_000` iterações + salt 16 bytes) no cofre do sistema (`service="longevidade-hub"`, `owner-password-hash`), configurada via `.venv\Scripts\python.exe -m backend.app.access`.
  - PIN opcional (`--local-pin`, 4 dígitos, `owner-local-pin-hash`, `PBKDF2-HMAC-SHA256` `600_000` iterações): aceito tanto em HTTP loopback quanto em acesso remoto (HTTP/HTTPS). Sessões abertas com PIN (`is_local_pin = 1` em `auth_sessions`) são aceitas em acesso local e remoto, mantendo o limite de `8 tentativas/min` por IP em `/api/owner/login` e o cookie `HttpOnly` + `SameSite=Strict` (`Secure` em HTTPS). **Atenção:** habilitar PIN de 4 dígitos (`10.000` combinações) externamente reduz o padrão de segurança frente à senha forte de ≥ 12 caracteres; quando expor fora da rede local, recomenda-se VPN/rede confiável e/ou TLS/HTTPS.
  - Cookie: `longevidade_owner` (`HttpOnly`, `SameSite=Strict`, `Secure` quando HTTPS, TTL `12 horas`), persistido em SQLite na tabela `auth_sessions` via hash `SHA-256`.
- **Personal Trainer (`backend/app/routers/personal_auth.py`):**
  - Contas na tabela `personal_trainer_accounts` com `PBKDF2-HMAC-SHA256` (`600_000` iterações + upgrade transparente de hashes legados de `100_000` iterações após login válido). Sem seed automático de conta ou senha padrão em novos bancos.
  - Cookie `longevidade_trainer` (`HttpOnly`, `SameSite=Strict`, TTL `30 dias`) ou header `X-Personal-Token` / `Authorization: Bearer`, igualmente persistido em `auth_sessions` com hash `SHA-256`.
  - Troca obrigatória da senha inicial (`must_change_password` / `requires_password_change`): bloqueia leitura de dados até trocar; troca inicial remota é recusada com `403` salvo se feita pelo proprietário autenticado. Desativar a conta, excluí-la ou trocar/redefinir senha revoga imediatamente as sessões em `auth_sessions`.
  - Administração pelo proprietário via CLI (`python -m backend.app.personal_access`) ou UI (**Perfil → Acessos**, endpoints `/api/personal/accounts*`).
- **Regra absoluta:** identidade e papel vêm exclusivamente da sessão validada no servidor (`auth_sessions`) por `authorization_middleware` — nunca de parâmetros enviados pelo navegador.

---

## 2. Permissões e Proteção de Transporte

Respostas das rotas privadas autorizadas recebem `Cache-Control: no-store`, inclusive laudos, fotos, arquivos ZIP e relatórios. Metas e pareceres do Portal do Personal usam o armazenamento local do perfil do navegador, compartilhado por contas que abram a mesma origem nesse perfil. [Acesso e credenciais](acesso-e-credenciais.md)

- **Middleware global (`authorization_middleware`):** bloqueia qualquer rota `/api/*`, `/docs`, `/redoc` e `/openapi.json` sem sessão válida (exceto as 9 rotas explícitas de auth, `/api/google-health/callback` e `/api/google-health/webhook`).
- **Escopo do Personal:** restrito por regex em `_TRAINER_GET` a `GET` somente leitura em `/api/labs` e endpoints de leitura/fotos/ZIP de `/api/physical-assessments`. Qualquer mutação ou outra rota retorna `401`.
- **Transporte HTTP/HTTPS e PIN (`secure_transport`):** acesso com usuário e senha forte ou com o **PIN de 4 dígitos** (e sessões geradas por PIN) é permitido via HTTP ou HTTPS em acesso local e remoto para viabilizar o uso self-hosted. Cabeçalhos `X-Forwarded-Proto` continuam confiados apenas quando o IP do peer estiver em `LONGEVIDADE_TRUSTED_PROXIES`, e Uvicorn roda com `--no-proxy-headers`.
- **Proteção CSRF/Origin:** mutações (`POST`/`PUT`/`PATCH`/`DELETE`, exceto webhook público) que enviam cabeçalho `Origin` devem bater exatamente com esquema + `Host` efetivos (`403` caso contrário).
- **CORS e URL pública (`LONGEVIDADE_PUBLIC_URL`):** controlado por `DEFAULT_LOCAL_ALLOWED_ORIGINS`, origem de `LONGEVIDADE_PUBLIC_URL`, `LONGEVIDADE_CORS_ORIGINS` (recusa wildcard `*`) e `LONGEVIDADE_ALLOW_LAN`. O link compartilhável `#personal` preserva o protocolo configurado sem downgrade `https: -> http:`.

---

## 3. Segredos e Variáveis de Ambiente

- **Precedência de leitura (`src/longevidade/env.py` + `secrets_store.py`):**
  1. Variáveis do processo / `.env` (ignorado pelo Git, modelo em [.env.example](file:///e:/hermes/longevidade/.env.example)).
  2. Cofre do sistema operacional (`keyring` / Windows Credential Manager, serviços `longevidade-hub` e `longevidade.ai`).
  3. Arquivos legados locais (somente leitura; novas gravações pela UI vão sempre para o cofre ou falham fechado sem gravar texto plano).
- **Chaves de API:** nunca retornam em claro pelas rotas HTTP (apenas booleanos `has_*` e máscaras `abcd****wxyz`).
- **Proibição em repositório:** `.gitignore` bloqueia `.env`, `*.sqlite3`, `*.db`, `data/*`, `*token*.json`, `credentials.json`, PDFs e planilhas clínicas.

---

## 4. Validação, Dados de Saúde e IA

- **SQL:** consultas parametrizadas (`?`); proibido concatenar input do usuário em SQL.
- **Uploads de laudos e fotos:**
  - Laudos limitados a `16 MB`, `20` páginas, `20` megapixels e subprocesso isolado com timeout de `60s`.
  - Fotos corporais restritas a `JPEG`/`PNG`/`WEBP` ≤ `15 MB` (máx `20`/avaliação), validadas por Pillow + magic bytes, com remoção de metadados EXIF, hash `SHA-256` e validação estrita contra *path traversal* no download/stream.
- **Webhooks Google Health:** exigem `GOOGLE_HEALTH_WEBHOOK_SECRET` ou `GOOGLE_HEALTH_ENDPOINT_AUTH` e/ou verificação de assinatura ECDSA P-256 (Tink).
- **Consentimento para IA externa.** Chat, análise, suplementos e síntese contextual usam a mesma revisão. A prévia local apresenta o provedor, o modelo e as mensagens exatas de sistema e usuário. O `review_hash` assina o conteúdo com HMAC-SHA256, expira em dez minutos e é invalidado quando o processo reinicia. Mudanças no conteúdo revisado exigem nova prévia. O teste de conexão envia uma mensagem fixa. [Contrato da API](API.md#37-timeline-context-insights-copiloto-ia-e-relatórios) · [HMAC no Python](https://docs.python.org/3/library/hmac.html)
- **Modo mínimo.** O contexto automático omite identificadores diretos do perfil e campos de texto livre como anotações de suplementos, títulos e descrições de eventos e detalhes livres da síntese. O texto digitado e as instruções personalizadas continuam visíveis para revisão. O histórico local de novos envios guarda metadados e títulos fixos, sem transcrever perguntas, respostas ou resultados narrativos. O modo `full` preserva conteúdo no histórico. Registros anteriores seguem a política de retenção existente.
- **Logs e respostas:** nunca registrar chaves, tokens ou payload bruto clínico em logs (`data/sync.log`, `pipeline_run`) nem devolver stack traces ou caminhos locais ao cliente.
- **Servidor MCP local (`src/longevidade/mcp/`):** opera exclusivamente via `stdio` local (sem porta HTTP aberta), não expõe tabelas/chaves de autenticação (`auth_sessions`, `personal_trainer_accounts`, `ai_settings.*_api_key`, `keyring`, tokens OAuth/Zepp/Hevy, `.env`) nem coordenadas GPS brutas de treinos, impede escritas nas 38 tools de leitura (`readOnlyHint=True`) e oferece a flag `--read-only` para desabilitar as 4 tools de escrita operacional ([docs/MCP.md](MCP.md)).

---

## 5. Estado da Auditoria de Segurança (Sprint de Hardening)

Itens resolvidos na Sprint de Hardening e dívidas remanescentes de baixo risco:

1. ~~**Sessões apenas em memória RAM:**~~ **Resolvido (`Migration 27`):** `_owner_sessions` e `_ACTIVE_TRAINER_SESSIONS` foram substituídos pela tabela `auth_sessions` no SQLite com tokens armazenados via hash `SHA-256` e revogação persistente.
2. ~~**Identidades e senha seed hardcoded:**~~ **Resolvido:** `OWNER_USERNAME` parametrizado por `LONGEVIDADE_OWNER_USERNAME` (`owner` padrão), seed automático removido na `Migration 20` e `personal_auth.py`, e `PersonalTrainerUnlockModal.tsx` removido.
3. ~~**Domínio/IP pessoais hardcoded e bug de downgrade HTTPS→HTTP:**~~ **Resolvido:** domínios/IPs pessoais removidos do código e substituídos por `LONGEVIDADE_PUBLIC_URL` (`buildPersonalPortalShareUrl` preservando o protocolo configurado).
4. ~~**Iterações PBKDF2 assimétricas:**~~ **Resolvido:** `personal_auth.py` padronizado em `600_000` iterações com upgrade transparente de hashes antigos no login.
5. **Dívida remanescente (compatibilidade):** `ai_settings` mantém colunas textuais legadas de API keys no esquema SQLite (leitura de fallback apenas; gravações usam o cofre do SO).
6. **Risco assumido deliberadamente (PIN remoto habilitado em `2027-01-01`):** por decisão explícita do proprietário, o PIN de 4 dígitos (`--local-pin`) e suas sessões (`is_local_pin = 1`) passaram a ser aceitos também fora de loopback (HTTP/HTTPS remoto), reduzindo a entropia efetiva de autenticação remota em troca de conveniência de acesso. O rate limit de `8 tentativas/min` por IP em memória, a verificação de `Origin` e o `authorization_middleware` permanecem ativos; recomenda-se manter o acesso restrito a VPN/rede confiável ou protegido por TLS/HTTPS.

---

## 6. Checklist Antes de Publicar / Expor Remotamente & Regras para IA

- [ ] Senha forte do proprietário (≥ 12 chars) e contas de personal configuradas com senhas exclusivas; quando expor pela internet pública, preferir TLS/HTTPS via proxy reverso confiável (`LONGEVIDADE_TRUSTED_PROXIES` + `LONGEVIDADE_PUBLIC_URL`).
- [ ] `pytest` completo (incluindo `tests/test_access_boundary.py` e `tests/test_security_config.py`) aprovado.
- [ ] Nenhuma chave, dado clínico real, `*.sqlite3` ou foto pessoal rastreado no Git.
- [ ] **Nunca** desativar `authorization_middleware`, `secure_transport`, checagem de `Origin`, isolamento do `conftest.py` ou mascaramento de chaves para "facilitar" um teste ou feature.
