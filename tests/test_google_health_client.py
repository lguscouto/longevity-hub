import json
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

from longevidade.ingestion.google_health_client import (
    GoogleHealthClient,
    GoogleHealthCredentials,
    GOOGLE_HEALTH_SCOPES,
)


def test_google_health_credentials_save_and_load(tmp_path: Path):
    token_file = tmp_path / "google_health_token.json"
    creds = GoogleHealthCredentials(
        client_id="test_client_id",
        client_secret="test_client_secret",
        access_token="test_access_token",
        refresh_token="test_refresh_token",
        expiry=datetime.now(timezone.utc) + timedelta(hours=1),
        scopes=list(GOOGLE_HEALTH_SCOPES),
    )
    creds.save_to_file(token_file)

    loaded = GoogleHealthCredentials.from_file(token_file)
    assert loaded is not None
    assert loaded.client_id == "test_client_id"
    assert loaded.access_token == "test_access_token"
    assert loaded.refresh_token == "test_refresh_token"
    assert "https://www.googleapis.com/auth/googlehealth.sleep.readonly" in loaded.scopes


def test_google_health_client_is_authenticated(tmp_path: Path):
    token_file = tmp_path / "empty_token.json"
    client_unauth = GoogleHealthClient(token_path=token_file)
    assert not client_unauth.is_authenticated()

    creds = GoogleHealthCredentials(access_token="valid_token")
    client_auth = GoogleHealthClient(credentials=creds, token_path=token_file)
    assert client_auth.is_authenticated()

    # Reauthentication required deve marcar como não autenticado
    creds.reauthentication_required = True
    assert not client_auth.is_authenticated()
    assert client_auth.is_reauthentication_required()


def test_google_health_client_fetch_data_points(tmp_path: Path):
    creds = GoogleHealthCredentials(
        access_token="valid_token",
        expiry=datetime.now(timezone.utc) + timedelta(hours=1),
    )
    client = GoogleHealthClient(credentials=creds, token_path=tmp_path / "token.json")

    mock_resp = {
        "dataPoints": [
            {
                "startTime": "2026-08-18T10:00:00Z",
                "endTime": "2026-08-18T11:00:00Z",
                "steps": {"count": 4500},
            }
        ]
    }

    with patch.object(client, "_get_json", return_value=(mock_resp, None)):
        points, err = client.fetch_data_points("steps")
        assert err is None
        assert len(points) == 1
        assert points[0]["steps"]["count"] == 4500


def test_google_health_client_fetch_daily_summary(tmp_path: Path):
    creds = GoogleHealthCredentials(
        access_token="valid_token",
        expiry=datetime.now(timezone.utc) + timedelta(hours=1),
    )
    client = GoogleHealthClient(credentials=creds, token_path=tmp_path / "token.json")

    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    def mock_fetch(data_type, *args, **kwargs):
        if data_type == "steps":
            return [
                {"startTime": f"{today_str}T08:00:00Z", "steps": {"count": 8200}}
            ], None
        if data_type == "heart-rate":
            return [
                {"startTime": f"{today_str}T08:00:00Z", "heartRate": {"bpm": 62}},
                {"startTime": f"{today_str}T12:00:00Z", "heartRate": {"bpm": 74}},
            ], None
        if data_type == "daily-resting-heart-rate":
            return [
                {"startTime": f"{today_str}T06:00:00Z", "dailyRestingHeartRate": {"bpm": 58.0}}
            ], None
        if data_type == "sleep":
            return [
                {
                    "startTime": f"{today_str}T01:00:00Z",
                    "sleep": {
                        "durationMinutes": 450,
                        "stages": {"deepMinutes": 90, "remMinutes": 100, "lightMinutes": 240, "awakeMinutes": 20},
                    },
                }
            ], None
        if data_type == "oxygen-saturation":
            return [
                {"startTime": f"{today_str}T04:00:00Z", "oxygenSaturation": {"percentage": 98.0}}
            ], None
        if data_type == "weight":
            return [
                {"startTime": f"{today_str}T07:00:00Z", "weight": {"kilograms": 78.5}}
            ], None
        return [], None

    with patch.object(client, "fetch_data_points", side_effect=mock_fetch):
        records, errors = client.fetch_daily_metrics_summary(days=1)
        assert len(errors) == 0
        assert len(records) >= 1
        rec = next(r for r in records if r["date_ref"] == today_str)
        assert rec["steps"] == 8200
        assert rec["rhr_bpm"] == 58.0
        assert rec["avg_hr_bpm"] == 68.0
        assert rec["max_hr_bpm"] == 74.0
        assert rec["sleep_minutes"] == 450
        assert rec["sleep_deep_min"] == 90
        assert rec["sleep_rem_min"] == 100
        assert rec["spo2_avg_pct"] == 98.0
        assert rec["weight_kg"] == 78.5


