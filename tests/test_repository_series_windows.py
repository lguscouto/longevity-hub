import json

import pytest

from longevidade.db.repository import LongevityRepository
from longevidade.db.schema import initialize_db


def test_zepp_series_can_return_only_explicit_sleep_intervals(tmp_path):
    database = tmp_path / "series-windows.sqlite3"
    initialize_db(database)
    repo = LongevityRepository(database)
    points = [
        ("inside-a", "zepp", "hrv_rmssd.value", "2026-11-28T23:00:00-03:00", 41),
        ("inside-b", "zepp", "hrv_rmssd.value", "2026-11-29T06:59:00-03:00", 42),
        ("at-end", "zepp", "hrv_rmssd.value", "2026-11-29T07:00:00-03:00", 43),
        ("daytime", "zepp", "hrv_rmssd.value", "2026-11-29T12:00:00-03:00", 44),
        ("other-provider", "google_health", "hrv_rmssd.value", "2026-11-29T02:00:00-03:00", 45),
        ("other-series", "zepp", "heart_rate_band.value", "2026-11-29T02:00:00-03:00", 46),
    ]
    repo.insert_health_data_points([
        {
            "id": point_id,
            "provider": provider,
            "data_type": data_type,
            "start_time": stamp,
            "end_time": stamp,
            "value": value,
            "unit": "ms",
            "raw_json": json.dumps({"device_id": "watch-a"}),
        }
        for point_id, provider, data_type, stamp, value in points
    ])

    expected = repo.get_zepp_series(
        "hrv_rmssd.value", "2026-11-28", "2026-11-30", limit=-1,
    )
    selected = repo.get_zepp_series(
        "hrv_rmssd.value", "2026-11-28", "2026-11-30", limit=-1,
        time_windows=[("2026-11-28T23:00:00-03:00", "2026-11-29T07:00:00-03:00")],
    )

    assert [row["id"] for row in selected] == ["inside-a", "inside-b"]
    assert [row["id"] for row in selected] == [
        row["id"] for row in expected
        if "2026-11-28T23:00:00-03:00" <= row["start_time"] < "2026-11-29T07:00:00-03:00"
    ]
    assert repo.get_zepp_series("hrv_rmssd.value", "2026-11-28", "2026-11-30", limit=-1, time_windows=[]) == []


def test_zepp_series_window_query_rejects_invalid_intervals(tmp_path):
    database = tmp_path / "invalid-windows.sqlite3"
    initialize_db(database)
    repo = LongevityRepository(database)

    with pytest.raises(ValueError, match="início e fim válidos"):
        repo.get_zepp_series(
            "hrv_rmssd.value", "2026-11-28", "2026-11-30", limit=-1,
            time_windows=[("2026-11-29", "2026-11-28")],
        )
