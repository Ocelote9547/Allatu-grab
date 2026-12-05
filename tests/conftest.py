"""Fixtures compartidas. Todo el estado va a un directorio temporal."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

import allatu_grabber.config as config_module


@pytest.fixture
def cfg(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    directory = tmp_path / "cfg"
    directory.mkdir()
    monkeypatch.setattr(config_module, "config_dir", lambda: directory)
    return directory


class FakeResponse:
    def __init__(self, text: str, status_code: int = 200, request: httpx.Request | None = None) -> None:
        self.text = text
        self.status_code = status_code
        self.request = request or httpx.Request("GET", "https://www.mediasetinfinity.es/")

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("error", request=self.request, response=self)  # type: ignore[arg-type]


class FakeClient:
    def __init__(self, html: str = "", status_code: int = 200) -> None:
        self.html = html
        self.status_code = status_code
        self.calls: list[str] = []

    def get(self, url: str, **_kwargs: object) -> FakeResponse:
        self.calls.append(url)
        request = httpx.Request("GET", url)
        return FakeResponse(self.html, self.status_code, request)

    def post(self, url: str, **_kwargs: object) -> FakeResponse:
        self.calls.append(url)
        return FakeResponse("", 200, httpx.Request("POST", url))

    def close(self) -> None:
        pass


def write_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data), encoding="utf-8")
