# Regras do Projeto Longevidade (GEMINI)

Siga integralmente as regras operacionais definidas em [AGENTS.md](AGENTS.md) e os 8 documentos canônicos em `docs/` (`PRD.md`, `DESIGN_SYSTEM.md`, `ARCHITECTURE.md`, `DATABASE.md`, `API.md`, `SECURITY.md`, `CODE_STYLE.md`).

## Build Obrigatório do Frontend

- **Rebuild Automático após Alterações no Frontend:** Sempre que qualquer arquivo relacionado ao frontend (em `frontend/`, incluindo componentes, páginas, estilos, tipos, rotas ou assets) for criado, editado ou removido, é **obrigatório** executar o rebuild de produção antes de concluir a tarefa:
  ```powershell
  cd frontend
  npm run build
  ```
- **Motivo:** O servidor integrado (`run_app.bat` / FastAPI na porta `8887`) serve os arquivos estáticos compilados em `frontend/dist` e só os compila automaticamente se a pasta `dist` não existir. Sem o rebuild, alterações em `frontend/src` não aparecem na aplicação em execução.
