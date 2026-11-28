"""Preview or replay local Zepp snapshots without making network requests.

Default mode is read-only. ``--apply`` acquires the shared lock, creates and
verifies a consistent backup, then fills only currently empty daily fields.
Existing metric values and their provenance are left for the separate HRV
reconciliation workflow.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import uuid
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for import_root in (ROOT, ROOT / "src"):
    if str(import_root) not in sys.path:
        sys.path.insert(0, str(import_root))

from backend.app.config import get_db_path
from longevidade.db.repository import LongevityRepository
from longevidade.ingestion.zepp_importer import _has_importable_daily_value, import_zepp_data
from longevidade.sync_lock import file_sync_lock


def _backup_and_verify(db_path: Path) -> None:
    env = dict(os.environ)
    env["PYTHONPATH"] = ""
    archive = ROOT / "data" / "backups" / f"longevity_backup_zepp-replay-{uuid.uuid4().hex}.zip"
    created = subprocess.run(
        [sys.executable, "-m", "src.longevidade.backup", "create", "--db", str(db_path), "--output", str(archive),
         "--notes", "Reprocessamento offline de snapshots Zepp"],
        cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300, check=False,
    )
    if created.returncode != 0:
        raise RuntimeError("O backup consistente falhou; nenhum snapshot foi reprocessado.")
    if not archive.is_file():
        raise RuntimeError("O arquivo de backup não foi localizado; nenhum snapshot foi reprocessado.")
    verified = subprocess.run(
        [sys.executable, "-m", "src.longevidade.backup", "verify", str(archive)],
        cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300, check=False,
    )
    # `backup verify` exits 0 and reports `valid` (not `success`) after its
    # SHA-256 and SQLite integrity checks. Its human-readable prefix is also
    # locale/console-encoding dependent, so use the process result as contract.
    if verified.returncode != 0:
        raise RuntimeError("A verificação do backup falhou; nenhum snapshot foi reprocessado.")


def _preview(data_dir: Path, db_path: Path, start: date, end: date) -> dict:
    scripts = ROOT / "integrations" / "zepp" / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    from health_metrics import build_zepp_daily_record

    repo = LongevityRepository(db_path) if db_path.is_file() else None
    field_map = {
        "passos_zepp": "steps", "calorias_zepp": "calories", "sono_zepp_min": "sleep_minutes",
        "sono_profundo_min": "sleep_deep_min", "sono_leve_min": "sleep_light_min", "sono_rem_min": "sleep_rem_min",
        "tempo_acordado_min": "sleep_awake_min", "fc_repouso_bpm": "rhr_bpm", "fc_media_bpm": "avg_hr_bpm",
        "hrv_rmssd_media_ms": "hrv_ms", "hrv_sono_ms": "hrv_ms", "readiness": "readiness_score",
        "hrv_method": "hrv_method", "hrv_source": "hrv_source",
        "vo2_max": "vo2_max", "vo2_max_measured_at": "vo2_max_measured_at", "skin_temp_delta_c": "skin_temp_delta_c",
        "body_battery_inicial": "body_battery_start", "body_battery_final": "body_battery_end",
        "pai_diario": "pai_daily", "pai_total": "pai_total", "pai_zonas": "pai_zones_json", "pai": "pai_score",
        "spo2_media_pct": "spo2_avg_pct", "spo2_min_pct": "spo2_min_pct", "spo2_max_pct": "spo2_max_pct",
        "amostras_spo2": "spo2_measurement_count", "spo2_odi_index": "spo2_odi_index",
        "spo2_osa_decrease_pct": "spo2_osa_decrease_pct", "frequencia_respiratoria_rpm": "respiratory_rate_rpm",
        "amostras_estresse": "stress_samples", "all_day_stress_samples": "all_day_stress_samples",
        "all_day_stress_summary": "all_day_stress_summary_json", "readiness_components": "readiness_components_json",
        "sleep_score": "sleep_score", "sleep_awakenings": "sleep_awakenings", "peso_kg": "weight_kg", "imc": "bmi",
        "tempo_na_cama_min": "sleep_time_in_bed_min", "latencia_sono_min": "sleep_latency_min",
        "permanencia_pos_acordar_min": "sleep_lingering_min", "eficiencia_sono_pct": "sleep_efficiency_pct",
        "cochilos_min": "nap_minutes", "cochilos_qtd": "nap_count",
        "distancia_diaria_m": "daily_distance_m", "passos_horarios": "hourly_steps_json",
        "vo2_max_modality": "vo2_max_modality", "vo2_max_run": "vo2_max_run", "vo2_max_walking": "vo2_max_walking",
    }
    days = []
    def has_number(value: object) -> bool:
        if isinstance(value, bool) or value is None:
            return False
        if isinstance(value, (int, float)):
            return True
        if isinstance(value, dict):
            return any(has_number(child) for child in value.values())
        if isinstance(value, (list, tuple)):
            return any(has_number(child) for child in value)
        return False

    for offset in range((end - start).days + 1):
        ref = start + timedelta(days=offset)
        record = build_zepp_daily_record(data_dir, ref)
        if not _has_importable_daily_value(record):
            continue
        current = repo.get_daily_metric_by_date(ref.isoformat()) if repo else None
        fillable = []
        for key, field in field_map.items():
            value = record.get(key)
            if not has_number(value):
                continue
            if not current or current.get(field) is None:
                fillable.append(field)
        series = {key: len(value) for key, value in record.items() if key.endswith("_series") and isinstance(value, list) and value}
        days.append({"date": ref.isoformat(), "fillable_fields": sorted(fillable), "series_sample_counts": series})
    return {"mode": "preview", "days_with_data": len(days), "days": days}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", required=True, type=date.fromisoformat, help="Data inicial inclusiva (YYYY-MM-DD)")
    parser.add_argument("--end", required=True, type=date.fromisoformat, help="Data final inclusiva (YYYY-MM-DD)")
    parser.add_argument("--apply", action="store_true", help="Preencher campos vazios depois de backup e lock")
    args = parser.parse_args()
    if args.end < args.start or (args.end - args.start).days > 3650:
        parser.error("O período deve estar em ordem e conter no máximo dez anos.")

    db_path = get_db_path()
    data_dir = ROOT / "integrations" / "zepp" / "data"
    preview = _preview(data_dir, db_path, args.start, args.end)
    if not args.apply:
        print(json.dumps(preview, ensure_ascii=False, indent=2))
        return 0
    if not db_path.is_file():
        parser.error(f"Banco de dados não encontrado: {db_path}")

    with file_sync_lock(lock_path=db_path.parent / "sync.lock", timeout_seconds=5.0):
        _backup_and_verify(db_path)
        from longevidade.db.schema import initialize_db
        initialize_db(db_path)
        result = import_zepp_data(data_dir, LongevityRepository(db_path), collect=False,
                                  fill_missing_only=True, start_date=args.start, end_date=args.end)
    print(json.dumps({"mode": "applied", "preview": preview, "result": result}, ensure_ascii=False, indent=2))
    return 0 if result.get("status") == "SUCESSO" else 1


if __name__ == "__main__":
    raise SystemExit(main())
