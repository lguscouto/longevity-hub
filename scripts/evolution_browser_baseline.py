"""Mede a tela Hoje com navegador, FastAPI e SQLite sintético em loopback."""

from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from urllib.error import HTTPError
from urllib.request import ProxyHandler, build_opener

REFERENCE_DAY = "2025-01-15"
REFERENCE_STEPS = 8423
ROOT = Path(__file__).resolve().parents[1]
SYSTEM_ENV_KEYS = {"SYSTEMROOT", "WINDIR", "COMSPEC", "PATH", "PATHEXT"}
BROWSER_ENV_KEYS = SYSTEM_ENV_KEYS | {
    "APPDATA", "LOCALAPPDATA", "USERPROFILE", "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMW6432",
    "PLAYWRIGHT_BROWSERS_PATH",
}


def _copy_application(root: Path, runtime: Path) -> None:
    tracked = subprocess.check_output([
        "git", "-c", f"safe.directory={root.as_posix()}", "-c", "core.fsmonitor=false",
        "ls-files", "-z", "--", "backend", "src", "integrations",
    ], cwd=root)
    for name in tracked.decode("utf-8").split("\0"):
        path = Path(name)
        if path.suffix != ".py" and path.as_posix() != "src/longevidade/data/exercises_catalog.json":
            continue
        source = (root / path).resolve(strict=True)
        if not source.is_relative_to(root):
            raise ValueError(f"Arquivo fora do repositório: {path.as_posix()}")
        target = runtime / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    shutil.copytree(root / "frontend" / "dist", runtime / "frontend" / "dist")


def _runtime_environment(runtime: Path) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items() if key.upper() in SYSTEM_ENV_KEYS}
    temporary = runtime / "tmp"
    temporary.mkdir()
    env.update({
        "PYTHONPATH": os.pathsep.join((str(runtime), str(runtime / "src"))),
        "HERMES_HOME": str(runtime / "hermes"),
        "LONGEVIDADE_ENV_FILE": "0",
        "LONGEVIDADE_DB_PATH": str(runtime / "data" / "baseline.sqlite3"),
        "LONGEVIDADE_OWNER_USERNAME": "baseline-owner",
        "TEMP": str(temporary),
        "TMP": str(temporary),
        "TMPDIR": str(temporary),
    })
    return env


def _serve() -> None:
    runtime = Path.cwd().resolve()
    db_path = runtime / "data" / "baseline.sqlite3"
    if not runtime.name.startswith("evolution-browser-") or Path(__file__).resolve().parent != runtime:
        raise RuntimeError("Inicie o servidor de ensaio pelo executor da linha de base.")
    if db_path.exists() or os.getenv("LONGEVIDADE_DB_PATH") != str(db_path):
        raise RuntimeError("O servidor de ensaio exige um banco sintético novo.")

    import keyring
    from keyring.backend import KeyringBackend
    import uvicorn

    class MemoryKeyring(KeyringBackend):
        priority = 1

        def __init__(self) -> None:
            self.values: dict[tuple[str, str], str] = {}

        def get_password(self, service, username):
            return self.values.get((service, username))

        def set_password(self, service, username, password):
            self.values[(service, username)] = password

        def delete_password(self, service, username):
            self.values.pop((service, username), None)

    def limit_network(event, args):
        if event in {"socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyaddr"}:
            if args[0] not in {None, "127.0.0.1", "::1", "localhost"}:
                raise PermissionError("O DNS de ensaio usa somente loopback.")
        elif event == "socket.connect":
            address = args[1]
            if not isinstance(address, tuple) or address[0] not in {"127.0.0.1", "::1"}:
                raise PermissionError("A linha de base usa somente loopback.")

    keyring.set_keyring(MemoryKeyring())
    sys.addaudithook(limit_network)

    from backend.app.access import OWNER_COOKIE, get_owner_username, hash_session_token
    from backend.app.config import BASE_DIR, get_db_path
    from backend.app.main import app
    from longevidade.db.repository import LongevityRepository
    from longevidade.db.schema import initialize_db

    if BASE_DIR != runtime or get_db_path() != db_path:
        raise RuntimeError("A aplicação não foi carregada na cópia de ensaio.")

    initialize_db(db_path)
    repo = LongevityRepository(db_path)
    repo.upsert_daily_metric({
        "date_ref": REFERENCE_DAY, "steps": REFERENCE_STEPS, "rhr_bpm": 48,
        "sleep_minutes": 445, "source": "manual",
    })
    token = secrets.token_urlsafe(24)
    expires = datetime.now(timezone.utc) + timedelta(hours=1)
    repo.create_auth_session(hash_session_token(token), "owner", get_owner_username(), expires.isoformat())

    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        port = listener.getsockname()[1]
        handoff = {
            "url": f"http://127.0.0.1:{port}",
            "referenceDay": REFERENCE_DAY,
            "expectedSteps": REFERENCE_STEPS,
            "cookie": {"name": OWNER_COOKIE, "value": token},
        }
        (runtime / "server.json").write_text(json.dumps(handoff), encoding="utf-8")
        server = uvicorn.Server(uvicorn.Config(app, access_log=False, log_level="warning", proxy_headers=False))
        server.run(sockets=[listener])


