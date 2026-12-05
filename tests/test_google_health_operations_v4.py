"""
Suíte de testes para operações REST v4 da Google Health API (P1.1, P1.2, P1.3 Codex).

Cobre:
- list (família de origem, paginação e fallback temporal)
- reconcile (com e sem dataSourceFamily, filtros e paginação)
- rollUp (POST JSON, body, windowSize, dataSourceFamily, parsing e erros)
- dailyRollUp (POST JSON, range civilTime, windowSizeDays, dataSourceFamily e parsing)
"""

from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch
import pytest

from longevidade.integrations.google_health.client import (
    GoogleHealthClient,
    GoogleHealthCredentials,
)

SOURCE_FAMILY = "users/me/dataSourceFamilies/test-source"


@pytest.fixture
def client_instance():
    creds = GoogleHealthCredentials(
        client_id="cid",
        client_secret="csec",
        access_token="valid_token",
        refresh_token="ref_token",
    )
    return GoogleHealthClient(credentials=creds)


def test_list_without_source_family(client_instance: GoogleHealthClient):
    with patch.object(client_instance, "_get_json", return_value=({"dataPoints": []}, None)) as mock_get:
        assert client_instance.list("steps", page_size=100) == ([], None)

    mock_get.assert_called_once_with(
        "https://health.googleapis.com/v4/users/me/dataTypes/steps/dataPoints", {"pageSize": 100}
    )


def test_list_source_family_pagination(client_instance: GoogleHealthClient):
    first, second = {"id": "p1"}, {"id": "p2"}
    pages = [({"dataPoints": [first], "nextPageToken": "next"}, None), ({"dataPoints": [second]}, None)]
    with patch.object(client_instance, "_get_json", side_effect=pages) as mock_get:
        assert client_instance.list("steps", data_source_family=SOURCE_FAMILY) == ([first, second], None)

    assert [call.args[1] for call in mock_get.call_args_list] == [
        {"pageSize": 1000, "dataSourceFamily": SOURCE_FAMILY},
        {"pageSize": 1000, "dataSourceFamily": SOURCE_FAMILY, "pageToken": "next"},
    ]


@pytest.mark.parametrize("data_type", ["sleep", "food", "food-measurement-unit"])
def test_list_omits_source_family_for_unsupported_types(client_instance: GoogleHealthClient, data_type: str):
    with patch.object(client_instance, "_get_json", return_value=({"dataPoints": []}, None)) as mock_get:
        assert client_instance.list(data_type, data_source_family=SOURCE_FAMILY) == ([], None)

    mock_get.assert_called_once()
    assert "dataSourceFamily" not in mock_get.call_args.args[1]


def test_list_temporal_fallback_keeps_source_family(client_instance: GoogleHealthClient):
    start = datetime(2026, 9, 1, tzinfo=timezone.utc)
    inside = {"startTime": "2026-09-01T12:00:00Z"}
    outside = {"startTime": "2026-08-31T12:00:00Z"}
    responses = [
        (None, "HTTP 400 INVALID_DATA_POINT_FILTER"),
        ({"dataPoints": [inside, outside], "nextPageToken": "next"}, None),
        ({"dataPoints": []}, None),
    ]
    with patch.object(client_instance, "_get_json", side_effect=responses) as mock_get:
        assert client_instance.list("steps", start_time=start, data_source_family=SOURCE_FAMILY) == ([inside], None)

    base_params = {"pageSize": 1000, "dataSourceFamily": SOURCE_FAMILY}
    assert [call.args[1] for call in mock_get.call_args_list] == [
        {**base_params, "filter": 'steps.interval.start_time >= "2026-09-01T00:00:00Z"'},
        base_params,
        {**base_params, "pageToken": "next"},
    ]


