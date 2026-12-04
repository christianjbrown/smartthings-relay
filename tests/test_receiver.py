import logging
from collections.abc import Iterator
from datetime import UTC, datetime
from http.client import HTTPConnection

import pytest

from smartthings_relay.readings import Pending, Reading
from smartthings_relay.receiver import BadReading, ReadingServer, parse_reading

NOW = datetime(2026, 7, 22, 14, 0, tzinfo=UTC)
LOGGER = logging.getLogger("test")
LOOPBACK = "127.0.0.1"


def test_parse_reading_reads_a_drivers_post() -> None:
    body = b'{"deviceId": "sensor-1", "label": "Sample sensor", "measurement": "humidity", "value": 55}'

    assert parse_reading(body, NOW) == Reading("sensor-1", "Sample sensor", "humidity", 55.0, NOW)


def test_parse_reading_takes_a_missing_label_as_empty() -> None:
    assert parse_reading(b'{"deviceId": "sensor-1", "measurement": "temperature", "value": 21.5}', NOW).label == ""


@pytest.mark.parametrize(
    ("body", "message"),
    [
        (b"{", "not JSON"),
        (b"[]", "not a JSON object"),
        (b'{"measurement": "temperature", "value": 1}', "deviceId missing"),
        (b'{"deviceId": "", "measurement": "temperature", "value": 1}', "deviceId missing"),
        (b'{"deviceId": "s", "label": 3, "measurement": "temperature", "value": 1}', "label is not text"),
        (b'{"deviceId": "s", "measurement": "pressure", "value": 1}', "unknown measurement: pressure"),
        (b'{"deviceId": "s", "measurement": "temperature", "value": "1"}', "value is not a number"),
        (b'{"deviceId": "s", "measurement": "temperature", "value": true}', "value is not a number"),
    ],
)
def test_parse_reading_refuses_a_bad_post(body: bytes, message: str) -> None:
    with pytest.raises(BadReading, match=message):
        parse_reading(body, NOW)


def serve(pending: Pending, allowed_clients: frozenset[str]) -> ReadingServer:
    server = ReadingServer(0, pending, lambda: NOW, allowed_clients, LOGGER)
    server.start()
    return server


@pytest.fixture
def pending() -> Pending:
    return Pending()


@pytest.fixture
def server(pending: Pending) -> Iterator[ReadingServer]:
    server = serve(pending, frozenset())
    yield server
    server.stop()


def post(server: ReadingServer, path: str, body: bytes, headers: dict[str, str] | None = None) -> int:
    connection = HTTPConnection(LOOPBACK, server.port, timeout=5)
    try:
        connection.request("POST", path, body=body, headers=headers or {})
        return connection.getresponse().status
    finally:
        connection.close()


def test_keeps_a_posted_reading(server: ReadingServer, pending: Pending) -> None:
    status = post(server, "/readings", b'{"deviceId": "sensor-1", "measurement": "temperature", "value": 21.5}')

    assert status == 204
    assert pending.snapshot() == [Reading("sensor-1", "", "temperature", 21.5, NOW)]


def test_refuses_a_bad_reading(server: ReadingServer, pending: Pending) -> None:
    assert post(server, "/readings", b"{") == 400
    assert pending.snapshot() == []


def test_answers_not_found_elsewhere(server: ReadingServer) -> None:
    assert post(server, "/other", b"{}") == 404


def test_refuses_a_body_too_big_for_a_reading(server: ReadingServer) -> None:
    assert post(server, "/readings", b"x" * 5000) == 413


def test_reads_a_post_with_no_length_as_empty(server: ReadingServer) -> None:
    connection = HTTPConnection(LOOPBACK, server.port, timeout=5)
    try:
        connection.putrequest("POST", "/readings")
        connection.endheaders()
        assert connection.getresponse().status == 400
    finally:
        connection.close()


def test_only_listens_to_allowed_clients(pending: Pending, caplog: pytest.LogCaptureFixture) -> None:
    allowed = serve(pending, frozenset({LOOPBACK}))
    refused = serve(pending, frozenset({"192.0.2.10"}))
    body = b'{"deviceId": "sensor-1", "measurement": "temperature", "value": 21.5}'
    try:
        assert post(allowed, "/readings", body) == 204
        with caplog.at_level(logging.WARNING):
            assert post(refused, "/readings", body) == 403
        assert f"refused a reading from {LOOPBACK}" in caplog.text
    finally:
        allowed.stop()
        refused.stop()