def _wait_for_server(runtime: Path, process: subprocess.Popen) -> None:
    handoff = runtime / "server.json"
    opener = build_opener(ProxyHandler({}))
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline and process.poll() is None:
        if handoff.exists():
            try:
                url = json.loads(handoff.read_text(encoding="utf-8"))["url"]
                with opener.open(f"{url}/api/owner/session", timeout=1):
                    raise RuntimeError("A verificação de prontidão recebeu sessão não autenticada aceita.")
            except HTTPError as exc:
                if exc.code == 401:
                    return
            except (OSError, json.JSONDecodeError):
                pass
        time.sleep(0.1)
    raise RuntimeError("O FastAPI de ensaio não ficou pronto.")


@contextmanager
def _isolated_server(runtime: Path):
    script = runtime / Path(__file__).name
    shutil.copyfile(__file__, script)
    log_path = runtime / "server.log"
    with log_path.open("w", encoding="utf-8") as log:
        process = subprocess.Popen(
            [sys.executable, str(script), "--serve"],
            cwd=runtime, env=_runtime_environment(runtime), stdout=log, stderr=subprocess.STDOUT,
        )
        try:
            _wait_for_server(runtime, process)
            yield
        except RuntimeError as exc:
            log.flush()
            log_tail = log_path.read_text(encoding="utf-8", errors="replace")[-3000:]
            raise RuntimeError(f"{exc}\n{log_tail}".rstrip()) from exc
        finally:
            if process.poll() is None:
                process.terminate()
            process.wait(timeout=15)


def main() -> None:
    if sys.argv[1:] == ["--serve"]:
        _serve()
        return

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=3, help="Carregamentos independentes por viewport.")
    parser.add_argument("--channel", help="Canal Chromium instalado, por exemplo chrome.")
    args = parser.parse_args()
    if not 1 <= args.samples <= 30:
        parser.error("--samples deve estar entre 1 e 30")

    subprocess.run(["node", "frontend/scripts/build-freshness.mjs", "--check"], cwd=ROOT, check=True, stdout=sys.stderr)
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    if build.resolve() != build:
        raise RuntimeError("O diretório de ensaio deve estar dentro do repositório.")

    with TemporaryDirectory(prefix="evolution-browser-", dir=build) as dirname:
        runtime = Path(dirname)
        _copy_application(ROOT, runtime)
        with _isolated_server(runtime):
            command = [
                "node", str(ROOT / "scripts" / "evolution_browser_baseline.cjs"),
                str(runtime / "server.json"), str(ROOT / "frontend" / "node_modules" / "playwright"),
                str(args.samples), args.channel or "",
            ]
            browser_env = {key: value for key, value in os.environ.items() if key.upper() in BROWSER_ENV_KEYS}
            browser_env.update(dict.fromkeys(("TEMP", "TMP", "TMPDIR"), str(runtime / "tmp")))
            subprocess.run(command, cwd=runtime, env=browser_env, check=True, timeout=180)


if __name__ == "__main__":
    main()
