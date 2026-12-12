import io
import json
import zipfile
from fastapi.testclient import TestClient


def test_portable_export_preserves_raw_units_and_does_not_write(client: TestClient):
    from backend.app.config import get_db_path
    from longevidade.db.repository import LongevityRepository
    from longevidade.reports.portable_export import EXPORT_TABLES
    repo = LongevityRepository(get_db_path())
    repo.add_lab_result({'collected_at': '2026-01-01', 'metric_key': 'glucose_mgdl', 'metric_name': 'Glicose',
                         'value': 90, 'unit': 'mg/dL', 'raw_value': 5, 'raw_unit': 'mmol/L', 'record_origin': 'patient_lab'})
    repo.upsert_daily_checkin({'date_ref': '2026-01-01', 'notes': 'Registro sintético'})
    with repo._get_connection() as conn:
        before = list(conn.iterdump())
        legacy = {table: [dict(row) for row in conn.execute(f'SELECT * FROM {table} ORDER BY rowid')]
                  for table in EXPORT_TABLES}
    response = client.get('/api/reports/measurements-export')
    assert response.status_code == 200
    assert response.headers['cache-control'] == 'no-store'
    assert int(response.headers['content-length']) == len(response.content)
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert {'manifest.json', 'LEIA-ME.txt', 'lab_results.json', 'daily_metrics.json', 'daily_metric_quality.json',
                'daily_checkins.json', 'health_events.json', 'interventions.json'}.issubset(archive.namelist())
        assert 'ai_settings.json' not in archive.namelist()
        assert {table: json.loads(archive.read(f'{table}.json')) for table in EXPORT_TABLES} == legacy
        assert json.loads(archive.read('daily_checkins.json'))[0]['notes'] == 'Registro sintético'
        lab = json.loads(archive.read('lab_results.json'))[0]
        assert (lab['value'], lab['unit'], lab['raw_value'], lab['raw_unit'], lab['record_origin']) == (90, 'mg/dL', 5, 'mmol/L', 'patient_lab')
    with repo._get_connection() as conn:
        assert list(conn.iterdump()) == before


def test_export_uses_one_snapshot_while_writer_commits(client: TestClient, monkeypatch):
    from backend.app.config import get_db_path
    from longevidade.db.repository import LongevityRepository

    repo = LongevityRepository(get_db_path())
    repo.upsert_daily_checkin({'date_ref': '2026-01-01', 'notes': 'Antes'})
    original = zipfile.ZipFile.writestr

    def write_and_commit(archive, name, data, *args, **kwargs):
        if name == 'manifest.json':
            repo.upsert_daily_checkin({'date_ref': '2026-01-01', 'notes': 'Depois'})
            repo.upsert_daily_checkin({'date_ref': '2026-01-02', 'notes': 'Nova linha'})
        return original(archive, name, data, *args, **kwargs)

    monkeypatch.setattr(zipfile.ZipFile, 'writestr', write_and_commit)
    response = client.get('/api/reports/measurements-export')
    assert response.status_code == 200
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert archive.testzip() is None
        assert json.loads(archive.read('manifest.json'))['records']['daily_checkins'] == 1
        assert [row['notes'] for row in json.loads(archive.read('daily_checkins.json'))] == ['Antes']
    assert len(repo.list_daily_checkins()) == 2


def test_export_closes_interrupted_stream_and_incomplete_zip_is_rejected():
    from longevidade.reports.portable_export import stream_portable_export

    full = io.BytesIO()
    with zipfile.ZipFile(full, 'w') as archive:
        archive.writestr('rows', b'a' * (256 * 1024))
    full.seek(0)
    stream = stream_portable_export(full)
    first = next(stream)
    stream.close()
    assert full.closed
    assert not zipfile.is_zipfile(io.BytesIO(first))
