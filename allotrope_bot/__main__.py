"""Entry point: ``python3 -m allotrope_bot``."""

from __future__ import annotations

import argparse
import logging
import signal
import sys

from . import __version__
from .app import BotApp
from .config import Config, ConfigError, load_env_file


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="allotrope_bot",
        description="Allotrope VPN bot for Gomo6 (Bot API v1).",
    )
    parser.add_argument(
        "--env-file",
        help="optional KEY=VALUE file with configuration (existing environment wins)",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"Allotrope Gomo6 bot {__version__}",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.env_file:
        try:
            load_env_file(args.env_file)
        except ConfigError as exc:
            print(f"Configuration error: {exc}", file=sys.stderr)
            return 2
    try:
        cfg = Config.from_env()
    except ConfigError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2

    logging.basicConfig(
        level=getattr(logging, cfg.log_level),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        stream=sys.stderr,
    )

    app = BotApp(cfg)

    def _stop(signum: int, _frame: object) -> None:
        logging.getLogger("allotrope_bot").info("received signal %s, stopping", signum)
        app.request_stop()

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    try:
        ok = app.run()
    except KeyboardInterrupt:
        app.request_stop()
        ok = True
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
