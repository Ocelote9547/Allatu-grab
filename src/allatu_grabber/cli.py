"""Interfaz de línea de comandos de allatu_grabber.

Subcomandos: preflight, grab <url>, watch [--once], cookies <path>, state reset.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import threading
import time
from pathlib import Path

from . import config, env, logging_setup, net, watcher
from .grab import grab
from .listing import fetch_episodes


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="allatu",
        description="Núcleo headless para grabar episodios de ¡Allá tu! (Mediaset Infinity / Telecinco).",
    )
    parser.add_argument(
        "--selftest",
        action="store_true",
        help="Ejecuta preflight y una obtención de listado en seco; sale con código de estado.",
    )
    sub = parser.add_subparsers(dest="command", required=False)

    sp_preflight = sub.add_parser("preflight", help="Comprueba el entorno (binarios, .wvd, cookies, espacio).")
    sp_preflight.set_defaults(func=_cmd_preflight)

    sp_grab = sub.add_parser("grab", help="Descarga un episodio por su URL.")
    sp_grab.add_argument("url", help="URL canónica del episodio.")
    sp_grab.set_defaults(func=_cmd_grab)

    sp_watch = sub.add_parser("watch", help="Vigila el listado del programa y notifica coincidencias.")
    sp_watch.add_argument("--once", action="store_true", help="Ejecuta un único ciclo de sondeo y sale.")
    sp_watch.set_defaults(func=_cmd_watch)

    sp_cookies = sub.add_parser("cookies", help="Importa y valida un archivo de cookies Netscape.")
    sp_cookies.add_argument("path", help="Ruta al archivo cookies.txt (formato Netscape).")
    sp_cookies.set_defaults(func=_cmd_cookies)

    sp_state = sub.add_parser("state", help="Gestiona el estado persistido de episodios vistos.")
    state_sub = sp_state.add_subparsers(dest="subcommand", required=True)
    sp_state_reset = state_sub.add_parser("reset", help="Borra el estado de episodios vistos.")
    sp_state_reset.set_defaults(func=_cmd_state_reset)

    return parser


def main(argv: list[str] | None = None) -> int:
    logging_setup.setup()
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.selftest:
        return _cmd_selftest(args)
    if args.command is None:
        parser.print_help()
        return 1
    return int(args.func(args))


# ------------------------------------------------------------------ comandos
def _cmd_preflight(args: argparse.Namespace) -> int:
    findings = env.preflight()
    for f in findings:
        line = f"[{f.status.upper()}] {f.component}: {f.message}"
        if f.detail:
            line += f" (detalle: {f.detail})"
        if f.fix:
            line += f" | solución: {f.fix}"
        print(line)
    _ok, _warn, error, _info = env.summary(findings)
    print(f"\nResumen: errores={error}")
    return 1 if env.has_errors(findings) else 0


def _cmd_selftest(args: argparse.Namespace) -> int:
    """Preflight más obtención de listado en seco (sin descarga)."""
    findings = env.preflight()
    for f in findings:
        line = f"[{f.status.upper()}] {f.component}: {f.message}"
        if f.detail:
            line += f" (detalle: {f.detail})"
        if f.fix:
            line += f" | solución: {f.fix}"
        print(line)
    _ok, _warn, error, _info = env.summary(findings)
    print(f"\nResumen: errores={error}")
    if env.has_errors(findings):
        return 1
    # Obtención en seco del listado: valida red y parseo sin descargar nada.
    settings = config.Settings.load()
    client = net.build_client(settings.cookies_path)
    try:
        episodes = fetch_episodes(settings.program_url, client)
    except Exception as exc:  # no falla el preflight; aquí reportamos la red
        print(f"Listado en seco falló: {exc}")
        return 1
    print(f"Listado obtenido ({len(episodes)} episodios).")
    return 0


def _cmd_grab(args: argparse.Namespace) -> int:
    settings = config.Settings.load()
    client = net.build_client(settings.cookies_path)
    cancel = threading.Event()

    def on_event(event: dict[str, object]) -> None:
        print(json.dumps(event, ensure_ascii=False))

    result = grab(args.url, on_event=on_event, cancel=cancel, settings=settings, client=client)
    if result.state == "done":
        print(f"OK: {result.output_path}")
        return 0
    if result.state == "cancelled":
        print("Cancelado.")
        return 1
    error = result.error
    if error is not None:
        print(f"FALLO [{error.code}]: {error.user_message} | {error.fix}")
    return 1


def _cmd_watch(args: argparse.Namespace) -> int:
    settings = config.Settings.load()
    client = net.build_client(settings.cookies_path)

    def on_event(event: dict[str, object]) -> None:
        print(json.dumps(event, ensure_ascii=False))

    w = watcher.Watcher(settings=settings, client=client, on_event=on_event)
    if args.once:
        w.poll_once()
        return 0
    w.start()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        w.stop()
    return 0


def _cmd_cookies(args: argparse.Namespace) -> int:
    settings = config.Settings.load()
    src = Path(args.path)
    if not src.is_file():
        print(f"No existe: {src}")
        return 1
    dst = settings.cookies_path
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    rows = net.load_netscape_cookies(dst)
    print(f"Cookies importadas: {len(rows)} filas en {dst}")
    if not rows:
        print("Aviso: no se pudieron parsear filas Netscape válidas.")
        return 1
    return 0


def _cmd_state_reset(args: argparse.Namespace) -> int:
    path = config.state_path()
    if path.exists():
        path.unlink()
    print("Estado restablecido.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