def test_fetch_data_points_surfaces_rejected_source_family(client_instance: GoogleHealthClient):
    error = "HTTP 400 INVALID_ARGUMENT: dataSourceFamily"
    start = datetime(2026, 9, 1, tzinfo=timezone.utc)
    with patch.object(client_instance, "_get_json", return_value=(None, error)) as mock_get:
        assert client_instance.fetch_data_points(
            "steps", start_time=start, data_source_family=SOURCE_FAMILY
        ) == ([], error)

    assert [call.args[1]["dataSourceFamily"] for call in mock_get.call_args_list] == [SOURCE_FAMILY, SOURCE_FAMILY]


# ── P1.1: Reconcile Tests ─────────────────────────────────────────────

def test_reconcile_without_source_family(client_instance: GoogleHealthClient):
    """Valida chamada a reconcile sem dataSourceFamily."""
    with patch.object(client_instance, "_get_json", return_value=({"reconciledDataPoints": [{"id": "pt1"}]}, None)) as mock_get:
        points, err = client_instance.reconcile("steps", page_size=100)
        assert err is None
        assert len(points) == 1
        assert points[0]["id"] == "pt1"
        mock_get.assert_called_once()
        url, params = mock_get.call_args[0]
        assert "users/me/dataTypes/steps/dataPoints:reconcile" in url
        assert params["pageSize"] == 100
        assert "dataSourceFamily" not in params


def test_reconcile_with_source_family(client_instance: GoogleHealthClient):
    """Valida envio do query param dataSourceFamily no endpoint reconcile."""
    with patch.object(client_instance, "_get_json", return_value=({"dataPoints": [{"id": "pt2"}]}, None)) as mock_get:
        family = "users/me/dataSourceFamilies/all-sources"
        points, err = client_instance.reconcile("steps", data_source_family=family)
        assert err is None
        assert len(points) == 1
        mock_get.assert_called_once()
        url, params = mock_get.call_args[0]
        assert params.get("dataSourceFamily") == family


def test_reconcile_filter(client_instance: GoogleHealthClient):
    """Valida filtro temporal server-side em reconcile."""
    st = datetime(2026, 9, 1, 0, 0, 0, tzinfo=timezone.utc)
    et = datetime(2026, 9, 2, 0, 0, 0, tzinfo=timezone.utc)

    with patch.object(client_instance, "_get_json", return_value=({"dataPoints": []}, None)) as mock_get:
        points, err = client_instance.reconcile("heart-rate", start_time=st, end_time=et)
        assert err is None
        url, params = mock_get.call_args[0]
        assert 'heart_rate.sample_time.physical_time >= "2026-09-01T00:00:00Z"' in params["filter"]
        assert 'heart_rate.sample_time.physical_time < "2026-09-02T00:00:00Z"' in params["filter"]


def test_reconcile_pagination(client_instance: GoogleHealthClient):
    """Valida paginação correta em reconcile preservando páginas sucessivas."""
    page1 = {"dataPoints": [{"id": "p1"}], "nextPageToken": "tok_page2"}
    page2 = {"dataPoints": [{"id": "p2"}], "nextPageToken": None}

    with patch.object(client_instance, "_get_json", side_effect=[(page1, None), (page2, None)]) as mock_get:
        points, err = client_instance.reconcile("steps")
        assert err is None
        assert len(points) == 2
        assert [p["id"] for p in points] == ["p1", "p2"]
        assert mock_get.call_count == 2


# ── P1.2: rollUp Tests ────────────────────────────────────────────────

def test_rollup_uses_post(client_instance: GoogleHealthClient):
    """Valida que rollUp utiliza POST e não GET."""
    with patch.object(client_instance, "_post_json", return_value=({"rollupDataPoints": []}, None)) as mock_post:
        aggs, err = client_instance.roll_up("steps", window_size="3600s")
        assert err is None
        mock_post.assert_called_once()
        url, body = mock_post.call_args[0]
        assert "users/me/dataTypes/steps/dataPoints:rollUp" in url


