"""
Cliente oficial para a Google Health API v4 (https://health.googleapis.com/v4).

Conforme especificação Longevidade Hub Codex (P0 e P1):
- Autenticação OAuth 2.0 com renovação automática e detecção de reauthentication_required.
- Scopes oficiais da Google Health API v4.
- Filtro temporal server-side com formato canônico (snake_case, RFC 3339 UTC).
- Validação temporal defensiva no client-side com precisão completa de microssegundos/nanossegundos.
- Operações REST v4 canônicas: list, reconcile (com dataSourceFamily), rollUp (POST JSON) e dailyRollUp (POST JSON civilTime).
- Camada raw health_data_points com ID determinístico (hash SHA-256) garantindo idempotência total.
- Suporte a consentimento parcial (Partial Consent).
"""

from __future__ import annotations

import hashlib
import json
import logging
from math import fsum, isfinite
import os
import random
import re
import time as pytime
import keyring
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from longevidade.metrics.provenance import measurement_time
from longevidade.integrations.google_health.registry import (
    GoogleHealthDataTypeRegistry,
    SCOPE_ACTIVITY,
    SCOPE_HEALTH_METRICS,
    SCOPE_SLEEP,
    SCOPE_NUTRITION,
    SCOPE_CATEGORY_MAP,
)

logger = logging.getLogger("longevidade.google_health.client")

GOOGLE_HEALTH_BASE_URL = "https://health.googleapis.com/v4"
GOOGLE_OAUTH_TOKEN_URL = "https://oauth2.googleapis.com/token"

GOOGLE_HEALTH_SCOPES = [
    SCOPE_ACTIVITY,
    SCOPE_HEALTH_METRICS,
    SCOPE_SLEEP,
]


@dataclass
class GoogleHealthCredentials:
    client_id: Optional[str] = None
    client_secret: Optional[str] = None
    access_token: Optional[str] = None
    refresh_token: Optional[str] = None
    token_uri: str = GOOGLE_OAUTH_TOKEN_URL
    token_type: Optional[str] = "Bearer"
    expiry: Optional[datetime] = None
    scopes: List[str] = field(default_factory=lambda: list(GOOGLE_HEALTH_SCOPES))
    reauthentication_required: bool = False
    last_error: Optional[str] = None
    health_user_id: Optional[str] = None
    project_number: Optional[str] = None

    def has_scope(self, scope_or_category: str) -> bool:
        """Verifica se um escopo específico ou categoria foi autorizado."""
        target_scope = SCOPE_CATEGORY_MAP.get(scope_or_category, scope_or_category)
        return target_scope in (self.scopes or [])

    def get_scope_status(self) -> Dict[str, bool]:
        """Retorna o status de consentimento detalhado por módulo."""
        return {
            "activity": self.has_scope("activity"),
            "health_metrics": self.has_scope("health_metrics"),
            "sleep": self.has_scope("sleep"),
            "nutrition": self.has_scope("nutrition"),
        }

    @classmethod
    def from_file(cls, path: str | Path) -> Optional[GoogleHealthCredentials]:
        token_path = Path(path)
        try:
            account = hashlib.sha256(str(token_path.resolve()).encode()).hexdigest()
            stored = keyring.get_password("longevidade-google-health", account)
            if stored is not None:
                data = json.loads(stored)
            elif token_path.is_file():
                data = json.loads(token_path.read_text(encoding="utf-8"))
            else:
                return None
            expiry_dt = None
            if "expiry" in data and data["expiry"]:
                try:
                    expiry_dt = datetime.fromisoformat(str(data["expiry"]).replace("Z", "+00:00"))
                except Exception:
                    pass
            return cls(
                client_id=data.get("client_id"),
                client_secret=data.get("client_secret"),
                access_token=data.get("access_token") or data.get("token"),
                refresh_token=data.get("refresh_token"),
                token_uri=data.get("token_uri") or GOOGLE_OAUTH_TOKEN_URL,
                token_type=data.get("token_type") or "Bearer",
                expiry=expiry_dt,
                scopes=data.get("scopes") or list(GOOGLE_HEALTH_SCOPES),
                reauthentication_required=bool(data.get("reauthentication_required", False)),
                last_error=data.get("last_error"),
                health_user_id=data.get("health_user_id") or data.get("healthUserId"),
                project_number=data.get("project_number") or data.get("projectNumber"),
            )
        except Exception:
            return None

    def save_to_file(self, path: str | Path) -> None:
        token_path = Path(path)
        payload = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "access_token": self.access_token,
            "refresh_token": self.refresh_token,
            "token_uri": self.token_uri,
            "token_type": self.token_type or "Bearer",
            "expiry": self.expiry.isoformat() if self.expiry else None,
            "scopes": self.scopes,
            "reauthentication_required": self.reauthentication_required,
            "last_error": self.last_error,
            "health_user_id": self.health_user_id,
            "healthUserId": self.health_user_id,
            "project_number": self.project_number,
        }
        account = hashlib.sha256(str(token_path.resolve()).encode()).hexdigest()
        keyring.set_password("longevidade-google-health", account, json.dumps(payload))



def get_default_token_path() -> Path:
    """Local padrão do arquivo de token do Google Health."""
    hermes_home = os.environ.get("HERMES_HOME")
    if hermes_home:
        return Path(hermes_home) / "google_health_token.json"
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        return Path(local_app_data) / "hermes" / "google_health_token.json"
    return Path.home() / "AppData" / "Local" / "hermes" / "google_health_token.json"


