import logging
import threading
from datetime import UTC, datetime

import pytest

from smartthings_relay.readings import Pending, Reading
from smartthings_relay.tado.auth import TOKEN_URL, TadoAuth
from smartthings_relay.tado.client import API_URL, TadoClient
from smartthings_relay.tado.http import Response
from smartthings_relay.tado.poller import TadoPoller, poll_until_stopped
from tests.tado_fakes import FakeHttp, MemoryTokenStore, ok

LOGGER = logging.getLogger("test")
ME = API_URL + "/me"
ZONES = API_URL + "/homes/123/zones"
STATES = API_URL + "/homes/123/zoneStates"
TOKENS = ok({"access_token": "access", "refresh_token": "refresh"})


def states(zone_id: str, temperature: float, at: str) -> Response:
    point = {"celsius": temperature, "timestamp": at}
    return ok({"zoneStates": {zone_id: {"sensorDataPoints": {"insideTemperature": point}}}})


def poller(http: FakeHttp, pending: Pending, token: str | None = "refresh") -> TadoPoller:  # noqa: S107 - a stand-in
    return TadoPoller(TadoAuth(http, MemoryTokenStore(token), "client-1"), TadoClient(http), pending, "Thermostat", LOGGER)


def test_passes_on_new_readings_with_the_zone_as_the_room_and_skips_unchanged_ones() -> None:
    http = FakeHttp(
        {
            TOKEN_URL: [TOKENS, TOKENS, TOKENS],
            ME: [ok({"homes": [{"id": 123}]})],
            STATES: [
                states("1", 19.5, "2026-07-22T14:00:00Z"),
                states("1", 19.5, "2026-07-22T14:00:00Z"),
                states("1", 20.0, "2026-07-22T14:30:00Z"),
            ],
            ZONES: [ok([{"id": 1, "name": "Sample room"}])],
        }
    )
    pending = Pending()
    tado = poller(http, pending)

    tado.poll()
    assert pending.snapshot() == [
        Reading("tado-123-1", "Thermostat", "temperature", 19.5, datetime(2026, 7, 22, 14, 0, tzinfo=UTC), "Sample room")
    ]
    pending.clear(pending.snapshot())

    tado.poll()
    assert pending.snapshot() == []

    tado.poll()
    assert [reading.value for reading in pending.snapshot()] == [20.0]
    # The home and the zone names are looked up once, not on every poll.
    assert [url for url, _ in http.gets] == [ME, STATES, ZONES, STATES, STATES]


def test_asks_for_zone_names_again_when_a_new_zone_appears() -> None:
    http = FakeHttp(
        {
            TOKEN_URL: [TOKENS, TOKENS],
            ME: [ok({"homes": [{"id": 123}]})],
            STATES: [states("1", 19.5, "2026-07-22T14:00:00Z"), states("2", 18.0, "2026-07-22T14:00:00Z")],
            ZONES: [ok([{"id": 1, "name": "Sample room"}]), ok([{"id": 1, "name": "Sample room"}, {"id": 2, "name": "Other room"}])],
        }
    )
    pending = Pending()
    tado = poller(http, pending)

    tado.poll()
    tado.poll()

    assert sorted(reading.room for reading in pending.snapshot()) == ["Other room", "Sample room"]


def test_says_how_to_sign_in_when_signed_out(caplog: pytest.LogCaptureFixture) -> None:
    pending = Pending()

    poller(FakeHttp({}), pending, token=None).poll()

    assert pending.snapshot() == []
    assert "smartthings_relay.tado.login" in caplog.text


@pytest.mark.parametrize("answer", [Response(429, None), OSError("network down")])
def test_tries_again_next_time_when_tado_cannot_be_read(answer: Response | OSError, caplog: pytest.LogCaptureFixture) -> None:
    pending = Pending()

    poller(FakeHttp({TOKEN_URL: [answer]}), pending).poll()

    assert pending.snapshot() == []
    assert "trying again next time" in caplog.text


def test_polls_straight_away_and_then_on_the_clock_until_stopped() -> None:
    stop = threading.Event()
    polls: list[int] = []

    def poll() -> None:
        polls.append(1)
        if len(polls) >= 3:
            stop.set()

    poll_until_stopped(poll, 0.01, stop).join(timeout=5)

    assert len(polls) == 3
