import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

import pytest

from smartthings_relay.tado.http import Response, UrllibJsonHttp

SEEN: list[dict[str, Any]] = []


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        SEEN.append({"path": self.path, "auth": self.headers.get("Authorization")})
        self._answer(200, json.dumps({"hello": "world"}).encode())

    def do_POST(self) -> None:
        body = self.rfile.read(int(self.headers["Content-Length"]))
        SEEN.append({"path": self.path, "body": body.decode(), "type": self.headers.get("Content-Type")})
        if self.path == "/refused":
            self._answer(400, json.dumps({"error": "invalid_grant"}).encode())
        else:
            self._answer(200, b"not json")

    def _answer(self, status: int, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: Any) -> None:
        pass


@pytest.fixture
def base_url() -> Iterator[str]:
    SEEN.clear()
    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


def test_gets_json_with_a_bearer_token(base_url: str) -> None:
    answer = UrllibJsonHttp(5).get(base_url + "/me", "token-1")

    assert answer == Response(200, {"hello": "world"})
    assert answer.ok
    assert SEEN == [{"path": "/me", "auth": "Bearer token-1"}]


def test_posts_a_form_and_keeps_a_body_that_is_not_json_as_none(base_url: str) -> None:
    answer = UrllibJsonHttp(5).post_form(base_url + "/token", {"grant_type": "refresh_token", "client_id": "a b"})

    assert answer == Response(200, None)
    assert SEEN == [{"path": "/token", "body": "grant_type=refresh_token&client_id=a+b", "type": "application/x-www-form-urlencoded"}]


def test_answers_an_error_status_instead_of_raising(base_url: str) -> None:
    answer = UrllibJsonHttp(5).post_form(base_url + "/refused", {})

    assert answer == Response(400, {"error": "invalid_grant"})
    assert not answer.ok


def test_refuses_an_address_that_is_not_on_the_web() -> None:
    with pytest.raises(ValueError, match="not a web address"):
        UrllibJsonHttp(5).get("file:///etc/passwd", "token")