def test_google_health_credentials_scope_status():
    from longevidade.ingestion.google_health_registry import SCOPE_ACTIVITY, SCOPE_SLEEP

    creds = GoogleHealthCredentials(
        scopes=[SCOPE_ACTIVITY, SCOPE_SLEEP],
        token_type="Bearer",
    )
    assert creds.token_type == "Bearer"
    assert creds.has_scope("activity") is True
    assert creds.has_scope("sleep") is True
    assert creds.has_scope("health_metrics") is False
    assert creds.has_scope("nutrition") is False

    status = creds.get_scope_status()
    assert status == {
        "activity": True,
        "health_metrics": False,
        "sleep": True,
        "nutrition": False,
    }


def test_google_health_client_partial_consent_fetch(tmp_path: Path):
    from longevidade.ingestion.google_health_registry import SCOPE_ACTIVITY

    # Credenciais concederam apenas atividade física (steps), recusando sono e métricas corporais
    creds = GoogleHealthCredentials(
        access_token="valid_token",
        expiry=datetime.now(timezone.utc) + timedelta(hours=1),
        scopes=[SCOPE_ACTIVITY],
    )
    client = GoogleHealthClient(credentials=creds, token_path=tmp_path / "token.json")

    queried_types = []

    def mock_fetch(data_type, *args, **kwargs):
        queried_types.append(data_type)
        if data_type == "steps":
            today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            return [{"startTime": f"{today_str}T08:00:00Z", "steps": {"count": 10000}}], None
        return [], None

    with patch.object(client, "fetch_data_points", side_effect=mock_fetch):
        records, errors = client.fetch_daily_metrics_summary(days=1)
        assert len(errors) == 0
        # Apenas steps deve ser consultado, respeitando o consentimento parcial
        assert queried_types == ["steps"]
        assert len(records) >= 1
        assert records[0]["steps"] == 10000
        assert "sleep_minutes" not in records[0]
        assert "avg_hr_bpm" not in records[0]


def test_google_health_client_retry_on_429(tmp_path: Path):
    from urllib.error import HTTPError
    import io

    creds = GoogleHealthCredentials(
        access_token="valid_token",
        expiry=datetime.now(timezone.utc) + timedelta(hours=1),
    )
    client = GoogleHealthClient(credentials=creds, token_path=tmp_path / "token.json")

    attempts = 0

    def mock_urlopen(req, *args, **kwargs):
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            fp = io.BytesIO(b'{"error": "rate limit"}')
            raise HTTPError(req.full_url, 429, "Too Many Requests", {}, fp)
        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps({"dataPoints": [{"value": 1}]}).encode("utf-8")
        mock_resp.__enter__.return_value = mock_resp
        mock_resp.__exit__.return_value = False
        return mock_resp

    with patch("longevidade.ingestion.google_health_client.urlopen", side_effect=mock_urlopen):
        with patch("time.sleep", return_value=None):
            data, err = client._get_json("https://health.googleapis.com/v4/test", base_delay=0.01)
            assert err is None
            assert data == {"dataPoints": [{"value": 1}]}
            assert attempts == 3


def test_google_health_data_type_registry():
    from longevidade.ingestion.google_health_registry import (
        GoogleHealthDataTypeRegistry,
        SCOPE_ACTIVITY,
        SCOPE_HEALTH_METRICS,
    )

    assert GoogleHealthDataTypeRegistry.is_active("steps") is True
    assert GoogleHealthDataTypeRegistry.is_active("basal-metabolic-rate") is False
    assert GoogleHealthDataTypeRegistry.is_active("skin-temperature") is False

    # Blood pressure é gerenciado pelo Health Connect, não pela Google Health API direta
    bp_cfg = GoogleHealthDataTypeRegistry.get("blood-pressure")
    assert bp_cfg is not None
    assert bp_cfg.provider == "health_connect"

    # Filtragem de escopos
    filtered = GoogleHealthDataTypeRegistry.filter_types_by_scopes(
        ["steps", "heart-rate", "sleep"],
        authorized_scopes=[SCOPE_ACTIVITY, SCOPE_HEALTH_METRICS],
    )
    assert set(filtered) == {"steps", "heart-rate"}


