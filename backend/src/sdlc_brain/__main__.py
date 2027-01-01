"""Điểm vào: `python -m sdlc_brain api|worker`."""

from __future__ import annotations

import argparse
import signal
import sys

import uvicorn

from .db.session import get_engine
from .logging_setup import configure_logging
from .services.providers import worker_factory
from .settings import get_settings
from .telemetry import configure_tracing
from .worker import run_forever

KEEP_ALIVE_SECONDS = 75


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sdlc_brain")
    parser.add_argument("role", choices=["api", "worker"])
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    settings = get_settings()
    configure_logging(settings.log_level)
    if args.role == "api":
        uvicorn.run(
            "sdlc_brain.api.app:create_app",
            factory=True,
            host=args.host,
            port=args.port,
            timeout_keep_alive=KEEP_ALIVE_SECONDS,
        )
        return 0
    configure_tracing(settings.otlp_endpoint)
    engine = get_engine(settings.database_url)
    flag = {"stop": False}
    signal.signal(signal.SIGTERM, lambda *_: flag.update(stop=True))
    signal.signal(signal.SIGINT, lambda *_: flag.update(stop=True))
    run_forever(engine, settings, worker_factory(settings), lambda: flag["stop"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
