# Longevidade Hub — Open-Source Personal Longevity OS & Healthspan Platform

Aplicação Web e plataforma local auditável de inteligência para longevidade, combinando métricas de wearables (**Zepp/Amazfit**, **Google Health API v4**, **Health Connect**, **Hevy**), exames laboratoriais, cálculo de idade biológica fenotípica baseada em sangue (**PhenoAge Morgan Levine 2018** e **Klemera-Doubal KDM Age**), experimentos estocásticos **N-of-1**, catálogo completo de treinos, monitoramento contínuo de glicemia (**CGM**) e gerador de relatórios clínicos (**Doctor Briefing**).

---

## 🚀 Como Executar (1 Clique)

Antes do primeiro acesso, configure a senha do proprietário no cofre do sistema executando `.venv\Scripts\python.exe -m backend.app.access`. A senha do personal é independente. Para integrações locais (Zepp, Hevy, Google Health e chaves de IA), você pode copiar `.env.example` para `.env` na raiz do repositório. Para acesso remoto, configuração de HTTPS, proxies, `.env` e migração de credenciais legadas, consulte [Acesso e credenciais](docs/acesso-e-credenciais.md).

No Windows, `run_app.bat` inicia o FastAPI na porta **8887** e verifica se o build do painel está atualizado.

```cmd
run_app.bat
```

Acesse no seu navegador em: **http://127.0.0.1:8887**

Para a documentação completa de visão geral do projeto, consulte **[docs/overview.md](docs/overview.md)**.

Para instalação com locks, backups, restauração isolada, retenção e limites das fontes e mídias, consulte [Operação, backup e fontes](docs/operacao-backup-e-fontes.md).

Para entrada manual, leitura local de PDF ou imagem, instalação do OCR, resumo selecionado e exportação de medições, consulte [Laudos, histórico e portabilidade](docs/importacao-laudos-e-exportacao.md).

---

## 🌟 Funcionalidades Principais

