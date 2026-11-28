from __future__ import annotations

import json
from pathlib import Path

from longevidade.ingestion.zepp_importer import _workout_detail_events
from longevidade.ingestion.zepp_workout_decoder import (
    decode_zepp_heart_zones,
    decode_zepp_strength_workout,
    decode_zepp_workout_detail,
)


def _detail_payload() -> dict:
    return {"data": {
        "trackid": "1760000000",
        "time": "1;1;1;1;1",
        "heart_rate": "-1,100;1,2;1,3;1,bad;1,4",
        "speed": "0,0.0;1,2.5;1,3.0",
        "gait": "1,0,105,170;1,0,110,175",
        "currentDistance": "1,10000;1,10200;1,10199",
        "longitude_latitude": "100000000,200000000;100000,200000",
        "altitude": "-2000000;12000",
        "lap": "0,300,500,s00000000000,130,300,other;1,300,500,s00000000000,140,600,other",
        "strengthSets": "[]",
    }}


def test_decoder_interprets_verified_series_and_preserves_route_and_laps():
    decoded = decode_zepp_workout_detail(
        _detail_payload(), {"dis": 2000, "duration_seconds": 600}, sport_code=1,
    )

    assert decoded is not None
    assert decoded["schema_version"] == 1
    assert decoded["series"]["heart_rate"]["unit"] == "bpm"
    assert decoded["series"]["heart_rate"]["sample_count"] == 3
    assert decoded["series"]["speed"]["points"][-1]["value"] == 3.0
    assert decoded["series"]["cadence"]["points"][-1]["value"] == 175
    assert decoded["series"]["stride"]["points"][-1]["value"] == 110
    assert decoded["series"]["distance"]["points"][-1]["value"] == 102.0
    assert len(decoded["route"]) == 2
    assert decoded["route"][0]["latitude"] == 1.0
    # Laps disagree with the deliberately larger summary distance and are refused.
    assert decoded["laps"] == []


def test_decoder_keeps_laps_only_when_they_reconcile_to_the_workout():
    payload = _detail_payload()
    payload["data"]["lap"] = "0,300,500,s00000000000,130,300,other;1,300,500,s00000000000,140,600,other"
    decoded = decode_zepp_workout_detail(payload, {"dis": 1000, "duration_seconds": 600}, sport_code=1)
    assert decoded is not None
    assert [lap["distance_m"] for lap in decoded["laps"]] == [500.0, 500.0]
    assert [lap["duration_seconds"] for lap in decoded["laps"]] == [300, 300]


def test_decoder_rejects_bad_timestamps_and_drops_invalid_route_tail():
    assert decode_zepp_workout_detail({"data": {"trackid": "bad"}}) is None
    payload = _detail_payload()
    payload["data"]["longitude_latitude"] = "100000000,200000000;bad,200000"
    decoded = decode_zepp_workout_detail(payload)
    assert decoded is not None
    assert len(decoded["route"]) == 1
    assert decoded["route_dropped_points"] == 1


def test_workout_detail_events_are_idempotent_and_include_decoded_data(tmp_path: Path):
    detail = _detail_payload()
    (tmp_path / "workout_details.json").write_text(json.dumps({"items": [
        {"trackid": "1760000000", "sport": 1, "status": "complete", "detail": detail},
    ]}), encoding="utf-8")
    (tmp_path / "workout_history.json").write_text(json.dumps({"data": {"summary": [
        {"trackid": "1760000000", "dis": 1000, "run_time": 600},
    ]}}), encoding="utf-8")

    first = _workout_detail_events(tmp_path)
    second = _workout_detail_events(tmp_path)
    assert first[0]["id"] == second[0]["id"]
    normalized = json.loads(first[0]["normalized_json"])
    assert normalized["decoded"]["coverage"]["heart_rate"] == 3
    assert first[0]["parser_version"] == "2"


def test_decode_zepp_heart_zones_six_bands_preserves_percentages_and_bounds():
    zones = decode_zepp_heart_zones("100,109;200,139;300,158;50,165;25,180;25,189")
    assert zones is not None
    assert zones["total_seconds"] == 700
    assert zones["zone_count"] == 6
    assert zones["zones"][0]["zone_label"] == "Abaixo de Z1"
    assert zones["zones"][0]["lower_bpm"] == 0
    assert zones["zones"][0]["upper_bpm"] == 109
    assert zones["zones"][2]["zone_label"] == "Zona 2"
    assert zones["zones"][2]["lower_bpm"] == 139
    assert zones["zones"][2]["upper_bpm"] == 158
    assert zones["zones"][2]["percent"] == 42.9


def test_strength_decoder_handles_bodyweight_rest_rows_and_lcs_reconciliation():
    def lap_row(idx: int, action_code: int, reps: int, weight: float, unit: int, sec: int = 40, hr: int = 128) -> str:
        cols = ["0"] * 45
        cols[0] = str(idx)
        cols[1] = str(sec)
        cols[4] = str(hr)
        cols[15] = "12.5"
        cols[21] = str(weight)
        cols[22] = str(reps)
        cols[23] = str(unit)
        cols[28] = str(action_code)
        cols[43] = str(sec * 1000)
        return ",".join(cols)

    # 3 séries reais + 1 linha de descanso (ação 0, reps 0, peso -1) + exercício de peso corporal (unit -1, peso -1)
    lap_str = ";".join([
        lap_row(0, 6, 10, 60.0, 0),       # Supino Reto 60kg
        lap_row(1, 0, 0, -1, -1),         # Descanso -> deve ser ignorado sem abortar
        lap_row(2, 65, 12, 16.0, 0),      # Rosca Direta removida na edição no app
        lap_row(3, 62, 15, -1, -1),       # Flexão de Braço (peso corporal, unit -1!)
    ])
    detail = {"data": {"trackid": "1760000000", "lap": lap_str}}
    raw_summary = {
        "trackid": "1760000000",
        "type": 52,
        "total_group": 2,
        "restTimeBetweenGroupsWithMillis": 180000,
        "strength_training_group": json.dumps([
            {"actionType": 6, "count": 12},
            {"actionType": 62, "count": 15},
        ]),
        "detail": detail,
    }
    decoded = decode_zepp_workout_detail(detail, sport_code=52)
    assert decoded is not None
    assert len(decoded["strength_sets"]) == 3
    assert decoded["strength_sets"][2]["action_name_pt"] == "Flexão de Braço"

    strength = decode_zepp_strength_workout(raw_summary, decoded)
    assert strength is not None
    assert strength["total_sets"] == 2
    assert strength["total_reps"] == 27
    assert strength["total_volume_kg"] == 720.0  # 12 reps editadas * 60 kg
    assert strength["rest_seconds"] == 180
    assert [g["action_name_pt"] for g in strength["exercise_groups"]] == ["Supino Reto", "Flexão de Braço"]
    assert strength["exercise_groups"][0]["muscle_group_pt"] == "Peitoral"
