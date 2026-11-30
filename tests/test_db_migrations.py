import sqlite3
import pytest
from longevidade.db.migrations import MIGRATIONS, apply_migrations
from longevidade.db.schema import initialize_db


def test_future_database_version_raises_runtime_error_and_does_not_downgrade(tmp_path):
    db_file = tmp_path / "future_db.sqlite3"
    conn = sqlite3.connect(db_file)
    try:
        conn.execute("PRAGMA user_version = 999;")
        conn.commit()

        max_supported = max(m.version for m in MIGRATIONS)

        with pytest.raises(RuntimeError) as exc_info:
            apply_migrations(conn)

        assert f"Versão do banco de dados (999) é superior à versão suportada pela aplicação ({max_supported})" in str(exc_info.value)

        # Verificar que PRAGMA user_version NÃO foi alterado
        cursor = conn.execute("PRAGMA user_version;")
        version_after = cursor.fetchone()[0]
        assert version_after == 999
    finally:
        conn.close()


def test_fresh_database_applies_all_migrations(tmp_path):
    db_file = tmp_path / "fresh_db.sqlite3"
    conn = sqlite3.connect(db_file)
    try:
        final_version = apply_migrations(conn)
        max_supported = max(m.version for m in MIGRATIONS)
        assert final_version == max_supported

        cursor = conn.execute("PRAGMA user_version;")
        assert cursor.fetchone()[0] == max_supported
    finally:
        conn.close()


def test_zepp_migration_adds_daily_fields_event_tables_and_query_indexes(tmp_path):
    db_file = tmp_path / "zepp_migration.sqlite3"
    initialize_db(db_file)
    conn = sqlite3.connect(db_file)
    try:
        daily_columns = {row[1] for row in conn.execute("PRAGMA table_info(daily_metrics)")}
        assert {
            "sleep_score", "skin_temp_delta_c", "spo2_max_pct", "spo2_measurement_count",
            "spo2_odi_index", "spo2_osa_decrease_pct", "all_day_stress_summary_json",
            "all_day_stress_samples", "readiness_components_json", "body_battery_start",
            "body_battery_end", "pai_daily", "pai_total", "pai_zones_json",
            "vo2_max_measured_at", "hrv_method", "hrv_source",
        } <= daily_columns
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert {"zepp_events", "zepp_sync_state", "zepp_reconciliation_log"} <= tables
        indexes = {row[1] for row in conn.execute("PRAGMA index_list(health_data_points)")}
        assert "idx_zepp_series_window" in indexes
        quality_columns = {row[1] for row in conn.execute("PRAGMA table_info(daily_metric_quality)")}
        assert {"method", "device_id", "original_reference", "parser_version"} <= quality_columns
    finally:
        conn.close()


def test_zepp_v23_repairs_a_database_already_marked_v22_with_partial_columns():
    conn = sqlite3.connect(":memory:")
    try:
        conn.execute("CREATE TABLE daily_metrics (date_ref TEXT PRIMARY KEY)")
        conn.execute("PRAGMA user_version = 22")

        final_version = apply_migrations(conn)

        assert final_version == max(m.version for m in MIGRATIONS)
        columns = {row[1] for row in conn.execute("PRAGMA table_info(daily_metrics)")}
        assert {"pai_total", "vo2_max_measured_at", "hrv_method", "hrv_source", "spo2_max_pct"} <= columns
    finally:
        conn.close()


def test_zepp_v24_adds_daily_provenance_to_an_existing_quality_table():
    conn = sqlite3.connect(":memory:")
    try:
        conn.execute("""CREATE TABLE daily_metric_quality (
            date_ref TEXT NOT NULL, metric_key TEXT NOT NULL, source TEXT NOT NULL,
            observed_at TEXT, sample_count INTEGER, coverage_pct REAL, quality_status TEXT NOT NULL,
            warnings_json TEXT NOT NULL DEFAULT '[]', PRIMARY KEY(date_ref, metric_key))""")
        conn.execute("PRAGMA user_version = 23")

        assert apply_migrations(conn) == max(m.version for m in MIGRATIONS)
        columns = {row[1] for row in conn.execute("PRAGMA table_info(daily_metric_quality)")}
        assert {"method", "device_id", "original_reference", "parser_version"} <= columns
        indexes = {row[1] for row in conn.execute("PRAGMA index_list(daily_metric_quality)")}
        assert "idx_daily_metric_quality_source" in indexes
    finally:
        conn.close()


