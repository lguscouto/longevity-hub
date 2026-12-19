from datetime import date, datetime, timedelta
import json
from zoneinfo import ZoneInfo

import pytest

from longevidade.metrics.nightly_observations import add_night_series, sleep_nights
from longevidade.metrics.nightly_scoring import (
    NIGHTLY_SCORING_VERSION,
    OBJECTIVE_WEIGHTS,
    build_nightly_readiness,
    score_nightly_indicator,
)


TODAY = date(2026, 6, 12)
ZONE = ZoneInfo("America/Sao_Paulo")


def _event():
    start = datetime(2026, 6, 11, 23, 30, tzinfo=ZONE)
    end = start + timedelta(hours=8)
    body = {
        "start_time": start.isoformat(), "end_time": end.isoformat(),
        "minutes": {"deep": 100, "light": 265, "rem": 105, "awake": 10},
    }
    return {"id": "sleep-test", "device_id": "clock", "normalized_json": json.dumps(body)}


def _sample(night, minutes, *, device="30,012345ABCDEF", value=40):
    return {
        "start_time": (night["start"] + timedelta(minutes=minutes)).isoformat(),
        "value": value, "raw_json": json.dumps({"device_id": device}),
    }


def test_nightly_series_crosses_midnight_and_deduplicates_without_rewriting_raw_device():
    key = TODAY.isoformat()
    nights = sleep_nights([_event()], ZONE, key, key)
    night = nights[key]
    points = [_sample(night, i) for i in range(0, 480, 5)]
    duplicate = _sample(night, 60, device="14,012345abcdef")
    points += [duplicate, _sample(night, -1, value=200), _sample(night, 480, value=200)]

    add_night_series(nights, points, rmssd=True)

    assert night["rmssd"]["status"] == "eligible"
    assert night["rmssd"]["sample_count"] == 96
    assert night["rmssd"]["coverage_pct"] == 100
    assert night["rmssd"]["value"] == 40
    assert night["light_minutes"] == 265
    assert json.loads(duplicate["raw_json"])["device_id"] == "14,012345abcdef"


def test_nightly_measurement_remains_visible_when_identity_is_missing():
    key = TODAY.isoformat()
    nights = sleep_nights([_event()], ZONE, key, key)
    night = nights[key]
    add_night_series(nights, [_sample(night, i, device=None) for i in range(0, 480, 5)], rmssd=True)
    assert night["rmssd"]["status"] == "coverage_unknown"
    assert night["rmssd"]["value"] == 40
    assert night["rmssd"]["sample_count"] == 96
    assert night["rmssd"]["coverage_pct"] == 100


def test_zepp_importer_normalizes_rmssd_packet_count_for_daily_device_identity():
    from longevidade.ingestion.zepp_importer import _metric_device_id

    record = {"hrv_rmssd_series": [
        ("2026-06-11T23:30:00-03:00", 40, "96,012345abcdef"),
        ("2026-06-12T00:05:00-03:00", 41, "117,012345ABCDEF"),
    ]}
    assert _metric_device_id(record, "hrv_ms") == "012345ABCDEF"


@pytest.mark.parametrize(("variant", "status"), [
    ("gaps", "insufficient_coverage"), ("unknown_device", "coverage_unknown"),
    ("second_device", "invalid"), ("conflicting_duplicate", "invalid"),
])
def test_nightly_series_keeps_coverage_and_conflict_states_distinct(variant, status):
    key = TODAY.isoformat()
    nights = sleep_nights([_event()], ZONE, key, key)
    night = nights[key]
    points = [_sample(night, i) for i in range(0, 480, 5)]
    if variant == "gaps":
        points = points[:45] + points[60:]
    elif variant == "unknown_device":
        points.append(_sample(night, 1, device=None))
    elif variant == "second_device":
        points.append(_sample(night, 1, device="15,000000ABCDEF"))
    else:
        points.append(_sample(night, 60, value=65))
    add_night_series(nights, points, rmssd=True)

    assert night["rmssd"]["status"] == status
    if variant == "gaps":
        assert night["rmssd"]["coverage_pct"] > 70
        assert night["rmssd"]["max_gap_minutes"] > 60


