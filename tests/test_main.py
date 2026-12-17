import logging
import threading
from datetime import UTC

import pytest

from smartthings_relay import __main__ as entry
from smartthings_relay.config import Settings, TadoSettings
from smartthings_relay.readings import Pending
from smartthings_relay.sender import LoggingPoster, UrllibPoster

ENV = {"LISTEN_PORT": "0", "SEND_SECONDS": "0.01", "HTTP_TIMEOUT_SECONDS": "1"}


def test_utc_now_is_in_utc() -> None:
    assert entry.utc_now().tzinfo is UTC


def test_poster_for_picks_the_endpoint_when_there_is_one() -> None:
    logger = logging.getLogger("test")
    with_url = Settings.from_env({**ENV, "ENDPOINT_URL": "https://example.com/", "ENDPOINT_SECRET": "secret"})

    assert isinstance(entry.poster_for(with_url, logger), UrllibPoster)
    assert isinstance(entry.poster_for(Settings.from_env(ENV), logger), LoggingPoster)


def test_main_runs_until_stopped(monkeypatch: pytest.MonkeyPatch) -> None:
    sends: list[int] = []
    stop = threading.Event()

    def send(_: object) -> None:
        sends.append(1)
        if len(sends) >= 2:
            stop.set()

    monkeypatch.setattr(entry.Sender, "send", send)
    monkeypatch.setattr(entry.signal, "signal", lambda *_: None)

    entry.main(ENV, stop)

    # At least one send on the clock, and one more on the way out.
    assert len(sends) >= 3


def test_tado_poller_is_built_from_the_settings() -> None:
    poller = entry.tado_poller(TadoSettings("client-1", "/nowhere/token", 1800, "Thermostat"), 1, Pending(), logging.getLogger("test"))

    assert isinstance(poller, entry.TadoPoller)


def test_main_also_polls_tado_when_it_is_enabled(monkeypatch: pytest.MonkeyPatch) -> None:
    polls: list[int] = []
    stop = threading.Event()

    def poll(_: object) -> None:
        polls.append(1)
        stop.set()

    monkeypatch.setattr(entry.TadoPoller, "poll", poll)
    monkeypatch.setattr(entry.Sender, "send", lambda _: None)
    monkeypatch.setattr(entry.signal, "signal", lambda *_: None)
    tado_env = {
        "TADO_ENABLED": "true",
        "TADO_CLIENT_ID": "client-1",
        "TADO_TOKEN_FILE": "/nowhere/token",
        "TADO_POLL_SECONDS": "60",
        "TADO_LABEL": "Thermostat",
    }

    entry.main({**ENV, **tado_env}, stop)

    assert polls == [1]
