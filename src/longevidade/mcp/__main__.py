"""CLI entrypoint para executar o servidor MCP local do Longevidade Hub via stdio."""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
import sys

from longevidade.mcp.config import REPO_ROOT, resolve_mcp_config
from longevidade.mcp.server import create_mcp_server


def _configure_stderr_logging(level: str = "WARNING") -> None:
    """Garante que nenhum log polua stdout (reservado ao protocolo JSON-RPC stdio)."""
    numeric = getattr(logging, level.upper(), logging.WARNING)
    logging.basicConfig(
        level=numeric,
        stream=sys.stderr,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        force=True,
    )


def _python_executable() -> str:
    venv_python = REPO_ROOT / ".venv" / "Scripts" / "python.exe"
    if venv_python.is_file():
        return str(venv_python)
    return sys.executable


def build_client_config_snippet(
    client: str,
    *,
    db_path: str | None = None,
    read_only: bool = False,
) -> str:
    """Gera snippet pronto de configuração para clientes MCP locais."""
    py_exe = _python_executable()
    args = ["-m", "longevidade.mcp"]
    if db_path:
        args.extend(["--db-path", db_path])
    if read_only:
        args.append("--read-only")

    env = {
        "PYTHONPATH": f"{REPO_ROOT};{REPO_ROOT / 'src'}",
    }

    if client == "codex":
        args_toml = ", ".join(json.dumps(item) for item in args)
        return "\n".join([
            "[mcp_servers.longevidade-hub]",
            f"command = {json.dumps(py_exe)}",
            f"args = [{args_toml}]",
            f"cwd = {json.dumps(str(REPO_ROOT))}",
            "",
            "[mcp_servers.longevidade-hub.env]",
            f"PYTHONPATH = {json.dumps(env['PYTHONPATH'])}",
        ])

    entry = {
        "command": py_exe,
        "args": args,
        "cwd": str(REPO_ROOT),
        "env": env,
    }
    payload = {"mcpServers": {"longevidade-hub": entry}}
    return json.dumps(payload, indent=2, ensure_ascii=False)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="longevidade-mcp",
        description="Servidor MCP local (stdio) do Longevidade Hub.",
    )
    parser.add_argument(
        "--db-path",
        default=None,
        help="Caminho alternativo para o banco SQLite (padrão: LONGEVIDADE_DB_PATH ou data/longevity.sqlite3).",
    )
    parser.add_argument(
        "--read-only",
        action="store_true",
        help="Desabilita todas as tools de escrita operacional, expondo apenas leitura.",
    )
    parser.add_argument(
        "--log-level",
        default="WARNING",
        choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
        help="Nível de log em stderr (padrão: WARNING).",
    )
    parser.add_argument(
        "--print-config",
        choices=["generic", "antigravity", "claude", "codex", "hermes"],
        default=None,
        help="Imprime snippet pronto de configuração para o cliente MCP especificado e encerra.",
    )
    args = parser.parse_args(argv)

    if args.print_config:
        sys.stdout.write(
            build_client_config_snippet(
                args.print_config,
                db_path=args.db_path,
                read_only=args.read_only,
            )
            + "\n"
        )
        return

    _configure_stderr_logging(args.log_level)
    config = resolve_mcp_config(
        db_path=Path(args.db_path) if args.db_path else None,
        read_only=True if args.read_only else None,
    )
    server = create_mcp_server(config)
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
