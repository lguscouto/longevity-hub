"""Utilitários de validação, serialização JSON segura e erros de domínio do MCP."""

from __future__ import annotations

from datetime import date, datetime
import json
import math
from pathlib import Path
from typing import Any

from pydantic import BaseModel


class McpDomainError(ValueError):
    """Erro de validação ou domínio exposto de forma limpa ao cliente MCP."""


def parse_iso_date(value: str, field_name: str = "date") -> date:
    """Valida e converte uma data estritamente no formato AAAA-MM-DD."""
    raw = (value or "").strip()
    try:
        parsed = date.fromisoformat(raw)
        if parsed.isoformat() != raw:
            raise ValueError
        return parsed
    except (TypeError, ValueError) as exc:
        raise McpDomainError(
            f"O campo '{field_name}' deve estar no formato AAAA-MM-DD (recebido: {value!r})."
        ) from exc


def sanitize_json_value(value: Any) -> Any:
    """Converte estruturas Python/Pydantic para JSON estrito sem NaN/Inf."""
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, BaseModel):
        return sanitize_json_value(value.model_dump(mode="json"))
    if isinstance(value, dict):
        return {str(k): sanitize_json_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [sanitize_json_value(item) for item in value]
    return str(value)


def to_json_text(value: Any) -> str:
    """Serializa payload sanitizado em JSON UTF-8 sem permitir NaN."""
    return json.dumps(sanitize_json_value(value), ensure_ascii=False, allow_nan=False)
