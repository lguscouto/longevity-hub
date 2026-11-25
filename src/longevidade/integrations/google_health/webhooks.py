"""
Modelos e processadores de eventos de Webhook para a Google Health API v4 (P1.7).

Conforme especificação oficial:
- Handshake inicial com {"type": "verification"}
- Eventos de notificação contendo data.healthUserId, data.operation, data.dataType, data.intervals
- Notificações indicam existência de dados alterados ("há dados novos/modificados")
"""

from __future__ import annotations

from datetime import date as date_cls
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, model_validator


def _format_civil_datetime_dict(dt_obj: Any) -> Optional[str]:
    """Converte objeto CivilDateTime ({date: {year, month, day}, time: ...}) para ISO local."""
    if not isinstance(dt_obj, dict):
        return None
    d_info = dt_obj.get("date")
    if isinstance(d_info, dict) and all(k in d_info for k in ("year", "month", "day")):
        t_info = dt_obj.get("time") if isinstance(dt_obj.get("time"), dict) else {}
        return (
            f"{int(d_info['year']):04d}-{int(d_info['month']):02d}-{int(d_info['day']):02d}"
            f"T{int(t_info.get('hours', 0)):02d}:{int(t_info.get('minutes', 0)):02d}:{int(t_info.get('seconds', 0)):02d}"
        )
    return None


class WebhookInterval(BaseModel):
    startTime: Optional[str] = None
    endTime: Optional[str] = None
    physicalTimeInterval: Optional[Dict[str, Any]] = None
    civilIso8601TimeInterval: Optional[Dict[str, Any]] = None
    civilDateTimeInterval: Optional[Dict[str, Any]] = None

    @model_validator(mode="before")
    @classmethod
    def _extract_nested_intervals(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        normalized = dict(data)
        start_val = normalized.get("startTime")
        end_val = normalized.get("endTime")

        if not start_val or not end_val:
            civil_iso = normalized.get("civilIso8601TimeInterval")
            if isinstance(civil_iso, dict):
                start_val = start_val or civil_iso.get("startTime")
                end_val = end_val or civil_iso.get("endTime")

            civil_dt = normalized.get("civilDateTimeInterval")
            if isinstance(civil_dt, dict):
                start_val = start_val or _format_civil_datetime_dict(
                    civil_dt.get("startDateTime") or civil_dt.get("start")
                )
                end_val = end_val or _format_civil_datetime_dict(
                    civil_dt.get("endDateTime") or civil_dt.get("end")
                )

            phys_iv = normalized.get("physicalTimeInterval")
            if isinstance(phys_iv, dict):
                start_val = start_val or phys_iv.get("startTime")
                end_val = end_val or phys_iv.get("endTime")

        if start_val is not None:
            normalized["startTime"] = start_val
        if end_val is not None:
            normalized["endTime"] = end_val
        return normalized


def iter_interval_dates(intervals: Optional[List[WebhookInterval]]) -> List[str]:
    """Extrai datas YYYY-MM-DD únicas e válidas de uma lista de WebhookInterval."""
    dates: List[str] = []
    if not intervals:
        return dates
    for iv in intervals:
        for raw_ts in (iv.startTime, iv.endTime):
            if isinstance(raw_ts, str) and len(raw_ts) >= 10:
                d_candidate = raw_ts[:10]
                try:
                    date_cls.fromisoformat(d_candidate)
                except ValueError:
                    continue
                if d_candidate not in dates:
                    dates.append(d_candidate)
    return dates


class WebhookNotificationData(BaseModel):
    healthUserId: Optional[str] = None
    operation: Optional[str] = "UPSERT"  # "UPSERT", "DELETE", "user-deleted", "user-revoked-access"
    dataType: Optional[str] = None
    intervals: Optional[List[WebhookInterval]] = None
    deviceInfo: Optional[Dict[str, Any]] = None
    version: Optional[str] = None
    clientProvidedSubscriptionName: Optional[str] = None
    recordId: Optional[str] = None


class GoogleHealthWebhookPayload(BaseModel):
    type: Optional[str] = "notification"  # "verification" ou "notification"
    data: Optional[WebhookNotificationData] = None

    # Compatibilidade com payloads diretos / simplificados ou legados
    dataType: Optional[str] = None
    collectionType: Optional[str] = None
    date: Optional[str] = None
    healthUserId: Optional[str] = None
    ownerId: Optional[str] = None
    operation: Optional[str] = None
    subscriptionId: Optional[str] = None
    notificationType: Optional[str] = None


def parse_webhook_payload(data: Dict[str, Any]) -> GoogleHealthWebhookPayload:
    """Faz o parse resiliente do payload do webhook da Google Health API."""
    return GoogleHealthWebhookPayload.model_validate(data)


def normalize_webhook_payloads(raw_data: Any) -> List[GoogleHealthWebhookPayload]:
    """
    Normaliza o corpo do webhook recebido para uma lista interna de payloads (P1.3).
    Suporta payload único {"data": {...}}, lote [{"data": {...}}, ...], ou dicts envelopados {"events": [...]}.
    """
    if not raw_data:
        return []

    items: List[Dict[str, Any]] = []
    if isinstance(raw_data, list):
        items = [i for i in raw_data if isinstance(i, dict)]
    elif isinstance(raw_data, dict):
        if "events" in raw_data and isinstance(raw_data["events"], list):
            items = [i for i in raw_data["events"] if isinstance(i, dict)]
        elif "notifications" in raw_data and isinstance(raw_data["notifications"], list):
            items = [i for i in raw_data["notifications"] if isinstance(i, dict)]
        else:
            items = [raw_data]

    results: List[GoogleHealthWebhookPayload] = []
    for item in items:
        try:
            results.append(parse_webhook_payload(item))
        except Exception:
            # Continua processando itens restantes mesmo com item corrompido
            continue
    return results


def extract_notification_events(payloads: List[GoogleHealthWebhookPayload]) -> List[WebhookNotificationData]:
    """Extrai lista unificada de eventos de notificação a partir dos payloads normalizados."""
    events: List[WebhookNotificationData] = []
    for p in payloads:
        if p.type == "verification":
            continue

        if p.data:
            ev = p.data
            # Mescla campos de topo se ausentes no objeto data
            h_id = ev.healthUserId or p.healthUserId or p.ownerId
            dt = ev.dataType or p.dataType or p.collectionType
            op = ev.operation or p.operation or "UPSERT"
            events.append(
                WebhookNotificationData(
                    healthUserId=h_id,
                    dataType=dt,
                    operation=op,
                    intervals=ev.intervals,
                    deviceInfo=ev.deviceInfo,
                    version=ev.version,
                    clientProvidedSubscriptionName=ev.clientProvidedSubscriptionName,
                    recordId=ev.recordId,
                )
            )
        else:
            # Payload em formato plano
            intervals = None
            if p.date:
                intervals = [WebhookInterval(startTime=f"{p.date}T00:00:00Z", endTime=f"{p.date}T23:59:59Z")]
            events.append(
                WebhookNotificationData(
                    healthUserId=p.healthUserId or p.ownerId,
                    dataType=p.dataType or p.collectionType,
                    operation=p.operation or "UPSERT",
                    intervals=intervals,
                )
            )
    return events

