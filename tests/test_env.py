"""Pruebas de env.py: preflight tipado que nunca lanza."""

from __future__ import annotations

from pathlib import Path

from allatu_grabber.env import FindingLevel, run_preflight


def test_preflight_never_raises() -> None:
    # Rutas inexistentes: nunca lanza, solo devuelve hallazgos.
    findings = run_preflight(
        wvd_path=Path("/no/existe.wvd"),
        cookies_path=Path("/no/existe.txt"),
        output_dir=Path("/tmp"),
    )
    assert isinstance(findings, list)
    levels = {f.level for f in findings}
    assert FindingLevel.ERROR in levels or FindingLevel.WARN in levels


def test_missing_binary_is_error_with_winget() -> None:
    findings = run_preflight(output_dir=Path("/tmp"))
    binaries = {f.code: f for f in findings if f.code.startswith("binary_")}
    for name in ("ffmpeg", "ffprobe", "mp4decrypt"):
        f = binaries[f"binary_{name}"]
        assert f.level == FindingLevel.ERROR
        assert f.winget.startswith("winget install")


def test_wvd_missing_is_error() -> None:
    findings = run_preflight(
        wvd_path=Path("/no/existe.wvd"), output_dir=Path("/tmp")
    )
    wvd = [f for f in findings if f.code == "wvd"][0]
    assert wvd.level == FindingLevel.ERROR


def test_wvd_ok_when_readable(tmp_path: Path) -> None:
    wvd = tmp_path / "device.wvd"
    wvd.write_bytes(b"fake-wvd")
    findings = run_preflight(wvd_path=wvd, output_dir=Path("/tmp"))
    wvd_f = [f for f in findings if f.code == "wvd"][0]
    assert wvd_f.level == FindingLevel.OK


def test_cookies_missing_is_warn() -> None:
    findings = run_preflight(cookies_path=Path("/no/existe.txt"), output_dir=Path("/tmp"))
    cookie = [f for f in findings if f.code == "cookies"][0]
    assert cookie.level == FindingLevel.WARN


def test_disk_space_ok(tmp_path: Path) -> None:
    findings = run_preflight(output_dir=tmp_path, min_free_space_gb=0.0)
    disk = [f for f in findings if f.code == "disk_space"][0]
    assert disk.level == FindingLevel.OK
