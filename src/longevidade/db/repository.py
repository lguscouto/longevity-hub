"""
Repositório de dados SQLite para o Sistema Longevidade.
Fornece interface para consulta, inserção e atualização auditável de dados.
"""

from __future__ import annotations

from contextlib import contextmanager, nullcontext
from collections.abc import Collection
import json
import math
import re
import sqlite3
import unicodedata
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from longevidade.ai.secrets_store import (
    AISecretsStore,
    AI_SECRET_PROVIDERS,
    KeyringSecretsStore,
    PROVIDER_HAS_FIELDS,
    PROVIDER_SECRET_FIELDS,
    is_masked_or_blank_secret,
    is_plain_secret_value,
)
from longevidade.metrics.provenance import (
    COMPANIONS, OBSERVATION_PREFIX, SLEEP_SESSION_FIELDS, build_observation, measurement_time, observation_rank,
)
from longevidade.ingestion.google_revisions import deleted_key, logical_key, prepare_google_versions
from longevidade.db.workout_policy import WORKOUT_FILTER
from longevidade.lab_provenance import (
    normalize_lab_record_origin,
)


_DAILY_METRIC_FIELDS = [
    "date_ref", "steps", "calories", "sleep_minutes", "sleep_deep_min", "sleep_light_min",
    "sleep_rem_min", "sleep_awake_min", "sleep_start", "sleep_end", "rhr_bpm", "avg_hr_bpm", "hrv_ms",
    "readiness_score", "weight_kg", "bmi", "waist_cm", "body_fat_pct",
    "vo2_max", "skin_temp_c", "stress_samples", "systolic_bp", "diastolic_bp",
    "grip_strength_kg", "spo2_avg_pct", "spo2_min_pct", "respiratory_rate_rpm",
    "pai_score", "training_load_daily", "training_load_rolling",
    "training_load_optimal_min", "training_load_optimal_max",
    "workout_count", "workout_duration_min", "source",
    "sleep_score", "sleep_awakenings", "skin_temp_delta_c", "body_battery_start",
    "body_battery_end", "pai_daily", "pai_zones_json", "pai_total", "vo2_max_measured_at",
    "hrv_method", "hrv_source", "spo2_max_pct", "spo2_measurement_count", "spo2_odi_index",
    "spo2_osa_decrease_pct", "all_day_stress_summary_json", "all_day_stress_samples",
    "readiness_components_json", "sleep_time_in_bed_min", "sleep_latency_min",
    "sleep_lingering_min", "sleep_efficiency_pct", "nap_minutes", "nap_count",
    "daily_distance_m", "hourly_steps_json", "vo2_max_modality",
    "vo2_max_run", "vo2_max_walking",
]


def _normalize_compound_name(name: str) -> str:
    """Normaliza nome de composto removendo acentos, espaços extras e caixa."""
    cleaned = re.sub(r"\s+", " ", (name or "").strip())
    decomposed = unicodedata.normalize("NFKD", cleaned)
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return stripped.casefold()


def normalize_daily_metric_row(row: Dict[str, Any]) -> Dict[str, Any]:
    """Converte sentinelas zero de sono (noite sem relógio) em None na leitura."""
    out = dict(row)
    sleep_min = out.get("sleep_minutes")
    if sleep_min is not None:
        try:
            sleep_val = float(sleep_min)
        except (TypeError, ValueError):
            sleep_val = None
        if sleep_val is not None and sleep_val <= 0:
            has_timestamps = bool(out.get("sleep_start") or out.get("sleep_end"))
            stage_sum = sum(
                float(out.get(k) or 0)
                for k in ("sleep_deep_min", "sleep_light_min", "sleep_rem_min")
            )
            if not has_timestamps and stage_sum <= 0:
                out["sleep_minutes"] = None
                out["sleep_deep_min"] = None
                out["sleep_light_min"] = None
                out["sleep_rem_min"] = None
                out["sleep_awake_min"] = None
                out["sleep_time_in_bed_min"] = None
                out["sleep_latency_min"] = None
                out["sleep_lingering_min"] = None
                out["sleep_efficiency_pct"] = None
                if out.get("sleep_score") == 0:
                    out["sleep_score"] = None
                if out.get("sleep_awakenings") == 0:
                    out["sleep_awakenings"] = None
    return out


class RoutinePauseConflict(ValueError):
    """A transição solicitada não é válida para o estado atual da rotina."""