def format_rfc3339_utc(dt: datetime) -> str:
    """Formata datetime para string RFC 3339 UTC com preservação de precisão."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    if dt.microsecond > 0:
        return dt.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def format_civil_iso8601(dt: datetime) -> str:
    """Formata datetime civil ISO 8601 sem sufixo Z nem offset (YYYY-MM-DDTHH:MM:SS)."""
    if dt.microsecond > 0:
        return dt.strftime("%Y-%m-%dT%H:%M:%S.%f")
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


DAILY_DATA_TYPES = {
    "daily-resting-heart-rate",
    "daily_resting_heart_rate",
    "daily-heart-rate-variability",
    "daily_heart_rate_variability",
    "daily-oxygen-saturation",
    "daily_oxygen_saturation",
    "daily-respiratory-rate",
    "daily_respiratory_rate",
    "daily-heart-rate-zones",
    "daily_heart_rate_zones",
    "daily-sleep-temperature-derivations",
    "daily_sleep_temperature_derivations",
    "daily-vo2-max",
    "daily_vo2_max",
}

SAMPLE_DATA_TYPES = {
    "heart-rate",
    "heart_rate",
    "heart-rate-variability",
    "heart_rate_variability",
    "weight",
    "body-fat",
    "body_fat",
    "oxygen-saturation",
    "oxygen_saturation",
    "respiratory-rate",
    "respiratory_rate",
    "core-body-temperature",
    "core_body_temperature",
    "respiratory-rate-sleep-summary",
    "respiratory_rate_sleep_summary",
    "vo2-max",
    "vo2_max",
    "run-vo2-max",
    "run_vo2_max",
    "blood-glucose",
    "blood_glucose",
    "height",
    "skin-temperature-sensors",
    "skin_temperature_sensors",
}

SLEEP_DATA_TYPES = {
    "sleep",
}

SESSION_CIVIL_DATA_TYPES = {
    "exercise",
    "hydration-log",
    "hydration_log",
    "nutrition-log",
    "nutrition_log",
    "irregular-rhythm-notification",
    "irregular_rhythm_notification",
}

ECG_DATA_TYPES = {
    "electrocardiogram",
}


def _data_type_to_camel_key(field_key: str) -> str:
    """Converte identificador kebab/snake_case (ex.: daily-resting-heart-rate) para camelCase JSON v4."""
    if "-" not in field_key and "_" not in field_key:
        return field_key
    parts = [p for p in re.split(r"[-_]+", field_key) if p]
    if not parts:
        return field_key
    return parts[0].lower() + "".join(p[:1].upper() + p[1:].lower() for p in parts[1:])


def _extract_data_obj(pt: Dict[str, Any], field_key: Optional[str] = None) -> Dict[str, Any]:
    """Localiza o subobjeto tipado de um DataPoint aceitando chaves kebab, snake e camelCase."""
    if not field_key or not isinstance(pt, dict):
        return {}
    candidates = (
        field_key,
        field_key.replace("-", "_"),
        _data_type_to_camel_key(field_key),
    )
    for key in candidates:
        val = pt.get(key)
        if isinstance(val, dict):
            return val
    return {}


def build_server_filter(
    start_time: Optional[datetime] = None,
    end_time: Optional[datetime] = None,
    data_type: Optional[str] = None,
) -> Optional[str]:
    """
    Constrói a expressão de filtro temporal server-side para a Google Health API v4 (AIP-160).
    
    Regras da especificação oficial do Google (Record Types):
    - Sessões de Sono (sleep):
      filtra exclusivamente por physical end_time UTC: sleep.interval.end_time >= "..." AND sleep.interval.end_time < "..."
      (A API rejeita sleep.interval.start_time com INVALID_DATA_POINT_FILTER)
    - Eletrocardiograma (electrocardiogram):
      suporta apenas comparação >= em electrocardiogram.interval.start_time (limite superior aplicado client-side)
    - Sessões com início civil (exercise, hydration-log, nutrition-log, irregular-rhythm-notification):
      filtra por civil_start_time ISO 8601 local sem sufixo Z: {dataType}.interval.civil_start_time
    - Tipos Daily (ex: daily-resting-heart-rate, daily-heart-rate-variability, daily-oxygen-saturation):
      filtra por data civil YYYY-MM-DD: {dataType}.date >= "YYYY-MM-DD" AND {dataType}.date < "YYYY-MM-DD"
    - Tipos Sample / Instantâneo (ex: heart-rate, weight, body-fat, blood-glucose, height, skin-temperature-sensors):
      filtra por physical_time UTC: {dataType}.sample_time.physical_time >= "..." AND {dataType}.sample_time.physical_time < "..."
    - Tipos Interval (ex: steps, active-energy-burned, distance):
      filtra por start_time UTC: {dataType}.interval.start_time >= "..." AND {dataType}.interval.start_time < "..."
    - Compatibilidade: se data_type for None, utiliza a expressão genérica start_time / end_time.
    """
    if start_time is not None and end_time is not None:
        st_utc = start_time if start_time.tzinfo else start_time.replace(tzinfo=timezone.utc)
        et_utc = end_time if end_time.tzinfo else end_time.replace(tzinfo=timezone.utc)
        if st_utc >= et_utc:
            raise ValueError("start_time deve ser estritamente anterior a end_time")

    if data_type is not None:
        filter_name = data_type.replace("-", "_")
        clean_type = data_type.lower().strip()

        if clean_type in SLEEP_DATA_TYPES or clean_type.replace("_", "-") in SLEEP_DATA_TYPES:
            field_path = "sleep.interval.end_time"
            st_val = format_rfc3339_utc(start_time) if start_time else None
            et_val = format_rfc3339_utc(end_time) if end_time else None
        elif clean_type in ECG_DATA_TYPES or clean_type.replace("_", "-") in ECG_DATA_TYPES:
            if start_time is not None:
                return f'electrocardiogram.interval.start_time >= "{format_rfc3339_utc(start_time)}"'
            return None
        elif (
            clean_type in DAILY_DATA_TYPES
            or clean_type.replace("_", "-") in DAILY_DATA_TYPES
            or clean_type.startswith("daily-")
            or clean_type.startswith("daily_")
        ):
            field_path = f"{filter_name}.date"
            st_val = (start_time if start_time.tzinfo else start_time.replace(tzinfo=timezone.utc)).strftime("%Y-%m-%d") if start_time else None
            et_val = (end_time if end_time.tzinfo else end_time.replace(tzinfo=timezone.utc)).strftime("%Y-%m-%d") if end_time else None
        elif clean_type in SAMPLE_DATA_TYPES or clean_type.replace("_", "-") in SAMPLE_DATA_TYPES:
            field_path = f"{filter_name}.sample_time.physical_time"
            st_val = format_rfc3339_utc(start_time) if start_time else None
            et_val = format_rfc3339_utc(end_time) if end_time else None
        elif clean_type in SESSION_CIVIL_DATA_TYPES or clean_type.replace("_", "-") in SESSION_CIVIL_DATA_TYPES:
            field_path = f"{filter_name}.interval.civil_start_time"
            st_val = format_civil_iso8601(start_time) if start_time else None
            et_val = format_civil_iso8601(end_time) if end_time else None
        else:
            field_path = f"{filter_name}.interval.start_time"
            st_val = format_rfc3339_utc(start_time) if start_time else None
            et_val = format_rfc3339_utc(end_time) if end_time else None

        if st_val is not None and et_val is not None:
            return f'{field_path} >= "{st_val}" AND {field_path} < "{et_val}"'
        if st_val is not None:
            return f'{field_path} >= "{st_val}"'
        if et_val is not None:
            return f'{field_path} < "{et_val}"'
        return None

    if start_time is not None and end_time is not None:
        return f'start_time >= "{format_rfc3339_utc(start_time)}" AND end_time < "{format_rfc3339_utc(end_time)}"'
    if start_time is not None:
        return f'start_time >= "{format_rfc3339_utc(start_time)}"'
    if end_time is not None:
        return f'end_time < "{format_rfc3339_utc(end_time)}"'
    return None


def parse_point_timestamp_utc(pt: Dict[str, Any], field_key: Optional[str] = None) -> Optional[datetime]:
    """
    Extrai datetime UTC de alta precisão de um dataPoint da Google Health API.
    Preserva nanos/microssegundos e suporta physicalTime, startTime, endTime, recordedAt e civilTime.
    Para registros de sono (sleep), prioriza endTime como referência temporal canônica.
    """
    data_obj = _extract_data_obj(pt, field_key)

    sample_time = data_obj.get("sampleTime") or pt.get("sampleTime") or {}
    interval = data_obj.get("interval") or pt.get("interval") or {}

    st_val = interval.get("startTime") if isinstance(interval, dict) else None
    st_phys = st_val.get("physicalTime") if isinstance(st_val, dict) else (st_val if isinstance(st_val, str) else None)

    et_val = interval.get("endTime") if isinstance(interval, dict) else None
    et_phys = et_val.get("physicalTime") if isinstance(et_val, dict) else (et_val if isinstance(et_val, str) else None)

    is_sleep = (
        (field_key and field_key.lower().replace("_", "-") in ("sleep", "sleep-session"))
        or "sleep" in pt
        or "sleep" in data_obj
    )

    if is_sleep and et_phys:
        phys = et_phys
    else:
        phys = (
            (sample_time.get("physicalTime") if isinstance(sample_time, dict) else None)
            or st_phys
            or et_phys
            or pt.get("startTime")
            or pt.get("endTime")
            or data_obj.get("startTime")
            or pt.get("recordedAt")
        )

    if isinstance(phys, str):
        try:
            clean_str = phys.replace("Z", "+00:00")
            dt = datetime.fromisoformat(clean_str)
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except Exception:
            pass

    # Fallback para tempo civil se presente
    civil = (
        (sample_time.get("civilTime") if isinstance(sample_time, dict) else None)
        or (data_obj.get("civilTime") if isinstance(data_obj, dict) else None)
        or (interval.get("civilStartTime") if isinstance(interval, dict) else None)
        or (interval.get("civilEndTime") if isinstance(interval, dict) else None)
        or {}
    )
    if isinstance(civil, dict):
        date_dict = civil.get("date") or {}
        time_dict = civil.get("time") or {}
        y, m, d = date_dict.get("year"), date_dict.get("month"), date_dict.get("day")
        if y and m and d:
            hh = time_dict.get("hours", 0)
            mm = time_dict.get("minutes", 0)
            ss = time_dict.get("seconds", 0)
            nanos = time_dict.get("nanos", 0)
            micros = max(0, min(999999, nanos // 1000))
            return datetime(y, m, d, hh, mm, ss, micros, tzinfo=timezone.utc)

    return None


def is_point_in_interval(
    pt: Dict[str, Any],
    start_time: Optional[datetime] = None,
    end_time: Optional[datetime] = None,
    field_key: Optional[str] = None,
) -> bool:
    """
    Validação defensiva client-side usando precisão total (UTC) ou data civil para tipos Daily*.
    start_time <= timestamp < end_time.
    """
    if start_time is None and end_time is None:
        return True

    pt_dt = parse_point_timestamp_utc(pt, field_key=field_key)
    if pt_dt is None:
        data_obj = _extract_data_obj(pt, field_key)
        date_obj = data_obj.get("date") if isinstance(data_obj.get("date"), dict) else pt.get("date")
        if isinstance(date_obj, dict) and all(k in date_obj for k in ("year", "month", "day")):
            try:
                pt_date = date(int(date_obj["year"]), int(date_obj["month"]), int(date_obj["day"]))
            except (TypeError, ValueError):
                return True
            st_utc = (
                (start_time if start_time.tzinfo else start_time.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)
                if start_time is not None
                else None
            )
            et_utc = (
                (end_time if end_time.tzinfo else end_time.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)
                if end_time is not None
                else None
            )
            if st_utc is not None and pt_date < st_utc.date():
                return False
            if et_utc is not None:
                if st_utc is not None and st_utc.date() == et_utc.date():
                    if pt_date > st_utc.date():
                        return False
                elif pt_date >= et_utc.date():
                    return False
            return True
        return True  # Não rejeita se timestamp não puder ser determinado

    if start_time is not None:
        st_utc = start_time if start_time.tzinfo else start_time.replace(tzinfo=timezone.utc)
        if pt_dt < st_utc:
            return False

    if end_time is not None:
        et_utc = end_time if end_time.tzinfo else end_time.replace(tzinfo=timezone.utc)
        if pt_dt >= et_utc:
            return False

    return True


def _first_not_none(*values: Any) -> Any:
    """Retorna o primeiro valor que não seja None (preservando zeros numéricos válidos)."""
    for val in values:
        if val is not None:
            return val
    return None


def _date_str_from_civil_obj(civil: Any) -> Optional[str]:
    """Extrai YYYY-MM-DD explícito de CivilDateTime, Date ou ISO civil."""
    if isinstance(civil, str):
        try:
            return date.fromisoformat(civil[:10]).isoformat()
        except ValueError:
            return None
    if not isinstance(civil, dict):
        return None
    dt_info = civil.get("date") if isinstance(civil.get("date"), dict) else civil
    if isinstance(dt_info, dict):
        y = dt_info.get("year")
        m = dt_info.get("month")
        d = dt_info.get("day")
        if y and m and d:
            return f"{int(y):04d}-{int(m):02d}-{int(d):02d}"
    return None


def _date_str_from_ts_val(ts_val: Any) -> Optional[str]:
    """Extrai YYYY-MM-DD de Timestamp RFC 3339, dict {physicalTime} ou CivilDateTime."""
    if isinstance(ts_val, dict):
        civil_d = _date_str_from_civil_obj(ts_val)
        if civil_d:
            return civil_d
        phys = ts_val.get("physicalTime")
        if isinstance(phys, str) and len(phys) >= 10:
            return phys[:10]
    elif isinstance(ts_val, str) and len(ts_val) >= 10:
        return ts_val[:10]
    return None


def _format_civil_or_iso(civil_obj: Any, phys_val: Any) -> Optional[str]:
    """Formata CivilDateTime para ISO local ou extrai string de physicalTime."""
    if isinstance(civil_obj, dict):
        d_info = civil_obj.get("date")
        if isinstance(d_info, dict) and all(k in d_info for k in ("year", "month", "day")):
            t_info = civil_obj.get("time") if isinstance(civil_obj.get("time"), dict) else {}
            return (
                f"{int(d_info['year']):04d}-{int(d_info['month']):02d}-{int(d_info['day']):02d}"
                f"T{int(t_info.get('hours', 0)):02d}:{int(t_info.get('minutes', 0)):02d}:{int(t_info.get('seconds', 0)):02d}"
            )
    if isinstance(phys_val, dict):
        phys = phys_val.get("physicalTime")
        if isinstance(phys, str):
            return phys
    if isinstance(phys_val, str):
        return phys_val
    return None


def _sleep_local_end(interval: dict) -> datetime | None:
    """Resolve the sleep end using the offset recorded by the source."""
    end, offset = interval.get("endTime"), interval.get("endUtcOffset")
    if not isinstance(end, str) or not isinstance(offset, str):
        return None
    try:
        stamp = datetime.fromisoformat(end.replace("Z", "+00:00"))
        if stamp.tzinfo is None or not re.fullmatch(r"[+-]?\d+(?:\.\d+)?s", offset):
            return None
        zone = timezone(timedelta(seconds=float(offset[:-1])))
        return stamp.astimezone(zone)
    except (ValueError, OverflowError):
        return None


def _physiological_value(value: Any, minimum: float, maximum: float) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if isfinite(number) and minimum <= number <= maximum else None


def _temperature_delta(data: dict) -> float | None:
    nightly = _physiological_value(data.get("nightlyTemperatureCelsius"), 0, 60)
    baseline = _physiological_value(data.get("baselineTemperatureCelsius"), 0, 60)
    if nightly is not None and baseline is not None:
        return nightly - baseline
    return _physiological_value(
        _first_not_none(data.get("temperatureDeltaCelsius"), data.get("deltaCelsius")), -60, 60,
    )


def _extract_date_ref_from_point(pt: Dict[str, Any], field_key: str) -> Optional[str]:
    """Extrai data civil YYYY-MM-DD canônica (camelCase/Daily/Sleep end/RollUp)."""
    data_obj = _extract_data_obj(pt, field_key)
    interval = (data_obj.get("interval") if isinstance(data_obj.get("interval"), dict) else None) or (
        pt.get("interval") if isinstance(pt.get("interval"), dict) else {}
    )
    sample_time = (data_obj.get("sampleTime") if isinstance(data_obj.get("sampleTime"), dict) else None) or (
        pt.get("sampleTime") if isinstance(pt.get("sampleTime"), dict) else {}
    )

    is_sleep = bool(
        (field_key and field_key.lower().replace("_", "-") in ("sleep", "sleep-session"))
        or isinstance(pt.get("sleep"), dict)
    )
    if is_sleep:
        local_end = _sleep_local_end(interval)
        for candidate in (
            _date_str_from_civil_obj(interval.get("civilEndTime")),
            local_end.date().isoformat() if local_end else None,
            _date_str_from_ts_val(interval.get("endTime")),
            _date_str_from_ts_val(pt.get("endTime")),
            _date_str_from_ts_val(data_obj.get("endTime")),
            _date_str_from_civil_obj(interval.get("civilStartTime")),
            _date_str_from_ts_val(interval.get("startTime")),
            _date_str_from_ts_val(pt.get("startTime")),
            _date_str_from_ts_val(data_obj.get("startTime")),
        ):
            if candidate:
                return candidate
        return None

    # 1. Objeto `date` direto (DailyRestingHeartRate, DailyHeartRateVariability, DailyVO2Max, etc.)
    for direct_date in (data_obj.get("date"), pt.get("date")):
        if isinstance(direct_date, dict):
            parsed = _date_str_from_civil_obj(direct_date)
            if parsed:
                return parsed
        elif isinstance(direct_date, str) and len(direct_date) >= 10:
            return direct_date[:10]

    # 2. civilTime / localTime de Sample ou civilStartTime de DailyRollupDataPoint / Interval
    for civil_candidate in (
        sample_time.get("civilTime"),
        sample_time.get("localTime"),
        data_obj.get("civilTime"),
        pt.get("civilStartTime"),
        interval.get("civilStartTime"),
    ):
        parsed = _date_str_from_civil_obj(civil_candidate)
        if parsed:
            return parsed

    # 3. physicalTime / localTime string / startTime / endTime / recordedAt
    for ts_candidate in (
        sample_time.get("physicalTime"),
        sample_time.get("localTime"),
        interval.get("startTime"),
        pt.get("startTime"),
        pt.get("endTime"),
        data_obj.get("startTime"),
        pt.get("recordedAt"),
    ):
        parsed = _date_str_from_ts_val(ts_candidate)
        if parsed:
            return parsed

    return None


def _parse_sleep_session(pt: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Extrai duração, estágios e horários de uma sessão Sleep v4 (com fallback legado)."""
    sleep_data = _extract_data_obj(pt, "sleep")
    if not sleep_data:
        return None

    metadata = sleep_data.get("metadata") if isinstance(sleep_data.get("metadata"), dict) else {}
    main_sleep = bool(metadata.get("mainSleep", False))
    is_nap = bool(metadata.get("nap", False))

    interval = (sleep_data.get("interval") if isinstance(sleep_data.get("interval"), dict) else None) or (
        pt.get("interval") if isinstance(pt.get("interval"), dict) else {}
    )
    sleep_start = _format_civil_or_iso(interval.get("civilStartTime"), interval.get("startTime") or pt.get("startTime"))
    sleep_end = _format_civil_or_iso(interval.get("civilEndTime"), interval.get("endTime") or pt.get("endTime"))

    summary = sleep_data.get("summary") if isinstance(sleep_data.get("summary"), dict) else {}
    raw_min = summary.get("minutesAsleep")
    if raw_min is None:
        stages = summary.get("stagesSummary")
        if isinstance(stages, list):
            totals = {}
            for stage in stages:
                if isinstance(stage, dict):
                    minutes = _physiological_value(stage.get("minutes"), 0, 1440)
                    if minutes is not None:
                        totals[str(stage.get("type") or "").upper()] = minutes
            if all(key in totals for key in ("LIGHT", "DEEP", "REM")):
                raw_min = sum(totals[key] for key in ("LIGHT", "DEEP", "REM"))
            elif "ASLEEP" in totals:
                raw_min = totals["ASLEEP"]
        legacy_stages = sleep_data.get("stages")
        if raw_min is None and isinstance(legacy_stages, dict):
            stages = [_physiological_value(legacy_stages.get(key), 0, 1440)
                      for key in ("lightMinutes", "deepMinutes", "remMinutes")]
            if all(value is not None for value in stages):
                raw_min = sum(stages)
    sleep_minutes: Optional[int] = None
    valid_minutes = _physiological_value(raw_min, 0, 1440)
    if valid_minutes is not None:
        sleep_minutes = int(round(valid_minutes))

    sleep_deep_min: Optional[int] = None
    sleep_rem_min: Optional[int] = None
    sleep_light_min: Optional[int] = None
    sleep_awake_min: Optional[int] = None

    stages_summary = summary.get("stagesSummary")
    stages_raw = sleep_data.get("stages")

    if isinstance(stages_summary, list) and stages_summary:
        stage_totals: Dict[str, int] = {}
        for item in stages_summary:
            if not isinstance(item, dict):
                continue
            s_type = str(item.get("type") or "").upper()
            s_mins = item.get("minutes")
            minutes = _physiological_value(s_mins, 0, 1440)
            if s_type and minutes is not None:
                stage_totals[s_type] = stage_totals.get(s_type, 0) + int(round(minutes))
        if "DEEP" in stage_totals:
            sleep_deep_min = stage_totals["DEEP"]
        if "REM" in stage_totals:
            sleep_rem_min = stage_totals["REM"]
        if "LIGHT" in stage_totals:
            sleep_light_min = stage_totals["LIGHT"]
        if "AWAKE" in stage_totals:
            sleep_awake_min = stage_totals["AWAKE"]
    elif isinstance(stages_raw, list) and stages_raw:
        stage_secs: Dict[str, float] = {}
        for seg in stages_raw:
            if not isinstance(seg, dict):
                continue
            s_type = str(seg.get("type") or "").upper()
            st_raw = seg.get("startTime")
            et_raw = seg.get("endTime")
            if not s_type or not isinstance(st_raw, str) or not isinstance(et_raw, str):
                continue
            try:
                st_dt = datetime.fromisoformat(st_raw.replace("Z", "+00:00"))
                et_dt = datetime.fromisoformat(et_raw.replace("Z", "+00:00"))
                dur_s = (et_dt - st_dt).total_seconds()
                if dur_s > 0:
                    stage_secs[s_type] = stage_secs.get(s_type, 0.0) + dur_s
            except ValueError:
                continue
        if "DEEP" in stage_secs:
            sleep_deep_min = int(round(stage_secs["DEEP"] / 60.0))
        if "REM" in stage_secs:
            sleep_rem_min = int(round(stage_secs["REM"] / 60.0))
        if "LIGHT" in stage_secs:
            sleep_light_min = int(round(stage_secs["LIGHT"] / 60.0))
        if "AWAKE" in stage_secs:
            sleep_awake_min = int(round(stage_secs["AWAKE"] / 60.0))
        if sleep_minutes is None:
            asleep_secs = (sum(stage_secs[key] for key in ("DEEP", "REM", "LIGHT"))
                           if all(key in stage_secs for key in ("DEEP", "REM", "LIGHT"))
                           else stage_secs.get("ASLEEP", 0.0))
            if 0 < asleep_secs <= 1440 * 60:
                sleep_minutes = int(round(asleep_secs / 60.0))
    elif isinstance(stages_raw, dict):
        if "deepMinutes" in stages_raw and stages_raw["deepMinutes"] is not None:
            sleep_deep_min = int(stages_raw["deepMinutes"])
        if "remMinutes" in stages_raw and stages_raw["remMinutes"] is not None:
            sleep_rem_min = int(stages_raw["remMinutes"])
        if "lightMinutes" in stages_raw and stages_raw["lightMinutes"] is not None:
            sleep_light_min = int(stages_raw["lightMinutes"])
        if "awakeMinutes" in stages_raw and stages_raw["awakeMinutes"] is not None:
            sleep_awake_min = int(stages_raw["awakeMinutes"])

    parsed: Dict[str, Any] = {
        "_is_main": main_sleep,
        "_is_nap": is_nap,
    }
    if sleep_minutes is not None:
        parsed["sleep_minutes"] = sleep_minutes
    if sleep_deep_min is not None:
        parsed["sleep_deep_min"] = sleep_deep_min
    if sleep_rem_min is not None:
        parsed["sleep_rem_min"] = sleep_rem_min
    if sleep_light_min is not None:
        parsed["sleep_light_min"] = sleep_light_min
    if sleep_awake_min is not None:
        parsed["sleep_awake_min"] = sleep_awake_min
    if sleep_start:
        parsed["sleep_start"] = sleep_start
    if sleep_end:
        parsed["sleep_end"] = sleep_end

    if len(parsed) <= 2:
        return None
    return parsed