def test_fetch_daily_summary_canonical_v4_payloads(tmp_path: Path):
    """Valida parsers canônicos JSON v4 (strings, date{Y,M,D}, mainSleep vs nap, SpO2, RR, Temp, VO2Max)."""
    creds = GoogleHealthCredentials(
        access_token="valid_token",
        expiry=datetime.now(timezone.utc) + timedelta(hours=1),
    )
    client = GoogleHealthClient(credentials=creds, token_path=tmp_path / "token.json")

    now = datetime.now(timezone.utc)
    today_str = now.strftime("%Y-%m-%d")
    yesterday_str = (now - timedelta(days=1)).strftime("%Y-%m-%d")
    y, m, d = now.year, now.month, now.day

    def mock_fetch(data_type, *args, **kwargs):
        if data_type == "heart-rate":
            return [
                {"heartRate": {"sampleTime": {"physicalTime": f"{today_str}T09:00:00Z"}, "beatsPerMinute": "64"}},
                {"heartRate": {"sampleTime": {"physicalTime": f"{today_str}T15:00:00Z"}, "beatsPerMinute": "76"}},
            ], None
        if data_type == "daily-resting-heart-rate":
            return [
                {"dailyRestingHeartRate": {"date": {"year": y, "month": m, "day": d}, "beatsPerMinute": "54"}}
            ], None
        if data_type == "daily-heart-rate-variability":
            return [
                {
                    "dailyHeartRateVariability": {
                        "date": {"year": y, "month": m, "day": d},
                        "averageHeartRateVariabilityMilliseconds": 61.4,
                    }
                }
            ], None
        if data_type == "sleep":
            return [
                # Nap no mesmo dia NÃO deve sobrescrever o mainSleep
                {
                    "sleep": {
                        "interval": {
                            "startTime": f"{today_str}T13:00:00Z",
                            "endTime": f"{today_str}T13:45:00Z",
                            "civilStartTime": {"date": {"year": y, "month": m, "day": d}, "time": {"hours": 13, "minutes": 0}},
                            "civilEndTime": {"date": {"year": y, "month": m, "day": d}, "time": {"hours": 13, "minutes": 45}},
                        },
                        "metadata": {"mainSleep": False, "nap": True},
                        "summary": {"minutesAsleep": "40", "minutesAwake": "5"},
                    }
                },
                {
                    "sleep": {
                        "interval": {
                            "startTime": f"{yesterday_str}T23:15:00Z",
                            "endTime": f"{today_str}T06:45:00Z",
                            "civilStartTime": {
                                "date": {"year": (now - timedelta(days=1)).year, "month": (now - timedelta(days=1)).month, "day": (now - timedelta(days=1)).day},
                                "time": {"hours": 23, "minutes": 15},
                            },
                            "civilEndTime": {
                                "date": {"year": y, "month": m, "day": d},
                                "time": {"hours": 6, "minutes": 45},
                            },
                        },
                        "metadata": {"mainSleep": True, "nap": False},
                        "summary": {
                            "minutesAsleep": "430",
                            "minutesAwake": "20",
                            "stagesSummary": [
                                {"type": "DEEP", "minutes": "95", "count": "4"},
                                {"type": "REM", "minutes": "110", "count": "3"},
                                {"type": "LIGHT", "minutes": "225", "count": "12"},
                                {"type": "AWAKE", "minutes": "20", "count": "5"},
                            ],
                        },
                    }
                },
            ], None
        if data_type == "daily-oxygen-saturation":
            return [
                {
                    "dailyOxygenSaturation": {
                        "date": {"year": y, "month": m, "day": d},
                        "averagePercentage": 97.6,
                        "lowerBoundPercentage": 95.0,
                        "upperBoundPercentage": 99.0,
                    }
                }
            ], None
        if data_type == "daily-respiratory-rate":
            return [
                {"dailyRespiratoryRate": {"date": {"year": y, "month": m, "day": d}, "breathsPerMinute": 14.8}}
            ], None
        if data_type == "daily-sleep-temperature-derivations":
            return [
                {
                    "dailySleepTemperatureDerivations": {
                        "date": {"year": y, "month": m, "day": d},
                        "nightlyTemperatureCelsius": 34.07,
                        "baselineTemperatureCelsius": 33.95,
                    }
                }
            ], None
        if data_type == "daily-vo2-max":
            return [
                {"dailyVo2Max": {"date": {"year": y, "month": m, "day": d}, "vo2Max": 49.5}}
            ], None
        if data_type == "weight":
            return [
                {"weight": {"sampleTime": {"physicalTime": f"{today_str}T07:05:00Z"}, "weightGrams": 77400}}
            ], None
        if data_type == "body-fat":
            return [
                {"bodyFat": {"sampleTime": {"physicalTime": f"{today_str}T07:05:00Z"}, "percentage": 14.2}}
            ], None
        return [], None

    with patch.object(client, "fetch_data_points", side_effect=mock_fetch):
        records, errors = client.fetch_daily_metrics_summary(days=2, include_extended_types=True)
        assert errors == []
        rec = next(r for r in records if r["date_ref"] == today_str)
        assert rec["avg_hr_bpm"] == 70.0
        assert rec["max_hr_bpm"] == 76.0
        assert rec["rhr_bpm"] == 54.0
        assert rec["hrv_ms"] == 61.4
        assert rec["sleep_minutes"] == 430
        assert rec["sleep_deep_min"] == 95
        assert rec["sleep_rem_min"] == 110
        assert rec["sleep_light_min"] == 225
        assert rec["sleep_awake_min"] == 20
        assert rec["sleep_start"] == f"{yesterday_str}T23:15:00"
        assert rec["sleep_end"] == f"{today_str}T06:45:00"
        assert rec["spo2_avg_pct"] == 97.6
        assert rec["spo2_min_pct"] == 95.0
        assert rec["spo2_max_pct"] == 99.0
        assert rec["respiratory_rate_rpm"] == 14.8
        assert rec["skin_temp_delta_c"] == 0.12
        assert rec["vo2_max"] == 49.5
        assert rec["weight_kg"] == 77.4
        assert rec["body_fat_pct"] == 14.2


