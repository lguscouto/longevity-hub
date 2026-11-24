from longevidade.db.schema import initialize_db
from longevidade.db.repository import LongevityRepository, normalize_daily_metric_row


def test_save_and_get_daily_metric_quality(tmp_path):
    db_file = tmp_path / "test_quality.sqlite3"
    initialize_db(db_file)
    repo = LongevityRepository(db_file)

    quality_data = [
        {
            "date_ref": "2026-08-05",
            "metric_key": "hrv_ms",
            "source": "Zepp",
            "sample_count": 14,
            "coverage_pct": 85.0,
            "quality_status": "high",
            "warnings": [],
        },
        {
            "date_ref": "2026-08-05",
            "metric_key": "rhr_bpm",
            "source": "Zepp",
            "sample_count": 1,
            "coverage_pct": 50.0,
            "quality_status": "medium",
            "warnings": ["Baixa densidade de amostras"],
        },
    ]

    repo.save_daily_metric_quality(quality_data)

    retrieved = repo.get_daily_metric_quality("2026-08-05")
    assert len(retrieved) == 2
    
    hrv = next(item for item in retrieved if item["metric_key"] == "hrv_ms")
    assert hrv["quality_status"] == "high"
    assert hrv["coverage_pct"] == 85.0

    rhr = next(item for item in retrieved if item["metric_key"] == "rhr_bpm")
    assert rhr["quality_status"] == "medium"
    assert "Baixa densidade de amostras" in rhr["warnings"]


def test_normalize_daily_metric_row_clears_zero_sleep_sentinel_and_preserves_valid_sleep():
    unworn = normalize_daily_metric_row({
        "date_ref": "2026-11-24",
        "steps": 1720,
        "sleep_minutes": 0,
        "sleep_deep_min": 0,
        "sleep_light_min": 0,
        "sleep_rem_min": 0,
        "sleep_awake_min": 0,
        "sleep_start": None,
        "sleep_end": None,
        "sleep_score": 0.0,
        "sleep_awakenings": 0,
    })
    assert unworn["steps"] == 1720
    assert unworn["sleep_minutes"] is None
    assert unworn["sleep_deep_min"] is None
    assert unworn["sleep_score"] is None
    assert unworn["sleep_awakenings"] is None

    valid = normalize_daily_metric_row({
        "date_ref": "2026-11-22",
        "sleep_minutes": 381,
        "sleep_deep_min": 85,
        "sleep_light_min": 209,
        "sleep_rem_min": 87,
        "sleep_start": "2026-11-22T02:20:00-03:00",
        "sleep_end": "2026-11-22T09:54:00-03:00",
        "sleep_score": 59.0,
    })
    assert valid["sleep_minutes"] == 381
    assert valid["sleep_score"] == 59.0
