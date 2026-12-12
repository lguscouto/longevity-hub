"""Check that the application version matches in Python and the frontend lock."""
from __future__ import annotations

import json
from pathlib import Path
import tomllib

from longevidade.version import __version__


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    package = json.loads((root / "frontend/package.json").read_text(encoding="utf-8"))
    lock = json.loads((root / "frontend/package-lock.json").read_text(encoding="utf-8"))
    versions = {project["project"]["version"], package["version"], lock["version"], lock["packages"][""]["version"]}
    if versions != {__version__}:
        raise SystemExit(f"Versões divergentes: esperado {__version__}, encontrado {sorted(versions)}")
    print(f"Versão consistente: {__version__}")


if __name__ == "__main__":
    main()
