"""Turns the stored refresh token into a short-lived access token."""

from http import HTTPStatus

from smartthings_relay.tado.http import JsonHttp
from smartthings_relay.tado.tokens import TokenStore

TOKEN_URL = "https://login.tado.com/oauth2/token"  # noqa: S105 - an address, not a secret
REFRESH_GRANT = "refresh_token"
# tado° answers these when the refresh token has expired or been revoked.
SIGNED_OUT_STATUSES = frozenset({HTTPStatus.BAD_REQUEST, HTTPStatus.UNAUTHORIZED})


class SignedOut(Exception):
    """Nobody is signed in, or the sign-in has lapsed. Only signing in again fixes it."""


class TadoError(Exception):
    """tado° did not answer as expected. Worth trying again later."""


class TadoAuth:
    def __init__(self, http: JsonHttp, store: TokenStore, client_id: str) -> None:
        self._http = http
        self._store = store
        self._client_id = client_id

    def access_token(self) -> str:
        refresh_token = self._store.load()
        if refresh_token is None:
            raise SignedOut("not signed in to tado°")
        form = {"client_id": self._client_id, "grant_type": REFRESH_GRANT, "refresh_token": refresh_token}
        answer = self._http.post_form(TOKEN_URL, form)
        if answer.status in SIGNED_OUT_STATUSES:
            raise SignedOut(f"tado° refused the refresh token ({answer.status})")
        if not answer.ok or not isinstance(answer.body, dict):
            raise TadoError(f"token refresh answered {answer.status}")
        access_token, new_refresh_token = answer.body.get("access_token"), answer.body.get("refresh_token")
        if not isinstance(access_token, str) or not isinstance(new_refresh_token, str):
            raise TadoError("token refresh answered without tokens")
        self._store.save(new_refresh_token)
        return access_token