def _extract_raw_value_and_unit(data_type: str, pt: Dict[str, Any]) -> Tuple[Any, Optional[str]]:
    """Extrai par (valor_numerico, unidade) de um DataPoint v4 ou DailyRollupDataPoint."""
    clean_dt = data_type.lower().strip().replace("_", "-")
    data_obj = _extract_data_obj(pt, clean_dt)

    if clean_dt == "steps":
        val = _first_not_none(data_obj.get("countSum"), data_obj.get("count"), data_obj.get("stepsCount"), pt.get("value"))
        return val, "count"
    if clean_dt == "heart-rate":
        val = _first_not_none(data_obj.get("beatsPerMinute"), data_obj.get("beatsPerMinuteAvg"), data_obj.get("bpm"), pt.get("value"))
        return val, "bpm"
    if clean_dt in ("daily-resting-heart-rate", "resting-heart-rate"):
        rhr_obj = data_obj or pt.get("dailyRestingHeartRate") or pt.get("daily_resting_heart_rate") or pt.get("restingHeartRate") or {}
        val = _first_not_none(rhr_obj.get("beatsPerMinute"), rhr_obj.get("bpm"), rhr_obj.get("value"), pt.get("value"))
        return val, "bpm"
    if clean_dt == "sleep":
        parsed_sleep = _parse_sleep_session(pt)
        val = parsed_sleep.get("sleep_minutes") if parsed_sleep and "sleep_minutes" in parsed_sleep else pt.get("value")
        return val, "minutes"
    if clean_dt in ("daily-oxygen-saturation", "oxygen-saturation"):
        spo2_obj = data_obj or pt.get("dailyOxygenSaturation") or pt.get("oxygenSaturation") or pt.get("oxygen_saturation") or {}
        val = _first_not_none(spo2_obj.get("averagePercentage"), spo2_obj.get("percentage"), pt.get("value"))
        return val, "percentage"
    if clean_dt == "weight":
        grams = _first_not_none(data_obj.get("weightGrams"), data_obj.get("weightGramsAvg"))
        if grams is not None:
            val = float(grams) / 1000.0
        else:
            val = _first_not_none(data_obj.get("kilograms"), pt.get("value"))
        return val, "kg"
    if clean_dt == "body-fat":
        val = _first_not_none(data_obj.get("percentage"), data_obj.get("bodyFatPercentageAvg"), data_obj.get("value"), pt.get("value"))
        return val, "percentage"
    if clean_dt in ("daily-heart-rate-variability", "heart-rate-variability"):
        hrv_obj = data_obj or pt.get("dailyHeartRateVariability") or pt.get("heartRateVariability") or pt.get("heart_rate_variability") or {}
        val = _first_not_none(
            hrv_obj.get("averageHeartRateVariabilityMilliseconds"),
            hrv_obj.get("rootMeanSquareOfSuccessiveDifferencesMilliseconds"),
            hrv_obj.get("rmssdMs"),
            pt.get("value"),
        )
        return val, "rmssd_ms"
    if clean_dt in ("daily-respiratory-rate", "respiratory-rate-sleep-summary", "respiratory-rate"):
        rr_obj = data_obj or pt.get("dailyRespiratoryRate") or pt.get("respiratoryRateSleepSummary") or pt.get("respiratoryRate") or {}
        full_stats = rr_obj.get("fullSleepStats") if isinstance(rr_obj.get("fullSleepStats"), dict) else {}
        val = _first_not_none(rr_obj.get("breathsPerMinute"), full_stats.get("breathsPerMinute"), pt.get("value"))
        return val, "rpm"
    if clean_dt == "daily-sleep-temperature-derivations":
        return _temperature_delta(data_obj), "celsius"
    if clean_dt in ("daily-vo2-max", "vo2-max", "run-vo2-max"):
        vo2_obj = data_obj or pt.get("dailyVo2Max") or pt.get("vo2Max") or pt.get("runVo2Max") or {}
        val = _first_not_none(vo2_obj.get("vo2Max"), vo2_obj.get("runVo2Max"), pt.get("value"))
        return val, "ml/kg/min"
    if clean_dt in ("active-energy-burned", "total-calories", "basal-energy-burned"):
        val = _first_not_none(data_obj.get("kcalSum"), data_obj.get("kcal"), data_obj.get("caloriesKcal"), pt.get("value"))
        return val, "kilocalories"
    if clean_dt == "active-zone-minutes":
        val = _first_not_none(data_obj.get("minutes"), pt.get("value"))
        return val, "minutes"
    return pt.get("value"), None


def _physical_measurement_time(pt: dict, data_obj: dict, interval: dict) -> str | None:
    sample = data_obj.get("sampleTime") or pt.get("sampleTime") or {}
    for value in (sample, interval.get("endTime"), pt.get("endTime"), interval.get("startTime"), pt.get("startTime")):
        physical = value.get("physicalTime") if isinstance(value, dict) else value
        if (stamp := measurement_time(physical)) is not None:
            return datetime.fromisoformat(stamp).isoformat()
    return None


def _build_raw_point(data_type: str, pt: Dict[str, Any], provider: str = "google_health") -> Dict[str, Any]:
    """
    Extrai e normaliza campos mínimos para persistência na camada raw health_data_points.
    Suporta DataPoint.name / ReconciledDataPoint.dataPointName e hash SHA-256 determinístico (P1.5).
    """
    primary_ds = (pt.get("primaryDataPoint") or {}).get("dataSource") if isinstance(pt.get("primaryDataPoint"), dict) else None
    ds = (pt.get("dataSource") if isinstance(pt.get("dataSource"), dict) else None) or (primary_ds if isinstance(primary_ds, dict) else {})
    ds_app = ds.get("application") if isinstance(ds.get("application"), dict) else {}
    ds_dev = ds.get("device") if isinstance(ds.get("device"), dict) else {}
    source_val = (
        ds.get("platform")
        or ds_app.get("packageName")
        or ds_dev.get("displayName")
        or ds_dev.get("manufacturer")
        or pt.get("source")
        or "GoogleHealthAPI"
    )

    data_obj = _extract_data_obj(pt, data_type)
    interval = (data_obj.get("interval") if isinstance(data_obj.get("interval"), dict) else None) or (
        pt.get("interval") if isinstance(pt.get("interval"), dict) else {}
    )

    # Extração de tempos
    parsed_iso = _physical_measurement_time(pt, data_obj, interval)
    date_ref = _extract_date_ref_from_point(pt, data_type)
    sample = data_obj.get("sampleTime") or pt.get("sampleTime") or {}
    sample_civil = sample.get("civilTime") if isinstance(sample, dict) else None

    raw_start = interval.get("startTime")
    raw_end = interval.get("endTime")
    start = (
        pt.get("startTime")
        or (raw_start.get("physicalTime") if isinstance(raw_start, dict) else raw_start if isinstance(raw_start, str) else None)
        or _format_civil_or_iso(interval.get("civilStartTime") or pt.get("civilStartTime"), None)
    )
    end = (
        pt.get("endTime")
        or (raw_end.get("physicalTime") if isinstance(raw_end, dict) else raw_end if isinstance(raw_end, str) else None)
        or _format_civil_or_iso(interval.get("civilEndTime") or pt.get("civilEndTime"), None)
    )
    st_val = start or parsed_iso or _format_civil_or_iso(sample_civil, None) or date_ref
    et_val = end or parsed_iso or _format_civil_or_iso(sample_civil, None) or date_ref
    rec_at = pt.get("recordedAt") or parsed_iso or st_val or date_ref

    val, unit = _extract_raw_value_and_unit(data_type, pt)
    val_float = None
    if val is not None:
        try:
            val_float = float(val)
        except Exception:
            pass

    # ID estável oficial v4 (DataPoint.name / ReconciledDataPoint.dataPointName) ou hash SHA-256
    pt_id = pt.get("id") or pt.get("dataPointId") or pt.get("name") or pt.get("dataPointName")
    if not pt_id:
        # Preserve the identity of points archived by the previous parser,
        # even when its time fallback was only a civil date.
        legacy_time = parse_point_timestamp_utc(pt, field_key=data_type)
        legacy_iso = legacy_time.isoformat() if legacy_time else date_ref
        pt_content = json.dumps(pt, sort_keys=True, default=str)
        seed = f"{provider}:{data_type}:{source_val}:{start or legacy_iso}:{end or legacy_iso}:{pt_content}"
        hash_digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()[:24]
        pt_id = f"{provider}_{data_type}_{hash_digest}"

    return {
        "id": str(pt_id),
        "provider": provider,
        "data_type": data_type,
        "source": str(source_val) if source_val else None,
        "start_time": str(st_val) if st_val else None,
        "end_time": str(et_val) if et_val else None,
        "recorded_at": str(rec_at) if rec_at else None,
        "value": val_float,
        "unit": unit,
        "raw_json": json.dumps(pt, default=str),
        "measured_at": parsed_iso,
    }


def _get_urlopen():
    import sys
    ingest = sys.modules.get("longevidade.ingestion.google_health_client")
    if ingest and hasattr(ingest, "urlopen"):
        return getattr(ingest, "urlopen")
    return urlopen


