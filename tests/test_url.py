"""Validacion de host."""

from __future__ import annotations

import pytest

from allatu_grabber.grab import GrabJob


@pytest.mark.parametrize(
    "host",
    ["www.mediasetinfinity.es", "mediasetinfinity.es", "www.mitele.es", "m.mediaset.es"],
)
def test_hosts_aceptados(host: str) -> None:
    assert GrabJob._host_allowed(host)


@pytest.mark.parametrize("host", ["youtube.com", "fakemediaset.es", "mediasetinfinity.es.evil.com"])
def test_hosts_rechazados(host: str) -> None:
    assert not GrabJob._host_allowed(host)