def test_v25_creates_supplement_catalog_items_table():
    conn = sqlite3.connect(":memory:")
    try:
        conn.execute("PRAGMA user_version = 24")

        assert apply_migrations(conn) == max(m.version for m in MIGRATIONS)
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert "supplement_catalog_items" in tables
        indexes = {row[1] for row in conn.execute("PRAGMA index_list(supplement_catalog_items)")}
        assert "idx_supp_catalog_category" in indexes
    finally:
        conn.close()


def test_v26_adds_advanced_sleep_activity_and_vo2_columns(tmp_path):
    db_file = tmp_path / "v26.sqlite3"
    initialize_db(db_file)
    conn = sqlite3.connect(db_file)
    try:
        cols = {row[1] for row in conn.execute("PRAGMA table_info(daily_metrics)")}
        assert {
            "sleep_time_in_bed_min", "sleep_latency_min", "sleep_lingering_min",
            "sleep_efficiency_pct", "nap_minutes", "nap_count", "daily_distance_m",
            "hourly_steps_json", "vo2_max_modality", "vo2_max_run", "vo2_max_walking",
        } <= cols
    finally:
        conn.close()


def test_v27_adds_auth_sessions_and_removes_hardcoded_trainer_seed(tmp_path):
    db_file = tmp_path / "v27.sqlite3"
    initialize_db(db_file)
    conn = sqlite3.connect(db_file)
    try:
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert "auth_sessions" in tables
        auth_cols = {row[1] for row in conn.execute("PRAGMA table_info(auth_sessions)")}
        assert {"token_hash", "role", "username", "is_local_pin", "requires_password_change", "expires_at", "revoked_at"} <= auth_cols

        trainer_cols = {row[1] for row in conn.execute("PRAGMA table_info(personal_trainer_accounts)")}
        assert "must_change_password" in trainer_cols
        trainer_count = conn.execute("SELECT COUNT(*) FROM personal_trainer_accounts;").fetchone()[0]
        assert trainer_count == 0
    finally:
        conn.close()


def test_v28_adds_optional_checkin_fields_without_changing_existing_rows():
    conn = sqlite3.connect(":memory:")
    try:
        conn.execute("CREATE TABLE daily_checkins (date_ref TEXT PRIMARY KEY, energy_score INTEGER)")
        conn.execute("INSERT INTO daily_checkins(date_ref, energy_score) VALUES ('2026-11-27', 4)")
        conn.execute("PRAGMA user_version = 27")

        assert apply_migrations(conn) == 29
        row = conn.execute(
            "SELECT energy_score, readiness_self_score, perceived_sleep_quality FROM daily_checkins WHERE date_ref = '2026-11-27'"
        ).fetchone()
        assert row == (4, None, None)
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 29

        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("UPDATE daily_checkins SET readiness_self_score = 0 WHERE date_ref = '2026-11-27'")
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("UPDATE daily_checkins SET perceived_sleep_quality = 6 WHERE date_ref = '2026-11-27'")
    finally:
        conn.close()


def test_v29_adds_zepp_series_index_to_existing_v28_without_changing_points():
    conn = sqlite3.connect(":memory:")
    try:
        conn.execute("""CREATE TABLE health_data_points (
            id TEXT PRIMARY KEY, provider TEXT NOT NULL, data_type TEXT NOT NULL,
            start_time TEXT NOT NULL, end_time TEXT, value REAL
        )""")
        conn.execute("CREATE INDEX idx_hdp_provider_type ON health_data_points(provider, data_type)")
        conn.execute("""INSERT INTO health_data_points
            (id, provider, data_type, start_time, end_time, value)
            VALUES ('kept', 'zepp', 'hrv_rmssd.value', '2026-11-28T23:00:00-03:00', '2026-11-28T23:00:00-03:00', 42)""")
        conn.execute("PRAGMA user_version = 28")

        assert apply_migrations(conn) == 29
        index = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='index' AND name='idx_zepp_series_window'",
        ).fetchone()
        assert index is not None
        assert "(provider, data_type, start_time, id)" in index[0]
        assert conn.execute("SELECT id, value FROM health_data_points").fetchall() == [("kept", 42.0)]
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 29

        assert apply_migrations(conn) == 29
        assert conn.execute("SELECT COUNT(*) FROM health_data_points").fetchone()[0] == 1
    finally:
        conn.close()