def _row(day, *, rmssd=42, watch="watch-a", awake=10, deep=100, rem=105, rhr=62):
    night = {
        "id": "test-night", "device_id": "sleep-watch", "start_local": f"{day - timedelta(days=1)}T23:10:00",
        "end_local": f"{day}T06:20:00", "sleep_minutes": 420, "deep_minutes": deep,
        "rem_minutes": rem, "waso_minutes": awake, "awakenings": None, "zepp_score": None,
        "latency_minutes": None, "efficiency_pct": None,
        "rmssd": {"status": "eligible", "value": rmssd, "device_id": watch, "source": "Zepp", "method": "RMSSD",
                  "coverage_pct": 95, "signal_quality": "unknown"},
        "heart_rate": {"status": "eligible", "value": rhr, "device_id": "hr-watch", "source": "Zepp",
                       "method": "HR", "coverage_pct": 95, "signal_quality": "unknown"},
    }
    return {"date_ref": day.isoformat(), "sleep_night": night}


def _history(days):
    return [_row(TODAY - timedelta(days=i)) for i in range(1, days + 1)]


def test_complete_score_uses_fixed_weights_while_eligible_partial_components_are_visible():
    history = _history(25)
    current = _row(TODAY)
    complete = build_nightly_readiness(current, history, {"readiness_self_score": 2},
                                       date_ref=TODAY, sleep_target_hours=7)
    assert complete["score"] == 86
    assert {c["metric_key"]: c["weight"] for c in complete["components"]} == OBJECTIVE_WEIGHTS
    assert complete["indicators"]["energy_perceived"]["value"] == 2
    assert complete["indicators"]["energy_perceived"]["score"] is None
    assert complete["confidence"] == "low"

    new_device = _row(TODAY, watch="watch-b")
    partial = build_nightly_readiness(new_device, history, None, date_ref=TODAY, sleep_target_hours=7)
    assert partial["score"] is None
    assert partial["coverage"]["objective_components"] == 2
    assert partial["indicators"]["hrv_nightly"]["value"] == 42
    assert partial["indicators"]["hrv_nightly"]["baseline"]["valid_days"] == 0
    assert partial["indicators"]["hrv_nightly"]["status"] == "calibrating"


def test_rmssd_excludes_current_and_future_and_distinguishes_provisional_reference():
    current = _row(TODAY, rmssd=400)
    result = score_nightly_indicator("hrv_nightly", current, _history(9) + [current, _row(
        TODAY + timedelta(days=1), rmssd=350,
    )], TODAY, 7)
    assert result["score"] == 0
    assert result["personal_status"] == "acima do habitual"
    assert result["baseline"]["kind"] == "provisional"
    assert result["baseline"]["valid_days"] == 9
    assert result["baseline"]["median"] == pytest.approx(42)
    assert result["confidence"] == "low"
    short_recent = [_row(TODAY - timedelta(days=i)) for i in [1, 2, *range(8, 29)]]
    result = score_nightly_indicator("hrv_nightly", current, short_recent, TODAY, 7)
    assert result["status"] == "calibrating"
    assert result["baseline"]["kind"] == "principal"
    assert result["baseline"]["recent_valid_days"] == 2


def test_sleep_continuity_reduces_the_score_and_a_missing_stage_has_no_zero_or_renormalization():
    history = _history(24)
    normal = score_nightly_indicator("sleep_composite", _row(TODAY), history, TODAY, 7)
    disrupted = score_nightly_indicator("sleep_composite", _row(TODAY, awake=50), history, TODAY, 7)
    less_deep = score_nightly_indicator("sleep_composite", _row(TODAY, deep=10), history, TODAY, 7)
    incomplete = score_nightly_indicator("sleep_composite", _row(TODAY, rem=None), history, TODAY, 7)

    assert normal["score"] > disrupted["score"]
    assert 0 < normal["score"] - less_deep["score"] <= 10
    assert set(normal["sleep_components"]) == {"duration", "continuity", "deep", "rem"}
    assert incomplete["sleep_components"]["duration"]["score"] == 85
    assert incomplete["sleep_components"]["rem"]["status"] == "missing"
    assert incomplete["score"] is None


