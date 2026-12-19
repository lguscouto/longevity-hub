from datetime import date, timedelta

import pytest

from longevidade.metrics.scoring import (
    READINESS_WEIGHTS,
    SCORING_VERSION,
    build_daily_readiness,
    classify_score,
    score_indicator,
)


def _observation(day: date, *, hrv: float = 42.0, rhr: float = 58.0) -> dict:
    return {
        "date_ref": day.isoformat(),
        "sleep_minutes": 420,
        "hrv_ms": hrv,
        "hrv_method": "RMSSD",
        "rhr_bpm": rhr,
        "respiratory_rate_rpm": 14.0,
        "steps": 0,
        "metric_provenance": {
            "sleep_minutes": {
                "source": "Google Health",
                "method": "sleep_daily",
                "device_id": "device-a",
                "quality_status": "high",
                "coverage_pct": 100,
                "sample_count": 1,
            },
            "hrv_ms": {
                "source": "Google Health",
                "method": "hrv_rmssd",
                "device_id": "device-a",
                "quality_status": "high",
                "coverage_pct": 100,
                "sample_count": 1,
            },
            "rhr_bpm": {
                "source": "Google Health",
                "method": "rhr_daily",
                "device_id": "device-a",
                "quality_status": "high",
                "coverage_pct": 100,
                "sample_count": 1,
            },
            "respiratory_rate_rpm": {
                "source": "Google Health",
                "method": "respiratory_sleep",
                "device_id": "device-a",
                "quality_status": "high",
                "coverage_pct": 100,
                "sample_count": 1,
            },
            "steps": {
                "source": "Google Health",
                "method": "steps_daily",
                "device_id": "device-a",
                "quality_status": "high",
                "coverage_pct": 100,
                "sample_count": 1,
            },
        },
    }


def test_score_classes_use_the_documented_internal_buckets():
    assert [classify_score(value) for value in (100, 89, 74, 59, 39, None)] == [
        "Excelente", "Boa", "Regular", "Baixa", "Muito baixa", None,
    ]


def test_missing_and_unverified_values_are_not_scored_as_zero():
    day = date(2026, 11, 28)
    missing = score_indicator("hrv_ms", None, [], date_ref=day)
    unverified = _observation(day)
    unverified["metric_provenance"]["hrv_ms"]["quality_status"] = "not_verifiable"
    hidden_score = score_indicator("hrv_ms", unverified, [], date_ref=day)

    assert missing["score"] is None
    assert missing["status"] == "no_observation"
    assert hidden_score["score"] is None
    assert hidden_score["status"] == "quality_unverified"
    assert hidden_score["value"] == 42


def test_baselines_use_only_comparable_verified_days_before_the_selected_date():
    selected = date(2026, 11, 28)
    history = [_observation(selected - timedelta(days=offset)) for offset in range(1, 31)]
    current = _observation(selected, hrv=30)
    current["metric_provenance"]["hrv_ms"]["method"] = "hrv_rmssd"
    result = score_indicator("hrv_ms", current, history, date_ref=selected)

    assert result["status"] == "scored"
    assert result["baseline"]["window_days"] == 30
    assert result["baseline"]["valid_days"] == 30
    assert result["delta_pct"] < 0
    assert result["score"] < 90
    assert result["method_version"] == SCORING_VERSION

    future = _observation(selected + timedelta(days=1), hrv=1)
    with_future = score_indicator("hrv_ms", current, history + [future], date_ref=selected)
    assert with_future["score"] == result["score"]


def test_source_or_device_change_does_not_mix_the_baseline():
    selected = date(2026, 11, 28)
    history = [_observation(selected - timedelta(days=offset)) for offset in range(1, 31)]
    for row in history:
        row["metric_provenance"]["rhr_bpm"]["device_id"] = "old-device"
    current = _observation(selected)
    result = score_indicator("rhr_bpm", current, history, date_ref=selected)

    assert result["score"] is None
    assert result["status"] == "baseline_insufficient"
    assert result["baseline"]["valid_days"] == 0


def test_civil_reference_ignores_invalid_and_duplicate_days():
    selected = date(2026, 11, 28)
    current = _observation(selected)
    history = [_observation(selected - timedelta(days=i)) for i in range(1, 10)]
    history[0]["hrv_ms"] = 0
    history[1]["hrv_ms"] = -1
    result = score_indicator("hrv_ms", current, history * 3, date_ref=selected)
    assert result["score"] is None
    assert result["baseline"]["valid_days"] == 7

    history[0]["hrv_ms"] = 42
    history[1]["hrv_ms"] = 42
    conflict = _observation(selected - timedelta(days=3), hrv=99)
    result = score_indicator("hrv_ms", current, history + [conflict], date_ref=selected)
    assert result["baseline"]["valid_days"] == 8


