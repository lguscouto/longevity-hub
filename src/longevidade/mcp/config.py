"""Configuração de runtime para o servidor MCP local do Longevidade Hub."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import sys

from longevidade.db.repository import LongevityRepository
from longevidade.env import load_project_dotenv

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
DEFAULT_DATA_DIR = REPO_ROOT / "data"
DEFAULT_DB_PATH = DEFAULT_DATA_DIR / "longevity.sqlite3"
DEFAULT_ZEPP_DATA_DIR = REPO_ROOT / "integrations" / "zepp" / "data"


@dataclass(frozen=True)
class McpRuntimeConfig:
    repo_root: Path
    data_dir: Path
    db_path: Path
    zepp_data_dir: Path
    read_only: bool = False


def resolve_mcp_config(
    *,
    db_path: str | Path | None = None,
    read_only: bool | None = None,
    zepp_data_dir: str | Path | None = None,
) -> McpRuntimeConfig:
    """Resolve caminhos 100% internos ao repositório ou overrides explícitos."""
    load_project_dotenv()

    if db_path is not None:
        resolved_db = Path(db_path).expanduser()
    else:
        env_db = (os.getenv("LONGEVIDADE_DB_PATH") or "").strip()
        resolved_db = Path(env_db).expanduser() if env_db else DEFAULT_DB_PATH

    if resolved_db != DEFAULT_DB_PATH:
        resolved_data_dir = resolved_db.parent
    else:
        resolved_data_dir = DEFAULT_DATA_DIR

    if zepp_data_dir is not None:
        resolved_zepp = Path(zepp_data_dir).expanduser()
    else:
        env_zepp = (os.getenv("LONGEVIDADE_ZEPP_DATA_DIR") or "").strip()
        resolved_zepp = Path(env_zepp).expanduser() if env_zepp else DEFAULT_ZEPP_DATA_DIR

    if read_only is not None:
        effective_read_only = bool(read_only)
    else:
        effective_read_only = (
            os.getenv("LONGEVIDADE_MCP_READ_ONLY", "").strip().lower() in {"1", "true", "yes"}
        )

    return McpRuntimeConfig(
        repo_root=REPO_ROOT,
        data_dir=resolved_data_dir,
        db_path=resolved_db,
        zepp_data_dir=resolved_zepp,
        read_only=effective_read_only,
    )


def get_repository(config: McpRuntimeConfig) -> LongevityRepository:
    """Cria instância do LongevityRepository sem disparar migrações nem escrita."""
    return LongevityRepository(config.db_path)