def test_short_sleep_curve_caps_readiness_below_70_and_recent_debt_fades_after_recovery():
    history = _history(25)
    short_night = _row(TODAY)
    short_night["sleep_night"].update({
        "sleep_minutes": 218, "deep_minutes": 52, "rem_minutes": 33, "waso_minutes": 41,
    })

    isolated_short = build_nightly_readiness(short_night, history, None, date_ref=TODAY, sleep_target_hours=7)

    duration = isolated_short["indicators"]["sleep_composite"]["sleep_components"]["duration"]
    assert NIGHTLY_SCORING_VERSION == "health-scoring@2.1.1"
    assert duration["score"] == pytest.approx(18.57, abs=0.02)
    assert isolated_short["score"] <= 69
    assert isolated_short["sleep_history"]["penalty_points"] == 0

    repeated_short_history = _history(25)
    for item in repeated_short_history[:2]:
        item["sleep_night"].update({
            "sleep_minutes": 218, "deep_minutes": 52, "rem_minutes": 33, "waso_minutes": 41,
        })
    short = build_nightly_readiness(
        short_night, repeated_short_history, None, date_ref=TODAY, sleep_target_hours=7,
    )
    assert short["sleep_history"]["window_nights"] == 3
    assert short["sleep_history"]["observed_nights"] == 2
    assert short["sleep_history"]["short_nights"] == 2
    assert short["sleep_history"]["consecutive_short_nights"] == 2
    assert short["score"] < 70
    assert any(factor["metric"] == "sleep_history" and factor["impact"] == "negative" for factor in short["factors"])
    assert "3 noites consecutivas" in short["primary_action"]

    recovery_rows = [short_night, *repeated_short_history]
    recovery_scores = []
    for offset in (1, 2, 3):
        recovery_day = TODAY + timedelta(days=offset)
        recovery_night = _row(recovery_day)
        recovered = build_nightly_readiness(
            recovery_night, recovery_rows, None, date_ref=recovery_day, sleep_target_hours=7,
        )
        recovery_scores.append(recovered["score"])
        recovery_rows = [recovery_night, *recovery_rows]

    assert recovery_scores[0] > short["score"]
    assert recovery_scores[0] < recovery_scores[1] < recovery_scores[2]
    assert "atingiu sua meta" in build_nightly_readiness(
        _row(TODAY + timedelta(days=1)), [short_night, *repeated_short_history], None,
        date_ref=TODAY + timedelta(days=1), sleep_target_hours=7,
    )["primary_action"]


def test_sleep_history_does_not_bridge_a_missing_night_as_a_consecutive_streak():
    history = _history(25)
    history[0].pop("sleep_night")
    history[1]["sleep_night"].update({
        "sleep_minutes": 218, "deep_minutes": 52, "rem_minutes": 33, "waso_minutes": 41,
    })
    current = _row(TODAY)
    current["sleep_night"].update({
        "sleep_minutes": 218, "deep_minutes": 52, "rem_minutes": 33, "waso_minutes": 41,
    })

    result = build_nightly_readiness(current, history, None, date_ref=TODAY, sleep_target_hours=7)

    assert result["sleep_history"]["observed_nights"] == 1
    assert result["sleep_history"]["short_nights"] == 1
    assert result["sleep_history"]["consecutive_short_nights"] == 0
    assert "consecutivas" not in result["primary_action"]


def test_aasm_duration_context_is_limited_to_known_adult_age_range():
    history = _history(24)
    row = _row(TODAY)
    adult = build_nightly_readiness(row, history, None, date_ref=TODAY, sleep_target_hours=6, adult_age=32)
    unknown_age = build_nightly_readiness(row, history, None, date_ref=TODAY, sleep_target_hours=6)
    assert adult["indicators"]["sleep_composite"]["sleep_context"]["adult_duration_context"] is True
    assert adult["indicators"]["sleep_composite"]["sleep_context"]["adult_reference_applicable"] is True
    assert unknown_age["indicators"]["sleep_composite"]["sleep_context"]["adult_duration_context"] is False
    assert unknown_age["indicators"]["sleep_composite"]["sleep_context"]["adult_reference_applicable"] is False


