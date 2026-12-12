"""Compara a seleção diária anterior e a proposta em bancos temporários sintéticos."""

from __future__ import annotations

import argparse
from datetime import date, timedelta
import json
from pathlib import Path
from statistics import median
import tempfile
from time import perf_counter

from longevidade.db.repository import LongevityRepository
from longevidade.db.schema import initialize_db


METRICS = ("steps", "weight_kg", "hrv_ms")


def rows_for(days: int) -> tuple[list, list, list, list]:
    manual, legacy, zepp, google = [], [], [], []
    for index in range(days):
        day = (date(2025, 1, 1) + timedelta(days=index)).isoformat()
        if index % 5 == 0:
            manual.append(({"date_ref": day, "source": "Manual", "weight_kg": 78.5}, [
                {"date_ref": day, "metric_key": "weight_kg", "source": "Manual", "method": "manual_entry"},
            ]))
        if index % 7 == 0:
            legacy.append(({"date_ref": day, "hrv_ms": 51}, []))
        for target, source, values in (
            (zepp, "Zepp", (6900 + index, 80.2, 46)),
            (google, "GoogleHealthAPI", (6500 + index, 80.0, 44)),
        ):
            metrics = dict(zip(METRICS, values))
            target.append(({"date_ref": day, "source": source, **metrics}, [
                {"date_ref": day, "metric_key": key, "source": source,
                 "observed_at": f"{day}T20:00:00Z", "quality_status": "not_verifiable", "coverage_pct": None,
                 "method": "rmssd_mean" if key == "hrv_ms" and source == "Zepp" else f"{source}_daily",
                 "device_id": "Balança sintética" if key == "weight_kg" and source == "GoogleHealthAPI" else "Relógio sintético"}
                for key in METRICS
            ]))
    return manual, legacy, zepp, google


def run(path: Path, days: int, proposed: bool, reverse: bool = False) -> dict:
    initialize_db(path)
    repository = LongevityRepository(path)
    manual, legacy, zepp, google = rows_for(days)
    repository.upsert_daily_metrics_batch(manual)
    repository.upsert_daily_metrics_batch(legacy)
    start = perf_counter()
    for series in (google, zepp) if reverse else (zepp, google):
        if proposed:
            repository.project_daily_import(series)
        else:
            previous = [
                (row, [
                    dict(item, coverage_pct=100.0, quality_status="high") if item["source"] == "GoogleHealthAPI" else item
                    for item in quality
                ]) for row, quality in series
            ]
            repository.upsert_daily_metrics_batch(previous)
    processing_ms = (perf_counter() - start) * 1000
    rows, quality = repository.get_daily_metrics_with_quality(days=days)
    fields = {
        (row["date_ref"], key): (
            row[key], provenance.get("source"), provenance.get("coverage_pct"),
        )
        for row in rows for key in METRICS
        for provenance in [quality.get(row["date_ref"], {}).get(key, {})]
    }
    timings = []
    for _ in range(10):
        start = perf_counter()
        repository.get_daily_metrics_with_quality(days=min(90, days))
        timings.append((perf_counter() - start) * 1000)
    with repository._get_connection() as conn:
        archived = conn.execute("SELECT COUNT(*) FROM health_data_points WHERE provider='daily_projection'").fetchone()[0]
    if proposed:
        for series in (zepp, google):
            assert repository.project_daily_import(series) == (0, 0)
    return {"fields": fields, "processing_ms": processing_ms, "reading_ms": median(timings), "archived": archived}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=90, choices=range(1, 366), metavar="1..365")
    args = parser.parse_args()
    build_dir = Path(__file__).resolve().parents[1] / "build"
    build_dir.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="proveniencia_", dir=build_dir) as temporary:
        path = Path(temporary)
        old = run(path / "legacy.sqlite3", args.days, False)
        new = run(path / "prospective.sqlite3", args.days, True)
        reverse = run(path / "reverse.sqlite3", args.days, True, reverse=True)
    old_fields, new_fields = old.pop("fields"), new.pop("fields")
    assert new_fields == reverse["fields"] and new["archived"] == reverse["archived"]
    report = {}
    for metric in METRICS:
        pairs = [(old_fields[key], value) for key, value in new_fields.items() if key[1] == metric]
        report[metric] = {
            "valor_alterado": sum(before[0] != after[0] for before, after in pairs),
            "origem_alterada": sum(before[1] != after[1] for before, after in pairs),
            "cobertura_desconhecida": sum(after[2] is None for _, after in pairs),
            "criterio_precedencia": sum(after[1] == "Zepp" if metric != "weight_kg" else after[1] == "GoogleHealthAPI" for _, after in pairs),
            "conflitos_entre_fontes": args.days,
            "manual_protegido": sum(after[1] == "Manual" for _, after in pairs),
            "legado_preservado": sum(after[1] is None for _, after in pairs),
        }
    print(json.dumps({"dias": args.days, "anterior": old, "proposta": new, "metricas": report}, indent=2))


if __name__ == "__main__":
    main()
