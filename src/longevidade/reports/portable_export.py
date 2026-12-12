"""Exportação portátil de medições sem incluir banco ou credenciais."""
from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime, timezone
import json
from typing import BinaryIO
import zipfile

from longevidade.db.repository import LongevityRepository

EXPORT_TABLES = (
    'lab_results', 'daily_metrics', 'daily_metric_quality', 'daily_checkins', 'health_events',
    'interventions', 'n_of_1_experiments', 'supplement_stack', 'supplement_logs',
    'supplement_audit_logs', 'manual_entries', 'cgm_readings', 'cgm_daily_summary',
    'phenoage_records', 'kdm_records', 'workouts', 'workout_exercises', 'workout_sets',
    'physical_assessments', 'health_data_points', 'protocol_compliance',
)


def write_portable_export(repo: LongevityRepository, output: BinaryIO) -> None:
    manifest = {'format': 'longevidade-measurements', 'version': 1,
                'created_at': datetime.now(timezone.utc).isoformat(),
                'excludes': ['credenciais', 'fotos', 'configurações', 'demais tabelas']}
    with (
        repo._get_connection() as conn,
        zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED) as archive,
    ):
        conn.execute('BEGIN')
        manifest['records'] = {
            table: conn.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0] for table in EXPORT_TABLES
        }
        archive.writestr('manifest.json', json.dumps(manifest, ensure_ascii=False, indent=2))
        archive.writestr('LEIA-ME.txt', 'Exportação de medições em JSON UTF-8. O pacote não é criptografado. '
                         'Exames incluem raw_value/raw_unit, value/unit, data e record_origin. '
                         'daily_metric_quality contém a origem por métrica quando disponível. '
                         'Ausência de origem representa informação indisponível. '
                         'Também inclui eventos, check-ins, intervenções e outros registros de saúde listados no manifesto. '
                         'Não substitui o backup de banco e fotos.')
        for table in EXPORT_TABLES:
            rows = conn.execute(f'SELECT * FROM {table} ORDER BY rowid')
            with archive.open(f'{table}.json', 'w', force_zip64=True) as member:
                separator = b'['
                for row in rows:
                    member.write(separator + json.dumps(dict(row), ensure_ascii=False, allow_nan=False).encode('utf-8'))
                    separator = b',\n'
                member.write(b'[]' if separator == b'[' else b']')


def stream_portable_export(output: BinaryIO) -> Iterator[bytes]:
    with output:
        while chunk := output.read(128 * 1024):
            yield chunk
