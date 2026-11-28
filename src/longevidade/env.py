"""Loader leve de variáveis de ambiente (.env) baseado apenas na stdlib."""

from __future__ import annotations

import os
import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ENV_PATH = PROJECT_ROOT / ".env"
DISABLED_ENV_FILE_VALUES = frozenset({"", "0", "false", "none", "off"})

_ENV_KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_INLINE_COMMENT_RE = re.compile(r"\s+#")
_DOUBLE_QUOTE_ESCAPES = {
    "n": "\n",
    "r": "\r",
    "t": "\t",
    '"': '"',
    "\\": "\\",
}


def _parse_double_quoted(raw: str) -> str:
    chars: list[str] = []
    idx = 1
    length = len(raw)
    while idx < length:
        ch = raw[idx]
        if ch == "\\":
            if idx + 1 < length:
                nxt = raw[idx + 1]
                if nxt in _DOUBLE_QUOTE_ESCAPES:
                    chars.append(_DOUBLE_QUOTE_ESCAPES[nxt])
                else:
                    chars.append("\\" + nxt)
                idx += 2
            else:
                chars.append("\\")
                idx += 1
            continue
        if ch == '"':
            return "".join(chars)
        chars.append(ch)
        idx += 1
    return raw.strip()


def _parse_single_quoted(raw: str) -> str:
    end_idx = raw.find("'", 1)
    if end_idx != -1:
        return raw[1:end_idx]
    return raw.strip()


def parse_dotenv(content: str) -> dict[str, str]:
    """Interpreta conteúdo no formato .env preservando tokens e comentários válidos."""
    parsed: dict[str, str] = {}
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        if "=" not in line:
            continue

        key, raw_value = line.split("=", 1)
        key = key.strip()
        if not _ENV_KEY_RE.match(key):
            continue

        value_part = raw_value.lstrip()
        if value_part.startswith('"'):
            value = _parse_double_quoted(value_part)
        elif value_part.startswith("'"):
            value = _parse_single_quoted(value_part)
        else:
            value = _INLINE_COMMENT_RE.split(value_part, maxsplit=1)[0].strip()

        parsed[key] = value
    return parsed


def _resolve_target_env_path(env_path: str | Path | None) -> Path | None:
    if env_path is not None:
        return Path(env_path).expanduser()

    raw_env_file = os.environ.get("LONGEVIDADE_ENV_FILE")
    if raw_env_file is not None:
        cleaned = raw_env_file.strip()
        if cleaned.lower() in DISABLED_ENV_FILE_VALUES:
            return None
        return Path(cleaned).expanduser()

    return DEFAULT_ENV_PATH


def load_project_dotenv(
    env_path: str | Path | None = None,
    *,
    override: bool = False,
) -> dict[str, str]:
    """Carrega variáveis do arquivo .env para os.environ sem sobrescrever por padrão."""
    target = _resolve_target_env_path(env_path)
    if target is None or not target.is_file():
        return {}

    try:
        content = target.read_text(encoding="utf-8-sig")
    except OSError:
        return {}

    parsed = parse_dotenv(content)
    loaded: dict[str, str] = {}
    for key, value in parsed.items():
        if value == "":
            continue
        if override or key not in os.environ:
            os.environ[key] = value
            loaded[key] = value
    return loaded
