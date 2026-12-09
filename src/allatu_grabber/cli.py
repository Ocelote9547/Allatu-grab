"""Interfaz de linea de comandos de allatu-grabber.

Subcomandos: preflight, grab <url>, watch [--once], cookies <path>, state reset.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Optional

from . import env, logging_setup
from .config import AppSettings
from .grab import grab
from .listing import fetch_episodes
from .notify import Notifier
from .state import State
from .watcher import EpisodeWatcher


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="allatu",
        description="Descarga episodios Widevine de '¡Allá tú!' y vigila a un concursante.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_pre = sub.add_parser("preflight", help="Comprueba entorno y binarios")
    p_pre.add_argument("--log-file", default=None)
    p_pre.add_argument(
        "--selftest",
        action="store_true",
        help="Preflight más una obtención en seco del listado (sin descargar).",
    )

    p_grab = sub.add_parser("grab", help="Descarga un episodio por URL")
    p_grab.add_argument("url")
    p_grab.add_argument("--output-dir", default=None)
    p_grab.add_argument("--cookies", default=None)
    p_grab.add_argument("--wvd", default=None)
    p_grab.add_argument("--license-url", default=None)
    p_grab.add_argument("--kid", default=None)

    p_watch = sub.add_parser("watch", help="Vigila el listado de episodios")
    p_watch.add_argument("--once", action="store_true", help="Un solo poll y salir")

    p_cookies = sub.add_parser("cookies", help="Importa y valida cookies.txt (Netscape)")
    p_cookies.add_argument("path")

    p_state = sub.add_parser("state", help="Gestiona el estado persistente")
    p_state.add_argument("action", choices=["reset"])

    return parser


def _event_printer(event: dict[str, Any]) -> None:
    ev = event.get("event", "")
    if ev == "state_change":
        print(f"[estado] {event.get('state')}", end="")
        if event.get("percent") is not None:
            print(f" ({event['percent']:.0f}%)", end="")
        if event.get("message"):
            print(f" - {event['message']}", end="")
        print()
    elif ev == "progress":
        pct = f" ({event.get('percent'):.0f}%)" if event.get("percent") is not None else ""
        print(f"[progreso] {event.get('message')}{pct}")
    elif ev == "error":
        print(f"[error] {event.get('code')}: {event.get('user_message_es')}")
        if event.get("suggested_fix"):
            print(f"        solucion: {event['suggested_fix']}")
    elif ev == "match":
        print(f"[MATCH] {event.get('title')} ({event.get('date')}) guid={event.get('guid')} score={event.get('score')}")
    else:
        print(f"[evento] {ev}")


def cmd_preflight(args: argparse.Namespace) -> int:
    logging_setup.setup(level="WARNING")
    settings = AppSettings()
    findings = env.run_preflight(
        wvd_path=settings.wvd_path,
        cookies_path=settings.cookies_path,
        output_dir=settings.output_dir,
        min_free_space_gb=settings.min_free_space_gb,
    )
    ok = True
    for f in findings:
        mark = "OK " if f.level.value == "ok" else ("!! " if f.level.value == "error" else "-- ")
        print(f"{mark}{f.code}: {f.message}")
        if f.detail:
            print(f"      {f.detail}")
        if f.winget:
            print(f"      instala: {f.winget}")
        if f.level.value == "error":
            ok = False
    if not ok:
        print("\nPreflight fallido. Resuelve los errores marcados con !! antes de usar la app.")
        return 1
    print("\nPreflight OK.")

    if getattr(args, "selftest", False):
        # Dry listing fetch: verifica red y acceso al feed sin descargar nada.
        print("\nObteniendo listado (seco)...")
        try:
            episodes = fetch_episodes(max_pages=1)
        except Exception as exc:  # red/feed: se informa y se falla con código
            print(f"  [FALLA] No se pudo obtener el listado: {exc}")
            print("  Comprueba tu conexión a internet y el acceso a mediasetinfinity.es.")
            return 1
        if not episodes:
            print("  [FALLA] El listado está vacío o no se pudo parsear.")
            print("  El feed de theplatform puede haber cambiado; revisa mediaset.py.")
            return 1
        print(f"  [OK] Listado obtenido: {len(episodes)} episodio(s) en la primera página.")
    return 0


def cmd_grab(args: argparse.Namespace) -> int:
    logging_setup.setup(level="INFO")
    settings = AppSettings()
    output_dir = Path(args.output_dir) if args.output_dir else settings.output_dir
    result = grab(
        args.url,
        output_dir,
        settings=settings,
        cookies_path=Path(args.cookies) if args.cookies else settings.cookies_path,
        wvd_path=Path(args.wvd) if args.wvd else settings.wvd_path,
        license_url=args.license_url or None,
        kid=args.kid or None,
        on_event=_event_printer,
    )
    if result.ok:
        print(f"\nDescarga OK: {result.output_path}")
        return 0
    print(f"\nDescarga fallida ({result.state}).", file=sys.stderr)
    if result.error:
        print(f"  {result.error.user_message_es}", file=sys.stderr)
        print(f"  solucion: {result.error.suggested_fix}", file=sys.stderr)
    return 1


def cmd_watch(args: argparse.Namespace) -> int:
    logging_setup.setup(level="INFO")
    settings = AppSettings()
    notifier = Notifier()
    watcher = EpisodeWatcher(settings=settings, notifier=notifier, on_event=_event_printer)
    if args.once:
        watcher.poll_once()
        return 0
    print("Vigilando listado (Ctrl+C para salir)...")
    watcher.watch(once=False)
    return 0


def _is_netscape_cookies(path: Path) -> bool:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) >= 7:
            return True
    return False


def cmd_cookies(args: argparse.Namespace) -> int:
    path = Path(args.path)
    if not path.exists():
        print(f"No existe el archivo: {path}", file=sys.stderr)
        return 1
    if not _is_netscape_cookies(path):
        print("El archivo no tiene formato Netscape cookies.txt valido.", file=sys.stderr)
        return 1
    # Guardar la ruta en config y copiar una referencia al directorio de config.
    settings = AppSettings()
    cfg_dir = settings.config_dir()
    cfg_dir.mkdir(parents=True, exist_ok=True)
    destino = cfg_dir / "cookies.txt"
    try:
        destino.write_bytes(path.read_bytes())
    except OSError as exc:
        print(f"No se pudo copiar cookies a {destino}: {exc}", file=sys.stderr)
        return 1
    settings.cookies_path = destino
    settings.save_config()
    print(f"Cookies importadas y validadas en {destino}")
    return 0


def cmd_state(args: argparse.Namespace) -> int:
    settings = AppSettings()
    state = State(settings.state_path())
    if args.action == "reset":
        state.reset()
        print("Estado reseteado.")
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    logging_setup.setup(level="WARNING")
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.command == "preflight":
        return cmd_preflight(args)
    if args.command == "grab":
        return cmd_grab(args)
    if args.command == "watch":
        return cmd_watch(args)
    if args.command == "cookies":
        return cmd_cookies(args)
    if args.command == "state":
        return cmd_state(args)
    parser.print_help()
    return 2