def test_fetch_daily_summary_prefer_rollup_deduplicates(tmp_path: Path):
    """prefer_rollup=True prioriza dailyRollUp para steps/calorias/FC e cai em fallback se rollup falhar."""
    creds = GoogleHealthCredentials(access_token="valid_token", expiry=datetime.now(timezone.utc) + timedelta(hours=1))
    client = GoogleHealthClient(credentials=creds, token_path=tmp_path / "token.json")

    now = datetime.now(timezone.utc)
    today_str = now.strftime("%Y-%m-%d")
    civil_start = {"date": {"year": now.year, "month": now.month, "day": now.day}, "time": {"hours": 0}}

    def mock_daily_rollup(data_type, *args, **kwargs):
        if data_type == "steps":
            return [{"civilStartTime": civil_start, "steps": {"countSum": "8450"}}], None
        if data_type == "active-energy-burned":
            return [{"civilStartTime": civil_start, "activeEnergyBurned": {"kcalSum": 612.4}}], None
        if data_type == "heart-rate":
            return [{"civilStartTime": civil_start, "heartRate": {"beatsPerMinuteAvg": 66.2, "beatsPerMinuteMax": 132.0}}], None
        return [], None

    with patch.object(client, "daily_roll_up", side_effect=mock_daily_rollup):
        with patch.object(client, "fetch_data_points", return_value=([], None)) as mock_fetch:
            records, errors = client.fetch_daily_metrics_summary(
                days=1,
                selected_types=["steps", "active-energy-burned", "heart-rate"],
                prefer_rollup=True,
            )
            assert errors == []
            mock_fetch.assert_not_called()
            rec = next(r for r in records if r["date_ref"] == today_str)
            assert rec["steps"] == 8450
            assert rec["calories"] == 612
            assert rec["avg_hr_bpm"] == 66.2
            assert rec["max_hr_bpm"] == 132.0
            assert "rhr_bpm" not in rec

    # Fallback quando dailyRollUp falha
    with patch.object(client, "daily_roll_up", return_value=([], "HTTP 500 Internal Error")):
        with patch.object(
            client,
            "fetch_data_points",
            return_value=([{"startTime": f"{today_str}T10:00:00Z", "steps": {"count": 1200}}], None),
        ):
            records, errors = client.fetch_daily_metrics_summary(
                days=1,
                selected_types=["steps"],
                prefer_rollup=True,
            )
            assert errors == []
            assert records[0]["steps"] == 1200


def test_hrv_fetch_error_appended_to_errors(tmp_path: Path):
    """Falha HTTP em HRV não deve ser descartada silenciosamente em fetch_daily_metrics_summary."""
    creds = GoogleHealthCredentials(access_token="valid_token", expiry=datetime.now(timezone.utc) + timedelta(hours=1))
    client = GoogleHealthClient(credentials=creds, token_path=tmp_path / "token.json")

    with patch.object(client, "fetch_data_points", return_value=([], "HTTP 403 MISSING_OAUTH_SCOPE")):
        records, errors = client.fetch_daily_metrics_summary(days=1, selected_types=["daily-heart-rate-variability"])
        assert records == []
        assert len(errors) == 1
        assert "daily-heart-rate-variability" in errors[0]