def test_confirmed_awake_resting_can_be_in_aha_range_and_above_personal_baseline():
    def add_awake(row, value):
        row.update({"rhr_bpm": value, "metric_provenance": {
            "rhr_bpm": {"source": "Manual", "method": "awake_resting", "quality_status": "high"},
        }})
        return row

    current = add_awake(_row(TODAY, rhr=72), 75)
    history = [add_awake(_row(TODAY - timedelta(days=i)), 71 if i <= 2 else 65) for i in range(1, 30)]
    result = score_nightly_indicator("readiness_heart_rate", current, history, TODAY, 7)
    awake = result["cardiovascular"]["awake_resting"]
    assert result["value"] == 72
    assert "aha_context" not in result["cardiovascular"]["sleep_mean"]
    assert awake["aha_context"] == "dentro da faixa geral"
    assert awake["delta_bpm"] == 10
    assert awake["personal_status"] == "elevada"
    assert awake["sustained_elevation"] is True


def test_heart_rate_uses_the_first_series_with_an_eligible_personal_reference():
    current = _row(TODAY)
    current.update({"rhr_bpm": 68, "metric_provenance": {
        "rhr_bpm": {"source": "Zepp", "method": "zepp_heart_rate_resting",
                    "device_id": "watch", "quality_status": "high"},
    }})
    history = []
    for offset in range(1, 30):
        row = _row(TODAY - timedelta(days=offset))
        row["sleep_night"]["heart_rate"] = {"status": "missing"}
        row.update({"rhr_bpm": 65, "metric_provenance": {
            "rhr_bpm": {"source": "Zepp", "method": "zepp_heart_rate_resting",
                        "device_id": "watch", "quality_status": "high"},
        }})
        history.append(row)

    result = score_nightly_indicator("readiness_heart_rate", current, history, TODAY, 7)

    assert result["label"] == "FC estimada pela Zepp"
    assert result["score"] is not None
    assert result["cardiovascular"]["sleep_mean"]["status"] == "calibrating"
    assert result["cardiovascular"]["manufacturer"]["score"] is not None


def test_provisional_sleep_and_unknown_zepp_summary_have_capped_confidence():
    current = _row(TODAY)
    sleep = score_nightly_indicator("sleep_composite", current, _history(9), TODAY, 7)
    assert sleep["score"] is not None
    assert sleep["confidence_index"] == 59
    assert sleep["confidence"] == "low"

    def summary(row, value=65):
        row["sleep_night"].pop("heart_rate")
        row.update({"rhr_bpm": value, "metric_provenance": {"rhr_bpm": {
            "source": "Zepp", "method": "zepp_heart_rate_resting", "device_id": "watch",
            "quality_status": "not_verifiable", "coverage_pct": None, "sample_count": 1,
            "original_reference": "sha256:" + "a" * 64, "warnings": [],
        }}})
        return row

    result = score_nightly_indicator("readiness_heart_rate", summary(_row(TODAY)),
                                     [summary(r) for r in _history(24)], TODAY, 7)
    assert result["score"] is not None
    assert result["confidence_index"] == 59


def test_duplicate_days_do_not_inflate_reference_and_conflicts_are_excluded():
    current = _row(TODAY)
    history = _history(8)
    result = score_nightly_indicator("hrv_nightly", current, history * 4, TODAY, 7)
    assert result["score"] is None
    assert result["baseline"]["valid_days"] == 8
    history.append(_row(TODAY - timedelta(days=1), rmssd=55))
    result = score_nightly_indicator("hrv_nightly", current, history, TODAY, 7)
    assert result["baseline"]["valid_days"] == 7


@pytest.mark.parametrize("value", [-1, 0, float("nan"), float("inf")])
def test_invalid_nightly_rmssd_never_enters_logarithm(value):
    result = score_nightly_indicator("hrv_nightly", _row(TODAY, rmssd=value), _history(24), TODAY, 7)
    assert result["score"] is None
    assert result["status"] == "invalid"


def test_unknown_device_cannot_establish_nightly_baseline():
    current = _row(TODAY, watch=None)
    result = score_nightly_indicator("hrv_nightly", current, _history(24), TODAY, 7)
    assert result["score"] is None
    assert result["status"] == "coverage_unknown"


@pytest.mark.parametrize("axis", ["source", "method"])
def test_reference_never_mixes_sources_or_protocols(axis):
    current = _row(TODAY)
    history = _history(24)
    for row in history:
        row["sleep_night"]["rmssd"][axis] = "different"
    result = score_nightly_indicator("hrv_nightly", current, history, TODAY, 7)
    assert result["score"] is None
    assert result["baseline"]["valid_days"] == 0
