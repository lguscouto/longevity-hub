from contextlib import closing
import sqlite3

import pytest

from longevidade.backup import BackupIntegrityError, verify_backup
from longevidade.db.schema import initialize_db
from longevidade.sync_lock import SyncLockTimeoutError, file_sync_lock
from scripts import reconcile_historical_labs


def test_reconcile_preserves_raw_values_and_requires_lock_and_verified_backup(tmp_path, monkeypatch):
    db = tmp_path / "labs.sqlite3"
    initialize_db(db)
    with closing(sqlite3.connect(db)) as conn, conn:
        conn.execute("""
            INSERT INTO lab_results (collected_at, metric_key, metric_name, value, unit, raw_value, raw_unit)
            VALUES ('2026-12-10', 'fasting_glucose', 'Glicemia', 5, 'mmol/L', 5, 'mmol/L')
        """)

    def read_lab(path):
        with closing(sqlite3.connect(path)) as conn:
            return conn.execute("SELECT value, unit, raw_value, raw_unit FROM lab_results").fetchone()

    before = read_lab(db)
    assert reconcile_historical_labs.inspect_and_reconcile_labs(db)["reconciled_count"] == 1
    assert read_lab(db) == before
    with file_sync_lock(tmp_path / "sync.lock"), pytest.raises(SyncLockTimeoutError):
        reconcile_historical_labs.inspect_and_reconcile_labs(db, apply_changes=True)
    assert not (tmp_path / "backups").exists()

    def invalid_backup(*_args):
        raise BackupIntegrityError("hash inválido")

    with monkeypatch.context() as broken:
        broken.setattr(reconcile_historical_labs, "create_verified_backup", invalid_backup)
        with pytest.raises(BackupIntegrityError, match="hash"):
            reconcile_historical_labs.inspect_and_reconcile_labs(db, apply_changes=True)
    assert read_lab(db) == before

    reconcile_historical_labs.inspect_and_reconcile_labs(db, apply_changes=True)
    archive, = (tmp_path / "backups").glob("*.zip")
    assert verify_backup(archive)["status"] == "valid"
    value, unit, raw_value, raw_unit = read_lab(db)
    assert value > before[0] and unit == "mg/dL"
    assert (raw_value, raw_unit) == before[2:]
    assert reconcile_historical_labs.inspect_and_reconcile_labs(db)["reconciled_count"] == 0
