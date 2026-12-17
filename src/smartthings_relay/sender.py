"""Sends what is pending to the cloud as one batch."""

import json
import logging
from typing import Any, Protocol
from urllib.request import Request, urlopen

from smartthings_relay.readings import Pending, Reading

AUTH_HEADER = "X-Request-Auth"
USER_AGENT = "smartthings-relay"
TIME_FORMAT_SPEC = "seconds"


class Poster(Protocol):
    def post_json(self, body: Any) -> None:
        """Send the body. Raises OSError (HTTPError included) when it did not arrive."""
        ...


class UrllibPoster:
    def __init__(self, url: str, secret: str, timeout_seconds: float) -> None:
        if not url.startswith(("https://", "http://")):
            raise ValueError(f"not a web address: {url}")
        self._url = url
        self._secret = secret
        self._timeout_seconds = timeout_seconds

    def post_json(self, body: Any) -> None:
        headers = {"User-Agent": USER_AGENT, "Content-Type": "application/json", AUTH_HEADER: self._secret}
        request = Request(self._url, data=json.dumps(body).encode(), headers=headers, method="POST")  # noqa: S310 - checked above
        with urlopen(request, timeout=self._timeout_seconds):  # noqa: S310
            pass


class LoggingPoster:
    """Stands in until there is somewhere to send to."""

    def __init__(self, logger: logging.Logger) -> None:
        self._logger = logger

    def post_json(self, body: Any) -> None:
        self._logger.info("would send %s", json.dumps(body))


class Sender:
    def __init__(self, pending: Pending, poster: Poster, rooms: dict[str, str], logger: logging.Logger) -> None:
        self._pending = pending
        self._poster = poster
        self._rooms = rooms
        self._logger = logger

    def send(self) -> None:
        """Send everything pending, if there is anything. On failure it stays for next time."""
        readings = self._pending.snapshot()
        if not readings:
            return
        try:
            self._poster.post_json({"readings": [self._entry(reading) for reading in readings]})
        except OSError as error:
            self._logger.warning("could not send %d readings, trying again next time: %s", len(readings), error)
            return
        self._pending.clear(readings)
        self._logger.info("sent %d readings", len(readings))

    def _entry(self, reading: Reading) -> dict[str, Any]:
        entry: dict[str, Any] = {
            "deviceId": reading.device_id,
            "measurement": reading.measurement,
            "value": reading.value,
            "at": reading.at.isoformat(timespec=TIME_FORMAT_SPEC),
        }
        if reading.label:
            entry["label"] = reading.label
        room = self._rooms.get(reading.device_id, reading.room)
        if room:
            entry["room"] = room
        return entry
