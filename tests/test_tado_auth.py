import pytest

from smartthings_relay.tado.auth import TOKEN_URL, SignedOut, TadoAuth, TadoError
from smartthings_relay.tado.http import Response
from tests.tado_fakes import FakeHttp, MemoryTokenStore, ok


def test_swaps_the_refresh_token_for_an_access_token_and_keeps_the_new_one() -> None:
    http = FakeHttp({TOKEN_URL: [ok({"access_token": "access-1", "refresh_token": "refresh-2"})]})
    store = MemoryTokenStore("refresh-1")

    assert TadoAuth(http, store, "client-1").access_token() == "access-1"

    assert http.posts == [(TOKEN_URL, {"client_id": "client-1", "grant_type": "refresh_token", "refresh_token": "refresh-1"})]
    assert store.token == "refresh-2"


def test_is_signed_out_with_no_token() -> None:
    with pytest.raises(SignedOut, match="not signed in"):
        TadoAuth(FakeHttp({}), MemoryTokenStore(), "client-1").access_token()


@pytest.mark.parametrize("status", [400, 401])
def test_is_signed_out_when_tado_refuses_the_token(status: int) -> None:
    http = FakeHttp({TOKEN_URL: [Response(status, {"error": "invalid_grant"})]})

    with pytest.raises(SignedOut, match=str(status)):
        TadoAuth(http, MemoryTokenStore("refresh-1"), "client-1").access_token()


@pytest.mark.parametrize(
    ("answer", "message"),
    [
        (Response(429, None), "answered 429"),
        (ok(["not", "an", "object"]), "answered 200"),
        (ok({"access_token": "access-1"}), "without tokens"),
        (ok({"refresh_token": "refresh-2"}), "without tokens"),
    ],
)
def test_other_failures_are_worth_trying_again(answer: Response, message: str) -> None:
    store = MemoryTokenStore("refresh-1")

    with pytest.raises(TadoError, match=message):
        TadoAuth(FakeHttp({TOKEN_URL: [answer]}), store, "client-1").access_token()
    assert store.token == "refresh-1"
