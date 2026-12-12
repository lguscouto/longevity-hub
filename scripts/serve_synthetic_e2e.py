"""Start the integrated FastAPI app using disposable synthetic data on loopback."""
from __future__ import annotations

import argparse
from datetime import datetime
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zoneinfo import ZoneInfo

from scripts.benchmark_evolution_baseline import _isolated_app_paths


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=3046)
    parser.add_argument("--frontend", type=Path)
    args = parser.parse_args()
    build = Path(__file__).resolve().parents[1] / "build"
    build.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="synthetic-e2e-", dir=build) as directory:
        runtime = Path(directory)
        db = runtime / "data" / "longevity.sqlite3"
        env = {"LONGEVIDADE_ENV_FILE": "0", "LONGEVIDADE_DB_PATH": str(db),
               # O processo de prévia de PDF precisa do pacote local mesmo sem instalação editável.
               "PYTHONPATH": str(build.parent / "src"),
               "HERMES_HOME": directory, "LONGEVIDADE_OWNER_USERNAME": "owner",
               "TEMP": directory, "TMP": directory, "TMPDIR": directory,
               "PYTEST_CURRENT_TEST": "synthetic-browser"}
        with patch.dict(os.environ, env, clear=True):
            import keyring
            import uvicorn
            from fastapi.staticfiles import StaticFiles
            from backend.app import config
            from backend.app.access import OWNER_KEY, SERVICE, password_hash
            from longevidade.db.repository import LongevityRepository
            from longevidade.db.schema import initialize_db

            stored = password_hash("synthetic-browser-owner")
            with (
                patch.multiple(config, **_isolated_app_paths(runtime, db)),
                patch.multiple(keyring, get_password=lambda service, key: stored if (service, key) == (SERVICE, OWNER_KEY) else None,
                               set_password=lambda *_: None, delete_password=lambda *_: None),
                patch("tempfile.tempdir", directory),
            ):
                initialize_db(db)
                repo = LongevityRepository(db)
                repo.upsert_user_profile({"name": "Perfil sintético", "timezone": "America/Sao_Paulo", "onboarding_completed": 1})
                today = datetime.now(ZoneInfo("America/Sao_Paulo")).date().isoformat()
                repo.upsert_daily_metric({"date_ref": today, "weight_kg": 72.4, "steps": 4225})
                repo.add_lab_result({"collected_at": "2025-01-01", "metric_key": "apob", "metric_name": "ApoB",
                                     "value": 82, "unit": "mg/dL", "record_origin": "patient_lab"})
                from backend.app.main import app

                if args.frontend:
                    next(route for route in app.routes if getattr(route, "name", None) == "frontend").app = StaticFiles(
                        directory=args.frontend.resolve(), html=True,
                    )
                uvicorn.run(app, host="127.0.0.1", port=args.port, proxy_headers=False)


if __name__ == "__main__":
    main()
