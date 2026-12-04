import json
import logging
import threading
from collections.abc import Iterator
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

import pytest

from smartthings_relay.readings import Pending, Reading
from smartthings_relay.sender import LoggingPoster, Sender, UrllibPoster

AT = datetime(2026, 7, 22, 14, 0, tzinfo=UTC)
LOGGER = logging.getLogger("test")


class FakePoster:
    def __init__(self, error: OSError | None = None) -> None:
        self.bodies: list[Any] = []
        self._error = error

    def post_json(self, body: Any) -> None:
        if self._error is not None:
            raise self._error
        self.bodies.append(body)


def test_sends_everything_pending_with_rooms_and_labels() -> None:
    pending = Pending()
    pending.put(Reading("sensor-1", "Sample sensor", "temperature", 21.5, AT))
    pending.put(Reading("sensor-2", "", "humidity", 55.0, AT))
    poster = FakePoster()

    Sender(pending, poster, {"sensor-1": "Sample room"}, LOGGER).send()

    assert poster.bodies == [
        {
            "readings": [
                {
                    "deviceId": "sensor-1",
                    "label": "Sample sensor",
                    "room": "Sample room",
                    "measurement": "temperature",
                    "value": 21.5,
                    "at": "2026-07-22T14:00:00+00:00",
                },
                {"deviceId": "sensor-2", "measurement": "humidity", "value": 55.0, "at": "2026-07-22T14:00:00+00:00"},
            ]
        }
    ]
    assert pending.snapshot() == []


def test_sends_nothing_when_nothing_is_new() -> None:
    poster = FakePoster()

    Sender(Pending(), poster, {}, LOGGER).send()

    assert poster.bodies == []


def test_keeps_the_readings_when_sending_fails() -> None:
    pending = Pending()
    pending.put(Reading("sensor-1", "", "temperature", 21.5, AT))

    Sender(pending, FakePoster(OSError("unreachable")), {}, LOGGER).send()

    assert len(pending.snapshot()) == 1


def test_logging_poster_logs_the_batch(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO):
        LoggingPoster(LOGGER).post_json({"readings": []})

    assert 'would send {"readings": []}' in caplog.text


def test_urllib_poster_refuses_anything_but_a_web_address() -> None:
    with pytest.raises(ValueError, match="not a web address"):
        UrllibPoster("file:///etc/passwd", "secret", 5)


@pytest.fixture
def endpoint() -> Iterator[tuple[HTTPServer, list[tuple[dict[str, str], Any]]]]:
    received: list[tuple[dict[str, str], Any]] = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            body = self.rfile.read(int(self.headers["Content-Length"]))
            received.append((dict(self.headers), json.loads(body)))
            self.send_response(200)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, format: str, *args: Any) -> None:
            """Quiet."""

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server, received
    server.shutdown()
    server.server_close()
    thread.join()


def test_urllib_poster_posts_json_with_the_secret(endpoint: tuple[HTTPServer, list[tuple[dict[str, str], Any]]]) -> None:
    server, received = endpoint

    UrllibPoster(f"http://127.0.0.1:{server.server_address[1]}/", "secret", 5).post_json({"readings": [1]})

    headers, body = received[0]
    assert headers["X-Request-Auth"] == "secret"
    assert headers["Content-Type"] == "application/json"
    assert body == {"readings": [1]}
