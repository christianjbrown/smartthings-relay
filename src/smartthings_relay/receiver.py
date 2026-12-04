"""The web server the hub's drivers post each reading to."""

import json
import logging
import threading
from collections.abc import Callable
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from smartthings_relay.readings import MEASUREMENTS, Pending, Reading

READINGS_PATH = "/readings"
# A reading is a few dozen bytes; anything much bigger is not from a driver.
MAX_BODY_BYTES = 4096
LISTEN_ADDRESS = "0.0.0.0"  # noqa: S104 - the hub posts from elsewhere on the home network


class BadReading(ValueError):
    pass


def parse_reading(body: bytes, now: datetime) -> Reading:
    """A reading from a driver's JSON: deviceId, label, measurement and value."""
    try:
        data: Any = json.loads(body)
    except ValueError as error:
        raise BadReading("not JSON") from error
    if not isinstance(data, dict):
        raise BadReading("not a JSON object")
    device_id, label, measurement, value = data.get("deviceId"), data.get("label", ""), data.get("measurement"), data.get("value")
    if not isinstance(device_id, str) or not device_id:
        raise BadReading("deviceId missing")
    if not isinstance(label, str):
        raise BadReading("label is not text")
    if measurement not in MEASUREMENTS:
        raise BadReading(f"unknown measurement: {measurement}")
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise BadReading("value is not a number")
    return Reading(device_id, label, measurement, float(value), now)


class ReadingServer:
    """Listens for readings on its own thread and keeps the latest in pending."""

    def __init__(
        self,
        port: int,
        pending: Pending,
        now: Callable[[], datetime],
        allowed_clients: frozenset[str],
        logger: logging.Logger,
    ) -> None:
        self._server = ThreadingHTTPServer((LISTEN_ADDRESS, port), _handler(pending, now, allowed_clients, logger))
        self._thread = threading.Thread(target=self._server.serve_forever, name="reading-server", daemon=True)

    @property
    def port(self) -> int:
        return int(self._server.server_address[1])

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join()


def _handler(
    pending: Pending, now: Callable[[], datetime], allowed_clients: frozenset[str], logger: logging.Logger
) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            if allowed_clients and self.client_address[0] not in allowed_clients:
                logger.warning("refused a reading from %s, which is not in ALLOWED_CLIENTS", self.client_address[0])
                self._answer(HTTPStatus.FORBIDDEN)
                return
            if self.path != READINGS_PATH:
                self._answer(HTTPStatus.NOT_FOUND)
                return
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY_BYTES:
                self._answer(HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
                return
            try:
                reading = parse_reading(self.rfile.read(length), now())
            except BadReading as error:
                logger.warning("refused a reading: %s", error)
                self._answer(HTTPStatus.BAD_REQUEST)
                return
            pending.put(reading)
            logger.info("%s %s %s = %s", reading.device_id, reading.label, reading.measurement, reading.value)
            self._answer(HTTPStatus.NO_CONTENT)

        def _answer(self, status: HTTPStatus) -> None:
            self.send_response(status)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, format: str, *args: Any) -> None:
            """Quiet: each reading is already logged once, in plain words."""

    return Handler
