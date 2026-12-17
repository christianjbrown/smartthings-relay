"""Runs the relay until it is told to stop."""

import logging
import os
import signal
import threading
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path

from smartthings_relay.config import Settings, TadoSettings
from smartthings_relay.readings import Pending
from smartthings_relay.receiver import ReadingServer
from smartthings_relay.sender import LoggingPoster, Poster, Sender, UrllibPoster
from smartthings_relay.tado.auth import TadoAuth
from smartthings_relay.tado.client import TadoClient
from smartthings_relay.tado.http import UrllibJsonHttp
from smartthings_relay.tado.poller import TadoPoller, poll_until_stopped
from smartthings_relay.tado.tokens import FileTokenStore


def utc_now() -> datetime:
    return datetime.now(UTC)


def poster_for(settings: Settings, logger: logging.Logger) -> Poster:
    if settings.endpoint_url:
        return UrllibPoster(settings.endpoint_url, settings.endpoint_secret, settings.http_timeout_seconds)
    return LoggingPoster(logger)


def tado_poller(settings: TadoSettings, http_timeout_seconds: float, pending: Pending, logger: logging.Logger) -> TadoPoller:
    http = UrllibJsonHttp(http_timeout_seconds)
    auth = TadoAuth(http, FileTokenStore(Path(settings.token_file)), settings.client_id)
    return TadoPoller(auth, TadoClient(http), pending, settings.label, logger)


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
    if settings.tado is not None:
        poller = tado_poller(settings.tado, settings.http_timeout_seconds, pending, logger)
        poll_until_stopped(poller.poll, settings.tado.poll_seconds, stop)
        logger.info("reading tado° every %g seconds", settings.tado.poll_seconds)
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
