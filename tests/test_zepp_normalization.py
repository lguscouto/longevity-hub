"""
Testes unitários para normalização de métricas do Zepp:
- Fuso horário local
- Duração e contagem de treinos por data de referência
- Temperatura da pele calibrada
- Body battery inicial e final
"""

from __future__ import annotations

import sys
import tempfile
import unittest
import base64
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

BASE_DIR = Path(__file__).resolve().parent.parent
ZEPP_SCRIPTS_DIR = BASE_DIR / "integrations" / "zepp" / "scripts"
if str(ZEPP_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(ZEPP_SCRIPTS_DIR))

from health_metrics import (
    APP_TIMEZONE,
    _body_battery_values,
    _band_heart_rate_samples,
    _heart_rate_values,
    _hrv_rmssd_values,
    _merge_event_payloads,
    _respiratory_rate_series,
    _body_battery_series,
    _all_day_stress_values,
    _day_from_timestamp,
    _select_band_values,
    _select_advanced_band_metrics,
    _select_weight,
    _vo2_measurement_details,
    _sleep_score_values,
    _temperature_values,
    _workout_values,
    build_zepp_daily_record,
    get_workout_duration_seconds,
)
from storage_utils import atomic_write_json


class ZeppNormalizationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_timezone_conversion_near_utc_midnight(self):
        # 2026-08-31 01:30 UTC -> 2026-08-30 22:30 em America/Sao_Paulo (-03:00)
        dt_utc = datetime(2026, 8, 31, 1, 30, tzinfo=timezone.utc)
        ts = dt_utc.timestamp()

        local_day = _day_from_timestamp(ts, tz=ZoneInfo("America/Sao_Paulo"))
        self.assertEqual(local_day, date(2026, 8, 30))

    def test_band_heart_rate_series_converts_all_1440_minute_offsets(self):
        day = date(2026, 8, 1)
        minute_values = bytearray(1440)
        minute_values[0] = 60
        minute_values[59] = 61
        minute_values[60] = 62
        minute_values[1439] = 70
        payload = {"data": [{
            "date_time": day.isoformat(),
            "data_hr": base64.b64encode(minute_values).decode("ascii"),
            "device_id": "watch-test",
        }]}

        samples = _band_heart_rate_samples(payload, day)

        self.assertEqual(len(samples), 4)
        self.assertEqual(
            [sample[0] for sample in samples],
            [
                datetime.combine(day, datetime.min.time(), tzinfo=APP_TIMEZONE) + timedelta(minutes=offset)
                for offset in (0, 59, 60, 1439)
            ],
        )
        self.assertEqual([sample[1] for sample in samples], [60, 61, 62, 70])

    def test_workout_duration_extraction_keys(self):
        self.assertEqual(get_workout_duration_seconds({"run_time": 1800}), 1800)
        self.assertEqual(get_workout_duration_seconds({"duration": 2400}), 2400)
        self.assertEqual(get_workout_duration_seconds({"durationTime": 3600}), 3600)
        self.assertEqual(get_workout_duration_seconds({"totalTime": 1200}), 1200)
        self.assertEqual(get_workout_duration_seconds({"duration_min": 45}), 2700.0)
        self.assertIsNone(get_workout_duration_seconds({}))

    def test_workouts_filtered_by_reference_date(self):
        # Timestamps para 2026-08-01 10:00, 2026-08-01 16:00, e 2026-08-02 09:00 em America/Sao_Paulo
        ts_day1_a = datetime(2026, 8, 1, 10, 0, tzinfo=APP_TIMEZONE).timestamp()
        ts_day1_b = datetime(2026, 8, 1, 16, 0, tzinfo=APP_TIMEZONE).timestamp()
        ts_day2 = datetime(2026, 8, 2, 9, 0, tzinfo=APP_TIMEZONE).timestamp()

        payload = {
            "data": {
                "summary": [
                    {"trackid": str(int(ts_day1_a)), "run_time": 1800},  # 30 min
                    {"trackid": str(int(ts_day1_b)), "duration": 2400},  # 40 min
                    {"trackid": str(int(ts_day2)), "totalTime": 3600},   # 60 min
                ]
            }
        }

        # Dia 1: 2 treinos, 70 min total
        count_d1, dur_d1 = _workout_values(payload, date(2026, 8, 1), tz=APP_TIMEZONE)
        self.assertEqual(count_d1, 2)
        self.assertEqual(dur_d1, 70.0)

        # Dia 2: 1 treino, 60 min total
        count_d2, dur_d2 = _workout_values(payload, date(2026, 8, 2), tz=APP_TIMEZONE)
        self.assertEqual(count_d2, 1)
        self.assertEqual(dur_d2, 60.0)

        # Dia 3: 0 treinos
        count_d3, dur_d3 = _workout_values(payload, date(2026, 8, 3), tz=APP_TIMEZONE)
        self.assertEqual(count_d3, 0)
        self.assertIsNone(dur_d3)

    def test_temperature_values_calibration_and_sentinels(self):
        ref = date(2026, 8, 1)
        ts_base = datetime(2026, 8, 1, 8, 0, tzinfo=APP_TIMEZONE).timestamp()

        # Caso válido: 15 centésimos = 0.15°C
        payload_valid = {
            "items": [
                {
                    "timestamp": ts_base,
                    "value": {
                        "skinTempCalibrated": 15,
                        "skinTempScore": 88,
                    },
                }
            ]
        }
        delta_c, score = _temperature_values(payload_valid, ref)
        self.assertEqual(delta_c, 0.15)
        self.assertEqual(score, 88)

        # Sentinela 32767 descartada
        payload_sentinel = {
            "items": [
                {
                    "timestamp": ts_base,
                    "value": {
                        "skinTempCalibrated": 32767,
                        "skinTempScore": 0,
                    },
                }
            ]
        }
        delta_c_inv, score_inv = _temperature_values(payload_sentinel, ref)
        self.assertIsNone(delta_c_inv)
        self.assertIsNone(score_inv)

    def test_body_battery_initial_and_final(self):
        ref = date(2026, 8, 1)
        ts_base = datetime(2026, 8, 1, 0, 0, tzinfo=APP_TIMEZONE).timestamp()
        payload = {
            "items": [
                {"timestamp": ts_base + 3600 * 6, "value": {"value": 85}},   # 06:00 -> 85
                {"timestamp": ts_base + 3600 * 12, "value": {"value": 60}},  # 12:00 -> 60
                {"timestamp": ts_base + 3600 * 22, "value": {"value": 30}},  # 22:00 -> 30
            ]
        }
        init_bb, final_bb = _body_battery_values(payload, ref)
        self.assertEqual(init_bb, 85)
        self.assertEqual(final_bb, 30)

    def test_hrv_sample_offset_is_milliseconds_and_keeps_local_day(self):
        ref = date(2026, 11, 1)
        start = datetime(2026, 11, 1, 23, 58, tzinfo=APP_TIMEZONE)
        payload = {"items": [{"value": {"startTime": int(start.timestamp() * 1000), "samples": [
            {"s": 120_000, "hrv": 44}, {"s": 60_000, "hrv": 55}
        ]}}]}
        self.assertEqual(_hrv_rmssd_values(payload, ref), [55])
        self.assertEqual(_hrv_rmssd_values(payload, date(2026, 11, 2)), [44])

    def test_body_battery_reads_nested_samples_and_keeps_zero(self):
        ref = date(2026, 8, 1)
        start = int(datetime(2026, 8, 1, 0, 0, tzinfo=APP_TIMEZONE).timestamp() * 1000)
        payload = {"items": [{"timestamp": start, "value": {"startTime": start, "samples": [
            {"s": 0, "total": 0, "physical": 32, "mental": 0},
            {"s": 60_000, "total": 70, "physical": 255, "mental": 55},
        ]}}]}
        self.assertEqual(_body_battery_values(payload, ref), (0, 70))
        series = _body_battery_series(payload, ref)
        self.assertEqual(series[0][1], {"total": 0, "physical": 32, "mental": 0})
        self.assertNotIn("physical", series[1][1])

    def test_heart_rate_base64_and_band_minute_series(self):
        ref = date(2026, 8, 1)
        generated = int(datetime(2026, 8, 1, 12, 0, tzinfo=APP_TIMEZONE).timestamp())
        payload = {"items": [{"generatedTime": generated, "type": 1,
                              "heartRateData": base64.b64encode(bytes([61])).decode()}]}
        self.assertEqual(_heart_rate_values(payload, ref), (None, 61))
        samples = bytes([0, 255, 61]) + bytes(1437)
        band = {"data": [{"date_time": ref.isoformat(), "data_hr": base64.b64encode(samples).decode()}]}
        decoded = _band_heart_rate_samples(band, ref)
        self.assertEqual(len(decoded), 1)
        self.assertEqual(decoded[0][1], 61)

    def test_all_day_stress_decodes_curves_and_zero_scores(self):
        ref = date(2026, 8, 1)
        ts = int(datetime(2026, 8, 1, 12, 0, tzinfo=APP_TIMEZONE).timestamp() * 1000)
        payload = {"items": [{"timestamp": ts, "avgStress": "0", "data": json.dumps([
            {"time": ts, "value": 0}, {"time": ts + 60_000, "value": 25}
        ])}]}
        summary, series = _all_day_stress_values(payload, ref)
        self.assertEqual(summary["avgStress"], 0)
        self.assertEqual([point[1] for point in series], [0, 25])

    def test_respiration_decodes_minute_grid_without_filling_missing_zeroes(self):
        ref = date(2026, 8, 1)
        timestamp = int(datetime(2026, 8, 1, 0, 0, tzinfo=APP_TIMEZONE).timestamp() * 1000)
        values = bytes([0, 12, 255, 18]) + bytes(1436)
        payload = {"items": [{"timestamp": timestamp, "value": {
            "measurements": base64.b64encode(values).decode(), "timeZone": {"offset": -10800},
        }}]}
        points = _respiratory_rate_series(payload, ref)
        self.assertEqual([point[1] for point in points], [12, 18])
        self.assertEqual(points[0][0].hour, 0)
        self.assertEqual(points[0][0].minute, 1)
        self.assertEqual(points[1][0].minute, 3)
        self.assertEqual([point[0].date() for point in points], [ref, ref])

    def test_supplemental_spo2_snapshot_merges_without_exact_duplicates(self):
        click = {"items": [{"timestamp": 1, "type": "click", "value": 97}]}
        full = {"items": [
            {"timestamp": 1, "type": "click", "value": 97},
            {"timestamp": 2, "type": "night", "value": 95},
        ]}
        merged = _merge_event_payloads(click, full)
        self.assertEqual(merged["items"], [click["items"][0], full["items"][1]])

    def test_active_calories_extraction(self):
        import base64
        import json

        ref = date(2026, 8, 1)
        summary = {
            "stp": {"ttl": 10500, "cal": 650},
            "slp": {"dp": 60, "lt": 180, "dt": 80, "wk": 10},
        }
        b64 = base64.b64encode(json.dumps(summary).encode()).decode()
        payload = {"data": [{"date_time": "2026-08-01", "summary": b64}]}

        steps, cals, sleep_min, dp, lt, dt, wk, s_start, s_end = _select_band_values(payload, ref)
        self.assertEqual(steps, 10500)
        self.assertEqual(cals, 650)
        self.assertEqual(sleep_min, 320)
        self.assertIsNone(s_start)
        self.assertIsNone(s_end)

    def test_unworn_watch_zero_sleep_sentinel_returns_none(self):
        ref = date(2026, 11, 24)
        summary = {
            "stp": {"ttl": 1720, "cal": 57},
            "slp": {"dp": 0, "lt": 0, "dt": 0, "wk": 0, "st": 0, "ed": 0, "ss": 0, "wc": 0},
        }
        b64 = base64.b64encode(json.dumps(summary).encode()).decode()
        payload = {"data": [{"date_time": "2026-11-24", "summary": b64}]}

        steps, cals, sleep_min, dp, lt, dt, wk, s_start, s_end = _select_band_values(payload, ref)
        score, awakenings = _sleep_score_values(payload, ref)

        self.assertEqual(steps, 1720)
        self.assertEqual(cals, 57)
        self.assertIsNone(sleep_min)
        self.assertIsNone(dp)
        self.assertIsNone(lt)
        self.assertIsNone(dt)
        self.assertIsNone(wk)
        self.assertIsNone(s_start)
        self.assertIsNone(s_end)
        self.assertIsNone(score)
        self.assertIsNone(awakenings)

    def test_select_weight_filters_family_members_and_validates_bmi(self):
        ref = date(2026, 11, 20)
        ts = int(datetime(2026, 11, 20, 8, 0, tzinfo=APP_TIMEZONE).timestamp())
        payload = {
            "items": [
                {"generatedTime": ts, "memberId": "998877", "summary": {"weight": 54.0, "bmi": 19.5}},
                {"generatedTime": ts, "memberId": "-1", "summary": {"weight": 80.0, "height": 175.0, "bmi": 99.9}},
            ]
        }
        weight, weighed_on, bmi = _select_weight(payload, ref)
        self.assertEqual(weight, 80.0)
        self.assertEqual(weighed_on, "2026-11-20")
        self.assertEqual(bmi, 26.1)

    def test_vo2_measurement_separates_run_and_walking_modalities(self):
        ref = date(2026, 11, 20)
        payload = {
            "items": [
                {"dayId": "2026-11-18", "vo2_max_walking": 39},
                {"dayId": "2026-11-20", "vo2_max_run": 46, "vo2_max_walking": 41},
            ]
        }
        details = _vo2_measurement_details(payload, ref)
        self.assertEqual(details["vo2_max"], 46)
        self.assertEqual(details["vo2_max_modality"], "run")
        self.assertEqual(details["vo2_max_run"], 46)
        self.assertEqual(details["vo2_max_walking"], 41)

    def test_advanced_sleep_naps_and_binary_hourly_steps_extraction(self):
        ref = date(2026, 11, 20)
        zone = ZoneInfo("America/Sao_Paulo")
        st = int(datetime(2026, 11, 19, 23, 0, tzinfo=zone).timestamp())
        ed = int(datetime(2026, 11, 20, 6, 30, tzinfo=zone).timestamp())
        summary = {
            "tz": "-10800",
            "stp": {"ttl": 300, "cal": 120, "dis": 2500.5, "runDist": 1999},
            "slp": {
                "st": st,
                "ed": ed,
                "dp": 90,
                "lt": 240,
                "dt": 90,
                "wk": 15,
                "obt": -70,   # 22:50 (latency 10 min)
                "ebt": 405,   # 06:45 (lingering 15 min) -> total in bed = 475 min
                "is": 10,
                "lb": 15,
                "rhr": 52,
                "odd_stage": [{"start": 840, "stop": 869, "mode": 4}],
            },
        }
        # 1440 x 8 bytes matrix with 120 steps at 08:00 and 180 steps at 18:00 (byte +2)
        blob = bytearray(11520)
        blob[8 * 60 * 8 + 2] = 120
        blob[18 * 60 * 8 + 2] = 180
        payload = {"data": [{
            "date_time": "2026-11-20",
            "summary": base64.b64encode(json.dumps(summary).encode()).decode(),
            "data": base64.b64encode(blob).decode(),
        }]}
        adv = _select_advanced_band_metrics(payload, ref, 420, tz=zone)
        self.assertEqual(adv["tempo_na_cama_min"], 475)
        self.assertEqual(adv["latencia_sono_min"], 10)
        self.assertEqual(adv["permanencia_pos_acordar_min"], 15)
        self.assertEqual(adv["eficiencia_sono_pct"], 88.4)
        self.assertEqual(adv["cochilos_min"], 30)
        self.assertEqual(adv["cochilos_qtd"], 1)
        self.assertEqual(adv["slp_rhr_bpm"], 52)
        self.assertEqual(adv["distancia_diaria_m"], 2500.5)
        self.assertEqual(adv["passos_horarios"]["hourly"][8], 120)
        self.assertEqual(adv["passos_horarios"]["hourly"][18], 180)
        self.assertEqual(adv["passos_horarios"]["active_minutes"], 2)


if __name__ == "__main__":
    unittest.main()
