from datetime import date, timedelta
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any
import base64
import json
import os
import keyring
from pathlib import Path

from backend.app.config import ZEPP_DIR
from backend.app.config import get_db_path
from longevidade.db.repository import LongevityRepository
from longevidade.env import load_project_dotenv

router = APIRouter(prefix="/api/zepp", tags=["Zepp"])


class ZeppDailyResponse(BaseModel):
    date_ref: str
    metrics: Optional[Dict[str, Any]] = None
    quality: list[Dict[str, Any]] = Field(default_factory=list)
    sleep_episodes: list[Dict[str, Any]] = Field(default_factory=list)
    oxygen_events: list[Dict[str, Any]] = Field(default_factory=list)
    lactate_threshold: list[Dict[str, Any]] = Field(default_factory=list)
    charge_insights: list[Dict[str, Any]] = Field(default_factory=list)


class ZeppNutritionTotals(BaseModel):
    items_count: int
    calories_kcal: Optional[float] = None
    protein_g: Optional[float] = None
    carbohydrates_g: Optional[float] = None
    fat_g: Optional[float] = None


class ZeppNutritionResponse(BaseModel):
    items: list[Dict[str, Any]] = Field(default_factory=list)
    totals: ZeppNutritionTotals


class ZeppSeriesPoint(BaseModel):
    timestamp: str
    value: float
    unit: Optional[str] = None
    source: Optional[str] = None
    min: Optional[float] = None
    mean: Optional[float] = None
    max: Optional[float] = None
    count: Optional[int] = None


class ZeppSeriesResponse(BaseModel):
    data_type: str
    resolution: str
    points: list[ZeppSeriesPoint]
    next_cursor: Optional[str] = None


def _encode_cursor(payload: dict[str, str]) -> str:
    encoded = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode()
    return encoded.rstrip("=")


def _decode_cursor(cursor: str | None, resolution: str) -> tuple[str, str] | str | None:
    if not cursor:
        return None
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded).decode())
        if resolution == "raw" and isinstance(payload, dict) and isinstance(payload.get("timestamp"), str) and isinstance(payload.get("id"), str):
            return payload["timestamp"], payload["id"]
        if resolution != "raw" and isinstance(payload, dict) and isinstance(payload.get("bucket"), str):
            return payload["bucket"]
    except (ValueError, TypeError, UnicodeDecodeError, json.JSONDecodeError):
        pass
    raise HTTPException(422, "Cursor de série inválido para a resolução solicitada.")

ZEPP_CLI_DIR = ZEPP_DIR / "zepp-health-cli"
ZEPP_CONFIG_FILE = ZEPP_CLI_DIR / "config.json"


class ZeppCredentialsInput(BaseModel):
    app_token: str
    user_id: str
    host: Optional[str] = "api-mifit-us3.zepp.com"
    app_platform: Optional[str] = "ios_phone"
    lang: Optional[str] = "en"
    country: Optional[str] = "US"
    timezone: Optional[str] = "America/Sao_Paulo"


def _get_config_path() -> Path:
    # Permite override em ambiente de teste via HERMES_HOME ou variável ZEPP_CONFIG_PATH
    custom_path = os.environ.get("ZEPP_CONFIG_PATH")
    if custom_path:
        return Path(custom_path)
    hermes_home = os.environ.get("HERMES_HOME")
    if hermes_home:
        fallback_dir = Path(hermes_home) / "zepp"
        fallback_dir.mkdir(parents=True, exist_ok=True)
        return fallback_dir / "config.json"
    return ZEPP_CONFIG_FILE


_ZEPP_ENV_BY_KEY = {
    "app_token": "ZEPP_APP_TOKEN",
    "user_id": "ZEPP_USER_ID",
    "host": "ZEPP_HOST",
    "app_platform": "ZEPP_APP_PLATFORM",
    "lang": "ZEPP_LANG",
    "country": "ZEPP_COUNTRY",
    "timezone": "ZEPP_TIMEZONE",
}


