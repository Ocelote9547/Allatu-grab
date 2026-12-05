"""CLI: preflight, grab, watch, cookies, state reset, --selftest."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import threading
from pathlib import Path

from . import config, env, logging_setup, net
from .exceptions import GrabError
from .grab import grab
from .listing import fetch_episodes
from .notify import send_toast
from .watcher import Watcher


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="allatu", description="Núcleo headless para grabar ¡Allá tu! (Mediaset Infinity)."
    )
    parser.add_argument("--selftest", action="store_true", help="Preflight + listado en seco.")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("preflight", help="Comprueba el entorno.").set_defaults(func=_cmd_preflight)

    grab_parser = sub.add_parser("grab", help="Descarga un episodio por URL.")
    grab_parser.add_argument("url")
    grab_parser.set_defaults(func=_cmd_grab)

    watch_parser = sub.add_parser("watch", help="Vigila el listado y notifica coincidencias.")
    watch_parser.add_argument("--once", action="store_true")
    watch_parser.add_argument("--notify", action="store_true", help="Muestra toasts del sistema.")
    watch_parser.set_defaults(func=_cmd_watch)

    cookies_parser = sub.add_parser("cookies", help="Importa cookies Netscape.")
    cookies_parser.add_argument("path")
    cookies_parser.set_defaults(func=_cmd_cookies)

    state_parser = sub.add_parser("state", help="Estado persistido.")
    state_sub = state_parser.add_subparsers(dest="subcommand", required=True)
    state_sub.add_parser("reset", help="Borra el estado.").set_defaults(func=_cmd_state_reset)
    return parser


def main(argv: list[str] | None = None) -> int:
    logging_setup.setup()
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.selftest:
        return _cmd_selftest()
    if not getattr(args, "func", None):
        parser.print_help()
        return 1
    return int(args.func(args))


def _print_findings(findings: list[env.Finding]) -> None:
    for finding in findings:
        line = f"[{finding.status.upper()}] {finding.component}: {finding.message}"
        if finding.detail:
            line += f" ({finding.detail})"
        if finding.fix:
            line += f" | {finding.fix}"
        print(line)


def _cmd_preflight(_args: argparse.Namespace) -> int:
    findings = env.preflight(config.Settings.load())
    _print_findings(findings)
    ok, warn, error, info = env.summary(findings)
    print(f"\nResumen: ok={ok} avisos={warn} errores={error} info={info}")
    return 1 if env.has_errors(findings) else 0


def _cmd_selftest() -> int:
    findings = env.preflight(config.Settings.load())
    _print_findings(findings)
    if env.has_errors(findings):
        print("\nSelftest: fallan comprobaciones de entorno.")
        return 2
    settings = config.Settings.load()
    try:
        episodes = fetch_episodes(settings.program_url, net.build_client(settings.cookies_path))
    except Exception as exc:  # noqa: BLE001
        print(f"\nSelftest: el listado falló: {exc}")
        return 3
    if not episodes:
        print("\nSelftest: el listado se obtuvo pero no se parseó ningún episodio.")
        return 4
    print(f"\nSelftest correcto ({len(episodes)} episodios).")
    return 0


def _cmd_grab(args: argparse.Namespace) -> int:
    settings = config.Settings.load()
    result = grab(
        args.url,
        on_event=lambda event: print(json.dumps(event, ensure_ascii=False), flush=True),
        cancel=threading.Event(),
        settings=settings,
        client=net.build_client(settings.cookies_path),
    )
    if result.state == "done":
        print(f"OK: {result.output_path}")
        return 0
    if result.state == "cancelled":
        print("Cancelado.")
        return 130
    if result.error is not None:
        print(f"FALLO [{result.error.code}]: {result.error.user_message} | {result.error.fix}")
    return 1


def _cmd_watch(args: argparse.Namespace) -> int:
    settings = config.Settings.load()
    client = net.build_client(settings.cookies_path)

    def on_event(event: dict[str, object]) -> None:
        print(json.dumps(event, ensure_ascii=False, default=str), flush=True)
        if args.notify and event.get("type") == "match":
            episode = event.get("episode")
            if episode is not None:
                send_toast("Nuevo episodio de Marc", str(getattr(episode, "title", "")))

    watcher = Watcher(settings=settings, client=client, on_event=on_event)
    if args.once:
        watcher.poll_once()
        return 0
    watcher.start()
    try:
        while True:
            threading.Event().wait(1.0)
    except KeyboardInterrupt:
        print("\nDeteniendo…")
    finally:
        watcher.stop()
    return 0


def _cmd_cookies(args: argparse.Namespace) -> int:
    source = Path(args.path)
    if not source.is_file():
        print(f"No existe: {source}")
        return 1
    settings = config.Settings.load()
    settings.cookies_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, settings.cookies_path)
    rows = net.load_netscape_cookies(settings.cookies_path)
    print(f"Cookies importadas: {len(rows)} filas en {settings.cookies_path}")
    if not rows:
        print("Aviso: no se pudo parsear ninguna fila Netscape válida.")
        return 1
    return 0


def _cmd_state_reset(_args: argparse.Namespace) -> int:
    path = config.state_path()
    path.unlink(missing_ok=True)
    print("Estado restablecido.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