- **Google Health API v4 & Google OAuth 2.0:**
  - Integração canônica com a [Google Health API v4](https://developers.google.com/health/reference/rest) em `health.googleapis.com/v4`, utilizando filtros AIP-160 e janelamento automático em até 90 dias para `dailyRollUp`.
  - Deduplicação multi-fonte via `dailyRollUp` / `rollUp` / `reconcile`, além de suporte completo às estruturas aninhadas de `DataPoint` v4 para atividade, sono, vitais e composição corporal.
  - Suporte nativo a **Consentimento Parcial (*Partial Consent*)**, proteção contra *Zero Consent* (`MISSING_PERMISSIONS`), checagem de vínculo via `users.getIdentity` (`ACCOUNT_NOT_LINKED`) e `redirect_uri` dinâmico compatível com proxies ([Guia OAuth 2.0](https://developers.google.com/health/guides/oauth)).
  - Infraestrutura de [Webhooks Google Health](https://developers.google.com/health/guides/webhooks) para lotes de 1 a 99 notificações coalescidas, reconciliação de eventos `DELETE` em janela mínima, assinatura ECDSA P-256 (Tink), verificação simétrica `GOOGLE_HEALTH_ENDPOINT_AUTH` e separação de credenciais IAM `cloud-platform` para `projects/*/subscribers/*`.
  - Registry centralizado de Data Types (`daily-respiratory-rate`, `respiratory-rate-sleep-summary`, vitais e *roadmap* isolado), renovação resiliente com *exponential backoff* + *jitter* (HTTP 429 e 5xx), estado incremental (`google_health_sync_state`), camada raw idempotente (`health_data_points`) e proveniência por métrica (`daily_metric_quality`).
- **Dashboard de Métricas Diárias & Readiness:** Sincronização automatizada de Passos, Sono (Fases Profundo, Leve, REM), HRV, FC de Repouso (RHR), SpO2, Frequência Respiratória, VO2 Max, Peso e Pressão Arterial.
- **Orientação Diária & Bateria Corporal (Energy Bank):** Motores determinísticos com critérios de cobertura. A orientação diária compartilha a prontidão do Hub, calculada quando sono, VFC e FC estão elegíveis.
- **Idade Biológica Fenotípica (PhenoAge & KDM):** Calculadoras auditáveis baseadas em painéis clínicos sanguíneos (Morgan Levine PhenoAge e Klemera-Doubal KDM Age) com validação e histórico evolutivo.
- **Treinos & Catálogo de Exercícios:** Integração com Hevy e Zepp Workouts, mapeamento automático de exercícios e catálogo integrado com 1.300+ exercícios, grupos musculares, instruções e demonstrações visuais.
- **Experimentos N-of-1.** Compare séries, cobertura e diferença observada em duas janelas pessoais. O Hub exibe a estimativa de Welch e o d de Cohen quando elegíveis para uma leitura exploratória. [Método e limites](docs/importacao-laudos-e-exportacao.md#histórico-e-experimentos)
- **Copiloto de IA & Vault Local de Segredos:** Integração multi-provedor (OpenRouter, OpenAI, Anthropic) com vault seguro Windows Credential Vault (Keyring), modos de privacidade (`minimal` e `full`) e segurança clínica contextual por injeção fisiológica de prontidão (*Daily Guidance & Energy Bank*).
- **Servidor MCP Local (`stdio`):** Integração nativa via Model Context Protocol (`python -m longevidade.mcp`) usando o SDK oficial `mcp` v2 para conectar agentes de IA locais (Antigravity, Hermes, Codex, Claude Code/Desktop) a 38 tools de leitura completa (incluindo fotos corporais via `ImageContent`), 4 tools de escrita operacional (desabilitáveis com `--read-only`), 5 resources e 4 prompts. [Guia MCP](docs/MCP.md)
- **Exames Laboratoriais & Alvos de Longevidade:** Tabela comparativa com faixas de referência e **Alvos Ótimos de Longevidade** (ApoB < 60, hs-CRP < 0.5, etc.).
- **Glicemia Contínua (CGM):** Importador de CSVs de sensores contínuos (FreeStyle Libre) com cálculo de Glicemia Média, Variabilidade (CV%) e Time-in-Range (70-140 mg/dL).
- **Resumo para consulta (Markdown & PDF):** Relatório local e somente leitura com cobertura e origem, tendências de 7/30/90 dias, estimativas de idade e insumos disponíveis, check-ins, intervenções, experimentos e perguntas para a consulta. Não substitui avaliação profissional.
- **Sincronização Agendada em Segundo Plano:** Script autônomo (`scripts/run_scheduled_sync.py`) configurável para o Agendador de Tarefas do Windows ou Cron, garantindo atualização contínua e silenciosa dos dados.

---

## 🏗 Arquitetura do Projeto

```text
longevidade/
├── README.md
├── pyproject.toml
├── run_app.bat
├── data/
│   └── longevity.sqlite3
├── scripts/
│   ├── run_scheduled_sync.py        # Sincronização autônoma em segundo plano
│   ├── run_sync_silent.vbs          # Execução oculta para Agendador de Tarefas
│   └── setup_scheduled_tasks.ps1    # Instalação das tarefas agendadas no Windows
├── src/
│   └── longevidade/
│       ├── db/                      # Esquema SQLite, migrações auditáveis e repositório
│       ├── algorithms/              # Algoritmos PhenoAge, N-of-1 e CGM
│       ├── exercises/               # Pareamento semântico e catálogo de exercícios
│       ├── ingestion/               # Google Health API v4, Health Registry, Zepp, Hevy, Exames e CGM
│       └── reports/                 # Geradores de relatórios Markdown e PDF (Doctor Briefing)
├── backend/                         # FastAPI Backend API (Porta 8887)
│   └── app/
│       ├── main.py                  # Ponto de entrada e montagem estática do frontend
│       ├── config.py                # Configurações de diretórios, CORS e banco
│       └── routers/                 # Rotas da API (Google Health, Métricas, Workouts, IA, Labs, etc.)
└── frontend/                        # Web App React + Vite + TypeScript + Tailwind CSS + Recharts
```

Consulte o [fechamento do ciclo de dezembro, implantação e reversão](docs/evolucao-fase-8.md), o [piloto opcional do Hub 3.0](docs/evolucao-fase-7.md), o [plano histórico de novembro](docs/plano-implementacao-fases.md) e as [referências de regressão visual](docs/screenshots/README.md).

---

## 🧪 Testes Automatizados

O CI mantém os jobs Linux e tem um job Windows com instalação pelos locks e jornadas em Chromium contra o FastAPI real, em loopback e com dados sintéticos. [Desenvolvimento e validação](docs/development-and-validation.md)

- **Backend (Pytest):**
  ```powershell
  .venv\Scripts\python -m pytest -o pythonpath=". src"
  ```

- **Frontend (Vitest):**
  ```powershell
  cd frontend
  npm test -- --run
  ```

---

## 📚 Governança e Documentação Canônica

- [AGENTS.md](AGENTS.md) — Regras de trabalho, verificação e segurança para IAs e mantenedores
- [PRD](docs/PRD.md) · [Design System](docs/DESIGN_SYSTEM.md) · [Arquitetura](docs/ARCHITECTURE.md) · [Banco de Dados](docs/DATABASE.md)
- [API](docs/API.md) · [MCP Local](docs/MCP.md) · [Segurança](docs/SECURITY.md) · [Padrão de Código](docs/CODE_STYLE.md)
- Guias operacionais: [Desenvolvimento e validação](docs/development-and-validation.md) · [Acesso e credenciais](docs/acesso-e-credenciais.md) · [Operação, backup e fontes](docs/operacao-backup-e-fontes.md) · [Validação fase 7](docs/validacao-final-fase-7.md) · [Registro de tempo](docs/registro-de-tempo.md)
