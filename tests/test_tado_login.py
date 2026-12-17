import io
from pathlib import Path

import pytest

from smartthings_relay.tado import login
from smartthings_relay.tado.auth import TOKEN_URL, TadoError
from smartthings_relay.tado.http import Response
from smartthings_relay.tado.login import DEVICE_AUTHORIZE_URL, sign_in
from tests.tado_fakes import FakeHttp, MemoryTokenStore, ok

STARTED = ok(
    {"device_code": "device-1", "verification_uri_complete": "https://login.example/device?code=ABC", "interval": 5, "expires_in": 12}
)
PENDING = Response(400, {"error": "authorization_pending"})
SLOW_DOWN = Response(400, {"error": "slow_down"})


def test_prints_the_link_waits_for_approval_and_keeps_the_token() -> None:
    http = FakeHttp({DEVICE_AUTHORIZE_URL: [STARTED], TOKEN_URL: [SLOW_DOWN, ok({"access_token": "a", "refresh_token": "refresh-1"})]})
    store, out, slept = MemoryTokenStore(), io.StringIO(), []

    sign_in(http, store, "client-1", slept.append, out)

    assert store.token == "refresh-1"
    assert "https://login.example/device?code=ABC" in out.getvalue()
    assert slept == [5, 10]
    assert http.posts[0] == (DEVICE_AUTHORIZE_URL, {"client_id": "client-1", "scope": "offline_access"})
    assert http.posts[1][1] == {
        "client_id": "client-1",
        "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
        "device_code": "device-1",
    }


def test_gives_up_when_the_link_expires() -> None:
    http = FakeHttp({DEVICE_AUTHORIZE_URL: [STARTED], TOKEN_URL: [PENDING, PENDING, PENDING]})

    with pytest.raises(TadoError, match="expired"):
        sign_in(http, MemoryTokenStore(), "client-1", lambda _: None, io.StringIO())


@pytest.mark.parametrize("answer", [Response(400, {"error": "access_denied"}), ok({"access_token": "a"}), Response(500, None)])
def test_stops_when_tado_refuses(answer: Response) -> None:
    store = MemoryTokenStore()

    with pytest.raises(TadoError, match="refused the sign-in"):
        sign_in(FakeHttp({DEVICE_AUTHORIZE_URL: [STARTED], TOKEN_URL: [answer]}), store, "client-1", lambda _: None, io.StringIO())
    assert store.token is None


@pytest.mark.parametrize("answer", [Response(400, None), ok({"device_code": "device-1"}), ok([])])
def test_stops_when_tado_does_not_start_a_sign_in(answer: Response) -> None:
    with pytest.raises(TadoError, match="did not start"):
        sign_in(FakeHttp({DEVICE_AUTHORIZE_URL: [answer]}), MemoryTokenStore(), "client-1", lambda _: None, io.StringIO())


def test_main_signs_in_with_the_settings(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    calls: list[tuple[str, object]] = []
    monkeypatch.setattr(login, "sign_in", lambda _http, store, client_id, _sleep, _out: calls.append((client_id, store)))
    env = {
        "TADO_CLIENT_ID": "client-1",
        "TADO_TOKEN_FILE": str(tmp_path / "token"),
        "TADO_POLL_SECONDS": "1800",
        "TADO_LABEL": "Thermostat",
    }

    login.main(env, io.StringIO())

    assert calls[0][0] == "client-1"