def _load_zepp_config() -> Dict[str, Any]:
    load_project_dotenv()
    cfg: Dict[str, Any] = {}
    stored = keyring.get_password("longevidade.integrations", "zepp_config")
    if stored is not None:
        try:
            loaded = json.loads(stored)
            if isinstance(loaded, dict):
                cfg = loaded
        except (json.JSONDecodeError, TypeError):
            pass
    else:
        config_path = _get_config_path()
        if config_path.is_file():
            try:
                loaded = json.loads(config_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    cfg = loaded
            except (json.JSONDecodeError, OSError):
                pass

    for key, env_name in _ZEPP_ENV_BY_KEY.items():
        value = os.environ.get(env_name, "").strip()
        if value:
            cfg[key] = value

    if cfg.get("app_token") and cfg.get("user_id") and not str(cfg.get("host") or "").strip():
        cfg["host"] = "api-mifit-us3.zepp.com"
    return cfg


@router.get("/status")
def get_zepp_status() -> Dict[str, Any]:
    """Retorna o status atual da configuração e credenciais do Zepp OS (Amazfit)."""
    cfg = _load_zepp_config()
    token = cfg.get("app_token", "").strip()
    user_id = cfg.get("user_id", "").strip()
    host = cfg.get("host", "api-mifit-us3.zepp.com")

    is_configured = bool(token and user_id)
    masked_token = None
    if token:
        masked_token = f"{token[:6]}...{token[-4:]}" if len(token) > 10 else "***"

    return {
        "configured": is_configured,
        "connected": is_configured,
        "user_id": user_id if user_id else None,
        "host": host,
        "masked_app_token": masked_token,
        "has_app_token": bool(token),
        "error": None if is_configured else "Credenciais do Zepp não configuradas.",
    }


@router.get("/capabilities")
def get_zepp_capabilities() -> Dict[str, Any]:
    db_path = get_db_path()
    if not db_path.exists():
        return {"streams": []}
    return {"streams": LongevityRepository(db_path).get_zepp_sync_state()}


@router.get("/daily", response_model=ZeppDailyResponse)
def get_zepp_daily(date_ref: date = Query(..., alias="date")) -> Dict[str, Any]:
    db_path = get_db_path()
    if not db_path.exists():
        return {"date_ref": date_ref.isoformat(), "metrics": None, "quality": [], "sleep_episodes": [], "oxygen_events": [],
                "lactate_threshold": [], "charge_insights": []}
    repo = LongevityRepository(db_path)
    events = repo.get_zepp_events("sleep_episode", (date_ref - timedelta(days=1)).isoformat(), (date_ref + timedelta(days=1)).isoformat(), 10)
    episodes = []
    for event in events:
        try:
            normalized = json.loads(event["normalized_json"])
        except (ValueError, TypeError):
            continue
        if normalized.get("date_ref") == date_ref.isoformat():
            episodes.append({"id": event["id"], "device_id": event["device_id"], **normalized})
    metrics = repo.get_daily_metric_by_date(date_ref.isoformat())
    if metrics:
        for field in ("pai_zones_json", "all_day_stress_summary_json", "readiness_components_json", "hourly_steps_json"):
            raw = metrics.get(field)
            if isinstance(raw, str):
                try:
                    metrics[field.removesuffix("_json")] = json.loads(raw)
                except json.JSONDecodeError:
                    metrics[field.removesuffix("_json")] = None
                metrics.pop(field, None)
    oxygen_events = []
    for event_type in ("spo2_odi", "spo2_osa"):
        for event in repo.get_zepp_events(event_type, (date_ref - timedelta(days=1)).isoformat(), (date_ref + timedelta(days=1)).isoformat(), 1000):
            try:
                normalized = json.loads(event["normalized_json"])
            except (ValueError, TypeError):
                continue
            item = normalized.get("item") if isinstance(normalized, dict) else None
            event_date = str((item or {}).get("date_time") or (item or {}).get("date") or (item or {}).get("timestamp") or "")[:10]
            if event_date == date_ref.isoformat():
                oxygen_events.append({"id": event["id"], "event_type": event_type, "item": item})
    additional_events: dict[str, list[dict[str, Any]]] = {"lactate_threshold": [], "charge_insight": []}
    for event_type in additional_events:
        for event in repo.get_zepp_events(event_type, date_ref.isoformat(), (date_ref + timedelta(days=1)).isoformat(), 100):
            try:
                normalized = json.loads(event["normalized_json"])
            except (ValueError, TypeError):
                continue
            item = normalized.get("item") if isinstance(normalized, dict) else None
            additional_events[event_type].append({"id": event["id"], "item": item if isinstance(item, dict) else normalized})
    return {"date_ref": date_ref.isoformat(), "metrics": metrics,
            "quality": repo.get_daily_metric_quality(date_ref.isoformat()), "sleep_episodes": episodes,
            "oxygen_events": oxygen_events, "lactate_threshold": additional_events["lactate_threshold"],
            "charge_insights": additional_events["charge_insight"]}


@router.get("/series", response_model=ZeppSeriesResponse)
def get_zepp_series(
    data_type: str = Query(..., min_length=1, max_length=80),
    start: date = Query(...),
    end: date = Query(...),
    resolution: str = Query("raw", pattern="^(raw|hour|day)$"),
    limit: int = Query(2000, ge=1, le=2000),
    cursor: Optional[str] = Query(None, max_length=2048),
) -> Dict[str, Any]:
    if end < start or (end - start).days >= 90:
        raise HTTPException(422, "O período deve ser cronológico e conter no máximo 90 dias.")
    db_path = get_db_path()
    decoded_cursor = _decode_cursor(cursor, resolution)
    if not db_path.exists():
        return {"data_type": data_type, "resolution": resolution, "points": [], "next_cursor": None}
    rows = LongevityRepository(db_path).get_zepp_series(
        data_type, start.isoformat(), (end + timedelta(days=1)).isoformat(), limit + 1,
        resolution=resolution, cursor=decoded_cursor,
    )
    has_more = len(rows) > limit
    rows = rows[:limit]
    points = [{"timestamp": row["start_time"], "value": row["value"], "unit": row.get("unit"),
               "source": row.get("source"), "min": row.get("min"), "mean": row.get("mean"),
               "max": row.get("max"), "count": row.get("count")} for row in rows]
    next_cursor = None
    if has_more and rows:
        last = rows[-1]
        next_cursor = _encode_cursor({"timestamp": last["start_time"], "id": last["id"]}) if resolution == "raw" else _encode_cursor({"bucket": last["start_time"]})
    return {"data_type": data_type, "resolution": resolution, "points": points, "next_cursor": next_cursor}


def _nutrition_number(item: dict[str, Any], aliases: tuple[str, ...]) -> float | None:
    alias_set = {alias.lower().replace("_", "").replace("-", "") for alias in aliases}
    stack: list[Any] = [item]
    while stack:
        value = stack.pop()
        if isinstance(value, dict):
            for key, child in value.items():
                normalized_key = str(key).lower().replace("_", "").replace("-", "")
                if normalized_key in alias_set and not isinstance(child, (dict, list, bool)):
                    try:
                        number = float(child)
                    except (TypeError, ValueError):
                        continue
                    if number == number and abs(number) != float("inf"):
                        return number
                if isinstance(child, (dict, list)):
                    stack.append(child)
        elif isinstance(value, list):
            stack.extend(value)
    return None


@router.get("/nutrition", response_model=ZeppNutritionResponse)
def get_zepp_nutrition(start: date = Query(...), end: date = Query(...), limit: int = Query(500, ge=1, le=2000)) -> Dict[str, Any]:
    if end < start or (end - start).days >= 90:
        raise HTTPException(422, "O período deve ser cronológico e conter no máximo 90 dias.")
    db_path = get_db_path()
    if not db_path.exists():
        return {"items": [], "totals": {"items_count": 0}}
    rows = LongevityRepository(db_path).get_zepp_events("nutrition", start.isoformat(), (end + timedelta(days=1)).isoformat(), limit)
    items: list[dict[str, Any]] = []
    for row in rows:
        try:
            normalized = json.loads(row.pop("normalized_json"))
            row["item"] = normalized.get("item", normalized) if isinstance(normalized, dict) else normalized
        except (ValueError, TypeError):
            row["item"] = None
        items.append(row)
    aliases = {
        "calories_kcal": ("calories_kcal", "caloriesKcal", "kcal"),
        "protein_g": ("protein_g", "proteinGrams"),
        "carbohydrates_g": ("carbohydrates_g", "carbohydrate_g", "carbohydrateGrams", "carbs_g"),
        "fat_g": ("fat_g", "fatGrams"),
    }
    totals: dict[str, Any] = {"items_count": len(items)}
    for result_key, names in aliases.items():
        values = [_nutrition_number(row["item"], names) for row in items if isinstance(row.get("item"), dict)]
        present = [value for value in values if value is not None]
        totals[result_key] = round(sum(present), 2) if present else None
    return {"items": items, "totals": totals}


@router.post("/credentials")
def save_zepp_credentials(data: ZeppCredentialsInput) -> Dict[str, Any]:
    """Salva novas credenciais no cofre, preservando arquivos legados."""
    clean_token = data.app_token.strip()
    clean_user_id = data.user_id.strip()
    clean_host = (data.host or "api-mifit-us3.zepp.com").strip()

    if not clean_token:
        raise HTTPException(status_code=400, detail="O app_token do Zepp não pode estar vazio.")
    if not clean_user_id:
        raise HTTPException(status_code=400, detail="O user_id do Zepp não pode estar vazio.")

    payload = {
        "app_token": clean_token,
        "user_id": clean_user_id,
        "host": clean_host,
        "app_platform": data.app_platform or "ios_phone",
        "lang": data.lang or "en",
        "country": data.country or "US",
        "timezone": data.timezone or "America/Sao_Paulo",
    }

    try:
        keyring.set_password("longevidade.integrations", "zepp_config", json.dumps(payload))
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Cofre de credenciais indisponível.") from exc

    masked_token = f"{clean_token[:6]}...{clean_token[-4:]}" if len(clean_token) > 10 else "***"

    return {
        "status": "ok",
        "message": "Credenciais Zepp salvas com sucesso.",
        "user_id": clean_user_id,
        "host": clean_host,
        "masked_app_token": masked_token,
    }