def test_rollup_request_body(client_instance: GoogleHealthClient):
    """Valida corpo JSON com range RFC 3339 UTC e windowSize."""
    st = datetime(2026, 9, 1, 0, 0, 0, tzinfo=timezone.utc)
    et = datetime(2026, 9, 1, 23, 59, 59, tzinfo=timezone.utc)

    with patch.object(client_instance, "_post_json", return_value=({"rollupDataPoints": []}, None)) as mock_post:
        aggs, err = client_instance.roll_up("steps", start_time=st, end_time=et, window_size="3600s")
        assert err is None
        url, body = mock_post.call_args[0]
        assert body["windowSize"] == "3600s"
        assert body["range"]["startTime"] == "2026-09-01T00:00:00Z"
        assert body["range"]["endTime"] == "2026-09-01T23:59:59Z"


def test_rollup_window_size(client_instance: GoogleHealthClient):
    """Valida validação estrita de windowSize (formato em segundos e mínimo de 1s)."""
    aggs, err = client_instance.roll_up("steps", window_size="DAILY")
    assert "windowSize inválido" in err

    aggs, err = client_instance.roll_up("steps", window_size="0s")
    assert "pelo menos 1s" in err


def test_rollup_data_source_family(client_instance: GoogleHealthClient):
    """Valida inclusão de dataSourceFamily no corpo JSON de rollUp."""
    family = "users/me/dataSourceFamilies/google-wearables"
    with patch.object(client_instance, "_post_json", return_value=({"rollupDataPoints": []}, None)) as mock_post:
        aggs, err = client_instance.roll_up("steps", data_source_family=family)
        assert err is None
        url, body = mock_post.call_args[0]
        assert body.get("dataSourceFamily") == family


def test_rollup_response_parsing(client_instance: GoogleHealthClient):
    """Valida extração correta de rollupDataPoints."""
    mock_payload = {
        "rollupDataPoints": [
            {"steps": {"count": 1250}},
            {"steps": {"count": 2300}},
        ]
    }
    with patch.object(client_instance, "_post_json", return_value=(mock_payload, None)):
        aggs, err = client_instance.roll_up("steps")
        assert err is None
        assert len(aggs) == 2
        assert aggs[0]["steps"]["count"] == 1250


def test_rollup_http_error(client_instance: GoogleHealthClient):
    """Valida tratamento seguro de erro HTTP em rollUp."""
    with patch.object(client_instance, "_post_json", return_value=(None, "HTTP 403: Scope unauthorized")):
        aggs, err = client_instance.roll_up("steps")
        assert aggs == []
        assert "HTTP 403" in err


# ── P1.3: dailyRollUp Tests ───────────────────────────────────────────

def test_daily_rollup_uses_post(client_instance: GoogleHealthClient):
    """Valida que dailyRollUp usa endpoint próprio :dailyRollUp via POST."""
    with patch.object(client_instance, "_post_json", return_value=({"rollupDataPoints": []}, None)) as mock_post:
        aggs, err = client_instance.daily_roll_up("steps")
        assert err is None
        mock_post.assert_called_once()
        url, body = mock_post.call_args[0]
        assert "users/me/dataTypes/steps/dataPoints:dailyRollUp" in url


def test_daily_rollup_request_body(client_instance: GoogleHealthClient):
    """Valida corpo JSON com campos de tempo civil date/time."""
    st = datetime(2026, 9, 1, 0, 0, 0)
    et = datetime(2026, 9, 3, 23, 59, 59)

    with patch.object(client_instance, "_post_json", return_value=({"rollupDataPoints": []}, None)) as mock_post:
        aggs, err = client_instance.daily_roll_up("steps", start_time=st, end_time=et)
        assert err is None
        url, body = mock_post.call_args[0]
        assert body["windowSizeDays"] == 1
        assert body["range"]["start"]["date"] == {"year": 2026, "month": 9, "day": 1}
        assert body["range"]["end"]["date"] == {"year": 2026, "month": 9, "day": 3}


