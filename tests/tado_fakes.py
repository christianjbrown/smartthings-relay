"""Stand-ins shared by the tado° tests."""

from typing import Any

from smartthings_relay.tado.http import Response


class FakeHttp:
    """Answers from a queue per address, and remembers what was asked."""

    def __init__(self, answers: dict[str, list[Response | OSError]]) -> None:
        self._answers = answers
        self.gets: list[tuple[str, str]] = []
        self.posts: list[tuple[str, dict[str, str]]] = []

    def get(self, url: str, token: str) -> Response:
        self.gets.append((url, token))
        return self._next(url)

    def post_form(self, url: str, form: dict[str, str]) -> Response:
        self.posts.append((url, form))
        return self._next(url)

    def _next(self, url: str) -> Response:
        answer = self._answers[url].pop(0)
        if isinstance(answer, OSError):
            raise answer
        return answer


class MemoryTokenStore:
    def __init__(self, token: str | None = None) -> None:
        self.token = token

    def load(self) -> str | None:
        return self.token

    def save(self, token: str) -> None:
        self.token = token


def ok(body: Any) -> Response:
    return Response(200, body)
