"""Plain JSON over HTTP, answering with the status rather than raising on it."""

import json
from dataclasses import dataclass
from typing import Any, Protocol
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

USER_AGENT = "smartthings-relay"
GET = "GET"
POST = "POST"
FORM_CONTENT_TYPE = "application/x-www-form-urlencoded"
WEB_SCHEMES = ("https://", "http://")


@dataclass(frozen=True)
class Response:
    status: int
    # The decoded JSON, or None when the body was empty or not JSON.
    body: Any

    @property
    def ok(self) -> bool:
        return HTTP_OK_FIRST <= self.status <= HTTP_OK_LAST


HTTP_OK_FIRST = 200
HTTP_OK_LAST = 299


class JsonHttp(Protocol):
    def get(self, url: str, token: str) -> Response:
        """GET with a bearer token. Raises OSError only when nothing came back."""
        ...

    def post_form(self, url: str, form: dict[str, str]) -> Response:
        """POST a form. Raises OSError only when nothing came back."""
        ...


class UrllibJsonHttp:
    def __init__(self, timeout_seconds: float) -> None:
        self._timeout_seconds = timeout_seconds

    def get(self, url: str, token: str) -> Response:
        headers = {"User-Agent": USER_AGENT, "Authorization": f"Bearer {token}"}
        return self._send(Request(_web_address(url), headers=headers, method=GET))  # noqa: S310 - checked by _web_address

    def post_form(self, url: str, form: dict[str, str]) -> Response:
        headers = {"User-Agent": USER_AGENT, "Content-Type": FORM_CONTENT_TYPE}
        return self._send(Request(_web_address(url), data=urlencode(form).encode(), headers=headers, method=POST))  # noqa: S310

    def _send(self, request: Request) -> Response:
        try:
            with urlopen(request, timeout=self._timeout_seconds) as answer:  # noqa: S310 - checked above
                return Response(answer.status, _decode(answer.read()))
        except HTTPError as error:
            with error:
                return Response(error.code, _decode(error.read()))


def _web_address(url: str) -> str:
    if not url.startswith(WEB_SCHEMES):
        raise ValueError(f"not a web address: {url}")
    return url


def _decode(raw: bytes) -> Any:
    try:
        return json.loads(raw)
    except ValueError:
        return None
