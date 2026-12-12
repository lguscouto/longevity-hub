"""Comprovantes temporários de revisão para chamadas externas de IA."""

from __future__ import annotations

from dataclasses import astuple, dataclass
import hmac
import json
import re
import secrets
from time import monotonic

REVIEW_TTL_SECONDS = 600
_REVIEW_KEY = secrets.token_bytes(32)
_REVIEW_FORMAT = re.compile(r"([0-9]{1,12})\.([0-9a-f]{64})")


@dataclass(frozen=True)
class ExternalAIRequest:
    action: str
    provider: str
    model: str
    privacy_mode: str
    time_window: str
    context: str
    system_prompt: str
    user_prompt: str

    def _signature(self, timestamp: int) -> str:
        message = json.dumps((timestamp, *astuple(self)), ensure_ascii=False).encode("utf-8")
        return hmac.digest(_REVIEW_KEY, message, "sha256").hex()

    def issue_review(self) -> str:
        timestamp = int(monotonic())
        return f"{timestamp}.{self._signature(timestamp)}"

    def matches_review(self, review_hash: str | None) -> bool:
        match = _REVIEW_FORMAT.fullmatch(review_hash or "")
        if not match:
            return False
        timestamp, signature = int(match[1]), match[2]
        age = int(monotonic()) - timestamp
        return 0 <= age < REVIEW_TTL_SECONDS and hmac.compare_digest(signature, self._signature(timestamp))