class LongevityRepository:
    def __init__(self, db_path: str | Path, secrets_store: AISecretsStore | None = None):
        self.db_path = Path(db_path)
        self.secrets_store = secrets_store or KeyringSecretsStore()

    @contextmanager
    def _get_connection(self):
        if not self.db_path.exists():
            raise FileNotFoundError(f"Banco de dados SQLite não encontrado em {self.db_path}. A aplicação deve ser inicializada primeiro.")
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 30000")
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    # --- USER PROFILE ---
    def get_user_profile(self) -> Dict[str, Any]:
        sql = "SELECT * FROM user_profile WHERE id = 1;"
        with self._get_connection() as conn:
            row = conn.execute(sql).fetchone()
            if row:
                res = dict(row)
                birthdate_str = res.get("birthdate")
                if birthdate_str:
                    try:
                        from datetime import date
                        bdate = date.fromisoformat(birthdate_str[:10])
                        today = date.today()
                        res["chronological_age"] = float(today.year - bdate.year - ((today.month, today.day) < (bdate.month, bdate.day)))
                    except Exception:
                        pass

                goals = res.get("longevity_goals")
                if isinstance(goals, str):
                    try:
                        res["longevity_goals"] = json.loads(goals)
                    except Exception:
                        res["longevity_goals"] = []
                elif goals is None:
                    res["longevity_goals"] = []

                res["onboarding_completed"] = bool(res.get("onboarding_completed", 0))

                # Contexto clínico opcional (None = desconhecido, True = presente, False = ausente)
                for clinical_field in [
                    "diabetes", "hypertension", "current_smoker",
                    "antihypertensive_treatment", "lipid_lowering_treatment", "prior_cvd"
                ]:
                    val = res.get(clinical_field)
                    if val is None:
                        res[clinical_field] = None
                    else:
                        res[clinical_field] = bool(val)

                return res
            return {
                "id": 1,
                "name": "Paciente",
                "chronological_age": None,
                "height_cm": None,
                "target_weight_kg": None,
                "longevity_goals": [],
                "onboarding_completed": False,
                "diabetes": None,
                "hypertension": None,
                "current_smoker": None,
                "antihypertensive_treatment": None,
                "lipid_lowering_treatment": None,
                "prior_cvd": None,
            }

    def upsert_user_profile(self, data: Dict[str, Any]) -> None:
        data = dict(data)
        if "birthdate" in data and data["birthdate"] and "chronological_age" not in data:
            try:
                from datetime import date
                bdate = date.fromisoformat(str(data["birthdate"])[:10])
                today = date.today()
                data["chronological_age"] = float(today.year - bdate.year - ((today.month, today.day) < (bdate.month, bdate.day)))
            except Exception:
                pass

        if "longevity_goals" in data and isinstance(data["longevity_goals"], (list, dict)):
            data["longevity_goals"] = json.dumps(data["longevity_goals"], ensure_ascii=False)

        if "onboarding_completed" in data and data["onboarding_completed"] is not None:
            data["onboarding_completed"] = int(bool(data["onboarding_completed"]))

        # Converte contexto clínico para INTEGER nullable (NULL, 1, 0)
        for clinical_field in [
            "diabetes", "hypertension", "current_smoker",
            "antihypertensive_treatment", "lipid_lowering_treatment", "prior_cvd"
        ]:
            if clinical_field in data:
                c_val = data[clinical_field]
                if c_val is None:
                    data[clinical_field] = None
                else:
                    data[clinical_field] = 1 if bool(c_val) else 0

        fields = [
            "name", "email", "birthdate", "chronological_age",
            "height_cm", "current_weight_kg", "target_weight_kg", "gender", "avatar_url", "timezone",
            "blood_type", "allergies", "family_history", "chronic_conditions",
            "emergency_contact_name", "emergency_contact_phone", "primary_physician",
            "longevity_goals", "protocol_start_date",
            "fasting_window", "chronotype", "daily_water_target_ml",
            "target_sleep_hours", "target_body_fat_pct", "onboarding_completed",
            "diabetes", "hypertension", "current_smoker",
            "antihypertensive_treatment", "lipid_lowering_treatment", "prior_cvd"
        ]
        columns = [f for f in fields if f in data]
        if not columns:
            return
        update_set = ", ".join(f"{col} = ?" for col in columns)
        sql = f"UPDATE user_profile SET {update_set}, updated_at = CURRENT_TIMESTAMP WHERE id = 1;"
        values = [data[col] for col in columns]
        with self._get_connection() as conn:
            cursor = conn.execute(sql, values)
            if cursor.rowcount == 0:
                col_names = ", ".join(["id"] + columns)
                placeholders = ", ".join(["?"] * (len(columns) + 1))
                conn.execute(f"INSERT OR IGNORE INTO user_profile ({col_names}) VALUES ({placeholders});", [1] + values)
            conn.commit()

    def get_latest_weight_measurement(self) -> Optional[Dict[str, Any]]:
        """
        Retorna a medição de peso mais recente e auditável do sistema,
        priorizando a data real de medição entre dados brutos (health_data_points)
        e métricas diárias (daily_metrics).
        """
        from longevidade.integrations.google_health.client import _extract_date_ref_from_point

        candidates: List[Dict[str, Any]] = []

        # 1. Busca em health_data_points (Google Health, provedores compatíveis, etc.)
        sql_raw = """
        SELECT value AS weight_kg, COALESCE(start_time, recorded_at) AS measured_at, source, provider, raw_json
        FROM health_data_points
        WHERE data_type = 'weight' AND value IS NOT NULL AND value > 0
        ORDER BY measured_at DESC
        LIMIT 10;
        """
        # 2. Busca em daily_metrics (Zepp, manuais, etc.)
        sql_daily = """
        SELECT daily.weight_kg, daily.date_ref, COALESCE(point.start_time, daily.date_ref) AS measured_at,
               COALESCE(quality.source, daily.source) AS source, quality.original_reference
        FROM daily_metrics AS daily
        LEFT JOIN daily_metric_quality AS quality
               ON quality.date_ref = daily.date_ref AND quality.metric_key = 'weight_kg'
        LEFT JOIN health_data_points AS point
               ON point.id = quality.original_reference AND point.provider = 'daily_projection'
        WHERE daily.weight_kg IS NOT NULL AND daily.weight_kg > 0
        ORDER BY daily.date_ref DESC
        LIMIT 10;
        """
        with self._get_connection() as conn:
            try:
                for row in conn.execute(sql_raw).fetchall():
                    ts = row["measured_at"] or ""
                    civil = None
                    if row["raw_json"]:
                        try:
                            rj = json.loads(row["raw_json"])
                            ts = ts or (
                                rj.get("weight", {}).get("sampleTime", {}).get("physicalTime")
                                or rj.get("sampleTime", {}).get("physicalTime")
                                or ""
                            )
                            if row["provider"] == "google_health":
                                civil = _extract_date_ref_from_point(rj, "weight")
                        except (AttributeError, TypeError, ValueError):
                            civil = None
                    day_str = civil or ts[:10]
                    if day_str:
                        candidates.append({
                            "weight_kg": float(row["weight_kg"]),
                            "measured_at": ts,
                            "date_ref": day_str,
                            "source": row["source"] or row["provider"],
                        })
            except (sqlite3.OperationalError, Exception):
                pass

            try:
                selected = conn.execute(sql_daily).fetchall()
                protected_dates = {
                    row["date_ref"] for row in selected if str(row["source"]).lower() == "manual"
                    or str(row["original_reference"] or "").startswith(OBSERVATION_PREFIX)
                }
                candidates = [item for item in candidates if item["date_ref"] not in protected_dates]
                for row in selected:
                    ts = row["measured_at"] or ""
                    day_str = row["date_ref"]
                    if day_str:
                        candidates.append({
                            "weight_kg": float(row["weight_kg"]),
                            "measured_at": ts,
                            "date_ref": day_str,
                            "source": row["source"],
                        })
            except (sqlite3.OperationalError, Exception):
                pass

        if not candidates:
            return None

        candidates.sort(key=lambda c: (c["date_ref"], c["measured_at"]), reverse=True)
        return candidates[0]

    def sync_latest_profile_weight(self) -> Optional[float]:
        """
        Sincroniza o peso atual do perfil do usuário (user_profile.current_weight_kg)
        com a medição real mais recente disponível no banco de dados.
        Retorna o novo peso sincronizado ou None caso não haja medições.
        """
        latest = self.get_latest_weight_measurement()
        if not latest or latest.get("weight_kg") is None:
            return None

        new_weight = float(latest["weight_kg"])
        self.upsert_user_profile({"current_weight_kg": new_weight})
        return new_weight

    def get_profile_golden_metrics(self) -> Dict[str, Any]:
        """
        Retorna os valores mais recentes dos biomarcadores padrão-ouro de longevidade
        (VO2 Max, HRV, RHR, % Gordura, Cintura, Força de Preensão, SpO2).
        Cada biomarcador possui cadência própria de medição (ex: balança Fitdays vs relógio),
        portanto consolidamos a medição válida mais recente individualmente.
        """
        res: Dict[str, Any] = {
            "date_ref": None,
            "vo2_max": None,
            "vo2_max_date": None,
            "rhr_bpm": None,
            "rhr_date": None,
            "hrv_ms": None,
            "hrv_date": None,
            "body_fat_pct": None,
            "body_fat_date": None,
            "body_fat_source": None,
            "waist_cm": None,
            "waist_date": None,
            "grip_strength_kg": None,
            "grip_date": None,
            "respiratory_rate_rpm": None,
            "spo2_avg_pct": None,
        }

        with self._get_connection() as conn:
            try:
                # 1. VO2 Max
                row = conn.execute(
                    "SELECT vo2_max, date_ref FROM daily_metrics WHERE vo2_max IS NOT NULL AND vo2_max > 0 ORDER BY date_ref DESC LIMIT 1;"
                ).fetchone()
                if row:
                    res["vo2_max"] = row["vo2_max"]
                    res["vo2_max_date"] = row["date_ref"]

                # 2. Frequência Cardíaca de Repouso (RHR)
                row = conn.execute(
                    "SELECT rhr_bpm, date_ref FROM daily_metrics WHERE rhr_bpm IS NOT NULL AND rhr_bpm > 0 ORDER BY date_ref DESC LIMIT 1;"
                ).fetchone()
                if row:
                    res["rhr_bpm"] = row["rhr_bpm"]
                    res["rhr_date"] = row["date_ref"]

                # 3. Variabilidade Cardíaca (HRV)
                row = conn.execute(
                    "SELECT hrv_ms, date_ref FROM daily_metrics WHERE hrv_ms IS NOT NULL AND hrv_ms > 0 ORDER BY date_ref DESC LIMIT 1;"
                ).fetchone()
                if row:
                    res["hrv_ms"] = row["hrv_ms"]
                    res["hrv_date"] = row["date_ref"]

                # 4. SpO2 e Frequência Respiratória
                row = conn.execute(
                    "SELECT spo2_avg_pct, respiratory_rate_rpm, date_ref FROM daily_metrics WHERE spo2_avg_pct IS NOT NULL ORDER BY date_ref DESC LIMIT 1;"
                ).fetchone()
                if row:
                    res["spo2_avg_pct"] = row["spo2_avg_pct"]
                    res["respiratory_rate_rpm"] = row["respiratory_rate_rpm"]

                # 5. Força de Preensão Manual
                row = conn.execute(
                    "SELECT grip_strength_kg, date_ref FROM daily_metrics WHERE grip_strength_kg IS NOT NULL AND grip_strength_kg > 0 ORDER BY date_ref DESC LIMIT 1;"
                ).fetchone()
                if row:
                    res["grip_strength_kg"] = row["grip_strength_kg"]
                    res["grip_date"] = row["date_ref"]

                # 6. Gordura Corporal (% Body Fat):
                # Consolidação cronológica entre daily_metrics, physical_assessments e health_data_points
                bf_candidates = []
                try:
                    for r in conn.execute(
                        "SELECT body_fat_pct AS val, date_ref AS dt, source FROM daily_metrics WHERE body_fat_pct IS NOT NULL AND body_fat_pct > 0 ORDER BY date_ref DESC LIMIT 5;"
                    ).fetchall():
                        bf_candidates.append({"val": float(r["val"]), "dt": str(r["dt"]), "source": r["source"] or "daily_metrics"})
                except Exception:
                    pass

                try:
                    for r in conn.execute(
                        "SELECT body_fat_percentage AS val, assessment_date AS dt, 'physical_assessments' AS source FROM physical_assessments WHERE body_fat_percentage IS NOT NULL AND body_fat_percentage > 0 ORDER BY assessment_date DESC LIMIT 5;"
                    ).fetchall():
                        bf_candidates.append({"val": float(r["val"]), "dt": str(r["dt"]), "source": "physical_assessments"})
                except Exception:
                    pass

                try:
                    for r in conn.execute(
                        "SELECT value AS val, COALESCE(start_time, recorded_at) AS dt, source FROM health_data_points WHERE data_type IN ('body-fat', 'body_fat') AND value IS NOT NULL AND value > 0 ORDER BY dt DESC LIMIT 5;"
                    ).fetchall():
                        bf_candidates.append({"val": float(r["val"]), "dt": str(r["dt"])[:10], "source": r["source"] or "GoogleHealth"})
                except Exception:
                    pass

                if bf_candidates:
                    bf_candidates.sort(key=lambda x: x["dt"], reverse=True)
                    top_bf = bf_candidates[0]
                    res["body_fat_pct"] = top_bf["val"]
                    res["body_fat_date"] = top_bf["dt"]
                    res["body_fat_source"] = top_bf["source"]

                # 7. Circunferência da Cintura (waist_cm):
                # Consolidação cronológica entre daily_metrics e physical_assessments
                waist_candidates = []
                try:
                    for r in conn.execute(
                        "SELECT waist_cm AS val, date_ref AS dt FROM daily_metrics WHERE waist_cm IS NOT NULL AND waist_cm > 0 ORDER BY date_ref DESC LIMIT 5;"
                    ).fetchall():
                        waist_candidates.append({"val": float(r["val"]), "dt": str(r["dt"])})
                except Exception:
                    pass

                try:
                    for r in conn.execute(
                        "SELECT waist_cm AS val, assessment_date AS dt FROM physical_assessments WHERE waist_cm IS NOT NULL AND waist_cm > 0 ORDER BY assessment_date DESC LIMIT 5;"
                    ).fetchall():
                        waist_candidates.append({"val": float(r["val"]), "dt": str(r["dt"])})
                except Exception:
                    pass

                if waist_candidates:
                    waist_candidates.sort(key=lambda x: x["dt"], reverse=True)
                    top_waist = waist_candidates[0]
                    res["waist_cm"] = top_waist["val"]
                    res["waist_date"] = top_waist["dt"]

                # Data de referência mais recente dentre todas as métricas disponíveis
                all_dates = [d for d in [res["vo2_max_date"], res["rhr_date"], res["hrv_date"], res["body_fat_date"], res["waist_date"], res["grip_date"]] if d]
                res["date_ref"] = max(all_dates) if all_dates else None

            except Exception:
                pass

        return res

    def get_profile_biological_age_snapshot(self) -> Optional[Dict[str, Any]]:
        """
        Recupera o registro mais recente de idade biológica (PhenoAge ou KDM Age).
        Garante que valores incompletos ou ausentes retornem None sem inventar dados.
        """
        sql_pheno = """
        SELECT calculated_at, chronological_age, pheno_age, age_delta, record_origin
        FROM phenoage_records
        ORDER BY calculated_at DESC, id DESC
        LIMIT 1;
        """
        with self._get_connection() as conn:
            try:
                row = conn.execute(sql_pheno).fetchone()
                if row:
                    r = dict(row)
                    age_delta = round(float(r["age_delta"]), 1) if r.get("age_delta") is not None else None
                    chrono_age = round(float(r["chronological_age"]), 1) if r.get("chronological_age") is not None else None
                    pheno_age = round(float(r["pheno_age"]), 1) if r.get("pheno_age") is not None else None
                    return {
                        "calculated_at": r.get("calculated_at"),
                        "biological_age": pheno_age,
                        "chronological_age": chrono_age,
                        "age_delta": age_delta,
                        # PhenoAge / chronological age is not an aging velocity.
                        # A longitudinal rate needs comparable, dated repeated tests.
                        "pace_of_aging": None,
                        "method": "PhenoAge",
                        "status": "Estimativa exploratória",
                        "record_origin": r.get("record_origin", "unverified"),
                    }
            except Exception:
                pass

            # Fallback para KDM se phenoage não estiver disponível
            try:
                sql_kdm = """
                SELECT calculated_at, chronological_age, kdm_age, kdm_delta
                FROM kdm_records
                ORDER BY calculated_at DESC, id DESC
                LIMIT 1;
                """
                row_kdm = conn.execute(sql_kdm).fetchone()
                if row_kdm:
                    r = dict(row_kdm)
                    kdm_delta = round(float(r["kdm_delta"]), 1) if r.get("kdm_delta") is not None else None
                    chrono_age = round(float(r["chronological_age"]), 1) if r.get("chronological_age") is not None else None
                    kdm_age = round(float(r["kdm_age"]), 1) if r.get("kdm_age") is not None else None
                    return {
                        "calculated_at": r.get("calculated_at"),
                        "biological_age": kdm_age,
                        "chronological_age": chrono_age,
                        "age_delta": kdm_delta,
                        "pace_of_aging": None,
                        "method": "KDM",
                        "status": "Estimativa exploratória",
                        "record_origin": "kdm",
                    }
            except Exception:
                pass

        return None

    def get_active_supplements_count(self) -> int:
        """Retorna o total de suplementos com status ativo no banco."""
        sql = "SELECT COUNT(*) FROM supplement_stack WHERE is_active = 1;"
        with self._get_connection() as conn:
            try:
                return int(conn.execute(sql).fetchone()[0])
            except Exception:
                return 0

    # --- DAILY METRICS ---
    def upsert_daily_metric(
        self,
        data: Dict[str, Any],
        quality_items: List[Dict[str, Any]] | None = None,
    ) -> None:
        if "date_ref" not in data:
            raise ValueError("date_ref é obrigatório para daily_metrics")

        fields = _DAILY_METRIC_FIELDS

        columns = [f for f in fields if f in data]
        placeholders = ", ".join("?" for _ in columns)
        col_names = ", ".join(columns)
        update_set = ", ".join(
            f"{col} = COALESCE(excluded.{col}, daily_metrics.{col})"
            if col != "source" else "source = COALESCE(excluded.source, daily_metrics.source)"
            for col in columns if col != "date_ref"
        )

        sql = f"""
        INSERT INTO daily_metrics ({col_names})
        VALUES ({placeholders})
        ON CONFLICT(date_ref) DO UPDATE SET
        {update_set}, updated_at = CURRENT_TIMESTAMP;
        """

        values = [data[f] for f in columns]
        written_metrics = [key for key in columns if key not in ("date_ref", "source") and data[key] is not None]
        with self._get_connection() as conn:
            conn.execute(sql, values)
            # A qualidade anterior descreve outra observação. O importador pode
            # registrar a qualidade da nova observação após o upsert.
            conn.executemany(
                "DELETE FROM daily_metric_quality WHERE date_ref = ? AND metric_key = ?",
                [(data["date_ref"], key) for key in written_metrics],
            )
            if quality_items:
                self._save_daily_metric_quality(conn, quality_items)
            conn.commit()

    def upsert_daily_metrics_batch(
        self, items: List[tuple[Dict[str, Any], List[Dict[str, Any]]]], *, connection: sqlite3.Connection | None = None,
    ) -> int:
        """Upsert a bounded batch of daily metrics and quality atomically.

        This keeps the per-date COALESCE behavior while allowing offline
        historical imports to avoid one SQLite commit for every calendar day.
        """
        if not items:
            return 0
        fields = _DAILY_METRIC_FIELDS
        columns = [field for field in fields if any(field in data for data, _ in items)]
        if "date_ref" not in columns:
            raise ValueError("date_ref é obrigatório para daily_metrics")
        placeholders = ", ".join("?" for _ in columns)
        col_names = ", ".join(columns)
        update_set = ", ".join(
            f"{col} = COALESCE(excluded.{col}, daily_metrics.{col})"
            if col != "source" else "source = COALESCE(excluded.source, daily_metrics.source)"
            for col in columns if col != "date_ref"
        )
        sql = f"""
        INSERT INTO daily_metrics ({col_names}) VALUES ({placeholders})
        ON CONFLICT(date_ref) DO UPDATE SET {update_set}, updated_at = CURRENT_TIMESTAMP;
        """
        rows = [[data.get(column) for column in columns] for data, _ in items]
        written_quality_keys = [
            (data["date_ref"], key)
            for data, _ in items
            for key in columns
            if key not in {"date_ref", "source"} and data.get(key) is not None
        ]
        quality_rows = [quality_item for _, day_quality in items for quality_item in day_quality]
        with (self._get_connection() if connection is None else nullcontext(connection)) as conn:
            conn.executemany(sql, rows)
            if written_quality_keys:
                conn.executemany(
                    "DELETE FROM daily_metric_quality WHERE date_ref = ? AND metric_key = ?",
                    written_quality_keys,
                )
            if quality_rows:
                self._save_daily_metric_quality(conn, quality_rows)
            if connection is None:
                conn.commit()
        return len(rows)

    def project_daily_import(
        self, items: List[tuple[Dict[str, Any], List[Dict[str, Any]]]],
        raw_points: List[Dict[str, Any]] | None = None, *, fill_missing_only: bool = False,
    ) -> tuple[int, int]:
        """Archive observations and project only prospective winners, in one transaction."""
        raw_points = raw_points or []
        if not items and not raw_points:
            return 0, 0
        dates = list(dict.fromkeys(str(data["date_ref"]) for data, _ in items))
        ingested_at = datetime.now(timezone.utc).isoformat()
        with self._get_connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            raw_points, remap, superseded, activated = prepare_google_versions(conn, raw_points)
            fresh_ids = set()
            for offset in range(0, len(raw_points), 500):
                ids = list(dict.fromkeys(point["id"] for point in raw_points[offset:offset + 500]))
                slots = ", ".join("?" for _ in ids)
                existing = {row[0] for row in conn.execute(f"SELECT id FROM health_data_points WHERE id IN ({slots})", ids)}
                fresh_ids.update(set(ids) - existing)
            inserted_raw = self.insert_health_data_points(raw_points, ignore_existing=True, connection=conn)
            fresh_ids.update(activated)
            legacy_replaced, rollups_activated = self._supersede_legacy_google_rollups(conn, items, remap, fresh_ids)
            superseded.update(legacy_replaced)
            activated.update(rollups_activated)
            fresh_ids.update(rollups_activated)
            if superseded:
                self._invalidate_google_projections(conn, superseded)
            quality_map = self.get_daily_metric_quality_map(dates, include_reference=True, connection=conn)
            current: Dict[str, Dict[str, Any]] = {}
            for offset in range(0, len(dates), 500):
                chunk = dates[offset:offset + 500]
                slots = ", ".join("?" for _ in chunk)
                current.update({row["date_ref"]: dict(row) for row in conn.execute(
                    f"SELECT * FROM daily_metrics WHERE date_ref IN ({slots})", chunk,
                )})

            changes: Dict[str, Dict[str, Any]] = {}
            selected: Dict[str, Dict[str, Any]] = {}
            for data, qualities in items:
                day = data["date_ref"]
                values = current.setdefault(day, {})
                day_quality = quality_map.setdefault(day, {})
                by_key = {item["metric_key"]: item for item in qualities}
                source = data.get("source")
                # Sleep stages and timestamps describe one session. Project them together
                # so a partial observation cannot inherit stages from another source.
                duration = data.get("sleep_minutes")
                if isinstance(duration, (int, float)) and not isinstance(duration, bool) and math.isfinite(duration) and duration > 0:
                    anchor = dict(by_key.get("sleep_minutes") or {
                        "date_ref": day, "metric_key": "sleep_minutes", "source": source,
                        "quality_status": "not_verifiable",
                    })
                    anchor["observed_at"] = anchor.get("observed_at") or ingested_at
                    if anchor.get("raw_ids"):
                        anchor["raw_ids"] = [remap.get(key, key) for key in anchor["raw_ids"]]
                    present = [key for key in SLEEP_SESSION_FIELDS if values.get(key) is not None]
                    legacy = any(not str(day_quality.get(key, {}).get("original_reference") or "").startswith(
                        OBSERVATION_PREFIX
                    ) for key in present)
                    previous = day_quality.get("sleep_minutes", {})
                    if (not (present and (fill_missing_only or legacy))
                            and not any(key.startswith("google-deleted-unavailable:") for key in anchor.get("raw_ids") or [])
                            and not (anchor.get("raw_ids") and fresh_ids.isdisjoint(anchor["raw_ids"]))):
                        companions = {key: data.get(key) for key in sorted(SLEEP_SESSION_FIELDS - {"sleep_minutes"})}
                        candidate = build_observation(day, "sleep_minutes", duration, anchor, companions)
                        inserted = self.insert_health_data_points([candidate], ignore_existing=True, connection=conn)
                        if (inserted or activated.intersection(anchor.get("raw_ids") or [])) and (not present or observation_rank("sleep_minutes", anchor)
                                         > observation_rank("sleep_minutes", previous)):
                            updates = {"sleep_minutes": duration, **companions}
                            values.update(updates)
                            changes.setdefault(day, {"date_ref": day}).update(updates)
                            for key, value in updates.items():
                                if value is None:
                                    day_quality.pop(key, None)
                                    selected.get(day, {}).pop(key, None)
                                    continue
                                item = {**anchor, "metric_key": key, "original_reference": candidate["id"],
                                        "measured_at": measurement_time(anchor.get("measured_at"))}
                                selected.setdefault(day, {})[key] = item
                                day_quality[key] = item
                for key in _DAILY_METRIC_FIELDS:
                    value = data.get(key)
                    if value is None or key in {"date_ref", "source"} or key in COMPANIONS or key in SLEEP_SESSION_FIELDS:
                        continue
                    item = dict(by_key.get(key) or {
                        "date_ref": day, "metric_key": key, "source": source,
                        "quality_status": "not_verifiable",
                    })
                    item["observed_at"] = item.get("observed_at") or ingested_at
                    if item.get("raw_ids"):
                        item["raw_ids"] = [remap.get(raw_id, raw_id) for raw_id in item["raw_ids"]]
                    if any(key.startswith("google-deleted-unavailable:") for key in item.get("raw_ids") or []):
                        continue
                    if item.get("raw_ids") and fresh_ids.isdisjoint(item["raw_ids"]):
                        continue
                    previous = day_quality.get(key, {})
                    existing_ref = previous.get("original_reference") or ""
                    is_legacy = values.get(key) is not None and not existing_ref.startswith(OBSERVATION_PREFIX)
                    manual = str(previous.get("source") or "").lower() == "manual"
                    if values.get(key) is not None and (fill_missing_only or (is_legacy and not manual)):
                        continue
                    companion = {name: data.get(name) for name, anchor in COMPANIONS.items() if anchor == key}
                    candidate = build_observation(day, key, value, item, companion)
                    if (not self.insert_health_data_points([candidate], ignore_existing=True, connection=conn)
                            and not activated.intersection(item.get("raw_ids") or [])):
                        continue
                    if is_legacy:
                        continue
                    item["original_reference"] = candidate["id"]
                    item["measured_at"] = measurement_time(item.get("measured_at"))
                    if existing_ref.startswith(OBSERVATION_PREFIX) and observation_rank(key, item) <= observation_rank(key, previous):
                        continue
                    updates = {key: value, **companion}
                    values.update(updates)
                    changes.setdefault(day, {"date_ref": day}).update(updates)
                    selected.setdefault(day, {})[key] = item
                    day_quality[key] = item

            for day, updates in changes.items():
                if fill_missing_only and current[day].get("source"):
                    continue
                sources = {item.get("source") for item in quality_map[day].values() if item.get("source")}
                if current[day].get("source") and any(
                    current[day].get(key) is not None and key not in quality_map[day]
                    for key in _DAILY_METRIC_FIELDS if key not in {"date_ref", "source"} and key not in COMPANIONS
                ):
                    sources.add(current[day]["source"])
                updates["source"] = next(iter(sources)) if len(sources) == 1 else "Múltiplas fontes" if sources else None
            written = self.upsert_daily_metrics_batch(
                [(updates, list(selected[day].values())) for day, updates in changes.items()], connection=conn,
            )
            for day, updates in changes.items():
                for name in COMPANIONS:
                    if name in updates and updates[name] is None:
                        conn.execute(f"UPDATE daily_metrics SET {name} = NULL WHERE date_ref = ?", (day,))
                for name in SLEEP_SESSION_FIELDS:
                    if name in updates and updates[name] is None:
                        conn.execute(f"UPDATE daily_metrics SET {name} = NULL WHERE date_ref = ?", (day,))
                        conn.execute("DELETE FROM daily_metric_quality WHERE date_ref = ? AND metric_key = ?", (day, name))
            conn.commit()
        return written, inserted_raw

    def _supersede_legacy_google_rollups(self, conn, items, remap, fresh_ids) -> tuple[set[str], set[str]]:
        """Connect older content-hashed daily rollups to their stable window identity."""
        superseded, activated = set(), set()
        windows = {}
        for data, qualities in items:
            day = data["date_ref"]
            for quality in qualities:
                ids = quality.get("raw_ids") or []
                method = str(quality.get("method") or "")
                if len(ids) != 1 or not ids[0].startswith("google-rollup:") or ":daily_rollup" not in method:
                    continue
                target = remap.get(ids[0], ids[0])
                if target not in fresh_ids:
                    continue
                kind = ids[0].split(":", 2)[1]
                windows.setdefault(quality["metric_key"], {})[(day, method)] = (kind, target)
        for metric, targets in windows.items():
            rows = conn.execute("""SELECT raw_json FROM health_data_points
                WHERE provider='daily_projection' AND data_type=?""", (metric,))
            for row in rows.fetchall():
                observation = json.loads(row[0])
                if observation.get("source") != "GoogleHealthAPI":
                    continue
                match = targets.get((observation.get("date_ref"), observation.get("method")))
                if not match:
                    continue
                kind, target = match
                for old in observation.get("source_points") or []:
                    if not old.startswith(f"google_health_{kind}_"):
                        continue
                    point = conn.execute("""SELECT 1 FROM health_data_points
                        WHERE id=? AND provider='google_health' AND data_type=?""", (old, kind)).fetchone()
                    state_id = "google-current:" + logical_key(old)
                    state = conn.execute("SELECT 1 FROM health_data_points WHERE id=?", (state_id,)).fetchone()
                    if not point or state:
                        continue
                    conn.execute("""INSERT INTO health_data_points (id,provider,data_type,raw_json)
                        VALUES (?,'google_health_state',?,?)""",
                        (state_id, kind, json.dumps({"active_id": target})))
                    superseded.add(old)
                    activated.add(target)
        return superseded, activated

    def _invalidate_google_projections(self, conn: sqlite3.Connection, invalid: set[str], *, purge: bool = False) -> None:
        """Remove only projections backed by invalid Google versions and restore safe alternatives."""
        if not invalid:
            return

        def payload(row):
            try:
                value = json.loads(row["raw_json"] or "{}")
                return value if isinstance(value, dict) else {}
            except (TypeError, ValueError):
                return {}

        def usable(observation):
            ids = observation.get("source_points") or []
            if str(observation.get("source") or "").casefold() != "googlehealthapi":
                return True
            if not ids or invalid.intersection(ids):
                return False
            for point_id in ids:
                point = conn.execute("SELECT 1 FROM health_data_points WHERE id=? AND provider='google_health'",
                                     (point_id,)).fetchone()
                state = conn.execute("SELECT raw_json FROM health_data_points WHERE id=? AND provider='google_health_state'",
                                     ("google-current:" + logical_key(point_id),)).fetchone()
                if not point or (state and json.loads(state[0]).get("active_id") != point_id):
                    return False
            return True

        rows = conn.execute("""SELECT DISTINCT q.date_ref,q.original_reference,o.data_type,o.raw_json
            FROM daily_metric_quality q JOIN health_data_points o ON o.id=q.original_reference
            WHERE q.source='GoogleHealthAPI' AND o.provider='daily_projection'""").fetchall()
        affected = [row for row in rows if invalid.intersection(payload(row).get("source_points") or [])]
        for row in affected:
            day, reference, metric = row["date_ref"], row["original_reference"], row["data_type"]
            if metric not in _DAILY_METRIC_FIELDS:
                continue
            linked = {r[0] for r in conn.execute(
                "SELECT metric_key FROM daily_metric_quality WHERE date_ref=? AND original_reference=?", (day, reference)
            )}
            fields = (set(SLEEP_SESSION_FIELDS) if metric == "sleep_minutes" else
                      {metric, *(key for key, anchor in COMPANIONS.items() if anchor == metric)})
            current = conn.execute("SELECT * FROM daily_metrics WHERE date_ref=?", (day,)).fetchone()
            old_companions = payload(row).get("companion_fields") or {}
            matching_companions = {key for key, value in old_companions.items()
                                   if key in COMPANIONS and current and current[key] == value}
            clear = (linked | matching_companions) & set(_DAILY_METRIC_FIELDS)
            if not clear:
                continue
            candidates = []
            for alternative in conn.execute("""SELECT id,raw_json,recorded_at FROM health_data_points
                WHERE provider='daily_projection' AND data_type=? AND json_extract(raw_json,'$.date_ref')=?""",
                (metric, day)):
                data = payload(alternative)
                if alternative["id"] == reference or not usable(data):
                    continue
                quality = {key: data.get(key) for key in (
                    "source", "method", "device_id", "parser_version", "coverage_pct", "sample_count",
                    "quality_status", "warnings", "measured_at",
                )}
                quality.update(date_ref=day, metric_key=metric, original_reference=alternative["id"],
                               observed_at=alternative["recorded_at"])
                candidates.append((observation_rank(metric, quality), data, quality))

            updates = {key: None for key in clear}
            qualities = []
            if candidates:
                _, data, quality = max(candidates, key=lambda item: item[0])
                proposed = {metric: data.get("value"), **(data.get("companion_fields") or {})}
                protected = {key for key in proposed if key in _DAILY_METRIC_FIELDS and key not in clear
                             and current and current[key] is not None and key not in COMPANIONS}
                if not protected:
                    updates.update({key: value for key, value in proposed.items() if key in fields})
                    for key, value in updates.items():
                        if value is not None and key not in COMPANIONS:
                            qualities.append({**quality, "metric_key": key})
            assignments = ", ".join(f"{key}=?" for key in updates)
            conn.execute(f"UPDATE daily_metrics SET {assignments}, updated_at=CURRENT_TIMESTAMP WHERE date_ref=?",
                         (*updates.values(), day))
            for key in clear:
                conn.execute("DELETE FROM daily_metric_quality WHERE date_ref=? AND metric_key=?", (day, key))
            if qualities:
                self._save_daily_metric_quality(conn, qualities)
            sources = {r[0] for r in conn.execute(
                "SELECT DISTINCT source FROM daily_metric_quality WHERE date_ref=?", (day,)
            ) if r[0]}
            current = conn.execute("SELECT * FROM daily_metrics WHERE date_ref=?", (day,)).fetchone()
            known = {r[0] for r in conn.execute("SELECT metric_key FROM daily_metric_quality WHERE date_ref=?", (day,))}
            if current and current["source"] and any(current[key] is not None and key not in known
                    for key in _DAILY_METRIC_FIELDS if key not in {"date_ref", "source"} and key not in COMPANIONS):
                sources.add(current["source"])
            source = next(iter(sources)) if len(sources) == 1 else "Múltiplas fontes" if sources else None
            conn.execute("UPDATE daily_metrics SET source=? WHERE date_ref=?", (source, day))

        if purge:
            # Remove archived projections that contain deleted source data as well.
            archived = conn.execute("SELECT id,raw_json FROM health_data_points WHERE provider='daily_projection'").fetchall()
            ids = [r["id"] for r in archived if invalid.intersection(payload(r).get("source_points") or [])]
            conn.executemany("DELETE FROM health_data_points WHERE id=?", [(key,) for key in ids])

    def delete_google_records(self, data_type: str, record_ids: set[str], *, tombstone: bool = False) -> int:
        """Delete exact Google resources and their versions, preserving other sources."""
        if not data_type or not record_ids:
            return 0
        with self._get_connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            base_ids = set()
            for record_id in record_ids:
                if "/" in record_id:
                    rows = conn.execute("SELECT id FROM health_data_points WHERE provider='google_health' AND data_type=? AND id=?",
                                        (data_type, record_id))
                else:
                    rows = conn.execute("""SELECT id FROM health_data_points WHERE provider='google_health' AND data_type=?
                        AND (id=? OR substr(id,-length(?)-1)='/' || ?) AND substr(id,1,16) != 'google-revision:'""",
                        (data_type, record_id, record_id, record_id))
                base_ids.update(row[0] for row in rows)
            invalid = set(base_ids)
            state_ids = []
            for base in base_ids:
                key = logical_key(base)
                prefix = f"google-revision:{key}:"
                invalid.update(row[0] for row in conn.execute(
                    "SELECT id FROM health_data_points WHERE provider='google_health' AND data_type=? AND substr(id,1,?)=?",
                    (data_type, len(prefix), prefix)))
                state_ids.append("google-current:" + key)
            self._invalidate_google_projections(conn, invalid, purge=True)
            conn.executemany("DELETE FROM health_data_points WHERE provider='google_health' AND id=?", [(key,) for key in invalid])
            conn.executemany("DELETE FROM health_data_points WHERE provider='google_health_state' AND id=?", [(key,) for key in state_ids])
            if tombstone:
                conn.executemany("""INSERT OR IGNORE INTO health_data_points
                    (id,provider,data_type,raw_json) VALUES (?,'google_health_deleted',?,'{}')""",
                    [(deleted_key(data_type, key), data_type) for key in record_ids])
            conn.commit()
        return len(invalid)

    def get_daily_metrics(self, days: int = 30, *, connection: sqlite3.Connection | None = None) -> List[Dict[str, Any]]:
        sql = """
        SELECT * FROM daily_metrics
        ORDER BY date_ref DESC
        LIMIT ?;
        """
        with (self._get_connection() if connection is None else nullcontext(connection)) as conn:
            rows = conn.execute(sql, (days,)).fetchall()
            return [normalize_daily_metric_row(dict(row)) for row in rows]

    def get_daily_metric_by_date(self, date_ref: str) -> Optional[Dict[str, Any]]:
        sql = "SELECT * FROM daily_metrics WHERE date_ref = ?;"
        with self._get_connection() as conn:
            row = conn.execute(sql, (date_ref,)).fetchone()
            return normalize_daily_metric_row(dict(row)) if row else None

    def get_daily_metrics_between(
        self, start_date: str, end_date: str, *, connection: sqlite3.Connection | None = None,
    ) -> List[Dict[str, Any]]:
        with (self._get_connection() if connection is None else nullcontext(connection)) as conn:
            rows = conn.execute(
                "SELECT * FROM daily_metrics WHERE date_ref BETWEEN ? AND ? ORDER BY date_ref;",
                (start_date, end_date),
            ).fetchall()
            return [normalize_daily_metric_row(dict(row)) for row in rows]

    def get_daily_metrics_with_quality(
        self, *, days: int, date_range: tuple[str, str] | None = None,
    ) -> tuple[List[Dict[str, Any]], Dict[str, Dict[str, Dict[str, Any]]]]:
        """Read daily values and their provenance from the same SQLite snapshot."""
        with self._get_connection() as conn:
            conn.execute("BEGIN")
            rows = (
                self.get_daily_metrics_between(*date_range, connection=conn)
                if date_range is not None
                else self.get_daily_metrics(days=days, connection=conn)
            )
            quality = self.get_daily_metric_quality_map(
                [str(row["date_ref"]) for row in rows], include_reference=True, connection=conn,
            )
        return rows, quality

    def get_latest_daily_metric_date(self, source: Optional[str] = None) -> Optional[str]:
        """Retorna a data (date_ref) mais recente registrada em daily_metrics."""
        if source:
            sql = """SELECT MAX(date_ref) FROM (
                SELECT date_ref FROM daily_metrics WHERE source = ?
                UNION ALL SELECT date_ref FROM daily_metric_quality WHERE source = ?
            );"""
            params: tuple[Any, ...] = (source, source)
        else:
            sql = "SELECT MAX(date_ref) FROM daily_metrics;"
            params = ()
        with self._get_connection() as conn:
            row = conn.execute(sql, params).fetchone()
            return str(row[0]) if row and row[0] is not None else None

    # --- DAILY METRIC QUALITY ---
    @staticmethod
    def _save_daily_metric_quality(conn: sqlite3.Connection, items: List[Dict[str, Any]]) -> None:
        import json

        sql = """
        INSERT INTO daily_metric_quality (
            date_ref, metric_key, source, observed_at, sample_count, coverage_pct, quality_status, warnings_json,
            method, device_id, original_reference, parser_version
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(date_ref, metric_key) DO UPDATE SET
            source = excluded.source,
            observed_at = excluded.observed_at,
            sample_count = excluded.sample_count,
            coverage_pct = excluded.coverage_pct,
            quality_status = excluded.quality_status,
            warnings_json = excluded.warnings_json,
            method = excluded.method,
            device_id = excluded.device_id,
            original_reference = excluded.original_reference,
            parser_version = excluded.parser_version;
        """
        rows = [
            (
                item["date_ref"],
                item["metric_key"],
                item.get("source", "Zepp"),
                item.get("observed_at"),
                item.get("sample_count"),
                item.get("coverage_pct"),
                item.get("quality_status", "high"),
                json.dumps(item.get("warnings") or []),
                item.get("method"),
                item.get("device_id"),
                item.get("original_reference"),
                item.get("parser_version"),
            )
            for item in items
        ]
        conn.executemany(sql, rows)

    def save_daily_metric_quality(self, items: List[Dict[str, Any]]) -> None:
        with self._get_connection() as conn:
            self._save_daily_metric_quality(conn, items)
            conn.commit()

    def get_daily_metric_quality(self, date_ref: str) -> List[Dict[str, Any]]:
        import json

        sql = "SELECT * FROM daily_metric_quality WHERE date_ref = ?;"
        with self._get_connection() as conn:
            rows = conn.execute(sql, (date_ref,)).fetchall()
            result = []
            for row in rows:
                item = dict(row)
                item["warnings"] = json.loads(item.get("warnings_json") or "[]")
                result.append(item)
            return result

    def get_daily_metric_quality_map(
        self, date_refs: List[str], *, include_reference: bool = False, connection: sqlite3.Connection | None = None,
    ) -> Dict[str, Dict[str, Dict[str, Any]]]:
        """Retorna mapa {date_ref: {metric_key: provenance}} em consulta em lote."""
        unique_dates = [d for d in dict.fromkeys(str(r) for r in date_refs if r)]
        if not unique_dates:
            return {}
        result: Dict[str, Dict[str, Dict[str, Any]]] = {}
        with (self._get_connection() if connection is None else nullcontext(connection)) as conn:
            for idx in range(0, len(unique_dates), 500):
                chunk = unique_dates[idx : idx + 500]
                placeholders = ", ".join("?" for _ in chunk)
                rows = conn.execute(
                    f"""SELECT q.*, observation.start_time AS measurement_time, observation.recorded_at AS ingested_at
                        FROM daily_metric_quality AS q
                        LEFT JOIN health_data_points AS observation ON observation.id = q.original_reference
                             AND observation.provider = 'daily_projection'
                        WHERE q.date_ref IN ({placeholders});""",
                    chunk,
                ).fetchall()
                for row in rows:
                    row_dict = dict(row)
                    day_key = str(row_dict["date_ref"])
                    metric_key = str(row_dict["metric_key"])
                    result.setdefault(day_key, {})[metric_key] = {
                        "source": row_dict.get("source"),
                        "observed_at": row_dict.get("observed_at"),
                        "sample_count": row_dict.get("sample_count"),
                        "coverage_pct": row_dict.get("coverage_pct"),
                        "quality_status": row_dict.get("quality_status"),
                        "warnings": json.loads(row_dict.get("warnings_json") or "[]"),
                        "method": row_dict.get("method"),
                        "device_id": row_dict.get("device_id"),
                    }
                    if include_reference:
                        result[day_key][metric_key]["original_reference"] = row_dict.get("original_reference")
                    if row_dict.get("ingested_at") is not None:
                        result[day_key][metric_key]["measured_at"] = measurement_time(row_dict.get("measurement_time"))
                        result[day_key][metric_key]["ingested_at"] = row_dict["ingested_at"]
        return result

    # --- LAB RESULTS ---
    def add_lab_result(self, data: Dict[str, Any], connection=None) -> int:
        record_origin = normalize_lab_record_origin(data.get("record_origin"))
        raw_val = data.get("raw_value")
        if raw_val is None:
            raw_val = data.get("value")
        raw_u = data.get("raw_unit")
        if raw_u is None:
            raw_u = data.get("unit", "")
        sql = """
        INSERT INTO lab_results (collected_at, metric_key, metric_name, value, unit, ref_min, ref_max, optimal_target, category, notes, record_origin, raw_value, raw_unit)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """
        values = (
            data["collected_at"],
            data["metric_key"],
            data.get("metric_name", data["metric_key"]),
            data["value"],
            data.get("unit", ""),
            data.get("ref_min"),
            data.get("ref_max"),
            data.get("optimal_target"),
            data.get("category", "Geral"),
            data.get("notes"),
            record_origin,
            raw_val,
            raw_u,
        )
        if connection is not None:
            return connection.execute(sql, values).lastrowid
        with self._get_connection() as conn:
            cursor = conn.execute(sql, values)
            conn.commit()
            return cursor.lastrowid

    def get_lab_results(
        self,
        limit: int = 200,
        record_origins: Collection[str] | None = None,
        collected_at: str | None = None,
        *,
        collected_from: str | None = None,
        collected_until: str | None = None,
        name_query: str | None = None,
        ids: Collection[int] | None = None,
    ) -> List[Dict[str, Any]]:
        origins = tuple(normalize_lab_record_origin(origin) for origin in record_origins) if record_origins is not None else ()
        if record_origins is not None and not origins:
            return []
        conditions = []
        params: list[Any] = []
        if origins:
            placeholders = ", ".join("?" for _ in origins)
            conditions.append(f"record_origin IN ({placeholders})")
            params.extend(origins)
        if collected_at:
            conditions.append("(collected_at = ? OR DATE(collected_at) = DATE(?))")
            params.extend([collected_at, collected_at])
        if collected_from:
            conditions.append("DATE(collected_at) >= ?")
            params.append(collected_from)
        if collected_until:
            conditions.append("DATE(collected_at) <= ?")
            params.append(collected_until)
        if name_query:
            conditions.append("(instr(lower(metric_name), lower(?)) > 0 OR instr(lower(metric_key), lower(?)) > 0)")
            params.extend([name_query, name_query])
        if ids is not None:
            if not ids:
                return []
            placeholders = ", ".join("?" for _ in ids)
            conditions.append(f"id IN ({placeholders})")
            params.extend(ids)
        where_clause = f" WHERE {' AND '.join(conditions)}" if conditions else ""
        sql = f"SELECT * FROM lab_results{where_clause} ORDER BY collected_at DESC, id DESC LIMIT ?;"
        params.append(limit)
        with self._get_connection() as conn:
            rows = conn.execute(sql, tuple(params)).fetchall()
            return [dict(row) for row in rows]

    def delete_lab_results_by_date(self, collected_at: str) -> int:
        sql_labs = "DELETE FROM lab_results WHERE collected_at = ? OR DATE(collected_at) = DATE(?);"
        sql_pheno = "DELETE FROM phenoage_records WHERE calculated_at = ? OR DATE(calculated_at) = DATE(?);"
        sql_kdm = "DELETE FROM kdm_records WHERE calculated_at = ? OR DATE(calculated_at) = DATE(?);"
        sql_derived = "DELETE FROM derived_metric_records WHERE measured_at = ? OR DATE(measured_at) = DATE(?);"
        with self._get_connection() as conn:
            cursor = conn.execute(sql_labs, (collected_at, collected_at))
            conn.execute(sql_pheno, (collected_at, collected_at))
            conn.execute(sql_kdm, (collected_at, collected_at))
            try:
                conn.execute(sql_derived, (collected_at, collected_at))
            except Exception:
                pass
            conn.commit()
            return cursor.rowcount

    def save_derived_metric_records(self, records: List[Dict[str, Any]]) -> int:
        """Persiste registros de métricas derivadas (tabela derived_metric_records)."""
        if not records:
            return 0
        from datetime import timezone
        sql = """
        INSERT OR REPLACE INTO derived_metric_records (
            metric_id, algorithm_version, cohort_variant, status, value, unit,
            measured_at, input_snapshot_json, missing_inputs_json, limitations_json,
            source_url, calculated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """
        rows = []
        for r in records:
            rows.append((
                r["metric_id"],
                r.get("algorithm_version", "v1"),
                r.get("cohort_variant"),
                r["status"],
                r.get("value"),
                r.get("unit"),
                r.get("measured_at") or date.today().isoformat(),
                json.dumps(r.get("input_snapshot") or {}, ensure_ascii=False),
                json.dumps(r.get("missing_input_keys") or [], ensure_ascii=False),
                json.dumps(r.get("limitations") or [], ensure_ascii=False),
                r.get("source_url"),
                r.get("calculated_at") or datetime.now(timezone.utc).isoformat(),
            ))
        with self._get_connection() as conn:
            conn.executemany(sql, rows)
            conn.commit()
            return len(rows)

    def get_derived_metric_records(
        self,
        measured_at: Optional[str] = None,
        metric_id: Optional[str] = None,
        cohort_variant: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Recupera registros persistidos de métricas derivadas com filtros opcionais."""
        conditions = []
        params = []
        if measured_at:
            conditions.append("(measured_at = ? OR DATE(measured_at) = DATE(?))")
            params.extend([measured_at, measured_at])
        if metric_id:
            conditions.append("metric_id = ?")
            params.append(metric_id)
        if cohort_variant:
            conditions.append("(cohort_variant = ? OR cohort_variant IS NULL)")
            params.append(cohort_variant)

        where_clause = f" WHERE {' AND '.join(conditions)}" if conditions else ""
        sql = f"SELECT * FROM derived_metric_records{where_clause} ORDER BY measured_at DESC, id DESC;"
        with self._get_connection() as conn:
            try:
                rows = conn.execute(sql, params).fetchall()
                result = []
                for row in rows:
                    item = dict(row)
                    item["input_snapshot"] = json.loads(item.get("input_snapshot_json") or "{}")
                    item["missing_input_keys"] = json.loads(item.get("missing_inputs_json") or "[]")
                    item["limitations"] = json.loads(item.get("limitations_json") or "[]")
                    result.append(item)
                return result
            except (sqlite3.OperationalError, Exception):
                return []

    def get_distinct_lab_dates(
        self,
        record_origins: Collection[str] | None = None,
    ) -> List[str]:
        """Retorna todas as datas distintas (YYYY-MM-DD) com exames registrados."""
        origins = tuple(normalize_lab_record_origin(origin) for origin in record_origins) if record_origins is not None else ()
        origin_filter = ""
        if origins:
            placeholders = ", ".join("?" for _ in origins)
            origin_filter = f" WHERE record_origin IN ({placeholders})"
        sql = f"SELECT DISTINCT SUBSTR(collected_at, 1, 10) AS dt FROM lab_results{origin_filter} ORDER BY dt DESC;"
        with self._get_connection() as conn:
            try:
                rows = conn.execute(sql, origins).fetchall()
                return [row["dt"] for row in rows if row["dt"]]
            except (sqlite3.OperationalError, Exception):
                return []

    def get_latest_labs_by_key(
        self,
        record_origins: Collection[str] | None = None,
    ) -> Dict[str, Dict[str, Any]]:
        origins = tuple(normalize_lab_record_origin(origin) for origin in record_origins) if record_origins is not None else ()
        if record_origins is not None and not origins:
            return {}
        origin_filter = ""
        if origins:
            placeholders = ", ".join("?" for _ in origins)
            origin_filter = f"WHERE record_origin IN ({placeholders})"
        sql = f"""
        SELECT * FROM (
            SELECT *,
                   ROW_NUMBER() OVER (
                       PARTITION BY metric_key
                       ORDER BY collected_at DESC, id DESC
                   ) AS _rn
            FROM lab_results
            {origin_filter}
        )
        WHERE _rn = 1;
        """
        with self._get_connection() as conn:
            rows = conn.execute(sql, origins).fetchall()
            result: Dict[str, Dict[str, Any]] = {}
            for row in rows:
                d = dict(row)
                d.pop("_rn", None)
                result[row["metric_key"]] = d
            return result

    def count_lab_results_excluded_from_clinical_use(self) -> int:
        from longevidade.lab_provenance import CLINICALLY_ELIGIBLE_LAB_ORIGINS

        placeholders = ", ".join("?" for _ in CLINICALLY_ELIGIBLE_LAB_ORIGINS)
        sql = f"SELECT COUNT(*) FROM lab_results WHERE record_origin NOT IN ({placeholders});"
        with self._get_connection() as conn:
            return int(conn.execute(sql, tuple(CLINICALLY_ELIGIBLE_LAB_ORIGINS)).fetchone()[0])

    # --- PHENOAGE ---
    def add_phenoage_record(self, data: Dict[str, Any], connection=None) -> int:
        record_origin = normalize_lab_record_origin(data.get("record_origin"))
        sql = """
        INSERT INTO phenoage_records (
            calculated_at, chronological_age, pheno_age, age_delta,
            glucose_mgdl, creatinine_mgdl, albumin_gdl, hscrp_mgl,
            lymphocyte_pct, mcv_fl, rdw_pct, alk_phos_ul, wbc_1000ul, notes, record_origin
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """
        values = (
            data["calculated_at"],
            data["chronological_age"],
            data["pheno_age"],
            data["age_delta"],
            data.get("glucose_mgdl"),
            data.get("creatinine_mgdl"),
            data.get("albumin_gdl"),
            data.get("hscrp_mgl"),
            data.get("lymphocyte_pct"),
            data.get("mcv_fl"),
            data.get("rdw_pct"),
            data.get("alk_phos_ul"),
            data.get("wbc_1000ul"),
            data.get("notes"),
            record_origin,
        )
        if connection is not None:
            return connection.execute(sql, values).lastrowid
        with self._get_connection() as conn:
            cursor = conn.execute(sql, values)
            conn.commit()
            return cursor.lastrowid

    def get_phenoage_history(
        self,
        limit: int = 30,
        record_origins: Collection[str] | None = None,
    ) -> List[Dict[str, Any]]:
        origins = tuple(normalize_lab_record_origin(origin) for origin in record_origins) if record_origins is not None else ()
        if record_origins is not None and not origins:
            return []
        origin_filter = ""
        if origins:
            placeholders = ", ".join("?" for _ in origins)
            origin_filter = f" WHERE record_origin IN ({placeholders})"
        sql = f"SELECT * FROM phenoage_records{origin_filter} ORDER BY calculated_at DESC, id DESC LIMIT ?;"
        with self._get_connection() as conn:
            rows = conn.execute(sql, (*origins, limit)).fetchall()
            return [dict(row) for row in rows]

    def count_phenoage_records_excluded_from_clinical_use(self) -> int:
        from longevidade.lab_provenance import CLINICALLY_ELIGIBLE_LAB_ORIGINS

        placeholders = ", ".join("?" for _ in CLINICALLY_ELIGIBLE_LAB_ORIGINS)
        sql = f"SELECT COUNT(*) FROM phenoage_records WHERE record_origin NOT IN ({placeholders});"
        with self._get_connection() as conn:
            return int(conn.execute(sql, tuple(CLINICALLY_ELIGIBLE_LAB_ORIGINS)).fetchone()[0])

    # --- N-OF-1 EXPERIMENTS ---
    def add_n_of_1_experiment(self, data: Dict[str, Any]) -> int:
        sql = """
        INSERT INTO n_of_1_experiments (
            title, hypothesis, metric_key, control_start, control_end,
            treatment_start, treatment_end, control_mean, treatment_mean,
            cohens_d, p_value, statistically_significant, status, notes
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """
        values = (
            data["title"],
            data.get("hypothesis"),
            data["metric_key"],
            data["control_start"],
            data["control_end"],
            data["treatment_start"],
            data["treatment_end"],
            data.get("control_mean"),
            data.get("treatment_mean"),
            data.get("cohens_d"),
            data.get("p_value"),
            data.get("statistically_significant"),
            data.get("status", "em_andamento"),
            data.get("notes"),
        )
        with self._get_connection() as conn:
            cursor = conn.execute(sql, values)
            conn.commit()
            return cursor.lastrowid

    def get_n_of_1_experiments(self) -> List[Dict[str, Any]]:
        sql = "SELECT * FROM n_of_1_experiments ORDER BY id DESC;"
        with self._get_connection() as conn:
            rows = conn.execute(sql).fetchall()
            return [dict(row) for row in rows]

    # --- CGM ---
    def batch_insert_cgm_readings(self, readings: List[Dict[str, Any]]) -> int:
        """Insere leituras CGM brutas com dedup por timestamp.

        O índice único idx_cgm_readings_ts ignora duplicatas silenciosamente.
        Retorna o número real de linhas inseridas.
        """
        sql = """
        INSERT OR IGNORE INTO cgm_readings (timestamp, glucose_mgdl, device_id)
        VALUES (?, ?, ?);
        """
        with self._get_connection() as conn:
            before = conn.execute("SELECT COUNT(*) FROM cgm_readings").fetchone()[0]
            for r in readings:
                conn.execute(sql, (
                    r["timestamp"],
                    r["glucose_mgdl"],
                    r.get("device_id"),
                ))
            conn.commit()
            after = conn.execute("SELECT COUNT(*) FROM cgm_readings").fetchone()[0]
        return after - before

    def get_cgm_readings_by_date_range(
        self, start_date: str, end_date: str
    ) -> List[Dict[str, Any]]:
        """Retorna leituras brutas entre start_date e end_date (inclusive)."""
        sql = """
        SELECT id, timestamp, glucose_mgdl, device_id, created_at
        FROM cgm_readings
        WHERE date(timestamp) >= date(?) AND date(timestamp) <= date(?)
        ORDER BY timestamp ASC;
        """
        with self._get_connection() as conn:
            rows = conn.execute(sql, (start_date, end_date)).fetchall()
            return [dict(row) for row in rows]

    def recalculate_cgm_summary_from_readings(self, date_ref: str) -> Dict[str, Any]:
        """Recalcula o sumário diário a partir das leituras brutas salvas.

        Se não houver leituras para a data, o sumário é removido/zerado.
        Retorna o dicionário do sumário salvo.
        """
        from longevidade.algorithms.cgm_metrics import calculate_cgm_summary

        readings = self.get_cgm_readings_by_date_range(date_ref, date_ref)
        glucose_values = [r["glucose_mgdl"] for r in readings]

        stats = calculate_cgm_summary(glucose_values)
        stats["date_ref"] = date_ref
        self.add_cgm_summary(stats)
        return stats

    def add_cgm_summary(self, data: Dict[str, Any]) -> None:
        sql = """
        INSERT INTO cgm_daily_summary (
            date_ref, mean_glucose, glucose_sd, cv_pct, time_in_range_pct,
            time_above_range_pct, time_below_range_pct, total_readings
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(date_ref) DO UPDATE SET
        mean_glucose = excluded.mean_glucose,
        glucose_sd = excluded.glucose_sd,
        cv_pct = excluded.cv_pct,
        time_in_range_pct = excluded.time_in_range_pct,
        time_above_range_pct = excluded.time_above_range_pct,
        time_below_range_pct = excluded.time_below_range_pct,
        total_readings = excluded.total_readings;
        """
        values = (
            data["date_ref"], data["mean_glucose"], data.get("glucose_sd"), data.get("cv_pct"),
            data.get("time_in_range_pct"), data.get("time_above_range_pct"),
            data.get("time_below_range_pct"), data["total_readings"]
        )
        with self._get_connection() as conn:
            conn.execute(sql, values)
            conn.commit()

    def get_cgm_summaries(self, limit: int = 30) -> List[Dict[str, Any]]:
        sql = "SELECT * FROM cgm_daily_summary ORDER BY date_ref DESC LIMIT ?;"
        with self._get_connection() as conn:
            rows = conn.execute(sql, (limit,)).fetchall()
            return [dict(row) for row in rows]

    # --- AI SETTINGS & HISTORY ---
    def _get_legacy_ai_secret(self, provider: str) -> Optional[str]:
        secret_field = PROVIDER_SECRET_FIELDS.get(provider)
        if not secret_field:
            raise ValueError(f"Provedor de IA não suportado: {provider}")

        sql = f"SELECT {secret_field} FROM ai_settings WHERE id = 1;"
        with self._get_connection() as conn:
            row = conn.execute(sql).fetchone()
            if not row:
                return None
            value = row[secret_field]
            if isinstance(value, str) and value.strip():
                return value
            return None

    def get_ai_secret(self, provider: str) -> Optional[str]:
        """Busca a chave real no cofre; usa coluna legada apenas como fallback de leitura.

        O fallback preserva compatibilidade sem migrar nem apagar segredos existentes.
        Novas gravações passam por `upsert_ai_settings` e vão para o cofre.
        """
        if provider not in PROVIDER_SECRET_FIELDS:
            raise ValueError(f"Provedor de IA não suportado: {provider}")
        try:
            secret = self.secrets_store.get(provider)
        except RuntimeError:
            secret = None
        if secret:
            return secret
        return self._get_legacy_ai_secret(provider)

    def has_ai_secret(self, provider: str) -> bool:
        return self.get_ai_secret(provider) is not None

    def get_ai_settings(self) -> Dict[str, Any]:
        sql = "SELECT * FROM ai_settings WHERE id = 1;"
        with self._get_connection() as conn:
            row = conn.execute(sql).fetchone()
            raw = dict(row) if row else {}

        settings = {
            "id": raw.get("id", 1),
            "active_provider": raw.get("active_provider", "openrouter"),
            "selected_model": raw.get("selected_model", "deepseek/deepseek-v4-flash-0731"),
            "privacy_mode": raw.get("privacy_mode") or "minimal",
            "system_prompt_custom": raw.get("system_prompt_custom"),
        }
        for provider in AI_SECRET_PROVIDERS:
            settings[PROVIDER_HAS_FIELDS[provider]] = self.has_ai_secret(provider)
        return settings

    def upsert_ai_settings(self, data: Dict[str, Any]) -> None:
        update_data: Dict[str, Any] = {}
        for field in ["active_provider", "selected_model", "privacy_mode", "system_prompt_custom"]:
            if field in data:
                update_data[field] = data[field]

        # Novas chaves são gravadas no cofre e as colunas legadas ficam NULL.
        # Campos vazios/mascarados preservam o estado atual para não migrar/apagar segredos reais automaticamente.
        for provider, secret_field in PROVIDER_SECRET_FIELDS.items():
            if secret_field not in data:
                continue
            value = data[secret_field]
            if is_plain_secret_value(value):
                self.secrets_store.set(provider, str(value).strip())
                update_data[secret_field] = None
            elif is_masked_or_blank_secret(value):
                continue

        for provider in AI_SECRET_PROVIDERS:
            update_data[PROVIDER_HAS_FIELDS[provider]] = 1 if self.has_ai_secret(provider) else 0

        if not update_data:
            return
        update_set = ", ".join(f"{col} = ?" for col in update_data)
        sql = f"UPDATE ai_settings SET {update_set}, updated_at = CURRENT_TIMESTAMP WHERE id = 1;"
        values = list(update_data.values())
        with self._get_connection() as conn:
            conn.execute(sql, values)
            conn.commit()

    def save_ai_insight(self, data: Dict[str, Any]) -> int:
        sql = """
        INSERT INTO ai_insights_history (
            provider_used, model_used, category, headline, insight_text, actionable_steps, user_prompt, tokens_used
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
        """
        values = (
            data.get("provider_used", "openrouter"),
            data.get("model_used", "deepseek/deepseek-v4-flash-0731"),
            data.get("category", "geral"),
            data.get("headline", "Insight de Longevidade"),
            data.get("insight_text", ""),
            data.get("actionable_steps", ""),
            data.get("user_prompt"),
            data.get("tokens_used", 0)
        )
        with self._get_connection() as conn:
            cursor = conn.execute(sql, values)
            conn.commit()
            return cursor.lastrowid

    def get_ai_insights_history(self, limit: int = 50) -> List[Dict[str, Any]]:
        sql = "SELECT * FROM ai_insights_history ORDER BY id DESC LIMIT ?;"
        with self._get_connection() as conn:
            rows = conn.execute(sql, (limit,)).fetchall()
            return [dict(row) for row in rows]

    def save_ai_report(self, data: Dict[str, Any]) -> int:
        sql = """
        INSERT INTO ai_reports (
            provider, model, privacy_mode, time_window, summary, report_json, guardrail_applied, safety_reason
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
        """
        report_json = data.get("report_json")
        if isinstance(report_json, dict):
            report_json_str = json.dumps(report_json)
        else:
            report_json_str = str(report_json or "{}")

        values = (
            data.get("provider", "openrouter"),
            data.get("model", "deepseek/deepseek-v4-flash-0731"),
            data.get("privacy_mode", "minimal"),
            data.get("time_window", "30d"),
            data.get("summary", ""),
            report_json_str,
            1 if data.get("guardrail_applied") else 0,
            data.get("safety_reason"),
        )
        with self._get_connection() as conn:
            cursor = conn.execute(sql, values)
            conn.commit()
            return cursor.lastrowid

    def get_latest_ai_report(self) -> Optional[Dict[str, Any]]:
        sql = "SELECT * FROM ai_reports ORDER BY id DESC LIMIT 1;"
        with self._get_connection() as conn:
            row = conn.execute(sql).fetchone()
            if not row:
                return None
            res = dict(row)
            try:
                res["result"] = json.loads(res.get("report_json") or "{}")
            except Exception:
                res["result"] = None
            return res

    def get_ai_reports(self, limit: int = 20) -> List[Dict[str, Any]]:
        sql = "SELECT id, created_at, provider, model, privacy_mode, time_window, summary, guardrail_applied, safety_reason FROM ai_reports ORDER BY id DESC LIMIT ?;"
        with self._get_connection() as conn:
            rows = conn.execute(sql, (limit,)).fetchall()
            return [dict(row) for row in rows]

    def get_ai_report_by_id(self, report_id: int) -> Optional[Dict[str, Any]]:
        sql = "SELECT * FROM ai_reports WHERE id = ?;"
        with self._get_connection() as conn:
            row = conn.execute(sql, (report_id,)).fetchone()
            if not row:
                return None
            res = dict(row)
            try:
                res["result"] = json.loads(res.get("report_json") or "{}")
            except Exception:
                res["result"] = None
            return res

    # --- PIPELINE RUN ---
    def log_pipeline_run(
        self, source: str, records_inserted: int, status: str, logs: str = "", *, busy_timeout_ms: int | None = None,
    ) -> None:
        sql = "INSERT INTO pipeline_run (source, records_inserted, status, logs) VALUES (?, ?, ?, ?);"
        with self._get_connection() as conn:
            if busy_timeout_ms is not None:
                conn.execute(f"PRAGMA busy_timeout = {int(busy_timeout_ms)}")
            conn.execute(sql, (source, records_inserted, status, logs))
            conn.commit()

    def get_pipeline_runs(self, limit: int = 20) -> List[Dict[str, Any]]:
        legacy_sql = """SELECT id, source, run_at, records_inserted, status, logs FROM pipeline_run
                        WHERE source NOT LIKE 'SyncState:%' ORDER BY run_at DESC, id DESC LIMIT ?;"""
        state_sql = """SELECT id, source, run_at, records_inserted, status, logs FROM pipeline_run
                       WHERE source LIKE 'SyncState:%' ORDER BY id DESC LIMIT ?;"""
        with self._get_connection() as conn:
            legacy_rows = conn.execute(legacy_sql, (limit,)).fetchall()
            state_rows = list(reversed(conn.execute(state_sql, (max(limit * 8, 60),)).fetchall()))

        results: List[Dict[str, Any]] = []
        for row in legacy_rows:
            entry = dict(row)
            raw_logs = entry.pop("logs", "") or ""
            entry["log_summary"] = self._sanitize_log_summary(raw_logs)
            results.append(entry)

        anomalies = self._extract_sync_state_anomalies([dict(r) for r in state_rows])
        if anomalies:
            results.extend(anomalies)
            results.sort(key=lambda item: (str(item.get("run_at") or ""), int(item.get("id") or 0)), reverse=True)
            results = results[:limit]
        return results

    def _extract_sync_state_anomalies(self, state_rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Expõe execuções interrompidas e contenções de lock no histórico sem poluir com estados normais."""
        if not state_rows:
            return []

        from longevidade.sync_lock import SyncLockTimeoutError, file_sync_lock

        stage_labels = {
            "SyncState:zepp": "Zepp",
            "SyncState:google_health": "Google Health",
            "SyncState:hevy": "Hevy",
        }
        origin_labels = {
            "http": "interface web",
            "http-zepp": "interface web (Zepp)",
            "http-google": "interface web (Google Health)",
            "http-hevy": "interface web (Hevy)",
            "scheduled": "agendador",
            "webhook": "webhook",
        }
        origin_sources = {
            "http": "SyncAll",
            "http-zepp": "Zepp",
            "http-google": "GoogleHealthAPI",
            "http-hevy": "Hevy",
            "scheduled": "ScheduledSync",
            "webhook": "GoogleHealthAPI",
        }

        anomalies: List[Dict[str, Any]] = []
        active_run: Optional[Dict[str, Any]] = None
        active_stage: Optional[str] = None

        def _make_interrupted(run_row: Dict[str, Any], stage_name: Optional[str]) -> Dict[str, Any]:
            raw_origin = str(run_row.get("logs") or "").strip()
            origin_label = origin_labels.get(raw_origin, raw_origin or "sistema")
            stage_part = f" na etapa {stage_name}" if stage_name else ""
            return {
                "id": run_row["id"],
                "source": origin_sources.get(raw_origin, "SyncAll"),
                "run_at": run_row["run_at"],
                "records_inserted": 0,
                "status": "interrupted",
                "log_summary": self._sanitize_log_summary(
                    f"Sincronização interrompida{stage_part} antes da conclusão (origem: {origin_label})."
                ),
            }

        for row in state_rows:
            src = str(row.get("source") or "")
            st = str(row.get("status") or "")
            if src == "SyncState:lock" and st == "lock_busy":
                raw_origin = str(row.get("logs") or "").strip()
                origin_label = origin_labels.get(raw_origin, raw_origin or "sistema")
                anomalies.append(
                    {
                        "id": row["id"],
                        "source": "SyncLock",
                        "run_at": row["run_at"],
                        "records_inserted": 0,
                        "status": "lock_busy",
                        "log_summary": self._sanitize_log_summary(
                            f"Sincronização bloqueada: outra operação ocupava o lock (origem: {origin_label})."
                        ),
                    }
                )
            elif src == "SyncState:run":
                if st == "running":
                    if active_run is not None:
                        anomalies.append(_make_interrupted(active_run, active_stage))
                    active_run = row
                    active_stage = None
                else:
                    active_run = None
                    active_stage = None
            elif src in stage_labels and active_run is not None:
                if st == "running":
                    active_stage = stage_labels[src]

        if active_run is not None:
            lock_held = False
            try:
                with file_sync_lock(lock_path=Path(self.db_path).parent / "sync.lock", timeout_seconds=0):
                    lock_held = False
            except SyncLockTimeoutError:
                lock_held = True
            if not lock_held:
                anomalies.append(_make_interrupted(active_run, active_stage))

        return anomalies

    def get_latest_pipeline_event(
        self, sources: tuple[str, ...], statuses: tuple[str, ...] = (), *, older_than_source: str | None = None,
    ) -> Dict[str, Any] | None:
        source_slots = ", ".join("?" for _ in sources)
        sql = f"SELECT id, source, run_at, status, records_inserted, logs FROM pipeline_run WHERE source IN ({source_slots})"
        params: tuple[Any, ...] = (*sources, *statuses)
        if statuses:
            status_slots = ", ".join("?" for _ in statuses)
            sql += f" AND status IN ({status_slots})"
        if older_than_source:
            sql += " AND id < COALESCE((SELECT MIN(id) FROM pipeline_run WHERE source = ?), 9223372036854775807)"
            params += (older_than_source,)
        with self._get_connection() as conn:
            row = conn.execute(sql + " ORDER BY id DESC LIMIT 1", params).fetchone()
            return dict(row) if row else None

    def get_latest_sync_data(self) -> Dict[str, str | None]:
        with self._get_connection() as conn:
            # Use the stored observations and their source, never the run timestamp.
            return {
                "zepp": conn.execute("""
                    SELECT MAX(date_ref) FROM (
                        SELECT date_ref FROM daily_metric_quality WHERE source = 'Zepp'
                        UNION ALL SELECT workout_date FROM workouts WHERE source = 'Zepp'
                        UNION ALL SELECT date_ref FROM daily_metrics
                                  WHERE source = 'Zepp'
                    )
                    """).fetchone()[0],
                "google_health": conn.execute("""
                    SELECT MAX(date_ref) FROM (
                        SELECT date_ref FROM daily_metric_quality WHERE source LIKE 'Google%'
                        UNION ALL SELECT date_ref FROM daily_metrics WHERE source LIKE 'Google%'
                        UNION ALL SELECT SUBSTR(MAX(start_time), 1, 10) FROM health_data_points WHERE provider = 'google_health'
                    )
                    """).fetchone()[0],
                "hevy": conn.execute("SELECT MAX(workout_date) FROM workouts WHERE source = 'Hevy'").fetchone()[0],
            }

    @staticmethod
    def _sanitize_log_summary(raw_logs: str) -> str:
        """Gera um resumo sanitizado e curto dos logs do pipeline,
        sem vazar conteúdo sensível ou mensagens longas."""
        if not raw_logs:
            return ""

        first_line = raw_logs.strip().split("\n")[0][:120]

        # Sanitiza: remove caminhos de arquivo, IPs, tokens
        import re
        sanitized = re.sub(
            r"(/[a-zA-Z]:)?[/\\]{1,2}[^\\/:*?\"<>|]+[/\\][^\\/:*?\"<>|]+",
            "[caminho]",
            first_line,
        )
        sanitized = re.sub(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", "[ip]", sanitized)
        sanitized = re.sub(r"[A-Za-z0-9+/=]{40,}", "[token]", sanitized)
        return sanitized[:120]

    # --- SUPLEMENTOS & COMPLIANCE (FASE 3) ---
    def get_supplements(self, only_active: bool = True) -> List[Dict[str, Any]]:
        sql = "SELECT * FROM supplement_stack WHERE is_active = 1 ORDER BY timing ASC, name ASC;" if only_active else "SELECT * FROM supplement_stack ORDER BY is_active DESC, id ASC;"
        with self._get_connection() as conn:
            rows = conn.execute(sql).fetchall()
            return [dict(r) for r in rows]

    def add_supplement(self, data: Dict[str, Any]) -> int:
        category = data.get("category", "Suplemento")
        sql = """
        INSERT INTO supplement_stack (name, dosage, category, frequency, timing, start_date, notes, is_active)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?);
        """
        values = (
            data["name"], data["dosage"], category, data.get("frequency", "Diário"),
            data.get("timing", "Manhã"), data.get("start_date", "2026-06-01"),
            data.get("notes"), data.get("is_active", 1)
        )
        with self._get_connection() as conn:
            cursor = conn.execute(sql, values)
            supp_id = cursor.lastrowid
            
            # Log de Auditoria
            conn.execute(
                "INSERT INTO supplement_audit_logs (supplement_id, compound_name, category, action_type, new_value) VALUES (?, ?, ?, ?, ?);",
                (supp_id, data["name"], category, "ADICIONADO", f"Dose: {data['dosage']} ({data.get('timing', 'Manhã')})")
            )
            conn.commit()
            return supp_id

    def update_supplement(self, supplement_id: int, data: Dict[str, Any]) -> None:
        with self._get_connection() as conn:
            row = conn.execute("SELECT * FROM supplement_stack WHERE id = ?;", (supplement_id,)).fetchone()
            if not row:
                return
            old_item = dict(row)

            new_name = data.get("name", old_item["name"])
            new_dosage = data.get("dosage", old_item["dosage"])
            new_category = data.get("category", old_item.get("category", "Suplemento")) or "Suplemento"
            new_frequency = data.get("frequency", old_item["frequency"])
            new_timing = data.get("timing", old_item["timing"])
            new_notes = data.get("notes", old_item.get("notes"))
            new_is_active = data.get("is_active", old_item["is_active"])

            sql_update = """
            UPDATE supplement_stack SET
            name = ?, dosage = ?, category = ?, frequency = ?, timing = ?, notes = ?, is_active = ?
            WHERE id = ?;
            """
            conn.execute(sql_update, (new_name, new_dosage, new_category, new_frequency, new_timing, new_notes, new_is_active, supplement_id))

            # Audit Log independente para cada dimensão alterada
            if old_item["dosage"] != new_dosage:
                conn.execute(
                    "INSERT INTO supplement_audit_logs (supplement_id, compound_name, category, action_type, old_value, new_value) VALUES (?, ?, ?, ?, ?, ?);",
                    (supplement_id, new_name, new_category, "DOSE_ALTERADA", old_item["dosage"], new_dosage)
                )
            if old_item["timing"] != new_timing:
                conn.execute(
                    "INSERT INTO supplement_audit_logs (supplement_id, compound_name, category, action_type, old_value, new_value) VALUES (?, ?, ?, ?, ?, ?);",
                    (supplement_id, new_name, new_category, "HORARIO_ALTERADO", old_item["timing"], new_timing)
                )
            old_frequency = old_item.get("frequency") or ""
            if old_frequency != (new_frequency or ""):
                conn.execute(
                    "INSERT INTO supplement_audit_logs (supplement_id, compound_name, category, action_type, old_value, new_value) VALUES (?, ?, ?, ?, ?, ?);",
                    (supplement_id, new_name, new_category, "FREQUENCIA_ALTERADA", old_frequency, new_frequency)
                )
            old_category = old_item.get("category") or "Suplemento"
            if old_category != new_category:
                conn.execute(
                    "INSERT INTO supplement_audit_logs (supplement_id, compound_name, category, action_type, old_value, new_value) VALUES (?, ?, ?, ?, ?, ?);",
                    (supplement_id, new_name, new_category, "CATEGORIA_ALTERADA", old_category, new_category)
                )
            conn.commit()

    def get_custom_supplement_catalog(self) -> List[Dict[str, Any]]:
        """Retorna itens personalizados salvos no catálogo local."""
        sql = """
        SELECT
            id, name, normalized_name, category, subcategory,
            default_dosage, common_dosages_json, default_frequency,
            default_timing, default_notes, is_custom, created_at, updated_at
        FROM supplement_catalog_items
        ORDER BY category ASC, name ASC;
        """
        try:
            with self._get_connection() as conn:
                rows = conn.execute(sql).fetchall()
        except sqlite3.OperationalError as exc:
            if "no such table" in str(exc).lower():
                return []
            raise

        items: List[Dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            raw_json = item.pop("common_dosages_json", None)
            try:
                parsed = json.loads(raw_json) if raw_json else []
                common_dosages = [str(d).strip() for d in parsed if str(d).strip()] if isinstance(parsed, list) else []
            except (TypeError, ValueError):
                common_dosages = []
            item["common_dosages"] = common_dosages
            item["is_custom"] = bool(item.get("is_custom", 1))
            items.append(item)
        return items

    def upsert_custom_supplement_catalog_item(self, data: Dict[str, Any]) -> int:
        """Insere ou atualiza um item personalizado no catálogo local, mesclando dosagens."""
        raw_name = re.sub(r"\s+", " ", str(data.get("name") or "").strip())
        if not raw_name:
            raise ValueError("Nome do item não pode ser vazio.")

        normalized_name = _normalize_compound_name(raw_name)
        category = str(data.get("category") or "Suplemento").strip() or "Suplemento"
        subcategory = str(data.get("subcategory") or "Personalizado").strip() or "Personalizado"
        default_dosage = str(data.get("default_dosage") or "").strip() or None
        default_frequency = str(data.get("default_frequency") or "Diário").strip() or "Diário"
        default_timing = str(data.get("default_timing") or "Manhã").strip() or "Manhã"
        raw_notes = data.get("default_notes")
        default_notes = str(raw_notes).strip() if raw_notes is not None and str(raw_notes).strip() else None

        incoming_dosages: List[str] = []
        if default_dosage:
            incoming_dosages.append(default_dosage)
        extra_dosages = data.get("common_dosages")
        if isinstance(extra_dosages, list):
            for entry in extra_dosages:
                cleaned = str(entry).strip()
                if cleaned:
                    incoming_dosages.append(cleaned)

        def _merge_dosages(existing_list: List[str], new_list: List[str]) -> List[str]:
            merged: List[str] = []
            seen: set[str] = set()
            for val in [*existing_list, *new_list]:
                key = val.strip().casefold()
                if key and key not in seen:
                    seen.add(key)
                    merged.append(val.strip())
            return merged

        with self._get_connection() as conn:
            existing = conn.execute(
                "SELECT id, common_dosages_json FROM supplement_catalog_items WHERE normalized_name = ?;",
                (normalized_name,),
            ).fetchone()

            if existing:
                try:
                    prev_parsed = json.loads(existing["common_dosages_json"]) if existing["common_dosages_json"] else []
                    prev_dosages = [str(d).strip() for d in prev_parsed if str(d).strip()] if isinstance(prev_parsed, list) else []
                except (TypeError, ValueError):
                    prev_dosages = []

                merged_dosages = _merge_dosages(prev_dosages, incoming_dosages)
                conn.execute(
                    """
                    UPDATE supplement_catalog_items
                    SET
                        name = ?,
                        category = ?,
                        subcategory = COALESCE(?, subcategory),
                        default_dosage = COALESCE(?, default_dosage),
                        common_dosages_json = ?,
                        default_frequency = ?,
                        default_timing = ?,
                        default_notes = COALESCE(?, default_notes),
                        is_custom = 1,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?;
                    """,
                    (
                        raw_name,
                        category,
                        subcategory,
                        default_dosage,
                        json.dumps(merged_dosages, ensure_ascii=False),
                        default_frequency,
                        default_timing,
                        default_notes,
                        existing["id"],
                    ),
                )
                conn.commit()
                return int(existing["id"])

            merged_dosages = _merge_dosages([], incoming_dosages)
            cursor = conn.execute(
                """
                INSERT INTO supplement_catalog_items (
                    name, normalized_name, category, subcategory,
                    default_dosage, common_dosages_json, default_frequency,
                    default_timing, default_notes, is_custom
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1);
                """,
                (
                    raw_name,
                    normalized_name,
                    category,
                    subcategory,
                    default_dosage,
                    json.dumps(merged_dosages, ensure_ascii=False),
                    default_frequency,
                    default_timing,
                    default_notes,
                ),
            )
            conn.commit()
            return int(cursor.lastrowid)

    def delete_custom_supplement_catalog_item(self, item_id: int) -> bool:
        """Remove um item personalizado da tabela de catálogo."""
        with self._get_connection() as conn:
            cursor = conn.execute("DELETE FROM supplement_catalog_items WHERE id = ?;", (item_id,))
            conn.commit()
            return cursor.rowcount > 0

    def delete_supplement(self, supplement_id: int) -> None:
        with self._get_connection() as conn:
            row = conn.execute("SELECT name, category, dosage FROM supplement_stack WHERE id = ?;", (supplement_id,)).fetchone()
            if row:
                c_name, c_cat, c_dose = row["name"], row["category"] or "Suplemento", row["dosage"]
                conn.execute("DELETE FROM supplement_stack WHERE id = ?;", (supplement_id,))
                conn.execute(
                    "INSERT INTO supplement_audit_logs (supplement_id, compound_name, category, action_type, old_value) VALUES (?, ?, ?, ?, ?);",
                    (supplement_id, c_name, c_cat, "REMOVIDO", f"Dose: {c_dose}")
                )
                conn.commit()

    def get_supplement_audit_logs(self, limit: int = 50) -> List[Dict[str, Any]]:
        sql = "SELECT * FROM supplement_audit_logs ORDER BY id DESC LIMIT ?;"
        with self._get_connection() as conn:
            rows = conn.execute(sql, (limit,)).fetchall()
            history = [dict(r) for r in rows]
        for entry in history:
            if entry["action_type"] in {"PAUSADO", "RETOMADO"}:
                entry["routine_change"] = json.loads(entry["new_value"])
        return history

    @staticmethod
    def _supplement_pauses(
        conn: sqlite3.Connection, date_ref: str, supplement_id: int | None = None,
    ) -> dict[int, dict]:
        rows = conn.execute(
            """
            SELECT supplement_id, action_type, new_value
            FROM supplement_audit_logs
            WHERE id IN (
                SELECT MAX(id)
                FROM supplement_audit_logs
                WHERE action_type IN ('PAUSADO', 'RETOMADO')
                  AND (? IS NULL OR supplement_id = ?)
                  AND json_extract(new_value, '$.effective_on') <= ?
                GROUP BY supplement_id
            );
            """,
            (supplement_id, supplement_id, date_ref),
        )
        pauses = {}
        for row in rows:
            if row["action_type"] == "PAUSADO":
                pause = json.loads(row["new_value"])
                if pause["resume_on"] is None or date_ref < pause["resume_on"]:
                    pauses[row["supplement_id"]] = pause
        return pauses

    def get_routine_supplements(self, date_ref: str) -> list[dict]:
        with self._get_connection() as conn:
            conn.execute("BEGIN")
            rows = conn.execute("SELECT * FROM supplement_stack WHERE is_active = 1 ORDER BY timing, name;")
            items = [dict(row) for row in rows]
            pauses = self._supplement_pauses(conn, date_ref)
        return [{**item, "routine_pause": pauses.get(item["id"])} for item in items]

    def set_routine_pause(
        self, supplement_id: int, today: date, *, pause: bool, resume_on: date | None = None,
    ) -> None:
        if resume_on is not None and resume_on <= today:
            raise ValueError("A data de retomada deve ser posterior a hoje.")
        with self._get_connection() as conn:
            # Serializa a transição com outras pausas e com o registro de tomada.
            conn.execute("BEGIN IMMEDIATE")
            item = conn.execute(
                "SELECT name, category FROM supplement_stack WHERE id = ? AND is_active = 1;",
                (supplement_id,),
            ).fetchone()
            if item is None:
                raise LookupError("Item da rotina não encontrado.")
            effective_on = today.isoformat()
            paused = supplement_id in self._supplement_pauses(conn, effective_on, supplement_id)
            if paused == pause:
                raise RoutinePauseConflict("O item já está pausado." if pause else "O item já está ativo.")
            change = {"effective_on": effective_on, "resume_on": resume_on.isoformat() if resume_on else None}
            conn.execute(
                """
                INSERT INTO supplement_audit_logs (supplement_id, compound_name, category, action_type, new_value)
                VALUES (?, ?, ?, ?, ?);
                """,
                (supplement_id, item["name"], item["category"], "PAUSADO" if pause else "RETOMADO",
                 json.dumps(change)),
            )
            conn.commit()

    def toggle_supplement_log(self, supplement_id: int, taken_at_date: str, status: str = "tomado") -> None:
        sql_check = "SELECT id FROM supplement_logs WHERE supplement_id = ? AND taken_at_date = ?;"
        with self._get_connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            if supplement_id in self._supplement_pauses(conn, taken_at_date, supplement_id):
                raise RoutinePauseConflict("O item está pausado na data selecionada.")
            row = conn.execute(sql_check, (supplement_id, taken_at_date)).fetchone()
            if row:
                conn.execute("DELETE FROM supplement_logs WHERE id = ?;", (row["id"],))
            else:
                conn.execute("INSERT INTO supplement_logs (supplement_id, taken_at_date, status) VALUES (?, ?, ?);", (supplement_id, taken_at_date, status))
            conn.commit()

    def get_supplement_logs_for_date(self, taken_at_date: str) -> List[int]:
        sql = "SELECT supplement_id FROM supplement_logs WHERE taken_at_date = ? AND status = 'tomado';"
        with self._get_connection() as conn:
            rows = conn.execute(sql, (taken_at_date,)).fetchall()
            return [r["supplement_id"] for r in rows]

    def save_daily_compliance(self, data: Dict[str, Any]) -> None:
        sql = """
        INSERT INTO protocol_compliance (
            date_ref, sleep_schedule_ok, supplements_ok, exercise_ok, fasting_window_ok, compliance_score, notes
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(date_ref) DO UPDATE SET
        sleep_schedule_ok = excluded.sleep_schedule_ok,
        supplements_ok = excluded.supplements_ok,
        exercise_ok = excluded.exercise_ok,
        fasting_window_ok = excluded.fasting_window_ok,
        compliance_score = excluded.compliance_score,
        notes = excluded.notes;
        """
        score = (
            (1 if data.get("sleep_schedule_ok") else 0) +
            (1 if data.get("supplements_ok") else 0) +
            (1 if data.get("exercise_ok") else 0) +
            (1 if data.get("fasting_window_ok") else 0)
        ) * 25.0

        values = (
            data["date_ref"],
            1 if data.get("sleep_schedule_ok") else 0,
            1 if data.get("supplements_ok") else 0,
            1 if data.get("exercise_ok") else 0,
            1 if data.get("fasting_window_ok") else 0,
            score,
            data.get("notes")
        )
        with self._get_connection() as conn:
            conn.execute(sql, values)
            conn.commit()

    def get_daily_compliance_history(self, days: int = 14) -> List[Dict[str, Any]]:
        sql = "SELECT * FROM protocol_compliance ORDER BY date_ref DESC LIMIT ?;"
        with self._get_connection() as conn:
            rows = conn.execute(sql, (days,)).fetchall()
            return [dict(r) for r in rows]

    # --- INTERVENTIONS ---
    def get_interventions(self, only_active: bool = False) -> List[Dict[str, Any]]:
        if only_active:
            sql = "SELECT * FROM interventions WHERE is_active = 1 ORDER BY start_date DESC, name ASC;"
        else:
            sql = "SELECT * FROM interventions ORDER BY is_active DESC, start_date DESC, name ASC;"
        with self._get_connection() as conn:
            rows = conn.execute(sql).fetchall()
            return [dict(r) for r in rows]

    def add_intervention(self, data: Dict[str, Any]) -> int:
        sql = """
        INSERT INTO interventions (name, category, start_date, end_date, dosage, target_metric, is_active, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?);
        """
        values = (
            data["name"],
            data["category"],
            data["start_date"],
            data.get("end_date"),
            data.get("dosage"),
            data.get("target_metric"),
            data.get("is_active", 1),
            data.get("notes"),
        )
        with self._get_connection() as conn:
            cursor = conn.execute(sql, values)
            conn.commit()
            return cursor.lastrowid

    def update_intervention(self, intervention_id: int, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        with self._get_connection() as conn:
            row = conn.execute("SELECT * FROM interventions WHERE id = ?;", (intervention_id,)).fetchone()
            if not row:
                return None
            old_item = dict(row)

            new_name = data.get("name", old_item["name"])
            new_category = data.get("category", old_item["category"])
            new_start_date = data.get("start_date", old_item["start_date"])
            new_end_date = data.get("end_date", old_item.get("end_date"))
            new_dosage = data.get("dosage", old_item.get("dosage"))
            new_target_metric = data.get("target_metric", old_item.get("target_metric"))
            new_is_active = data.get("is_active", old_item["is_active"])
            new_notes = data.get("notes", old_item.get("notes"))

            sql = """
            UPDATE interventions SET
                name = ?, category = ?, start_date = ?, end_date = ?,
                dosage = ?, target_metric = ?, is_active = ?, notes = ?
            WHERE id = ?;
            """
            conn.execute(sql, (
                new_name, new_category, new_start_date, new_end_date,
                new_dosage, new_target_metric, new_is_active, new_notes,
                intervention_id,
            ))
            conn.commit()
            updated = conn.execute("SELECT * FROM interventions WHERE id = ?;", (intervention_id,)).fetchone()
            return dict(updated) if updated else None

    def delete_intervention(self, intervention_id: int) -> bool:
        with self._get_connection() as conn:
            row = conn.execute("SELECT id FROM interventions WHERE id = ?;", (intervention_id,)).fetchone()
            if not row:
                return False
            conn.execute("DELETE FROM interventions WHERE id = ?;", (intervention_id,))
            conn.commit()
            return True

    # --- KDM BIOLOGICAL AGE (FASE 3) ---
    def save_kdm_record(self, data: Dict[str, Any]) -> int:
        sql = """
        INSERT INTO kdm_records (calculated_at, chronological_age, kdm_age, kdm_delta, biomarkers_used, notes)
        VALUES (?, ?, ?, ?, ?, ?);
        """
        biomarkers_used = data.get("biomarkers_used", "")
        if isinstance(biomarkers_used, (list, tuple, set)):
            biomarkers_used = json.dumps(list(biomarkers_used), ensure_ascii=False)
        values = (
            data["calculated_at"], data["chronological_age"],
            data["kdm_age"], data["kdm_delta"],
            biomarkers_used, data.get("notes")
        )
        with self._get_connection() as conn:
            cursor = conn.execute(sql, values)
            conn.commit()
            return cursor.lastrowid

    def get_kdm_history(self, limit: int = 30) -> List[Dict[str, Any]]:
        sql = "SELECT * FROM kdm_records ORDER BY calculated_at DESC, id DESC LIMIT ?;"
        with self._get_connection() as conn:
            rows = conn.execute(sql, (limit,)).fetchall()
            return [dict(row) for row in rows]

    def get_latest_kdm_record(self) -> Optional[Dict[str, Any]]:
        history = self.get_kdm_history(limit=1)
        return history[0] if history else None

    # --- PHYSICAL ASSESSMENTS ---
    def create_physical_assessment(self, data: Dict[str, Any]) -> Dict[str, Any]:
        assessment_id = data.get("id") or str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        sql = """
        INSERT INTO physical_assessments (
            id, assessment_date, title, weight_kg, body_fat_percentage,
            waist_cm, abdomen_cm, hip_cm, notes, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """
        values = (
            assessment_id,
            data["assessment_date"],
            data.get("title"),
            data.get("weight_kg"),
            data.get("body_fat_percentage"),
            data.get("waist_cm"),
            data.get("abdomen_cm"),
            data.get("hip_cm"),
            data.get("notes"),
            data.get("created_at", now),
            data.get("updated_at", now),
        )
        with self._get_connection() as conn:
            conn.execute(sql, values)
            conn.commit()
        return self.get_physical_assessment(assessment_id)  # type: ignore

    def get_physical_assessment(self, assessment_id: str) -> Optional[Dict[str, Any]]:
        sql = "SELECT * FROM physical_assessments WHERE id = ?;"
        with self._get_connection() as conn:
            row = conn.execute(sql, (assessment_id,)).fetchone()
            if not row:
                return None
            record = dict(row)
            record["photos"] = self.list_physical_assessment_photos(assessment_id)
            return record

    def list_physical_assessments(
        self,
        limit: int = 50,
        offset: int = 0,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        conditions = []
        params: list[Any] = []
        if start_date:
            conditions.append("assessment_date >= ?")
            params.append(start_date)
        if end_date:
            conditions.append("assessment_date <= ?")
            params.append(end_date)
        where_clause = " WHERE " + " AND ".join(conditions) if conditions else ""
        sql = f"""
        SELECT * FROM physical_assessments
        {where_clause}
        ORDER BY assessment_date DESC, created_at DESC
        LIMIT ? OFFSET ?;
        """
        params.extend([limit, offset])
        with self._get_connection() as conn:
            rows = conn.execute(sql, params).fetchall()
            if not rows:
                return []
            results = [dict(r) for r in rows]
            assessment_ids = [rec["id"] for rec in results]
            placeholders = ", ".join(["?"] * len(assessment_ids))
            photos_sql = f"""
            SELECT * FROM physical_assessment_photos
            WHERE assessment_id IN ({placeholders})
            ORDER BY display_order ASC, created_at ASC;
            """
            photo_rows = conn.execute(photos_sql, assessment_ids).fetchall()
            photos_by_assessment: Dict[str, List[Dict[str, Any]]] = {aid: [] for aid in assessment_ids}
            for pr in photo_rows:
                p_dict = dict(pr)
                aid = p_dict["assessment_id"]
                if aid in photos_by_assessment:
                    photos_by_assessment[aid].append(p_dict)
            for rec in results:
                rec["photos"] = photos_by_assessment.get(rec["id"], [])
            return results

    # Alias para compatibilidade com o motor de métricas e convenções de nomenclatura
    get_physical_assessments = list_physical_assessments

    def update_physical_assessment(self, assessment_id: str, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        fields = []
        params: list[Any] = []
        updatable = [
            "assessment_date", "title", "weight_kg", "body_fat_percentage",
            "waist_cm", "abdomen_cm", "hip_cm", "notes"
        ]
        for key in updatable:
            if key in data:
                fields.append(f"{key} = ?")
                params.append(data[key])
        if not fields:
            return self.get_physical_assessment(assessment_id)
        now = datetime.now(timezone.utc).isoformat()
        fields.append("updated_at = ?")
        params.append(now)
        params.append(assessment_id)

        sql = f"UPDATE physical_assessments SET {', '.join(fields)} WHERE id = ?;"
        with self._get_connection() as conn:
            cursor = conn.execute(sql, params)
            conn.commit()
            if cursor.rowcount == 0:
                return None
        return self.get_physical_assessment(assessment_id)

    def delete_physical_assessment(self, assessment_id: str) -> bool:
        sql = "DELETE FROM physical_assessments WHERE id = ?;"
        with self._get_connection() as conn:
            cursor = conn.execute(sql, (assessment_id,))
            conn.commit()
            return cursor.rowcount > 0

    def add_physical_assessment_photo(self, photo_data: Dict[str, Any]) -> Dict[str, Any]:
        photo_id = photo_data.get("id") or str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        sql = """
        INSERT INTO physical_assessment_photos (
            id, assessment_id, angle, body_state, description, original_filename,
            stored_filename, relative_path, mime_type, file_size, sha256,
            width, height, display_order, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """
        values = (
            photo_id,
            photo_data["assessment_id"],
            photo_data.get("angle", "other"),
            photo_data.get("body_state", "unspecified"),
            photo_data.get("description"),
            photo_data.get("original_filename"),
            photo_data["stored_filename"],
            photo_data["relative_path"],
            photo_data["mime_type"],
            photo_data["file_size"],
            photo_data["sha256"],
            photo_data.get("width"),
            photo_data.get("height"),
            photo_data.get("display_order", 0),
            photo_data.get("created_at", now),
        )
        with self._get_connection() as conn:
            conn.execute(sql, values)
            conn.commit()
        return self.get_physical_assessment_photo(photo_id)  # type: ignore

    def get_physical_assessment_photo(self, photo_id: str) -> Optional[Dict[str, Any]]:
        sql = "SELECT * FROM physical_assessment_photos WHERE id = ?;"
        with self._get_connection() as conn:
            row = conn.execute(sql, (photo_id,)).fetchone()
            return dict(row) if row else None

    def list_physical_assessment_photos(self, assessment_id: str) -> List[Dict[str, Any]]:
        sql = """
        SELECT * FROM physical_assessment_photos
        WHERE assessment_id = ?
        ORDER BY display_order ASC, created_at ASC;
        """
        with self._get_connection() as conn:
            rows = conn.execute(sql, (assessment_id,)).fetchall()
            return [dict(r) for r in rows]

    def update_physical_assessment_photo(self, photo_id: str, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        fields = []
        params: list[Any] = []
        updatable = ["angle", "body_state", "description", "display_order"]
        for key in updatable:
            if key in data:
                fields.append(f"{key} = ?")
                params.append(data[key])
        if not fields:
            return self.get_physical_assessment_photo(photo_id)
        params.append(photo_id)
        sql = f"UPDATE physical_assessment_photos SET {', '.join(fields)} WHERE id = ?;"
        with self._get_connection() as conn:
            cursor = conn.execute(sql, params)
            conn.commit()
            if cursor.rowcount == 0:
                return None
        return self.get_physical_assessment_photo(photo_id)

    def delete_physical_assessment_photo(self, photo_id: str) -> bool:
        sql = "DELETE FROM physical_assessment_photos WHERE id = ?;"
        with self._get_connection() as conn:
            cursor = conn.execute(sql, (photo_id,))
            conn.commit()
            return cursor.rowcount > 0

    # --- WORKOUTS ---
    def count_workouts(self) -> int:
        sql = "SELECT COUNT(*) FROM workouts;"
        with self._get_connection() as conn:
            row = conn.execute(sql).fetchone()
            return row[0] if row else 0

    def get_latest_workout_date(self, source: Optional[str] = None) -> Optional[str]:
        """Retorna a data (workout_date) mais recente registrada em workouts."""
        if source:
            sql = "SELECT MAX(workout_date) FROM workouts WHERE source = ?;"
            params: tuple[Any, ...] = (source,)
        else:
            sql = "SELECT MAX(workout_date) FROM workouts;"
            params = ()
        with self._get_connection() as conn:
            row = conn.execute(sql, params).fetchone()
            return str(row[0]) if row and row[0] is not None else None

    def get_latest_workout_track_id(self, source: Optional[str] = "Zepp") -> Optional[int]:
        """Retorna o maior trackid numérico de treino registrado."""
        if source:
            sql = "SELECT MAX(CAST(id AS INTEGER)) FROM workouts WHERE source = ? AND CAST(id AS INTEGER) > 0;"
            params: tuple[Any, ...] = (source,)
        else:
            sql = "SELECT MAX(CAST(id AS INTEGER)) FROM workouts WHERE CAST(id AS INTEGER) > 0;"
            params = ()
        with self._get_connection() as conn:
            row = conn.execute(sql, params).fetchone()
            return int(row[0]) if row and row[0] is not None else None

    def upsert_workouts(self, workouts: List[Dict[str, Any]]) -> int:
        with self._get_connection() as conn, conn:
            return self._upsert_workouts(conn, workouts)

    def _upsert_workouts(self, conn: sqlite3.Connection, workouts: List[Dict[str, Any]]) -> int:
        if not workouts:
            return 0

        sql = """
        INSERT INTO workouts (
            id, workout_date, workout_time, category, activity_type,
            duration_min, calories, distance_km, avg_hr, max_hr,
            training_effect, steps, city, device, raw_json, source,
            title, volume_kg, sets_count, reps_count,
            updated_at
        ) VALUES (
            ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?,
            CURRENT_TIMESTAMP
        )
        ON CONFLICT(id) DO UPDATE SET
            workout_date = excluded.workout_date,
            workout_time = excluded.workout_time,
            category = excluded.category,
            activity_type = excluded.activity_type,
            duration_min = excluded.duration_min,
            calories = excluded.calories,
            distance_km = excluded.distance_km,
            avg_hr = excluded.avg_hr,
            max_hr = excluded.max_hr,
            training_effect = excluded.training_effect,
            steps = excluded.steps,
            city = excluded.city,
            device = excluded.device,
            raw_json = excluded.raw_json,
            source = excluded.source,
            title = excluded.title,
            volume_kg = excluded.volume_kg,
            sets_count = excluded.sets_count,
            reps_count = excluded.reps_count,
            updated_at = CURRENT_TIMESTAMP;
        """
        def _to_int(val: Any) -> Optional[int]:
            if val is None:
                return None
            try:
                return int(round(float(val)))
            except (TypeError, ValueError):
                return None

        def _to_float(val: Any, default: float = 0.0) -> float:
            if val is None:
                return default
            try:
                return float(val)
            except (TypeError, ValueError):
                return default

        rows = [
            (
                str(w.get("id")),
                str(w.get("workout_date")),
                str(w.get("workout_time") or "00:00"),
                str(w.get("category") or "Outros"),
                str(w.get("activity_type") or "Outro"),
                _to_float(w.get("duration_min")),
                _to_int(w.get("calories")) or 0,
                _to_float(w.get("distance_km")),
                _to_int(w.get("avg_hr")),
                _to_int(w.get("max_hr")),
                _to_int(w.get("training_effect")),
                _to_int(w.get("steps")),
                w.get("city") or "",
                w.get("device") or "",
                w.get("raw_json"),
                str(w.get("source") or "Zepp"),
                w.get("title") or w.get("category") or "Treino",
                _to_float(w.get("volume_kg")),
                _to_int(w.get("sets_count")) or 0,
                _to_int(w.get("reps_count")) or 0,
            )
            for w in workouts
            if w.get("id") and w.get("workout_date")
        ]

        if not rows:
            return 0

        conn.executemany(sql, rows)
        return len(rows)

    def upsert_hevy_workouts(self, workouts: List[Dict[str, Any]]) -> int:
        """Upserta treinos do Hevy com seus respectivos exercícios e séries de forma transacional."""
        with self._get_connection() as conn, conn:
            self._upsert_workouts(conn, workouts)
            for w in workouts:
                workout_id = str(w.get("id"))
                exercises = w.get("exercises") or []
                if not exercises:
                    continue

                # Remove exercícios e séries existentes deste treino para atualização limpa
                conn.execute("DELETE FROM workout_sets WHERE workout_id = ?;", (workout_id,))
                conn.execute("DELETE FROM workout_exercises WHERE workout_id = ?;", (workout_id,))

                ex_rows = []
                set_rows = []
                for ex_idx, ex in enumerate(exercises):
                    ex_id = str(ex.get("id") or f"{workout_id}_ex_{ex_idx}")
                    ex_title = str(ex.get("title") or "Exercício")
                    ex_tmpl_id = ex.get("exercise_template_id")
                    notes = ex.get("notes") or ""
                    ex_rows.append((ex_id, workout_id, ex_idx, ex_title, ex_tmpl_id, notes))

                    sets = ex.get("sets") or []
                    for s_idx, s in enumerate(sets):
                        s_id = str(s.get("id") or f"{ex_id}_s_{s_idx}")
                        s_type = str(s.get("set_type") or "normal")
                        w_kg = float(s.get("weight_kg") or 0.0)
                        reps = int(s.get("reps") or 0)
                        dist_m = float(s["distance_meters"]) if s.get("distance_meters") is not None else None
                        dur_s = float(s["duration_seconds"]) if s.get("duration_seconds") is not None else None
                        rpe = float(s["rpe"]) if s.get("rpe") is not None else None
                        set_rows.append((s_id, ex_id, workout_id, s_idx, s_type, w_kg, reps, dist_m, dur_s, rpe))

                if ex_rows:
                    conn.executemany(
                        """
                        INSERT INTO workout_exercises (id, workout_id, exercise_index, title, exercise_template_id, notes)
                        VALUES (?, ?, ?, ?, ?, ?);
                        """,
                        ex_rows,
                    )
                if set_rows:
                    conn.executemany(
                        """
                        INSERT INTO workout_sets (id, exercise_id, workout_id, set_index, set_type, weight_kg, reps, distance_meters, duration_seconds, rpe)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                        """,
                        set_rows,
                    )

            # Reprocessa títulos antigos quando o catálogo ganha novas correspondências.
            pending = conn.execute("""
                SELECT DISTINCT e.title
                FROM workout_exercises e
                JOIN workouts w ON w.id = e.workout_id
                LEFT JOIN exercise_mappings m ON m.exercise_title = e.title
                WHERE w.source = 'Hevy' AND m.exercise_title IS NULL
            """).fetchall()
            self._ensure_titles_mapped(conn, [row["title"] for row in pending])
            return len(workouts)

    def get_workout_details(self, workout_id: str) -> Optional[Dict[str, Any]]:
        """Retorna uma sessão de treino completa com seus exercícios e séries estruturados."""
        with self._get_connection() as conn:
            w_row = conn.execute("SELECT * FROM workouts WHERE id = ?;", (workout_id,)).fetchone()
            if not w_row:
                return None
            workout = dict(w_row)

            # Busca exercícios ordenados
            ex_rows = conn.execute(
                "SELECT * FROM workout_exercises WHERE workout_id = ? ORDER BY exercise_index ASC;",
                (workout_id,),
            ).fetchall()

            exercises = [dict(r) for r in ex_rows]

            # Busca séries ordenadas
            set_rows = conn.execute(
                "SELECT * FROM workout_sets WHERE workout_id = ? ORDER BY exercise_id ASC, set_index ASC;",
                (workout_id,),
            ).fetchall()

            sets_by_ex: Dict[str, List[Dict[str, Any]]] = {}
            for s in set_rows:
                s_dict = dict(s)
                sets_by_ex.setdefault(s_dict["exercise_id"], []).append(s_dict)

            # Enriquecimento com mídias do catálogo de exercícios
            titles = [ex["title"] for ex in exercises if ex.get("title")]
            catalog_by_title: Dict[str, Dict[str, Any]] = {}
            if titles:
                placeholders = ",".join("?" for _ in titles)
                mapped = conn.execute(
                    f"SELECT exercise_title FROM exercise_mappings WHERE exercise_title IN ({placeholders})",
                    titles,
                )
                existing = {row["exercise_title"] for row in mapped}
                with conn:
                    self._ensure_titles_mapped(conn, [title for title in titles if title not in existing])
                map_sql = f"""
                SELECT m.exercise_title, c.*
                FROM exercise_mappings m
                JOIN exercise_catalog c ON m.catalog_exercise_id = c.id
                WHERE m.exercise_title IN ({placeholders});
                """
                mapped_rows = conn.execute(map_sql, titles).fetchall()
                for mr in mapped_rows:
                    mr_dict = dict(mr)
                    t = mr_dict.pop("exercise_title")
                    catalog_by_title[t] = mr_dict

            from longevidade.exercises.matcher import (
                build_media_urls,
                BODY_PARTS_PT,
                TARGET_MUSCLES_PT,
                EQUIPMENT_PT,
            )
            import json

            for ex in exercises:
                ex["sets"] = sets_by_ex.get(ex["id"], [])
                cat = catalog_by_title.get(ex.get("title", ""))
                if cat:
                    urls = build_media_urls(cat.get("image_path"), cat.get("gif_path"))
                    ex["media"] = {
                        "catalog_id": cat["id"],
                        "name": cat["name"],
                        "category": cat.get("category"),
                        "body_part": cat.get("body_part"),
                        "body_part_pt": BODY_PARTS_PT.get(cat.get("body_part") or "", cat.get("body_part")),
                        "target": cat.get("target"),
                        "target_pt": TARGET_MUSCLES_PT.get(cat.get("target") or "", cat.get("target")),
                        "equipment": cat.get("equipment"),
                        "equipment_pt": EQUIPMENT_PT.get(cat.get("equipment") or "", cat.get("equipment")),
                        "secondary_muscles": json.loads(cat.get("secondary_muscles_json") or "[]"),
                        "instructions": json.loads(cat.get("instructions_json") or "{}"),
                        "image_url": urls["image_url"],
                        "image_fallback": urls["image_fallback"],
                        "gif_url": urls["gif_url"],
                        "gif_fallback": urls["gif_fallback"],
                        "media_id": cat.get("media_id"),
                    }
                else:
                    ex["media"] = None

            workout["exercises"] = exercises
            return workout

    def athlete_sessions(self, start: str, end: str) -> list[dict[str, Any]]:
        """Snapshot sem importação ou criação automática de vínculos de catálogo."""
        with self._get_connection() as conn:
            conn.execute("PRAGMA query_only = ON")
            conn.execute("BEGIN")
            sessions = {
                row["id"]: {**dict(row), "exercises": []}
                for row in conn.execute(f"""
                    SELECT id, workout_date, workout_time, title, category, activity_type,
                           duration_min, calories, distance_km, avg_hr, max_hr, source,
                           volume_kg, sets_count, raw_json
                    FROM workouts WHERE workout_date BETWEEN ? AND ? AND {WORKOUT_FILTER}
                    ORDER BY workout_date DESC, workout_time DESC, id
                """, (start, end))
            }
            exercises: dict[str, dict[str, Any]] = {}
            for row in conn.execute(f"""
                SELECT e.workout_id, e.id, e.title, c.target, s.id AS set_id,
                       s.reps, s.weight_kg, s.set_type
                FROM workouts
                JOIN workout_exercises e ON e.workout_id = workouts.id
                LEFT JOIN exercise_mappings m ON m.exercise_title = e.title
                LEFT JOIN exercise_catalog c ON c.id = m.catalog_exercise_id
                LEFT JOIN workout_sets s ON s.exercise_id = e.id AND s.workout_id = workouts.id
                WHERE workouts.workout_date BETWEEN ? AND ? AND {WORKOUT_FILTER}
                ORDER BY e.exercise_index, s.set_index
            """, (start, end)):
                key = row["id"]
                if key not in exercises:
                    exercises[key] = {"title": row["title"], "target": row["target"], "sets": []}
                    sessions[row["workout_id"]]["exercises"].append(exercises[key])
                if row["set_id"] is not None:
                    exercises[key]["sets"].append({
                        "reps": row["reps"], "weight_kg": row["weight_kg"], "set_type": row["set_type"],
                    })
            return list(sessions.values())

    def get_workouts(
        self,
        limit: int = 50,
        category: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        source: Optional[str] = None,
        search: Optional[str] = None,
        *,
        include_unselected: bool = False,
    ) -> List[Dict[str, Any]]:
        conditions = [] if include_unselected else [WORKOUT_FILTER]
        params: list[Any] = []

        if category and category.strip().lower() not in ("todas", "all", "todos"):
            conditions.append("category = ? COLLATE NOCASE")
            params.append(category.strip())
        if source and source.strip().lower() not in ("todas", "all", "todos"):
            conditions.append("source = ? COLLATE NOCASE")
            params.append(source.strip())
        if start_date:
            conditions.append("workout_date >= ?")
            params.append(start_date)
        if end_date:
            conditions.append("workout_date <= ?")
            params.append(end_date)
        if search and search.strip():
            term = f"%{search.strip()}%"
            conditions.append(
                """(
                    title LIKE ? OR
                    category LIKE ? OR
                    activity_type LIKE ? OR
                    id IN (SELECT workout_id FROM workout_exercises WHERE title LIKE ?)
                )"""
            )
            params.extend([term, term, term, term])

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        sql = f"""
        SELECT * FROM workouts
        {where_clause}
        ORDER BY workout_date DESC, workout_time DESC
        LIMIT ?;
        """
        params.append(limit)

        with self._get_connection() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [dict(r) for r in rows]

    def workout_days(self, start: str, end: str) -> dict[str, dict[str, Any]]:
        """Agrupa por dia as sessões selecionadas pela regra de origem."""
        with self._get_connection() as conn:
            rows = conn.execute(f"""
                SELECT workout_date, COUNT(*) AS count, ROUND(SUM(duration_min), 2) AS duration_min
                FROM workouts WHERE workout_date BETWEEN ? AND ? AND {WORKOUT_FILTER}
                GROUP BY workout_date
            """, (start, end))
            return {r["workout_date"]: {"count": r["count"], "duration_min": r["duration_min"]} for r in rows}

    def get_workouts_summary(
        self,
        days: Optional[int] = 30,
        source: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Calcula os KPIs agregados de treinos para o dashboard (volume, duração, calorias, frequência)."""
        conditions = [WORKOUT_FILTER]
        params: list[Any] = []

        if start_date:
            conditions.append("workout_date >= ?")
            params.append(start_date)
        elif days is not None and days > 0:
            from datetime import datetime, timedelta, timezone
            cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")
            conditions.append("workout_date >= ?")
            params.append(cutoff)

        if end_date:
            conditions.append("workout_date <= ?")
            params.append(end_date)

        if source and source.strip().lower() not in ("todas", "all", "todos"):
            conditions.append("source = ? COLLATE NOCASE")
            params.append(source.strip())

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        sql = f"""
        SELECT
            COUNT(*) AS total_workouts,
            COUNT(CASE WHEN source = 'Hevy' COLLATE NOCASE THEN 1 END) AS hevy_workouts,
            COUNT(CASE WHEN source = 'Zepp' COLLATE NOCASE THEN 1 END) AS zepp_workouts,
            COALESCE(SUM(volume_kg), 0.0) AS total_volume_kg,
            COALESCE(SUM(duration_min), 0.0) AS total_duration_min,
            COALESCE(SUM(calories), 0) AS total_calories,
            COALESCE(SUM(sets_count), 0) AS total_sets,
            COALESCE(SUM(reps_count), 0) AS total_reps,
            COALESCE(AVG(CASE WHEN avg_hr > 0 THEN avg_hr ELSE NULL END), 0) AS avg_hr
        FROM workouts
        {where_clause};
        """

        with self._get_connection() as conn:
            row = conn.execute(sql, params).fetchone()
            if not row:
                return {
                    "total_workouts": 0,
                    "hevy_workouts": 0,
                    "zepp_workouts": 0,
                    "total_volume_kg": 0.0,
                    "total_duration_min": 0.0,
                    "total_calories": 0,
                    "total_sets": 0,
                    "total_reps": 0,
                    "avg_hr": 0.0,
                }
            res = dict(row)
            res["total_volume_kg"] = round(float(res.get("total_volume_kg") or 0.0), 1)
            res["total_duration_min"] = round(float(res.get("total_duration_min") or 0.0), 1)
            res["avg_hr"] = round(float(res.get("avg_hr") or 0.0), 0)
            return res

    def _ensure_titles_mapped(self, conn: sqlite3.Connection, titles: List[str]) -> None:
        """Verifica se os títulos possuem mapeamento em exercise_mappings; se não, tenta pareamento automático."""
        if not titles:
            return

        cat_rows = conn.execute("SELECT id, name FROM exercise_catalog;").fetchall()
        if not cat_rows:
            return

        from longevidade.exercises.matcher import resolve_catalog_titles

        to_insert = resolve_catalog_titles(titles, [(r["id"], r["name"]) for r in cat_rows])

        if to_insert:
            conn.executemany(
                """
                INSERT INTO exercise_mappings (exercise_title, catalog_exercise_id, is_manual, confidence)
                VALUES (?, ?, 0, 1.0)
                ON CONFLICT(exercise_title) DO NOTHING;
                """,
                to_insert,
            )

    def get_exercise_catalog(
        self,
        query: Optional[str] = None,
        muscle_group: Optional[str] = None,
        equipment: Optional[str] = None,
        body_part: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Dict[str, Any]:
        """Consulta e pagina exercícios do catálogo com filtros."""
        import json
        from longevidade.exercises.matcher import (
            build_media_urls,
            BODY_PARTS_PT,
            TARGET_MUSCLES_PT,
            EQUIPMENT_PT,
        )

        conditions: list[str] = []
        params: list[Any] = []

        if query and query.strip():
            term = f"%{query.strip()}%"
            conditions.append("(name LIKE ? OR target LIKE ? OR muscle_group LIKE ?)")
            params.extend([term, term, term])

        if muscle_group and muscle_group.strip().lower() not in ("todos", "all"):
            conditions.append("muscle_group = ? COLLATE NOCASE")
            params.append(muscle_group.strip())

        if equipment and equipment.strip().lower() not in ("todos", "all"):
            conditions.append("equipment = ? COLLATE NOCASE")
            params.append(equipment.strip())

        if body_part and body_part.strip().lower() not in ("todos", "all"):
            conditions.append("body_part = ? COLLATE NOCASE")
            params.append(body_part.strip())

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        count_sql = f"SELECT COUNT(*) FROM exercise_catalog {where_clause};"
        data_sql = f"""
        SELECT * FROM exercise_catalog
        {where_clause}
        ORDER BY name ASC
        LIMIT ? OFFSET ?;
        """

        with self._get_connection() as conn:
            total = conn.execute(count_sql, params).fetchone()[0]
            rows = conn.execute(data_sql, (*params, limit, offset)).fetchall()

            items = []
            for r in rows:
                cat = dict(r)
                urls = build_media_urls(cat.get("image_path"), cat.get("gif_path"))
                items.append({
                    "id": cat["id"],
                    "name": cat["name"],
                    "category": cat.get("category"),
                    "body_part": cat.get("body_part"),
                    "body_part_pt": BODY_PARTS_PT.get(cat.get("body_part") or "", cat.get("body_part")),
                    "target": cat.get("target"),
                    "target_pt": TARGET_MUSCLES_PT.get(cat.get("target") or "", cat.get("target")),
                    "equipment": cat.get("equipment"),
                    "equipment_pt": EQUIPMENT_PT.get(cat.get("equipment") or "", cat.get("equipment")),
                    "secondary_muscles": json.loads(cat.get("secondary_muscles_json") or "[]"),
                    "instructions": json.loads(cat.get("instructions_json") or "{}"),
                    "image_url": urls["image_url"],
                    "image_fallback": urls["image_fallback"],
                    "gif_url": urls["gif_url"],
                    "gif_fallback": urls["gif_fallback"],
                    "media_id": cat.get("media_id"),
                })

            return {
                "total": total,
                "limit": limit,
                "offset": offset,
                "items": items,
            }

    def get_exercise_catalog_by_id(self, catalog_id: str) -> Optional[Dict[str, Any]]:
        """Busca um exercício específico do catálogo pelo seu ID."""
        import json
        from longevidade.exercises.matcher import (
            build_media_urls,
            BODY_PARTS_PT,
            TARGET_MUSCLES_PT,
            EQUIPMENT_PT,
        )

        with self._get_connection() as conn:
            row = conn.execute("SELECT * FROM exercise_catalog WHERE id = ?;", (catalog_id,)).fetchone()
            if not row:
                return None
            cat = dict(row)
            urls = build_media_urls(cat.get("image_path"), cat.get("gif_path"))
            return {
                "id": cat["id"],
                "name": cat["name"],
                "category": cat.get("category"),
                "body_part": cat.get("body_part"),
                "body_part_pt": BODY_PARTS_PT.get(cat.get("body_part") or "", cat.get("body_part")),
                "target": cat.get("target"),
                "target_pt": TARGET_MUSCLES_PT.get(cat.get("target") or "", cat.get("target")),
                "equipment": cat.get("equipment"),
                "equipment_pt": EQUIPMENT_PT.get(cat.get("equipment") or "", cat.get("equipment")),
                "secondary_muscles": json.loads(cat.get("secondary_muscles_json") or "[]"),
                "instructions": json.loads(cat.get("instructions_json") or "{}"),
                "image_url": urls["image_url"],
                "image_fallback": urls["image_fallback"],
                "gif_url": urls["gif_url"],
                "gif_fallback": urls["gif_fallback"],
                "media_id": cat.get("media_id"),
            }

    def set_exercise_mapping(
        self,
        exercise_title: str,
        catalog_exercise_id: str,
        is_manual: int = 1,
        confidence: float = 1.0,
    ) -> None:
        """Salva ou atualiza a associação entre um título de treino e o exercício do catálogo."""
        sql = """
        INSERT OR REPLACE INTO exercise_mappings (exercise_title, catalog_exercise_id, is_manual, confidence, updated_at)
        VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP);
        """
        with self._get_connection() as conn:
            conn.execute(sql, (exercise_title.strip(), catalog_exercise_id.strip(), is_manual, confidence))
            conn.commit()

    def get_exercise_mappings(self) -> Dict[str, Dict[str, Any]]:
        """Retorna todos os mapeamentos cadastrados."""
        with self._get_connection() as conn:
            rows = conn.execute("SELECT * FROM exercise_mappings;").fetchall()
            return {r["exercise_title"]: dict(r) for r in rows}

    def get_google_health_sync_state(self, data_type: Optional[str] = None) -> List[Dict[str, Any]]:
        """Retorna os registros de estado de sincronização da Google Health API."""
        sql = "SELECT * FROM google_health_sync_state"
        params: list[Any] = []
        if data_type:
            sql += " WHERE data_type = ?"
            params.append(data_type)
        sql += " ORDER BY data_type ASC;"

        with self._get_connection() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [dict(r) for r in rows]

    def upsert_google_health_sync_state(
        self,
        data_type: str,
        last_successful_sync: Optional[str] = None,
        last_attempt: Optional[str] = None,
        records_imported: int = 0,
        records_updated: int = 0,
        last_error: Optional[str] = None,
        next_retry: Optional[str] = None,
    ) -> None:
        """Atualiza ou insere o estado de sincronização para um tipo de dado da Google Health API."""
        sql = """
        INSERT INTO google_health_sync_state (
            data_type, last_successful_sync, last_attempt, records_imported, records_updated, last_error, next_retry, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(data_type) DO UPDATE SET
            last_successful_sync = COALESCE(excluded.last_successful_sync, google_health_sync_state.last_successful_sync),
            last_attempt = COALESCE(excluded.last_attempt, google_health_sync_state.last_attempt),
            records_imported = google_health_sync_state.records_imported + excluded.records_imported,
            records_updated = google_health_sync_state.records_updated + excluded.records_updated,
            last_error = excluded.last_error,
            next_retry = excluded.next_retry,
            updated_at = CURRENT_TIMESTAMP;
        """
        with self._get_connection() as conn:
            conn.execute(sql, (data_type, last_successful_sync, last_attempt, records_imported, records_updated, last_error, next_retry))
            conn.commit()

    def insert_health_data_points(
        self, points: List[Dict[str, Any]], *, ignore_existing: bool = False,
        connection: sqlite3.Connection | None = None,
    ) -> int:
        """Insere registros na camada de dados brutos (health_data_points)."""
        if not points:
            return 0
        verb = "INSERT OR IGNORE" if ignore_existing else "INSERT OR REPLACE"
        sql = f"""
        {verb} INTO health_data_points (
            id, provider, data_type, source, start_time, end_time, recorded_at, value, unit, raw_json, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP);
        """
        rows = [
            (
                p.get("id"),
                p.get("provider", "google_health"),
                p.get("data_type", "unknown"),
                p.get("source"),
                p.get("start_time"),
                p.get("end_time"),
                p.get("recorded_at"),
                p.get("value"),
                p.get("unit"),
                p.get("raw_json"),
            )
            for p in points
        ]
        with (self._get_connection() if connection is None else nullcontext(connection)) as conn:
            changed = conn.executemany(sql, rows).rowcount
            if connection is None:
                conn.commit()
        return changed

    def upsert_zepp_events(self, events: List[Dict[str, Any]]) -> int:
        if not events:
            return 0
        sql = """
        INSERT INTO zepp_events (id,event_type,device_id,start_time,end_time,normalized_json,raw_hash,parser_version,updated_at)
        VALUES (?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP)
        ON CONFLICT(id) DO UPDATE SET event_type=excluded.event_type, device_id=excluded.device_id,
          start_time=excluded.start_time, end_time=excluded.end_time, normalized_json=excluded.normalized_json,
          raw_hash=excluded.raw_hash, parser_version=excluded.parser_version, updated_at=CURRENT_TIMESTAMP;
        """
        rows = [(e["id"], e["event_type"], e.get("device_id"), e.get("start_time"), e.get("end_time"),
                 e["normalized_json"], e.get("raw_hash"), e.get("parser_version", "1")) for e in events]
        with self._get_connection() as conn:
            conn.executemany(sql, rows)
            conn.commit()
        return len(rows)

    def get_zepp_sync_state(self) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            return [dict(row) for row in conn.execute("SELECT * FROM zepp_sync_state ORDER BY stream").fetchall()]

    def upsert_zepp_sync_state(self, state: Dict[str, Any]) -> None:
        with self._get_connection() as conn:
            conn.execute("""
                INSERT INTO zepp_sync_state(stream,window_start,window_end,cursor,status,fetched_at,parser_version,
                    received_count,accepted_count,rejected_count,duplicate_count,error_code,last_success_at,updated_at)
                VALUES(:stream,:window_start,:window_end,:cursor,:status,:fetched_at,:parser_version,
                    :received_count,:accepted_count,:rejected_count,:duplicate_count,:error_code,:last_success_at,CURRENT_TIMESTAMP)
                ON CONFLICT(stream) DO UPDATE SET window_start=COALESCE(excluded.window_start,zepp_sync_state.window_start),
                    window_end=COALESCE(excluded.window_end,zepp_sync_state.window_end),
                    cursor=COALESCE(excluded.cursor,zepp_sync_state.cursor),status=excluded.status,fetched_at=excluded.fetched_at,
                    parser_version=excluded.parser_version,received_count=excluded.received_count,
                    accepted_count=excluded.accepted_count,rejected_count=excluded.rejected_count,
                    duplicate_count=excluded.duplicate_count,error_code=excluded.error_code,
                    last_success_at=COALESCE(excluded.last_success_at,zepp_sync_state.last_success_at),updated_at=CURRENT_TIMESTAMP
            """, {"stream": state["stream"], "window_start": state.get("window_start"), "window_end": state.get("window_end"),
                  "cursor": state.get("cursor"), "status": state["status"], "fetched_at": state.get("fetched_at"),
                  "last_success_at": state.get("last_success_at"),
                  "parser_version": state.get("parser_version", "1"), "received_count": state.get("received_count", 0),
                  "accepted_count": state.get("accepted_count", 0), "rejected_count": state.get("rejected_count", 0),
                  "duplicate_count": state.get("duplicate_count", 0), "error_code": state.get("error_code")})
            conn.commit()

    def get_zepp_series(
        self,
        data_type: str,
        start_time: str,
        end_time: str,
        limit: int = 1000,
        *,
        resolution: str = "raw",
        cursor: tuple[str, str] | str | None = None,
        time_windows: List[tuple[str, str]] | None = None,
    ) -> List[Dict[str, Any]]:
        windows = None
        if time_windows is not None:
            if resolution != "raw":
                raise ValueError("Intervalos explícitos são suportados somente na resolução raw.")
            if len(time_windows) > 400:
                raise ValueError("A consulta excede o limite seguro de intervalos temporais.")
            parsed_windows = []
            for start, end in time_windows:
                if not isinstance(start, str) or not isinstance(end, str) or start >= end:
                    raise ValueError("Cada intervalo temporal deve ter início e fim válidos.")
                try:
                    start_at = datetime.fromisoformat(start.replace("Z", "+00:00"))
                    end_at = datetime.fromisoformat(end.replace("Z", "+00:00"))
                except ValueError as exc:
                    raise ValueError("Cada intervalo deve usar timestamps ISO 8601 válidos.") from exc
                if start_at.tzinfo is None or end_at.tzinfo is None or start_at >= end_at:
                    raise ValueError("Cada intervalo deve conter timestamps com fuso e duração positiva.")
                parsed_windows.append((start_at, end_at, start, end))
            parsed_windows.sort(key=lambda item: item[0])
            windows = []
            for start_at, end_at, start, end in parsed_windows:
                if windows and start_at <= windows[-1][1]:
                    previous_start, previous_end, previous_start_text, previous_end_text = windows[-1]
                    windows[-1] = (
                        previous_start,
                        max(previous_end, end_at),
                        previous_start_text,
                        end if end_at > previous_end else previous_end_text,
                    )
                else:
                    windows.append((start_at, end_at, start, end))
            windows = [(start, end) for _, _, start, end in windows]
            if not windows:
                return []

        with self._get_connection() as conn:
            if resolution in {"hour", "day"}:
                bucket = "substr(start_time,1,13)" if resolution == "hour" else "substr(start_time,1,10)"
                after = cursor if isinstance(cursor, str) else None
                rows = conn.execute(f"""
                    SELECT {bucket} AS start_time, AVG(value) AS value, MIN(value) AS min,
                           AVG(value) AS mean, MAX(value) AS max, COUNT(*) AS count,
                           MIN(unit) AS unit, MIN(source) AS source
                    FROM health_data_points
                    WHERE provider='zepp' AND data_type=? AND start_time>=? AND start_time<?
                    GROUP BY {bucket}
                    HAVING (? IS NULL OR {bucket} > ?)
                    ORDER BY start_time LIMIT ?
                """, (data_type, start_time, end_time, after, after, limit)).fetchall()
            elif windows is None:
                after_time, after_id = cursor if isinstance(cursor, tuple) else (None, None)
                rows = conn.execute("""
                    SELECT id,provider,data_type,source,start_time,end_time,recorded_at,value,unit,raw_json
                    FROM health_data_points WHERE provider='zepp' AND data_type=? AND start_time>=? AND start_time<?
                      AND (? IS NULL OR start_time>? OR (start_time=? AND id>?))
                    ORDER BY start_time,id LIMIT ?
                """, (data_type, start_time, end_time, after_time, after_time, after_time, after_id, limit)).fetchall()
            else:
                after_time, after_id = cursor if isinstance(cursor, tuple) else (None, None)
                range_values = ",".join("(?,?)" for _ in windows)
                range_params = tuple(value for window in windows for value in window)
                rows = conn.execute(f"""
                    WITH requested_windows(start_time,end_time) AS (VALUES {range_values})
                    SELECT p.id,p.provider,p.data_type,p.source,p.start_time,p.end_time,p.recorded_at,p.value,p.unit,p.raw_json
                    FROM requested_windows AS w
                    CROSS JOIN health_data_points AS p INDEXED BY idx_zepp_series_window
                    WHERE p.provider='zepp' AND p.data_type=?
                      AND p.start_time>=w.start_time AND p.start_time<w.end_time
                      AND (? IS NULL OR p.start_time>? OR (p.start_time=? AND p.id>?))
                    ORDER BY p.start_time,p.id LIMIT ?
                """, (*range_params, data_type, after_time, after_time, after_time, after_id, limit)).fetchall()
        return [dict(row) for row in rows]

    def get_zepp_events(self, event_type: str, start_time: str, end_time: str, limit: int = 1000) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            rows = conn.execute(
                "SELECT id,event_type,device_id,start_time,end_time,normalized_json,raw_hash,parser_version FROM zepp_events WHERE event_type=? AND start_time>=? AND start_time<? ORDER BY start_time LIMIT ?",
                (event_type, start_time, end_time, limit),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_zepp_event_by_id(self, event_id: str) -> Optional[Dict[str, Any]]:
        """Returns one normalized Zepp event by its deterministic identifier."""
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT id,event_type,device_id,start_time,end_time,normalized_json,raw_hash,parser_version FROM zepp_events WHERE id=?",
                (event_id,),
            ).fetchone()
        return dict(row) if row else None

    # --- DAILY CHECKINS ---
    def get_daily_checkin(self, date_ref: str) -> Optional[Dict[str, Any]]:
        """Retorna o check-in diário para uma data específica ou None."""
        sql = "SELECT * FROM daily_checkins WHERE date_ref = ?;"
        with self._get_connection() as conn:
            row = conn.execute(sql, (date_ref,)).fetchone()
            if not row:
                return None
            item = dict(row)
            item["tags"] = json.loads(item.get("tags_json") or "[]")
            return item

    def upsert_daily_checkin(self, data: Dict[str, Any]) -> None:
        """Cria ou atualiza um registro de check-in diário."""
        sql = """
        INSERT INTO daily_checkins (
            date_ref, energy_score, readiness_self_score, perceived_sleep_quality, mood_score, perceived_stress, soreness_score, pain_score,
            symptom_severity, illness, alcohol_units, caffeine_last_at, bedtime_target_met, notes, tags_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(date_ref) DO UPDATE SET
            energy_score = excluded.energy_score,
            readiness_self_score = CASE WHEN ? THEN excluded.readiness_self_score ELSE daily_checkins.readiness_self_score END,
            perceived_sleep_quality = CASE WHEN ? THEN excluded.perceived_sleep_quality ELSE daily_checkins.perceived_sleep_quality END,
            mood_score = excluded.mood_score,
            perceived_stress = excluded.perceived_stress,
            soreness_score = excluded.soreness_score,
            pain_score = excluded.pain_score,
            symptom_severity = excluded.symptom_severity,
            illness = excluded.illness,
            alcohol_units = excluded.alcohol_units,
            caffeine_last_at = excluded.caffeine_last_at,
            bedtime_target_met = excluded.bedtime_target_met,
            notes = excluded.notes,
            tags_json = excluded.tags_json,
            updated_at = CURRENT_TIMESTAMP;
        """
        tags = data.get("tags")
        tags_json = data.get("tags_json") if data.get("tags_json") is not None else json.dumps(tags or [])
        provided_fields = data.get("_provided_fields")
        if provided_fields is None:
            provided_fields = data.keys()
        provided_fields = set(provided_fields)
        values = (
            data["date_ref"],
            data.get("energy_score"),
            data.get("readiness_self_score"),
            data.get("perceived_sleep_quality"),
            data.get("mood_score"),
            data.get("perceived_stress"),
            data.get("soreness_score"),
            data.get("pain_score"),
            data.get("symptom_severity"),
            data.get("illness") or 0,
            data.get("alcohol_units") or 0.0,
            data.get("caffeine_last_at"),
            data.get("bedtime_target_met"),
            data.get("notes"),
            tags_json,
            int("readiness_self_score" in provided_fields),
            int("perceived_sleep_quality" in provided_fields),
        )
        with self._get_connection() as conn:
            conn.execute(sql, values)
            conn.commit()

    def list_daily_checkins(self, days: int = 90) -> List[Dict[str, Any]]:
        """Lista os check-ins diários mais recentes."""
        sql = "SELECT * FROM daily_checkins ORDER BY date_ref DESC LIMIT ?;"
        with self._get_connection() as conn:
            rows = conn.execute(sql, (days,)).fetchall()
            result = []
            for r in rows:
                item = dict(r)
                item["tags"] = json.loads(item.get("tags_json") or "[]")
                result.append(item)
            return result

    def get_daily_checkins_between(self, start_date: str, end_date: str) -> List[Dict[str, Any]]:
        """Lista check-ins dentro de um intervalo civil sem carregar campos fora do período."""
        sql = "SELECT * FROM daily_checkins WHERE date_ref BETWEEN ? AND ? ORDER BY date_ref;"
        with self._get_connection() as conn:
            rows = conn.execute(sql, (start_date, end_date)).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["tags"] = json.loads(item.get("tags_json") or "[]")
            result.append(item)
        return result

    # --- AUTH SESSIONS ---
    def create_auth_session(
        self,
        token_hash: str,
        role: str,
        username: str,
        expires_at: str,
        *,
        is_local_pin: bool = False,
        requires_password_change: bool = False,
        created_at: Optional[str] = None,
    ) -> None:
        """Persiste uma sessão autenticada pelo hash SHA-256 do token opaco."""
        now_iso = created_at or datetime.now(timezone.utc).isoformat()
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO auth_sessions (
                    token_hash, role, username, is_local_pin, requires_password_change, created_at, expires_at, revoked_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, NULL)
                ON CONFLICT(token_hash) DO UPDATE SET
                    role = excluded.role,
                    username = excluded.username,
                    is_local_pin = excluded.is_local_pin,
                    requires_password_change = excluded.requires_password_change,
                    created_at = excluded.created_at,
                    expires_at = excluded.expires_at,
                    revoked_at = NULL;
                """,
                (
                    token_hash,
                    role,
                    username,
                    1 if is_local_pin else 0,
                    1 if requires_password_change else 0,
                    now_iso,
                    expires_at,
                ),
            )
            conn.commit()

    def get_auth_session(self, token_hash: str, *, role: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Retorna sessão ativa não revogada e não expirada, ou None."""
        if not token_hash:
            return None
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM auth_sessions WHERE token_hash = ?;",
                (token_hash,),
            ).fetchone()
            if not row:
                return None
            item = dict(row)
            if role and item.get("role") != role:
                return None
            if item.get("revoked_at"):
                return None
            try:
                expires_dt = datetime.fromisoformat(str(item["expires_at"]))
                if expires_dt.tzinfo is None:
                    expires_dt = expires_dt.replace(tzinfo=timezone.utc)
            except (KeyError, ValueError, TypeError):
                return None
            if expires_dt <= datetime.now(timezone.utc):
                conn.execute("DELETE FROM auth_sessions WHERE token_hash = ?;", (token_hash,))
                conn.commit()
                return None
            return item

    def clear_auth_session_password_change(self, token_hash: str) -> None:
        """Remove a pendência de troca obrigatória de senha após atualização bem-sucedida."""
        with self._get_connection() as conn:
            conn.execute(
                "UPDATE auth_sessions SET requires_password_change = 0 WHERE token_hash = ?;",
                (token_hash,),
            )
            conn.commit()

    def revoke_auth_session(self, token_hash: str) -> None:
        """Revoga imediatamente uma sessão específica."""
        if not token_hash:
            return
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._get_connection() as conn:
            conn.execute(
                "UPDATE auth_sessions SET revoked_at = ? WHERE token_hash = ? AND revoked_at IS NULL;",
                (now_iso, token_hash),
            )
            conn.commit()

    def revoke_user_auth_sessions(
        self,
        role: str,
        username: str,
        *,
        keep_token_hash: Optional[str] = None,
    ) -> None:
        """Revoga todas as sessões ativas de um usuário, preservando opcionalmente a sessão atual."""
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._get_connection() as conn:
            if keep_token_hash:
                conn.execute(
                    """
                    UPDATE auth_sessions
                    SET revoked_at = ?
                    WHERE role = ? AND lower(username) = lower(?) AND revoked_at IS NULL AND token_hash != ?;
                    """,
                    (now_iso, role, username, keep_token_hash),
                )
            else:
                conn.execute(
                    """
                    UPDATE auth_sessions
                    SET revoked_at = ?
                    WHERE role = ? AND lower(username) = lower(?) AND revoked_at IS NULL;
                    """,
                    (now_iso, role, username),
                )
            conn.commit()

    def prune_expired_auth_sessions(self) -> int:
        """Remove sessões expiradas da tabela de sessões."""
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._get_connection() as conn:
            cur = conn.execute(
                "DELETE FROM auth_sessions WHERE expires_at <= ?;",
                (now_iso,),
            )
            conn.commit()
            return int(cur.rowcount or 0)