class GoogleHealthClient:
    """Cliente para a Google Health API v4 com suporte completo a payloads REST v4."""

    def __init__(
        self,
        credentials: Optional[GoogleHealthCredentials] = None,
        token_path: Optional[str | Path] = None,
    ):
        self.token_path = Path(token_path) if token_path else get_default_token_path()
        self.credentials = credentials or GoogleHealthCredentials.from_file(self.token_path)
        self.last_collected_raw_points: List[Dict[str, Any]] = []
        self.last_collected_metric_provenance: dict = {}

    def is_authenticated(self) -> bool:
        """Verifica se há credenciais válidas configuradas e sem exigência de reautenticação."""
        if not self.credentials:
            return False
        if self.credentials.reauthentication_required:
            return False
        return bool(self.credentials.access_token or self.credentials.refresh_token)

    def is_reauthentication_required(self) -> bool:
        """Verifica se a reautenticação é necessária."""
        if not self.credentials:
            return False
        return bool(self.credentials.reauthentication_required)

    def refresh_access_token(self) -> Tuple[bool, Optional[str]]:
        """Renova o token de acesso utilizando o refresh_token."""
        if not self.credentials or not self.credentials.refresh_token:
            return False, "Credenciais ausentes ou refresh_token não configurado."

        cid = self.credentials.client_id or os.environ.get("GOOGLE_HEALTH_CLIENT_ID")
        csecret = self.credentials.client_secret or os.environ.get("GOOGLE_HEALTH_CLIENT_SECRET")

        if not cid or not csecret:
            return False, "Client ID ou Client Secret ausentes para renovação."

        token_data = {
            "client_id": cid,
            "client_secret": csecret,
            "refresh_token": self.credentials.refresh_token,
            "grant_type": "refresh_token",
        }

        req = Request(
            GOOGLE_OAUTH_TOKEN_URL,
            data=urlencode(token_data).encode("utf-8"),
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )

        try:
            with _get_urlopen()(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                new_access_token = data.get("access_token")
                expires_in = data.get("expires_in", 3600)

                if not new_access_token:
                    return False, "access_token ausente na resposta de renovação."

                self.credentials.access_token = new_access_token
                self.credentials.expiry = datetime.now(timezone.utc) + timedelta(seconds=expires_in)
                self.credentials.reauthentication_required = False
                self.credentials.last_error = None
                self.credentials.save_to_file(self.token_path)
                return True, None
        except HTTPError as err:
            err_body = err.read().decode("utf-8", errors="ignore")
            if err.code in (400, 401) and "invalid_grant" in err_body:
                self.credentials.reauthentication_required = True
                self.credentials.last_error = "Sessão expirada ou consentimento revogado. Reautenticação necessária."
                self.credentials.save_to_file(self.token_path)
                return False, self.credentials.last_error
            return False, f"Falha HTTP {err.code} ao renovar token: {err_body}"
        except Exception as exc:
            return False, f"Erro inesperado ao renovar token: {exc}"

    def ensure_active_token(self) -> Tuple[bool, Optional[str]]:
        """Garante que há um token de acesso válido, renovando se expirado e migrando health_user_id se ausente."""
        if not self.is_authenticated():
            return False, "Credenciais ausentes ou reautenticação necessária."

        now = datetime.now(timezone.utc)
        # Renova se não houver access_token ou se expirar em menos de 60 segundos
        if (
            not self.credentials.access_token
            or (self.credentials.expiry and (self.credentials.expiry - now).total_seconds() < 60)
        ):
            if self.credentials.refresh_token:
                ok, err = self.refresh_access_token()
                if not ok:
                    return False, err
            elif not self.credentials.access_token:
                return False, "Token de acesso expirado e refresh_token ausente."

        # Migração transparente de usuários existentes (P0.2):
        # Se autenticado mas sem health_user_id, busca e persiste sem exigir novo consentimento
        if not self.credentials.health_user_id:
            try:
                self.get_identity()
            except Exception as exc:
                logger.debug("Tentativa de migração de healthUserId em ensure_active_token falhou: %s", exc)

        return True, None

    def get_identity(self, access_token: Optional[str] = None) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """
        Executa GET https://health.googleapis.com/v4/users/me/identity (P0.1).
        Retorna dicionário contendo healthUserId e metadados, ou (None, erro).
        Atualiza e persiste health_user_id nas credenciais se disponíveis.
        """
        token = access_token
        if not token:
            if not self.credentials:
                return None, "Não autenticado no Google Health."
            if not self.credentials.access_token or (
                self.credentials.expiry
                and (self.credentials.expiry - datetime.now(timezone.utc)).total_seconds() < 30
            ):
                if self.credentials.refresh_token:
                    self.refresh_access_token()
            token = self.credentials.access_token

        if not token:
            return None, "Token de acesso ausente para obter identidade."

        url = f"{GOOGLE_HEALTH_BASE_URL}/users/me/identity"
        max_retries = 3
        base_delay = 1.0

        for attempt in range(max_retries + 1):
            req = Request(
                url,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Accept": "application/json",
                },
                method="GET",
            )
            try:
                with _get_urlopen()(req, timeout=20) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                    h_uid = data.get("healthUserId")
                    if self.credentials and h_uid:
                        self.credentials.health_user_id = h_uid
                        if self.token_path:
                            try:
                                self.credentials.save_to_file(self.token_path)
                            except Exception as save_err:
                                logger.warning("Falha ao persistir health_user_id: %s", save_err)
                    return data, None
            except HTTPError as err:
                err_body = err.read().decode("utf-8", errors="ignore")
                if err.code == 401 and not access_token and self.credentials and self.credentials.refresh_token:
                    ref_ok, _ = self.refresh_access_token()
                    if ref_ok and self.credentials:
                        token = self.credentials.access_token
                        continue
                if err.code == 403:
                    if "MISSING_OAUTH_SCOPE" in err_body or "ACCESS_TOKEN_SCOPE_INSUFFICIENT" in err_body:
                        return None, f"HTTP 403 MISSING_OAUTH_SCOPE: {err_body}"
                    return None, f"HTTP 403 (Permissão negada / Escopo não autorizado): {err_body}"
                if err.code in (429, 500, 502, 503, 504) and attempt < max_retries:
                    jitter = random.uniform(0.1, 0.4)
                    sleep_time = (base_delay * (2 ** attempt)) + jitter
                    pytime.sleep(sleep_time)
                    continue
                return None, f"HTTP {err.code}: {err_body}"
            except Exception as exc:
                if attempt < max_retries:
                    pytime.sleep(base_delay * (attempt + 1))
                    continue
                return None, str(exc)

        return None, "Limite de tentativas excedido na Google Health API ao obter identidade."

    def _resolve_cloud_platform_token(self, explicit_token: Optional[str] = None) -> Optional[str]:
        """Resolve token OAuth com escopo cloud-platform para gerenciar projects/*/subscribers/*."""
        if explicit_token and str(explicit_token).strip():
            return str(explicit_token).strip()

        env_token = os.environ.get("GOOGLE_HEALTH_CLOUD_TOKEN")
        if env_token and env_token.strip():
            return env_token.strip()

        sa_path = os.environ.get("GOOGLE_HEALTH_SERVICE_ACCOUNT_FILE") or os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
        if sa_path and Path(sa_path).is_file():
            try:
                from google.oauth2 import service_account  # type: ignore
                from google.auth.transport.requests import Request as GoogleAuthRequest  # type: ignore

                sa_creds = service_account.Credentials.from_service_account_file(
                    sa_path,
                    scopes=["https://www.googleapis.com/auth/cloud-platform"],
                )
                sa_creds.refresh(GoogleAuthRequest())
                if sa_creds.token:
                    return str(sa_creds.token)
            except Exception as exc:
                logger.warning("Falha ao obter token cloud-platform da service account: %s", exc)

        return None

    @staticmethod
    def _format_403_error(url: str, err_body: str) -> str:
        """Formata erro 403 diferenciando MISSING_OAUTH_SCOPE e IAM de subscribers."""
        if "MISSING_OAUTH_SCOPE" in err_body or "ACCESS_TOKEN_SCOPE_INSUFFICIENT" in err_body:
            return f"HTTP 403 MISSING_OAUTH_SCOPE: {err_body}"
        if "/projects/" in url and "/subscribers" in url:
            return (
                "HTTP 403 PERMISSION_DENIED (Operações de subscriber exigem escopo "
                "https://www.googleapis.com/auth/cloud-platform e permissões IAM health.subscribers.*): "
                f"{err_body}"
            )
        return f"HTTP 403 (Permissão negada / Escopo não autorizado): {err_body}"

    def _get_json(
        self,
        url: str,
        params: Optional[Dict[str, Any]] = None,
        max_retries: int = 3,
        base_delay: float = 1.0,
        auth_token: Optional[str] = None,
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """Executa requisição GET autenticada com retry exponencial, jitter e renovação de token."""
        token = auth_token or (self.credentials.access_token if self.credentials else None)
        if not token:
            return None, "Não autenticado no Google Health."

        full_url = url
        if params:
            full_url = f"{url}?{urlencode(params, quote_via=quote)}"

        for attempt in range(max_retries + 1):
            req = Request(
                full_url,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Accept": "application/json",
                },
                method="GET",
            )

            try:
                with _get_urlopen()(req, timeout=20) as resp:
                    return json.loads(resp.read().decode("utf-8")), None
            except HTTPError as err:
                if err.code == 401 and auth_token is None and self.credentials and self.credentials.refresh_token:
                    ref_ok, _ = self.refresh_access_token()
                    if ref_ok and self.credentials and self.credentials.access_token:
                        token = self.credentials.access_token
                        continue
                if err.code == 403:
                    err_body = err.read().decode("utf-8", errors="ignore")
                    return None, self._format_403_error(url, err_body)
                if err.code in (429, 500, 502, 503, 504) and attempt < max_retries:
                    jitter = random.uniform(0.1, 0.4)
                    sleep_time = (base_delay * (2 ** attempt)) + jitter
                    pytime.sleep(sleep_time)
                    continue

                err_body = err.read().decode("utf-8", errors="ignore")
                if "ACCOUNT_NOT_LINKED" in err_body:
                    return None, "Conta Google não vinculada ao ecossistema Google Health. Certifique-se de que sua conta e dispositivos compatíveis estejam configurados no aplicativo Google Health."
                return None, f"HTTP {err.code}: {err_body}"
            except Exception as exc:
                if attempt < max_retries:
                    pytime.sleep(base_delay * (attempt + 1))
                    continue
                return None, str(exc)

        return None, "Limite de tentativas excedido na Google Health API."

    def _post_json(
        self,
        url: str,
        payload: Dict[str, Any],
        max_retries: int = 3,
        base_delay: float = 1.0,
        auth_token: Optional[str] = None,
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """Executa requisição POST JSON autenticada com retry exponencial, jitter e renovação de token."""
        token = auth_token or (self.credentials.access_token if self.credentials else None)
        if not token:
            return None, "Não autenticado no Google Health."

        post_data = json.dumps(payload).encode("utf-8")

        for attempt in range(max_retries + 1):
            req = Request(
                url,
                data=post_data,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
                method="POST",
            )

            try:
                with _get_urlopen()(req, timeout=25) as resp:
                    raw = resp.read().decode("utf-8")
                    return json.loads(raw) if raw else {}, None
            except HTTPError as err:
                if err.code == 401 and auth_token is None and self.credentials and self.credentials.refresh_token:
                    ref_ok, _ = self.refresh_access_token()
                    if ref_ok and self.credentials and self.credentials.access_token:
                        token = self.credentials.access_token
                        continue
                if err.code == 403:
                    err_body = err.read().decode("utf-8", errors="ignore")
                    return None, self._format_403_error(url, err_body)
                if err.code in (429, 500, 502, 503, 504) and attempt < max_retries:
                    jitter = random.uniform(0.1, 0.4)
                    sleep_time = (base_delay * (2 ** attempt)) + jitter
                    pytime.sleep(sleep_time)
                    continue

                err_body = err.read().decode("utf-8", errors="ignore")
                if "ACCOUNT_NOT_LINKED" in err_body:
                    return None, "Conta Google não vinculada ao ecossistema Google Health. Certifique-se de que sua conta e dispositivos compatíveis estejam configurados no aplicativo Google Health."
                return None, f"HTTP {err.code}: {err_body}"
            except Exception as exc:
                if attempt < max_retries:
                    pytime.sleep(base_delay * (attempt + 1))
                    continue
                return None, str(exc)

        return None, "Limite de tentativas excedido na Google Health API."

    def _patch_json(
        self,
        url: str,
        payload: Dict[str, Any],
        params: Optional[Dict[str, Any]] = None,
        max_retries: int = 3,
        base_delay: float = 1.0,
        auth_token: Optional[str] = None,
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """Executa requisição PATCH JSON autenticada."""
        token = auth_token or (self.credentials.access_token if self.credentials else None)
        if not token:
            return None, "Não autenticado no Google Health."

        full_url = url
        if params:
            full_url = f"{url}?{urlencode(params, quote_via=quote)}"

        post_data = json.dumps(payload).encode("utf-8")

        for attempt in range(max_retries + 1):
            req = Request(
                full_url,
                data=post_data,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
                method="PATCH",
            )
            try:
                with _get_urlopen()(req, timeout=25) as resp:
                    raw = resp.read().decode("utf-8")
                    return json.loads(raw) if raw else {}, None
            except HTTPError as err:
                if err.code == 401 and auth_token is None and self.credentials and self.credentials.refresh_token:
                    ref_ok, _ = self.refresh_access_token()
                    if ref_ok and self.credentials and self.credentials.access_token:
                        token = self.credentials.access_token
                        continue
                if err.code == 403:
                    err_body = err.read().decode("utf-8", errors="ignore")
                    return None, self._format_403_error(url, err_body)
                if err.code in (429, 500, 502, 503, 504) and attempt < max_retries:
                    jitter = random.uniform(0.1, 0.4)
                    sleep_time = (base_delay * (2 ** attempt)) + jitter
                    pytime.sleep(sleep_time)
                    continue
                err_body = err.read().decode("utf-8", errors="ignore")
                return None, f"HTTP {err.code}: {err_body}"
            except Exception as exc:
                if attempt < max_retries:
                    pytime.sleep(base_delay * (attempt + 1))
                    continue
                return None, str(exc)

        return None, "Limite de tentativas excedido na Google Health API."

    def _delete(
        self,
        url: str,
        params: Optional[Dict[str, Any]] = None,
        max_retries: int = 3,
        base_delay: float = 1.0,
        auth_token: Optional[str] = None,
    ) -> Tuple[bool, Optional[str]]:
        """Executa requisição DELETE autenticada."""
        token = auth_token or (self.credentials.access_token if self.credentials else None)
        if not token:
            return False, "Não autenticado no Google Health."

        full_url = url
        if params:
            full_url = f"{url}?{urlencode(params, quote_via=quote)}"

        for attempt in range(max_retries + 1):
            req = Request(
                full_url,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Accept": "application/json",
                },
                method="DELETE",
            )
            try:
                with _get_urlopen()(req, timeout=20) as resp:
                    return True, None
            except HTTPError as err:
                if err.code == 401 and auth_token is None and self.credentials and self.credentials.refresh_token:
                    ref_ok, _ = self.refresh_access_token()
                    if ref_ok and self.credentials and self.credentials.access_token:
                        token = self.credentials.access_token
                        continue
                if err.code == 403:
                    err_body = err.read().decode("utf-8", errors="ignore")
                    return False, self._format_403_error(url, err_body)
                if err.code in (429, 500, 502, 503, 504) and attempt < max_retries:
                    jitter = random.uniform(0.1, 0.4)
                    sleep_time = (base_delay * (2 ** attempt)) + jitter
                    pytime.sleep(sleep_time)
                    continue
                err_body = err.read().decode("utf-8", errors="ignore")
                return False, f"HTTP {err.code}: {err_body}"
            except Exception as exc:
                if attempt < max_retries:
                    pytime.sleep(base_delay * (attempt + 1))
                    continue
                return False, str(exc)

        return False, "Limite de tentativas excedido na Google Health API."

    def _resolve_project_number(
        self,
        project_number: Optional[str] = None,
        project_id: Optional[str] = None,
    ) -> Tuple[Optional[str], Optional[str]]:
        """
        Resolve o Google Cloud Project Number obrigatório para operações de subscriber na Google Health API v4.
        A documentação oficial exige o Project Number numérico da GCP (diferente de project ID e client_id).
        Retorna (project_number, None) ou (None, mensagem_de_erro).
        """
        candidate = project_number or project_id
        if candidate and str(candidate).strip():
            return str(candidate).strip(), None

        env_num = os.environ.get("GOOGLE_HEALTH_PROJECT_NUMBER")
        if env_num and env_num.strip():
            return env_num.strip(), None

        if self.credentials and getattr(self.credentials, "project_number", None) and str(self.credentials.project_number).strip():
            return str(self.credentials.project_number).strip(), None

        # Fallback legado para GOOGLE_HEALTH_PROJECT_ID se configurado explicitamente no ambiente
        env_proj = os.environ.get("GOOGLE_HEALTH_PROJECT_ID")
        if env_proj and env_proj.strip():
            return env_proj.strip(), None

        return None, (
            "GOOGLE_HEALTH_PROJECT_NUMBER é obrigatório para operações de subscriber na Google Health API v4. "
            "Defina a variável de ambiente GOOGLE_HEALTH_PROJECT_NUMBER ou informe project_number explicitamente."
        )

    def _resolve_project_id(self, project_id: Optional[str] = None) -> str:
        """Alias de compatibilidade retroativa para resolução de projeto."""
        proj, _ = self._resolve_project_number(project_id=project_id)
        return proj or "default-project"

    def _cloud_auth_kwargs(self, cloud_token: Optional[str] = None) -> Dict[str, Any]:
        """Retorna {'auth_token': token} somente quando houver token cloud-platform resolvido."""
        resolved = self._resolve_cloud_platform_token(cloud_token)
        return {"auth_token": resolved} if resolved else {}

    # ── Subscriber Lifecycle (P1.5) ─────────────────────────────────────
    def create_subscriber(
        self,
        endpoint_uri: str,
        subscriber_id: str = "longevidade-subscriber",
        project_number: Optional[str] = None,
        project_id: Optional[str] = None,
        endpoint_auth: Optional[str | Dict[str, Any]] = None,
        subscription_create_policy: str = "AUTOMATIC",
        data_types: Optional[List[str]] = None,
        subscriber_configs: Optional[List[Dict[str, Any]]] = None,
        cloud_token: Optional[str] = None,
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """
        Cria um recurso subscriber (projects/{project_number}/subscribers/{subscriber}) na Google Health API v4.
        
        Segue o contrato canônico oficial:
        {
          "endpointUri": "https://...",
          "subscriberConfigs": [
            {
              "dataTypes": ["steps", "distance", ...],
              "subscriptionCreatePolicy": "AUTOMATIC"
            }
          ],
          "endpointAuthorization": {
            "secret": "Bearer ..."
          }
        }
        """
        proj, err = self._resolve_project_number(project_number, project_id)
        if err:
            return None, err

        if subscriber_configs is not None:
            configs = subscriber_configs
        else:
            types = data_types or GoogleHealthDataTypeRegistry.get_webhook_supported_types()
            configs = [
                {
                    "dataTypes": list(types),
                    "subscriptionCreatePolicy": subscription_create_policy,
                }
            ]

        payload: Dict[str, Any] = {
            "endpointUri": endpoint_uri,
            "subscriberConfigs": configs,
        }

        if endpoint_auth:
            if isinstance(endpoint_auth, dict):
                payload["endpointAuthorization"] = endpoint_auth
            else:
                payload["endpointAuthorization"] = {"secret": str(endpoint_auth)}

        url = f"{GOOGLE_HEALTH_BASE_URL}/projects/{proj}/subscribers"
        params = {"subscriberId": subscriber_id}
        full_url = f"{url}?{urlencode(params, quote_via=quote)}"
        return self._post_json(full_url, payload, **self._cloud_auth_kwargs(cloud_token))

    def get_subscriber(
        self,
        subscriber_id: str = "longevidade-subscriber",
        project_number: Optional[str] = None,
        project_id: Optional[str] = None,
        cloud_token: Optional[str] = None,
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """Recupera metadados de um subscriber existente."""
        proj, err = self._resolve_project_number(project_number, project_id)
        if err:
            return None, err
        url = f"{GOOGLE_HEALTH_BASE_URL}/projects/{proj}/subscribers/{subscriber_id}"
        return self._get_json(url, **self._cloud_auth_kwargs(cloud_token))

    def list_subscribers(
        self,
        project_number: Optional[str] = None,
        project_id: Optional[str] = None,
        cloud_token: Optional[str] = None,
    ) -> Tuple[Optional[List[Dict[str, Any]]], Optional[str]]:
        """Lista os subscribers do projeto Google Cloud."""
        proj, err = self._resolve_project_number(project_number, project_id)
        if err:
            return None, err
        url = f"{GOOGLE_HEALTH_BASE_URL}/projects/{proj}/subscribers"
        data, err = self._get_json(url, **self._cloud_auth_kwargs(cloud_token))
        if err:
            return None, err
        return data.get("subscribers", []) if isinstance(data, dict) else [], None

    def update_subscriber(
        self,
        endpoint_uri: Optional[str] = None,
        subscriber_id: str = "longevidade-subscriber",
        project_number: Optional[str] = None,
        project_id: Optional[str] = None,
        endpoint_auth: Optional[str | Dict[str, Any]] = None,
        subscription_create_policy: Optional[str] = None,
        data_types: Optional[List[str]] = None,
        subscriber_configs: Optional[List[Dict[str, Any]]] = None,
        update_mask: Optional[str] = None,
        cloud_token: Optional[str] = None,
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """Atualiza a configuração de um subscriber existente (PATCH com updateMask automático)."""
        proj, err = self._resolve_project_number(project_number, project_id)
        if err:
            return None, err

        payload: Dict[str, Any] = {}
        if endpoint_uri:
            payload["endpointUri"] = endpoint_uri

        if subscriber_configs is not None:
            payload["subscriberConfigs"] = subscriber_configs
        elif data_types is not None or subscription_create_policy is not None:
            types = data_types or GoogleHealthDataTypeRegistry.get_webhook_supported_types()
            policy = subscription_create_policy or "AUTOMATIC"
            payload["subscriberConfigs"] = [
                {
                    "dataTypes": list(types),
                    "subscriptionCreatePolicy": policy,
                }
            ]

        if endpoint_auth:
            if isinstance(endpoint_auth, dict):
                payload["endpointAuthorization"] = endpoint_auth
            else:
                payload["endpointAuthorization"] = {"secret": str(endpoint_auth)}

        effective_mask = update_mask
        if effective_mask is None and payload:
            mask_fields = [f for f in ("endpointUri", "subscriberConfigs", "endpointAuthorization") if f in payload]
            if mask_fields:
                effective_mask = ",".join(mask_fields)

        url = f"{GOOGLE_HEALTH_BASE_URL}/projects/{proj}/subscribers/{subscriber_id}"
        params = {"updateMask": effective_mask} if effective_mask else None
        return self._patch_json(url, payload, params=params, **self._cloud_auth_kwargs(cloud_token))

    patch_subscriber = update_subscriber

    def delete_subscriber(
        self,
        subscriber_id: str = "longevidade-subscriber",
        project_number: Optional[str] = None,
        project_id: Optional[str] = None,
        cloud_token: Optional[str] = None,
    ) -> Tuple[bool, Optional[str]]:
        """Remove um subscriber cadastrado."""
        proj, err = self._resolve_project_number(project_number, project_id)
        if err:
            return False, err
        url = f"{GOOGLE_HEALTH_BASE_URL}/projects/{proj}/subscribers/{subscriber_id}"
        return self._delete(url, **self._cloud_auth_kwargs(cloud_token))

    # ── Subscription Lifecycle (P1.5) ───────────────────────────────────
    def create_subscription(
        self,
        data_type: str | List[str],
        subscription_id: str,
        health_user_id: Optional[str] = None,
        subscriber_id: str = "longevidade-subscriber",
        project_number: Optional[str] = None,
        project_id: Optional[str] = None,
        cloud_token: Optional[str] = None,
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """
        Cria manualmente uma subscription para um usuário específico (MANUAL subscriptions).
        
        Segue o contrato canônico oficial da Google Health API v4:
        {
          "user": "users/{healthUserId}",
          "dataTypes": [
            "users/{healthUserId}/dataTypes/{dataType}"
          ]
        }
        """
        proj, err = self._resolve_project_number(project_number, project_id)
        if err:
            return None, err

        h_uid = health_user_id or (self.credentials.health_user_id if self.credentials else None)
        if not h_uid:
            return None, (
                "health_user_id é obrigatório para CreateSubscription na Google Health API v4. "
                "Informe health_user_id ou certifique-se de que as credenciais do usuário contenham health_user_id."
            )

        clean_uid = h_uid.replace("users/", "").strip()
        user_resource = f"users/{clean_uid}"

        if isinstance(data_type, list):
            dt_list = data_type
        else:
            dt_list = [data_type]

        formatted_types = []
        for dt in dt_list:
            clean_dt = dt.split("/")[-1].strip()
            formatted_types.append(f"{user_resource}/dataTypes/{clean_dt}")

        payload = {
            "user": user_resource,
            "dataTypes": formatted_types,
        }

        url = f"{GOOGLE_HEALTH_BASE_URL}/projects/{proj}/subscribers/{subscriber_id}/subscriptions"
        params = {"subscriptionId": subscription_id}
        full_url = f"{url}?{urlencode(params, quote_via=quote)}"
        return self._post_json(full_url, payload, **self._cloud_auth_kwargs(cloud_token))

    def list_subscriptions(
        self,
        subscriber_id: str = "longevidade-subscriber",
        project_number: Optional[str] = None,
        project_id: Optional[str] = None,
        cloud_token: Optional[str] = None,
    ) -> Tuple[Optional[List[Dict[str, Any]]], Optional[str]]:
        """Lista as subscriptions vinculadas a um subscriber."""
        proj, err = self._resolve_project_number(project_number, project_id)
        if err:
            return None, err
        url = f"{GOOGLE_HEALTH_BASE_URL}/projects/{proj}/subscribers/{subscriber_id}/subscriptions"
        data, err = self._get_json(url, **self._cloud_auth_kwargs(cloud_token))
        if err:
            return None, err
        return data.get("subscriptions", []) if isinstance(data, dict) else [], None

    def delete_subscription(
        self,
        subscription_id: str,
        subscriber_id: str = "longevidade-subscriber",
        project_number: Optional[str] = None,
        project_id: Optional[str] = None,
        cloud_token: Optional[str] = None,
    ) -> Tuple[bool, Optional[str]]:
        """Remove uma subscription específica."""
        proj, err = self._resolve_project_number(project_number, project_id)
        if err:
            return False, err
        url = f"{GOOGLE_HEALTH_BASE_URL}/projects/{proj}/subscribers/{subscriber_id}/subscriptions/{subscription_id}"
        return self._delete(url, **self._cloud_auth_kwargs(cloud_token))

    build_server_filter = staticmethod(build_server_filter)

    @staticmethod
    def _civil_datetime_dict(dt: datetime) -> Dict[str, Any]:
        """Serializa datetime para o objeto CivilDateTime esperado por dailyRollUp."""
        return {
            "date": {"year": dt.year, "month": dt.month, "day": dt.day},
            "time": {
                "hours": dt.hour,
                "minutes": dt.minute,
                "seconds": dt.second,
                "nanos": dt.microsecond * 1000,
            },
        }

    def _post_rollup_paginated(
        self,
        url: str,
        base_body: Dict[str, Any],
    ) -> Tuple[List[Dict[str, Any]], Optional[str]]:
        """Executa POST paginado via nextPageToken para endpoints :rollUp e :dailyRollUp."""
        collected: List[Dict[str, Any]] = []
        next_page_token: Optional[str] = None

        while True:
            req_body = dict(base_body)
            if next_page_token:
                req_body["pageToken"] = next_page_token

            data, err = self._post_json(url, req_body)
            if err:
                return collected, err
            if not data:
                break

            aggs = data.get("rollupDataPoints", []) or data.get("aggregates", []) or data.get("dataPoints", [])
            collected.extend(aggs)

            next_page_token = data.get("nextPageToken")
            if not next_page_token:
                break

        return collected, None

    def fetch_data_points(
        self,
        data_type: str,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        page_size: int = 1000,
        chunk_days: Optional[int] = None,
        data_source_family: Optional[str] = None,
    ) -> Tuple[List[Dict[str, Any]], Optional[str]]:
        """Busca dataPoints com paginação e filtros opcionais de tempo e família de origem."""
        url = f"{GOOGLE_HEALTH_BASE_URL}/users/me/dataTypes/{data_type}/dataPoints"
        max_page_size = GoogleHealthDataTypeRegistry.get_max_page_size(data_type, default=10000)
        effective_page_size = max(1, min(int(page_size), max_page_size))
        params: Dict[str, Any] = {"pageSize": effective_page_size}
        if data_source_family and data_type not in ("sleep", "food", "food-measurement-unit"):
            params["dataSourceFamily"] = data_source_family

        try:
            server_filter = build_server_filter(start_time, end_time, data_type=data_type)
        except ValueError as exc:
            return [], str(exc)

        if server_filter:
            params["filter"] = server_filter

        all_points: List[Dict[str, Any]] = []
        next_page_token = None
        seen_page_tokens = set()

        while True:
            call_params = dict(params)
            if next_page_token:
                call_params["pageToken"] = next_page_token

            data, err = self._get_json(url, call_params)
            if err and ("INVALID_DATA_POINT_FILTER" in err or "INVALID_ARGUMENT" in err) and "filter" in call_params:
                logger.warning(
                    "Retentando listagem de %s sem o filtro temporal, com validação local (%s).",
                    data_type,
                    err,
                )
                fallback_params = dict(call_params)
                fallback_params.pop("filter", None)
                data, err = self._get_json(url, fallback_params)
                if not err:
                    params.pop("filter", None)

            if err:
                return all_points, err
            if (not isinstance(data, dict) or not isinstance(data.get("dataPoints", []), list)
                    or any(not isinstance(point, dict) for point in data.get("dataPoints", []))):
                return all_points, "Resposta inválida na listagem de dataPoints."

            points = data.get("dataPoints", [])
            for pt in points:
                if is_point_in_interval(pt, start_time, end_time, field_key=data_type):
                    all_points.append(pt)

            next_page_token = data.get("nextPageToken")
            if not next_page_token:
                break
            if not isinstance(next_page_token, str):
                return all_points, "Token inválido na paginação de dataPoints."
            if next_page_token in seen_page_tokens:
                return all_points, "Token repetido na paginação de dataPoints."
            seen_page_tokens.add(next_page_token)

        return all_points, None

    def list(
        self,
        data_type: str,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        page_size: int = 1000,
        data_source_family: Optional[str] = None,
    ) -> Tuple[List[Dict[str, Any]], Optional[str]]:
        """Listagem canônica de dataPoints (alias para fetch_data_points)."""
        source_filter = {"data_source_family": data_source_family} if data_source_family else {}
        return self.fetch_data_points(
            data_type,
            start_time=start_time,
            end_time=end_time,
            page_size=page_size,
            **source_filter,
        )

    def reconcile(
        self,
        data_type: str,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        data_source_family: Optional[str] = None,
        page_size: int = 1000,
    ) -> Tuple[List[Dict[str, Any]], Optional[str]]:
        """
        Busca dataPoints reconciliados pela Google Health API (P1.1).
        Suporta filtro temporal server-side e dataSourceFamily opcional.
        """
        url = f"{GOOGLE_HEALTH_BASE_URL}/users/me/dataTypes/{data_type}/dataPoints:reconcile"
        max_page_size = GoogleHealthDataTypeRegistry.get_max_page_size(data_type, default=10000)
        effective_page_size = max(1, min(int(page_size), max_page_size))
        params: Dict[str, Any] = {"pageSize": effective_page_size}

        try:
            server_filter = build_server_filter(start_time, end_time, data_type=data_type)
        except ValueError as exc:
            return [], str(exc)

        if server_filter:
            params["filter"] = server_filter

        if data_source_family:
            params["dataSourceFamily"] = data_source_family

        all_points: List[Dict[str, Any]] = []
        next_page_token = None

        while True:
            call_params = dict(params)
            if next_page_token:
                call_params["pageToken"] = next_page_token

            data, err = self._get_json(url, call_params)
            if err and ("INVALID_DATA_POINT_FILTER" in err or "INVALID_ARGUMENT" in err) and "filter" in call_params:
                logger.warning(
                    "Filtro server-side em reconcile rejeitado pela Google Health API para %s (%s). Retentando sem filtro com validação client-side.",
                    data_type,
                    err,
                )
                fallback_params = dict(call_params)
                fallback_params.pop("filter", None)
                data, err = self._get_json(url, fallback_params)
                if not err:
                    params.pop("filter", None)

            if err:
                return all_points, err
            if not data:
                break

            points = data.get("dataPoints", []) or data.get("reconciledDataPoints", [])
            for pt in points:
                if is_point_in_interval(pt, start_time, end_time, field_key=data_type):
                    all_points.append(pt)

            next_page_token = data.get("nextPageToken")
            if not next_page_token:
                break

        return all_points, None

    def roll_up(
        self,
        data_type: str,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        window_size: str = "3600s",
        data_source_family: Optional[str] = None,
        page_size: Optional[int] = None,
    ) -> Tuple[List[Dict[str, Any]], Optional[str]]:
        """
        Busca agregados/roll-up de dados da Google Health API via POST JSON (P1.2).
        Suporta duração Protobuf fracionária (ex: '3.5s'), paginação nextPageToken e chunking 14d/90d.
        """
        url = f"{GOOGLE_HEALTH_BASE_URL}/users/me/dataTypes/{data_type}/dataPoints:rollUp"

        if not window_size or not re.fullmatch(r"\d+(?:\.\d{1,9})?s", str(window_size)):
            return [], f"windowSize inválido: {window_size}. Deve ser formato em segundos (ex: '3600s')"
        if float(str(window_size)[:-1]) < 1.0:
            return [], "windowSize deve ser de pelo menos 1s"

        windows: List[Tuple[Optional[datetime], Optional[datetime]]]
        if start_time is not None and end_time is not None:
            st_utc = (start_time if start_time.tzinfo else start_time.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)
            et_utc = (end_time if end_time.tzinfo else end_time.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)
            if st_utc >= et_utc:
                return [], "start_time deve ser estritamente anterior a end_time"
            max_days = GoogleHealthDataTypeRegistry.get_max_rollup_days(data_type, default=90)
            max_span = timedelta(days=max_days)
            if (et_utc - st_utc) > max_span:
                windows = []
                cur = st_utc
                while cur < et_utc:
                    nxt = min(cur + max_span, et_utc)
                    windows.append((cur, nxt))
                    cur = nxt
            else:
                windows = [(start_time, end_time)]
        else:
            windows = [(start_time, end_time)]

        effective_page_size = max(1, min(int(page_size), 10000)) if page_size is not None else None
        all_aggs: List[Dict[str, Any]] = []

        for win_st, win_et in windows:
            body: Dict[str, Any] = {
                "windowSize": window_size,
            }
            if win_st is not None or win_et is not None:
                range_dict: Dict[str, Any] = {}
                if win_st is not None:
                    range_dict["startTime"] = format_rfc3339_utc(win_st)
                if win_et is not None:
                    range_dict["endTime"] = format_rfc3339_utc(win_et)
                body["range"] = range_dict
            if effective_page_size is not None:
                body["pageSize"] = effective_page_size
            if data_source_family:
                body["dataSourceFamily"] = data_source_family

            chunk_aggs, err = self._post_rollup_paginated(url, body)
            all_aggs.extend(chunk_aggs)
            if err:
                return all_aggs, err

        return all_aggs, None

    def daily_roll_up(
        self,
        data_type: str,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        window_size_days: int = 1,
        data_source_family: Optional[str] = None,
        page_size: Optional[int] = None,
        align_to_civil_days: bool = False,
    ) -> Tuple[List[Dict[str, Any]], Optional[str]]:
        """
        Busca roll-up diário para métricas agregadas da Google Health API via POST JSON (P1.3).
        Preserva a semântica de tempo civil (civilTime), paginação nextPageToken e chunking 14d/90d.
        """
        url = f"{GOOGLE_HEALTH_BASE_URL}/users/me/dataTypes/{data_type}/dataPoints:dailyRollUp"

        if window_size_days < 1:
            return [], "windowSizeDays deve ser de pelo menos 1 dia"

        if start_time is not None and end_time is not None:
            st_utc = (start_time if start_time.tzinfo else start_time.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)
            et_utc = (end_time if end_time.tzinfo else end_time.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)
            if st_utc >= et_utc:
                return [], "start_time deve ser estritamente anterior a end_time"

        st_eff = start_time
        et_eff = end_time
        if align_to_civil_days:
            if st_eff is not None:
                st_eff = datetime.combine(st_eff.date(), time.min, tzinfo=st_eff.tzinfo)
            if et_eff is not None:
                has_subday = (et_eff.hour, et_eff.minute, et_eff.second, et_eff.microsecond) != (0, 0, 0, 0)
                if has_subday or (st_eff is not None and et_eff.date() <= st_eff.date()):
                    et_eff = datetime.combine(et_eff.date() + timedelta(days=1), time.min, tzinfo=et_eff.tzinfo)

        windows: List[Tuple[Optional[datetime], Optional[datetime]]]
        if st_eff is not None and et_eff is not None:
            st_eff_utc = (st_eff if st_eff.tzinfo else st_eff.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)
            et_eff_utc = (et_eff if et_eff.tzinfo else et_eff.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)
            max_days = GoogleHealthDataTypeRegistry.get_max_rollup_days(data_type, default=90)
            if (et_eff_utc - st_eff_utc) > timedelta(days=max_days):
                step_days = max(window_size_days, (max_days // window_size_days) * window_size_days)
                step_delta = timedelta(days=step_days)
                windows = []
                cur = st_eff
                while True:
                    cur_utc = (cur if cur.tzinfo else cur.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)
                    if cur_utc >= et_eff_utc:
                        break
                    nxt = cur + step_delta
                    nxt_utc = (nxt if nxt.tzinfo else nxt.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)
                    win_end = et_eff if nxt_utc > et_eff_utc else nxt
                    windows.append((cur, win_end))
                    cur = win_end
            else:
                windows = [(st_eff, et_eff)]
        else:
            windows = [(st_eff, et_eff)]

        effective_page_size: Optional[int] = None
        if page_size is not None:
            max_daily_ps = GoogleHealthDataTypeRegistry.get_max_daily_rollup_page_size(data_type, default=90)
            effective_page_size = max(1, min(int(page_size), max_daily_ps))

        all_aggs: List[Dict[str, Any]] = []

        for win_st, win_et in windows:
            body: Dict[str, Any] = {
                "windowSizeDays": window_size_days,
            }
            if win_st is not None or win_et is not None:
                range_dict: Dict[str, Any] = {}
                if win_st is not None:
                    range_dict["start"] = self._civil_datetime_dict(win_st)
                if win_et is not None:
                    range_dict["end"] = self._civil_datetime_dict(win_et)
                body["range"] = range_dict
            if effective_page_size is not None:
                body["pageSize"] = effective_page_size
            if data_source_family:
                body["dataSourceFamily"] = data_source_family

            chunk_aggs, err = self._post_rollup_paginated(url, body)
            all_aggs.extend(chunk_aggs)
            if err:
                return all_aggs, err

        return all_aggs, None

    def _fetch_first_available_type(
        self,
        candidates: List[Tuple[str, datetime]],
        start_time: datetime,
        types_to_fetch: set[str],
    ) -> Tuple[List[Dict[str, Any]], Optional[str], Optional[str], Optional[str]]:
        """Consulta em ordem os data types autorizados até obter pontos ou registrar falha."""
        filtered = [(dt_name, dt_end) for dt_name, dt_end in candidates if dt_name in types_to_fetch]
        if not filtered:
            return [], None, None, None

        any_succeeded = False
        last_err: Optional[str] = None
        last_err_dt: Optional[str] = None
        for dt_name, dt_end in filtered:
            pts, err = self.fetch_data_points(dt_name, start_time=start_time, end_time=dt_end)
            if err:
                last_err = err
                last_err_dt = dt_name
                continue
            any_succeeded = True
            if pts:
                return pts, dt_name, None, None

        if not any_succeeded and last_err:
            return [], None, last_err_dt, last_err
        return [], None, None, None

    def fetch_daily_metrics_summary(
        self,
        days: int = 30,
        selected_types: Optional[List[str]] = None,
        prefer_rollup: bool = False,
        include_extended_types: bool = False,
    ) -> Tuple[List[Dict[str, Any]], List[str]]:
        """Coleta e agrega métricas diárias com parsers v4, deduplicação por dailyRollUp e camada raw."""
        now = datetime.now(timezone.utc)
        start_time = now - timedelta(days=days)
        daily_end_time = datetime.combine(now.date() + timedelta(days=1), time.min, tzinfo=timezone.utc)
        errors: List[str] = []

        daily_map: Dict[str, Dict[str, Any]] = {}

        def ensure_day(d_str: str) -> Dict[str, Any]:
            if d_str not in daily_map:
                daily_map[d_str] = {
                    "date_ref": d_str,
                    "source": "GoogleHealthAPI",
                    "source_platform": "GoogleHealth_v4",
                    "provider": "google_health",
                }
            return daily_map[d_str]

        contributions: dict[tuple[str, str], list[dict[str, Any]]] = {}
        sleep_sessions: dict[str, dict] = {}
        seen: set[str] = set()

        def register(data_type: str, point: dict, *, rollup: bool = False) -> dict | None:
            raw = _build_raw_point(data_type, point)
            if rollup:
                day = _extract_date_ref_from_point(point, data_type)
                if day:
                    # A daily rollup is a window, not a named individual data point.
                    raw["id"] = f"google-rollup:{data_type}:{day}"
            if raw["id"] in seen:
                return None
            seen.add(raw["id"])
            raw_points_collected.append(raw)
            primary = point.get("primaryDataPoint")
            primary = primary if isinstance(primary, dict) else {}
            source = point.get("dataSource") or primary.get("dataSource") or {}
            source = source if isinstance(source, dict) else {}
            device = source.get("device")
            device = device if isinstance(device, dict) else {}
            label = device.get("displayName") or device.get("model")
            app = source.get("application")
            app = app if isinstance(app, dict) else {}
            stream = tuple(str(value or "") for value in (
                label, device.get("manufacturer"), device.get("formFactor"), source.get("platform"), app.get("packageName")
            ))
            return {
                "id": raw["id"],
                "measured_at": measurement_time(raw["measured_at"]),
                "start_time": measurement_time(raw["start_time"]),
                "end_time": measurement_time(raw["end_time"]),
                "device_id": label if isinstance(label, str) and label else None,
                "stream": stream,
                "method": f"google_health_v4:{data_type}" + (":daily_rollup" if rollup else ""),
            }

        def note(day: str, raw: dict, *keys: str) -> None:
            for key in keys:
                contributions.setdefault((day, key), []).append(raw)

        def point_order(raw: dict) -> tuple[str, str]:
            return raw["measured_at"] or "", raw["id"]

        def select_stream(observations: list[tuple[float, dict]]) -> list[tuple[float, dict]]:
            streams: dict[tuple, list[tuple[float, dict]]] = {}
            for observation in observations:
                streams.setdefault(observation[1]["stream"], []).append(observation)
            return max(streams.values(), key=lambda group: (len(group), max(point_order(x[1]) for x in group)))

        def fetch_candidates(candidates: list[tuple[str, datetime]]):
            # A valid daily record takes precedence only for its own date.
            for data_type, end in candidates:
                if data_type not in types_to_fetch:
                    continue
                points, error = self.fetch_data_points(data_type, start_time=start_time, end_time=end)
                if error:
                    errors.append(f"{data_type}: {error}")
                else:
                    yield data_type, points

        def belongs_to_sleep(day: str, raw: dict) -> bool:
            session = sleep_sessions.get(day)
            if session is None:
                return True
            start, end, stamp = session["start_time"], session["end_time"], raw["measured_at"]
            if not start or not end or not stamp or not start <= stamp <= end:
                return False
            # Compare known source attributes without assuming that absent metadata matches.
            return all(not left or not right or left == right
                       for left, right in zip(session["stream"], raw["stream"]))

        def sleep_reference(day: str, raw: dict) -> str | None:
            # A sample before midnight belongs to the following wake date when
            # its physical timestamp falls inside that session.
            civil_day = date.fromisoformat(day)
            for offset in (0, 1, -1):
                candidate = (civil_day + timedelta(days=offset)).isoformat()
                if candidate in sleep_sessions and belongs_to_sleep(candidate, raw):
                    return candidate
            return None if day in sleep_sessions else day

        def select(day: str, key: str, value: float, raw: dict) -> None:
            prior = contributions.get((day, key))
            if not prior or point_order(raw) > point_order(prior[0]):
                ensure_day(day)[key] = value
                contributions[(day, key)] = [raw]

        for i in range(days + 1):
            ensure_day((now - timedelta(days=i)).strftime("%Y-%m-%d"))

        if selected_types:
            candidate_types = set(selected_types)
        else:
            candidate_types = {
                "steps",
                "heart-rate",
                "daily-resting-heart-rate",
                "sleep",
                "weight",
                "body-fat",
                "daily-oxygen-saturation",
                "oxygen-saturation",
                "daily-heart-rate-variability",
                "heart-rate-variability",
                "daily-respiratory-rate",
                "respiratory-rate-sleep-summary",
                "daily-sleep-temperature-derivations",
            }
            if include_extended_types:
                candidate_types.update({
                    "active-energy-burned",
                    "total-calories",
                    "daily-vo2-max",
                    "vo2-max",
                    "run-vo2-max",
                })

        # Filtrar tipos autorizados pelo usuário (Consentimento Parcial)
        authorized_scopes = set(self.credentials.scopes or []) if self.credentials else set()
        if authorized_scopes:
            types_to_fetch = set(GoogleHealthDataTypeRegistry.filter_types_by_scopes(candidate_types, authorized_scopes))
        else:
            types_to_fetch = candidate_types

        raw_points_collected: List[Dict[str, Any]] = []

        # 1. Passos (steps) — prioriza dailyRollUp quando prefer_rollup=True para deduplicar múltiplas fontes
        if "steps" in types_to_fetch:
            steps_from_rollup = False
            if prefer_rollup:
                rollup_steps, r_err = self.daily_roll_up(
                    "steps",
                    start_time=start_time,
                    end_time=now,
                    align_to_civil_days=True,
                )
                if not r_err and rollup_steps:
                    for pt in rollup_steps:
                        raw = register("steps", pt, rollup=True)
                        if raw is None:
                            continue
                        st = _extract_date_ref_from_point(pt, "steps")
                        s_obj = _extract_data_obj(pt, "steps")
                        val = _first_not_none(s_obj.get("countSum"), s_obj.get("count"), s_obj.get("stepsCount"), pt.get("value"))
                        if st and val is not None:
                            select(st, "steps", int(round(float(val))), raw)
                            steps_from_rollup = True

            if not steps_from_rollup:
                steps_points, err = self.fetch_data_points("steps", start_time=start_time, end_time=now)
                if err:
                    errors.append(f"steps: {err}")
                else:
                    by_device: dict[str, dict[tuple[str, ...], list[tuple[dict, int]]]] = {}
                    for pt in steps_points:
                        raw = register("steps", pt)
                        if raw is None:
                            continue
                        st = _extract_date_ref_from_point(pt, "steps")
                        s_obj = _extract_data_obj(pt, "steps")
                        val = _first_not_none(s_obj.get("count"), s_obj.get("countSum"), s_obj.get("stepsCount"), pt.get("value"))
                        if st and st in daily_map and val is not None:
                            group = raw["stream"]
                            by_device.setdefault(st, {}).setdefault(group, []).append((raw, int(round(float(val)))))
                    for day, groups in by_device.items():
                        _, samples = max(groups.items(), key=lambda pair: (len(pair[1]), any(pair[0]), pair[0]))
                        daily_map[day]["steps"] = sum(value for _, value in samples)
                        for point, _ in samples:
                            note(day, point, "steps")

        # 1b. Calorias (total-calories / active-energy-burned)
        if "total-calories" in types_to_fetch or "active-energy-burned" in types_to_fetch:
            cal_populated = False
            tc_err: Optional[str] = None
            if "total-calories" in types_to_fetch:
                tc_pts, tc_err = self.daily_roll_up(
                    "total-calories",
                    start_time=start_time,
                    end_time=now,
                    align_to_civil_days=True,
                )
                if not tc_err and tc_pts:
                    for pt in tc_pts:
                        raw = register("total-calories", pt, rollup=True)
                        if raw is None:
                            continue
                        st = _extract_date_ref_from_point(pt, "total-calories")
                        tc_obj = _extract_data_obj(pt, "total-calories")
                        kcal = _first_not_none(tc_obj.get("kcalSum"), tc_obj.get("kcal"), pt.get("value"))
                        if st and kcal is not None:
                            select(st, "calories", int(round(float(kcal))), raw)
                            cal_populated = True

            if not cal_populated and "active-energy-burned" in types_to_fetch:
                ae_from_rollup = False
                if prefer_rollup:
                    ae_pts, ae_r_err = self.daily_roll_up(
                        "active-energy-burned",
                        start_time=start_time,
                        end_time=now,
                        align_to_civil_days=True,
                    )
                    if not ae_r_err and ae_pts:
                        for pt in ae_pts:
                            raw = register("active-energy-burned", pt, rollup=True)
                            if raw is None:
                                continue
                            st = _extract_date_ref_from_point(pt, "active-energy-burned")
                            ae_obj = _extract_data_obj(pt, "active-energy-burned")
                            kcal = _first_not_none(ae_obj.get("kcalSum"), ae_obj.get("kcal"), ae_obj.get("caloriesKcal"), pt.get("value"))
                            if st and kcal is not None:
                                select(st, "calories", int(round(float(kcal))), raw)
                                ae_from_rollup = True
                                cal_populated = True

                if not ae_from_rollup:
                    ae_points, ae_err = self.fetch_data_points("active-energy-burned", start_time=start_time, end_time=now)
                    if ae_err:
                        errors.append(f"active-energy-burned: {ae_err}")
                    else:
                        ae_values: Dict[str, list[float]] = {}
                        for pt in ae_points:
                            raw = register("active-energy-burned", pt)
                            if raw is None:
                                continue
                            st = _extract_date_ref_from_point(pt, "active-energy-burned")
                            ae_obj = _extract_data_obj(pt, "active-energy-burned")
                            kcal = _first_not_none(ae_obj.get("kcal"), ae_obj.get("caloriesKcal"), pt.get("value"))
                            if st and kcal is not None:
                                ae_values.setdefault(st, []).append(float(kcal))
                                note(st, raw, "calories")
                        for d_str, values in ae_values.items():
                            ensure_day(d_str)["calories"] = int(round(fsum(values)))
                            cal_populated = True
            elif not cal_populated and tc_err and "active-energy-burned" not in types_to_fetch:
                errors.append(f"total-calories: {tc_err}")

        # 2. Frequência Cardíaca (heart-rate) — nunca preenche rhr_bpm (P1.5)
        if "heart-rate" in types_to_fetch:
            hr_from_rollup = False
            if prefer_rollup:
                rollup_hr, r_hr_err = self.daily_roll_up(
                    "heart-rate",
                    start_time=start_time,
                    end_time=now,
                    align_to_civil_days=True,
                )
                if not r_hr_err and rollup_hr:
                    for pt in rollup_hr:
                        raw = register("heart-rate", pt, rollup=True)
                        if raw is None:
                            continue
                        st = _extract_date_ref_from_point(pt, "heart-rate")
                        hr_obj = _extract_data_obj(pt, "heart-rate")
                        avg_bpm = hr_obj.get("beatsPerMinuteAvg")
                        max_bpm = hr_obj.get("beatsPerMinuteMax")
                        if st and (avg_bpm is not None or max_bpm is not None):
                            if avg_bpm is not None:
                                select(st, "avg_hr_bpm", round(float(avg_bpm), 1), raw)
                            if max_bpm is not None:
                                select(st, "max_hr_bpm", round(float(max_bpm), 1), raw)
                            hr_from_rollup = True

            if not hr_from_rollup:
                hr_points, err = self.fetch_data_points("heart-rate", start_time=start_time, end_time=now)
                if err:
                    errors.append(f"heart-rate: {err}")
                else:
                    hr_by_date: Dict[str, List[float]] = {}
                    for pt in hr_points:
                        raw = register("heart-rate", pt)
                        if raw is None:
                            continue
                        st = _extract_date_ref_from_point(pt, "heart-rate")
                        hr_obj = _extract_data_obj(pt, "heart-rate")
                        bpm = _first_not_none(hr_obj.get("beatsPerMinute"), hr_obj.get("bpm"), pt.get("value"))
                        if st and st in daily_map and bpm is not None:
                            hr_by_date.setdefault(st, []).append(float(bpm))
                            note(st, raw, "avg_hr_bpm", "max_hr_bpm")

                    for d_str, bpms in hr_by_date.items():
                        if bpms:
                            daily_map[d_str]["avg_hr_bpm"] = round(fsum(bpms) / len(bpms), 1)
                            daily_map[d_str]["max_hr_bpm"] = round(max(bpms), 1)

        # 2b. Frequência Cardíaca de Repouso Oficial (daily-resting-heart-rate)
        if "daily-resting-heart-rate" in types_to_fetch:
            rhr_points, err = self.fetch_data_points("daily-resting-heart-rate", start_time=start_time, end_time=daily_end_time)
            if err:
                errors.append(f"daily-resting-heart-rate: {err}")
            else:
                for pt in rhr_points:
                    raw = register("daily-resting-heart-rate", pt)
                    if raw is None:
                        continue
                    st = _extract_date_ref_from_point(pt, "daily-resting-heart-rate")
                    rhr_obj = _extract_data_obj(pt, "daily-resting-heart-rate") or pt.get("restingHeartRate") or {}
                    val = _first_not_none(rhr_obj.get("beatsPerMinute"), rhr_obj.get("bpm"), rhr_obj.get("value"), pt.get("value"))
                    if st and val is not None:
                        select(st, "rhr_bpm", round(float(val), 1), raw)

        # 3. Sono (sleep) — indexado pelo despertar (civilEndTime), priorizando mainSleep sobre naps
        if "sleep" in types_to_fetch:
            sleep_points, err = self.fetch_data_points("sleep", start_time=start_time, end_time=now)
            if err:
                errors.append(f"sleep: {err}")
            else:
                sleep_by_date: Dict[str, List[Dict[str, Any]]] = {}
                for pt in sleep_points:
                    raw = register("sleep", pt)
                    if raw is None:
                        continue
                    st = _extract_date_ref_from_point(pt, "sleep")
                    if not st or st not in daily_map:
                        continue
                    parsed_sleep = _parse_sleep_session(pt)
                    if parsed_sleep:
                        parsed_sleep["_provenance"] = raw
                        sleep_by_date.setdefault(st, []).append(parsed_sleep)

                for d_str, sessions in sleep_by_date.items():
                    sessions = [session for session in sessions
                                if not session.get("_is_nap") and (session.get("sleep_minutes") or 0) > 0]
                    if not sessions:
                        continue
                    best = max(
                        sessions,
                        key=lambda s: (
                            1 if s.get("_is_main") else 0,
                            0 if s.get("_is_nap") else 1,
                            s.get("sleep_minutes") or 0,
                            point_order(s["_provenance"]),
                        ),
                    )
                    if (best.get("sleep_minutes") or 0) > 0:
                        sleep_sessions[d_str] = best["_provenance"]
                    for key, val in best.items():
                        if not key.startswith("_"):
                            daily_map[d_str][key] = val
                            note(d_str, best["_provenance"], key)

        # 4. SpO2 (daily-oxygen-saturation com fallback oxygen-saturation)
        spo2_dates: set[str] = set()
        for spo2_used, spo2_points in fetch_candidates(
            [("daily-oxygen-saturation", daily_end_time), ("oxygen-saturation", now)]
        ):
            spo2_by_date: Dict[str, List[tuple[float, dict]]] = {}
            for pt in spo2_points:
                raw = register(spo2_used, pt)
                if raw is None:
                    continue
                st = _extract_date_ref_from_point(pt, spo2_used)
                sp_obj = _extract_data_obj(pt, spo2_used)
                if spo2_used == "daily-oxygen-saturation":
                    avg_v = _physiological_value(_first_not_none(sp_obj.get("averagePercentage"), sp_obj.get("percentage"), pt.get("value")), 0.01, 100)
                    # Bounds describe a confidence interval, not observed extrema.
                else:
                    avg_v = _physiological_value(_first_not_none(sp_obj.get("percentage"), sp_obj.get("averagePercentage"), pt.get("value")), 0.01, 100)
                if st and st in daily_map:
                    if avg_v is not None:
                        spo2_by_date.setdefault(st, []).append((avg_v, raw))

            for d_str, observations in spo2_by_date.items():
                if d_str in spo2_dates:
                    continue
                spo2_dates.add(d_str)
                selected = select_stream(observations)
                if spo2_used == "daily-oxygen-saturation":
                    selected = [max(selected, key=lambda x: point_order(x[1]))]
                values = [value for value, _ in selected]
                daily_map[d_str]["spo2_avg_pct"] = round(fsum(values) / len(values), 1)
                for _, raw in selected:
                    note(d_str, raw, "spo2_avg_pct")
                if spo2_used == "oxygen-saturation":
                    daily_map[d_str]["spo2_min_pct"] = round(min(values), 1)
                    daily_map[d_str]["spo2_max_pct"] = round(max(values), 1)
                    for _, raw in selected:
                        note(d_str, raw, "spo2_min_pct", "spo2_max_pct")

        # 5. Peso Corporal (weight em gramas ou kg)
        if "weight" in types_to_fetch:
            weight_points, err = self.fetch_data_points("weight", start_time=start_time, end_time=now)
            if err:
                errors.append(f"weight: {err}")
            else:
                for pt in weight_points:
                    raw = register("weight", pt)
                    if raw is None:
                        continue
                    st = _extract_date_ref_from_point(pt, "weight")
                    w_obj = _extract_data_obj(pt, "weight")
                    kg = None
                    if "weightGrams" in w_obj:
                        kg = float(w_obj["weightGrams"]) / 1000.0
                    elif "kilograms" in w_obj:
                        kg = float(w_obj["kilograms"])
                    elif "value" in pt:
                        kg = float(pt["value"])

                    if st and kg is not None:
                        select(st, "weight_kg", round(kg, 2), raw)

        # 5b. Percentual de Gordura Corporal (body-fat)
        if "body-fat" in types_to_fetch or "body_fat" in types_to_fetch:
            target_bf = "body-fat" if "body-fat" in types_to_fetch else "body_fat"
            fat_points, err = self.fetch_data_points(target_bf, start_time=start_time, end_time=now)
            if err:
                errors.append(f"body-fat: {err}")
            else:
                for pt in fat_points:
                    raw = register("body-fat", pt)
                    if raw is None:
                        continue
                    st = _extract_date_ref_from_point(pt, "body-fat")
                    bf_obj = _extract_data_obj(pt, "body-fat")
                    pct = _first_not_none(bf_obj.get("percentage"), bf_obj.get("value"), pt.get("value"))
                    if st and pct is not None:
                        select(st, "body_fat_pct", round(float(pct), 2), raw)

        # 6. Variabilidade de Frequência Cardíaca (daily-heart-rate-variability / heart-rate-variability)
        hrv_dates: set[str] = set()
        for hrv_used, hrv_points in fetch_candidates(
            [("daily-heart-rate-variability", daily_end_time), ("heart-rate-variability", now)]
        ):
            hrv_by_date: Dict[str, List[tuple[float, dict, str]]] = {}
            for pt in hrv_points:
                raw = register(hrv_used, pt)
                if raw is None:
                    continue
                st = _extract_date_ref_from_point(pt, hrv_used)
                hrv_obj = _extract_data_obj(pt, hrv_used)
                ms = _first_not_none(
                    hrv_obj.get("averageHeartRateVariabilityMilliseconds"),
                    hrv_obj.get("rootMeanSquareOfSuccessiveDifferencesMilliseconds"),
                    hrv_obj.get("rmssdMs"),
                    pt.get("value"),
                )
                value = _physiological_value(ms, 1, 200)
                if st and hrv_used != "daily-heart-rate-variability":
                    st = sleep_reference(st, raw)
                if st and st in daily_map and value is not None:
                    source = pt.get("dataSource") or (pt.get("primaryDataPoint") or {}).get("dataSource") or {}
                    platform = str(source.get("platform") or "unknown").upper()
                    hrv_by_date.setdefault(st, []).append((value, raw, platform))

            for d_str, observations in hrv_by_date.items():
                if d_str in hrv_dates:
                    continue
                hrv_dates.add(d_str)
                streams: dict[tuple, list[tuple[float, dict, str]]] = {}
                for observation in observations:
                    streams.setdefault(observation[1]["stream"], []).append(observation)
                # Select one stream deterministically before aggregating its samples.
                selected = max(streams.values(), key=lambda group: (len(group), max(point_order(x[1]) for x in group)))
                platform = selected[0][2]
                if hrv_used == "daily-heart-rate-variability":
                    selected = [max(selected, key=lambda x: point_order(x[1]))]
                    aggregation = "median" if platform == "FITBIT" else "mean" if platform in {"HEALTH_CONNECT", "HEALTH_KIT"} else "unspecified"
                else:
                    aggregation = "sample_mean_sleep_window" if d_str in sleep_sessions else "sample_mean"
                if selected:
                    daily_map[d_str]["hrv_ms"] = round(fsum(x[0] for x in selected) / len(selected), 1)
                    daily_map[d_str]["hrv_method"] = "RMSSD"
                    daily_map[d_str]["hrv_source"] = "GoogleHealthAPI"
                    for _, raw, _ in selected:
                        note(d_str, {**raw, "method": f"{raw['method']}:{aggregation}:{platform}"}, "hrv_ms")

        # 7. Frequência Respiratória (daily-respiratory-rate / respiratory-rate-sleep-summary)
        rr_dates: set[str] = set()
        for rr_used, rr_points in fetch_candidates(
            [("daily-respiratory-rate", daily_end_time), ("respiratory-rate-sleep-summary", now)]
        ):
            rr_by_date: Dict[str, List[tuple[float, dict]]] = {}
            for pt in rr_points:
                raw = register(rr_used, pt)
                if raw is None:
                    continue
                st = _extract_date_ref_from_point(pt, rr_used)
                rr_obj = _extract_data_obj(pt, rr_used)
                full_stats = rr_obj.get("fullSleepStats") if isinstance(rr_obj.get("fullSleepStats"), dict) else {}
                brpm = _first_not_none(rr_obj.get("breathsPerMinute"), full_stats.get("breathsPerMinute"), pt.get("value"))
                value = _physiological_value(brpm, 0.01, 100)
                if st and rr_used == "respiratory-rate-sleep-summary":
                    st = sleep_reference(st, raw)
                if st and st in daily_map and value is not None:
                    rr_by_date.setdefault(st, []).append((value, raw))

            for d_str, observations in rr_by_date.items():
                if d_str in rr_dates:
                    continue
                rr_dates.add(d_str)
                selected = select_stream(observations)
                if rr_used in {"daily-respiratory-rate", "respiratory-rate-sleep-summary"}:
                    # Sleep summaries can occur once per session. Never average naps
                    # with the main session or combine separate unlinked summaries.
                    selected = [max(selected, key=lambda x: point_order(x[1]))]
                values = [value for value, _ in selected]
                daily_map[d_str]["respiratory_rate_rpm"] = round(fsum(values) / len(values), 1)
                for _, raw in selected:
                    if rr_used == "respiratory-rate-sleep-summary":
                        raw = {**raw, "method": raw["method"] + (":main_sleep_window" if d_str in sleep_sessions else ":unlinked_session")}
                    note(d_str, raw, "respiratory_rate_rpm")

        # 8. Temperatura Cutânea Noturna (daily-sleep-temperature-derivations -> skin_temp_delta_c)
        if "daily-sleep-temperature-derivations" in types_to_fetch:
            temp_points, temp_err = self.fetch_data_points(
                "daily-sleep-temperature-derivations",
                start_time=start_time,
                end_time=daily_end_time,
            )
            if temp_err:
                errors.append(f"daily-sleep-temperature-derivations: {temp_err}")
            else:
                for pt in temp_points:
                    raw = register("daily-sleep-temperature-derivations", pt)
                    if raw is None:
                        continue
                    st = _extract_date_ref_from_point(pt, "daily-sleep-temperature-derivations")
                    t_obj = _extract_data_obj(pt, "daily-sleep-temperature-derivations")
                    delta_c = _temperature_delta(t_obj)
                    if st and delta_c is not None:
                        select(st, "skin_temp_delta_c", round(delta_c, 2), raw)

        # 9. VO2 Max (daily-vo2-max / vo2-max / run-vo2-max)
        vo2_points, vo2_used, vo2_err_dt, vo2_err = self._fetch_first_available_type(
            [("daily-vo2-max", daily_end_time), ("vo2-max", now), ("run-vo2-max", now)],
            start_time=start_time,
            types_to_fetch=types_to_fetch,
        )
        if vo2_err:
            errors.append(f"{vo2_err_dt}: {vo2_err}")
        elif vo2_points and vo2_used:
            vo2_by_date: Dict[str, List[float]] = {}
            for pt in vo2_points:
                raw = register(vo2_used, pt)
                if raw is None:
                    continue
                st = _extract_date_ref_from_point(pt, vo2_used)
                v_obj = _extract_data_obj(pt, vo2_used)
                vo2_val = _first_not_none(v_obj.get("vo2Max"), v_obj.get("runVo2Max"), pt.get("value"))
                if st and vo2_val is not None:
                    vo2_by_date.setdefault(st, []).append(float(vo2_val))
                    note(st, raw, "vo2_max")

            for d_str, vals in vo2_by_date.items():
                if vals:
                    ensure_day(d_str)["vo2_max"] = round(fsum(vals) / len(vals), 2)

        self.last_collected_raw_points = raw_points_collected
        self.last_collected_metric_provenance = {}
        for (day, key), points in contributions.items():
            streams = {point["stream"] for point in points}
            instants = [point["measured_at"] for point in points if point["measured_at"]]
            self.last_collected_metric_provenance[(day, key)] = {
                "device_id": points[0]["device_id"] if len(streams) == 1 else None,
                "measured_at": max(instants) if instants else None,
                "method": points[0]["method"],
                "raw_ids": sorted(point["id"] for point in points),
                "sample_count": None if "daily_rollup" in points[0]["method"] else len(points),
            }

        non_metric_keys = {
            "date_ref",
            "source",
            "source_platform",
            "source_device",
            "provider",
            "hrv_method",
            "hrv_source",
        }
        valid_records = [
            rec for rec in daily_map.values()
            if any(k not in non_metric_keys and v is not None for k, v in rec.items())
        ]
        valid_records.sort(key=lambda x: x["date_ref"], reverse=True)

        return valid_records, errors
