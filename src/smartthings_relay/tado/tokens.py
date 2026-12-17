"""Where the tado° refresh token lives between runs.

tado° hands out a new refresh token every time one is used and revokes the old one, so
the newest has to be written down straight away or the next run is signed out.
"""

import os
from pathlib import Path
from typing import Protocol

# Only the relay's own user can read the token.
TOKEN_FILE_MODE = 0o600
TEMPORARY_SUFFIX = ".new"


class TokenStore(Protocol):
    def load(self) -> str | None:
        """The refresh token, or None before anyone has signed in."""
        ...

    def save(self, token: str) -> None: ...


class FileTokenStore:
    def __init__(self, path: Path) -> None:
        self._path = path

    def load(self) -> str | None:
        try:
            token = self._path.read_text().strip()
        except FileNotFoundError:
            return None
        return token or None

    def save(self, token: str) -> None:
        # Written aside and swapped in, so a crash halfway never leaves half a token.
        temporary = self._path.with_name(self._path.name + TEMPORARY_SUFFIX)
        temporary.write_text(token)
        temporary.chmod(TOKEN_FILE_MODE)
        os.replace(temporary, self._path)
