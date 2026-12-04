"""Runs the relay until it is told to stop."""

import logging
import os
import signal
import threading
from collections.abc import Mapping
from datetime import UTC, datetime

from smartthings_relay.config import Settings
from smartthings_relay.readings import Pending
from smartthings_relay.receiver import ReadingServer
from smartthings_relay.sender import LoggingPoster, Poster, Sender, UrllibPoster


def utc_now() -> datetime:
    return datetime.now(UTC)


def poster_for(settings: Settings, logger: logging.Logger) -> Poster:
    if settings.endpoint_url:
        return UrllibPoster(settings.endpoint_url, settings.endpoint_secret, settings.http_timeout_seconds)
    return LoggingPoster(logger)


def main(environ: Mapping[str, str], stop: threading.Event) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logger = logging.getLogger("smartthings-relay")
    settings = Settings.from_env(environ)
    pending = Pending()
    server = ReadingServer(settings.listen_port, pending, utc_now, settings.allowed_clients, logger)
    sender = Sender(pending, poster_for(settings, logger), settings.rooms, logger)
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    server.start()
    logger.info("listening on port %d, sending every %g seconds", server.port, settings.send_seconds)
    try:
        while not stop.wait(settings.send_seconds):
            sender.send()
    finally:
        server.stop()
        # Whatever arrived since the last send goes now rather than being lost.
        sender.send()


if __name__ == "__main__":
    main(os.environ, threading.Event())