def test_civil_reference_requires_identifiable_provenance():
    selected = date(2026, 11, 28)
    current = _observation(selected)
    history = [_observation(selected - timedelta(days=i)) for i in range(1, 25)]
    for row in [current, *history]:
        row["metric_provenance"]["hrv_ms"]["device_id"] = None
    result = score_indicator("hrv_ms", current, history, date_ref=selected)
    assert result["score"] is None
    assert result["baseline"]["valid_days"] == 0


def test_zero_steps_is_a_valid_adherence_value_with_quality_and_goal():
    day = date(2026, 11, 28)
    result = score_indicator("steps", _observation(day), [], date_ref=day, steps_target=8000)
    assert result["score"] == 0
    assert result["status"] == "scored"
    assert result["reference"] == {"type": "daily_target", "value": 8000, "unit": "passos", "source": None}


def test_readiness_is_partial_when_two_objective_signals_are_eligible():
    selected = date(2026, 11, 28)
    history = [_observation(selected - timedelta(days=offset)) for offset in range(1, 31)]
    current = _observation(selected)
    current["metric_provenance"]["sleep_minutes"]["quality_status"] = "not_verifiable"
    result = build_daily_readiness(
        current,
        history,
        {"energy_score": 4},
        date_ref=selected,
        sleep_target_hours=7,
    )

    assert result["score"] is not None
    assert result["coverage"]["objective_components"] == 2
    assert result["confidence"] == "medium"
    assert result["coverage"]["status"] == "partial"
    assert sum(READINESS_WEIGHTS.values()) == pytest.approx(1.0)
    assert result["indicators"]["sleep_minutes"]["score"] is None
    assert result["indicators"]["hrv_ms"]["score"] is not None
    assert result["indicators"]["rhr_bpm"]["score"] is not None


def test_readiness_self_score_precedes_energy_and_legacy_rows_fall_back_to_energy():
    selected = date(2026, 11, 28)
    history = [_observation(selected - timedelta(days=offset)) for offset in range(1, 31)]
    current = _observation(selected)

    preferred = build_daily_readiness(
        current,
        history,
        {"readiness_self_score": 4, "energy_score": 1},
        date_ref=selected,
        sleep_target_hours=7,
    )
    assert preferred["indicators"]["energy_perceived"]["value"] == 4
    assert preferred["indicators"]["energy_perceived"]["method"] == "readiness_self_checkin@1"
    assert preferred["indicators"]["energy_perceived"]["score"] == 75

    legacy = build_daily_readiness(
        current,
        history,
        {"energy_score": 3},
        date_ref=selected,
        sleep_target_hours=7,
    )
    assert legacy["indicators"]["energy_perceived"]["value"] == 3
    assert legacy["indicators"]["energy_perceived"]["method"] == "daily_energy_checkin@1"


@pytest.mark.parametrize("historical_change", [
    {},
    {"method": "zepp_heart_rate_resting"},
    {"device_id": "other-device"},
    {"original_reference": None},
    {"quality_status": "stale"},
])
def test_zepp_summary_requires_traceable_comparable_rhr_history(historical_change):
    selected = date(2026, 11, 28)

    def observation(day):
        row = _observation(day)
        row["hrv_ms"] = None
        summary = {
            "source": "Zepp",
            "method": "zepp_daily_summary",
            "quality_status": "not_verifiable",
            "original_reference": "sha256:" + "a" * 64,
            "sample_count": 1,
            "coverage_pct": None,
        }
        row["metric_provenance"]["sleep_minutes"] = summary
        row["metric_provenance"]["rhr_bpm"] = {
            **summary, "method": "zepp_readiness_sleep_rhr", "device_id": "watch-1",
        }
        return row

    history = [observation(selected - timedelta(days=i)) for i in range(1, 10)]
    history[0]["metric_provenance"]["rhr_bpm"].update(historical_change)
    current = observation(selected)
    result = build_daily_readiness(current, history, None, date_ref=selected, sleep_target_hours=7)
    assert result["indicators"]["sleep_minutes"]["score"] == 100
    if historical_change:
        assert result["score"] is None
        assert result["indicators"]["rhr_bpm"]["baseline"]["valid_days"] == 8
    else:
        assert result["score"] == 96
        assert result["confidence"] == "low"
        assert result["coverage"] == {"objective_components": 2, "objective_weight": 0.6, "status": "partial"}
        assert "cobertura de medição desconhecida" in result["limitations"][0]
        assert result["indicators"]["rhr_bpm"]["baseline"]["valid_days"] == 9

    strict = score_indicator("rhr_bpm", current, history, date_ref=selected)
    assert strict["status"] == "quality_unverified"