def test_daily_rollup_window_size_days(client_instance: GoogleHealthClient):
    """Valida parâmetro windowSizeDays configurável."""
    with patch.object(client_instance, "_post_json", return_value=({"rollupDataPoints": []}, None)) as mock_post:
        aggs, err = client_instance.daily_roll_up("steps", window_size_days=7)
        assert err is None
        url, body = mock_post.call_args[0]
        assert body["windowSizeDays"] == 7


def test_daily_rollup_civil_range(client_instance: GoogleHealthClient):
    """Valida representação de horas, minutos e segundos na estrutura civilTime."""
    st = datetime(2026, 9, 1, 8, 30, 45, 500000)
    with patch.object(client_instance, "_post_json", return_value=({"rollupDataPoints": []}, None)) as mock_post:
        client_instance.daily_roll_up("steps", start_time=st)
        url, body = mock_post.call_args[0]
        time_obj = body["range"]["start"]["time"]
        assert time_obj["hours"] == 8
        assert time_obj["minutes"] == 30
        assert time_obj["seconds"] == 45
        assert time_obj["nanos"] == 500000000


def test_daily_rollup_source_family(client_instance: GoogleHealthClient):
    """Valida envio de dataSourceFamily em dailyRollUp."""
    family = "users/me/dataSourceFamilies/google-sources"
    with patch.object(client_instance, "_post_json", return_value=({"rollupDataPoints": []}, None)) as mock_post:
        client_instance.daily_roll_up("steps", data_source_family=family)
        url, body = mock_post.call_args[0]
        assert body.get("dataSourceFamily") == family


def test_daily_rollup_response(client_instance: GoogleHealthClient):
    """Valida parsing de resposta de dailyRollUp contendo tempo civil."""
    mock_payload = {
        "rollupDataPoints": [
            {
                "interval": {
                    "civilStartTime": {"date": {"year": 2026, "month": 9, "day": 1}},
                    "civilEndTime": {"date": {"year": 2026, "month": 9, "day": 2}},
                },
                "steps": {"count": 8200},
            }
        ]
    }
    with patch.object(client_instance, "_post_json", return_value=(mock_payload, None)):
        aggs, err = client_instance.daily_roll_up("steps")
        assert err is None
        assert len(aggs) == 1
        assert aggs[0]["steps"]["count"] == 8200


def test_list_and_reconcile_clamp_max_page_size_for_sleep_and_exercise(client_instance: GoogleHealthClient):
    """Sleep e exercise devem limitar pageSize para no máximo 25 conforme especificação v4."""
    with patch.object(client_instance, "_get_json", return_value=({"dataPoints": []}, None)) as mock_get:
        points, err = client_instance.fetch_data_points("sleep", page_size=1000)
        assert err is None
        assert points == []
        _, params_sleep = mock_get.call_args[0]
        assert params_sleep["pageSize"] == 25

    with patch.object(client_instance, "_get_json", return_value=({"reconciledDataPoints": []}, None)) as mock_reconcile:
        points, err = client_instance.reconcile("exercise", page_size=500)
        assert err is None
        assert points == []
        _, params_ex = mock_reconcile.call_args[0]
        assert params_ex["pageSize"] == 25


def test_rollup_fractional_duration_and_pagination(client_instance: GoogleHealthClient):
    """rollUp deve aceitar durações fracionárias >= 1s (ex: 3.5s), rejeitar < 1s e paginar nextPageToken."""
    aggs_bad, err_bad = client_instance.roll_up("steps", window_size="0.5s")
    assert aggs_bad == []
    assert "pelo menos 1s" in err_bad

    p1 = {"rollupDataPoints": [{"steps": {"countSum": "100"}}], "nextPageToken": "tok_r2"}
    p2 = {"rollupDataPoints": [{"steps": {"countSum": "200"}}]}

    with patch.object(client_instance, "_post_json", side_effect=[(p1, None), (p2, None)]) as mock_post:
        aggs, err = client_instance.roll_up("steps", window_size="3.5s", page_size=500)
        assert err is None
        assert len(aggs) == 2
        assert mock_post.call_count == 2
        assert mock_post.call_args_list[0][0][1]["windowSize"] == "3.5s"
        assert mock_post.call_args_list[0][0][1]["pageSize"] == 500
        assert "pageToken" not in mock_post.call_args_list[0][0][1]
        assert mock_post.call_args_list[1][0][1]["pageToken"] == "tok_r2"


