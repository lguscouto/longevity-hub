from __future__ import annotations

import requests
import pytest
import sys
from pathlib import Path

CLI_DIR = Path(__file__).resolve().parents[1] / "integrations" / "zepp" / "zepp-health-cli"
if str(CLI_DIR) not in sys.path:
    sys.path.insert(0, str(CLI_DIR))
import zepp_health


class FakeResponse:
    def __init__(self, status_code: int, payload: dict, headers: dict[str, str] | None = None):
        self.status_code = status_code
        self.payload = payload
        self.headers = headers or {}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(response=self)

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.headers = {}
        self.calls = 0

    def get(self, *_args, **_kwargs):
        self.calls += 1
        return self.responses.pop(0)


def test_zepp_client_retries_429_and_respects_retry_after(monkeypatch):
    client = zepp_health.ZeppClient("token", "user")
    session = FakeSession([
        FakeResponse(429, {}, {"Retry-After": "2.5"}),
        FakeResponse(200, {"items": []}),
    ])
    sleeps = []
    monkeypatch.setattr(zepp_health.time, "sleep", sleeps.append)
    client.session = session

    assert client.get_json("/resource", {}) == {"items": []}
    assert session.calls == 2
    assert sleeps == [2.5]


def test_zepp_client_does_not_retry_authentication_failure(monkeypatch):
    client = zepp_health.ZeppClient("token", "user")
    session = FakeSession([FakeResponse(401, {}, {"Retry-After": "0"})])
    sleeps = []
    monkeypatch.setattr(zepp_health.time, "sleep", sleeps.append)
    client.session = session

    with pytest.raises(requests.HTTPError):
        client.get_json("/resource", {})
    assert session.calls == 1
    assert sleeps == []