def test_rollup_and_daily_rollup_chunking_14d_and_90d(client_instance: GoogleHealthClient):
    """rollUp e dailyRollUp devem fatiar janelas > 14d (HR/total-calories) e > 90d (steps) e paginar."""
    st = datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    et_30d = st + timedelta(days=30)

    # 30 dias em heart-rate -> 3 janelas (14d + 14d + 2d)
    with patch.object(
        client_instance,
        "_post_json",
        side_effect=[
            ({"rollupDataPoints": [{"id": "c1"}]}, None),
            ({"rollupDataPoints": [{"id": "c2"}]}, None),
            ({"rollupDataPoints": [{"id": "c3"}]}, None),
        ],
    ) as mock_post_hr:
        aggs, err = client_instance.roll_up("heart-rate", start_time=st, end_time=et_30d, window_size="3600s")
        assert err is None
        assert [a["id"] for a in aggs] == ["c1", "c2", "c3"]
        assert mock_post_hr.call_count == 3
        assert mock_post_hr.call_args_list[0][0][1]["range"] == {
            "startTime": "2026-01-01T00:00:00Z",
            "endTime": "2026-01-15T00:00:00Z",
        }
        assert mock_post_hr.call_args_list[2][0][1]["range"] == {
            "startTime": "2026-01-29T00:00:00Z",
            "endTime": "2026-01-31T00:00:00Z",
        }

    # 200 dias em steps dailyRollUp -> 3 janelas (90d + 90d + 20d) com pageToken em uma delas
    et_200d = st + timedelta(days=200)
    with patch.object(
        client_instance,
        "_post_json",
        side_effect=[
            ({"rollupDataPoints": [{"d": 1}], "nextPageToken": "p2"}, None),
            ({"rollupDataPoints": [{"d": 2}]}, None),
            ({"rollupDataPoints": [{"d": 3}]}, None),
            ({"rollupDataPoints": [{"d": 4}]}, None),
        ],
    ) as mock_post_steps:
        aggs, err = client_instance.daily_roll_up(
            "steps",
            start_time=st,
            end_time=et_200d,
            page_size=200,
        )
        assert err is None
        assert [a["d"] for a in aggs] == [1, 2, 3, 4]
        assert mock_post_steps.call_count == 4
        # pageSize clampado para máximo 90 em steps
        assert mock_post_steps.call_args_list[0][0][1]["pageSize"] == 90
        assert mock_post_steps.call_args_list[1][0][1]["pageToken"] == "p2"


def test_daily_rollup_civil_alignment_and_14d_page_size_clamp(client_instance: GoogleHealthClient):
    """align_to_civil_days alinha range à meia-noite civil e limita pageSize para tipos 14d."""
    st = datetime(2026, 9, 1, 14, 25, 10, tzinfo=timezone.utc)
    et = datetime(2026, 9, 1, 20, 15, 0, tzinfo=timezone.utc)

    with patch.object(client_instance, "_post_json", return_value=({"rollupDataPoints": []}, None)) as mock_post:
        aggs, err = client_instance.daily_roll_up(
            "total-calories",
            start_time=st,
            end_time=et,
            page_size=50,
            align_to_civil_days=True,
        )
        assert err is None
        assert aggs == []
        _, body = mock_post.call_args[0]
        assert body["pageSize"] == 14
        assert body["range"]["start"] == {
            "date": {"year": 2026, "month": 9, "day": 1},
            "time": {"hours": 0, "minutes": 0, "seconds": 0, "nanos": 0},
        }
        assert body["range"]["end"] == {
            "date": {"year": 2026, "month": 9, "day": 2},
            "time": {"hours": 0, "minutes": 0, "seconds": 0, "nanos": 0},
        }
