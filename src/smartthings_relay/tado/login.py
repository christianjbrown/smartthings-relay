"""Signs the relay in to tado° once, from the command line:

    docker compose run --rm relay python -m smartthings_relay.tado.login

It prints a link. Open it, sign in to tado° and approve, and the relay keeps the
refresh token it is given from then on.
"""

import os
import sys
import time
from collections.abc import Callable, Mapping
from http import HTTPStatus
from pathlib import Path
from typing import TextIO

from smartthings_relay.config import TadoSettings
from smartthings_relay.tado.auth import TOKEN_URL, TadoError
from smartthings_relay.tado.http import JsonHttp, UrllibJsonHttp
from smartthings_relay.tado.tokens import FileTokenStore, TokenStore

DEVICE_AUTHORIZE_URL = "https://login.tado.com/oauth2/device_authorize"
DEVICE_CODE_GRANT = "urn:ietf:params:oauth:grant-type:device_code"
SCOPE = "offline_access"
# Answers that mean "keep asking": not approved yet, or asking too often.
STILL_WAITING = frozenset({"authorization_pending", "slow_down"})
SLOW_DOWN = "slow_down"
SLOW_DOWN_EXTRA_SECONDS = 5
HTTP_TIMEOUT_SECONDS = 15


def sign_in(http: JsonHttp, store: TokenStore, client_id: str, sleep: Callable[[float], None], out: TextIO) -> None:
    started = http.post_form(DEVICE_AUTHORIZE_URL, {"client_id": client_id, "scope": SCOPE})
    body = started.body if started.ok and isinstance(started.body, dict) else {}
    device_code, link = body.get("device_code"), body.get("verification_uri_complete")
    interval, expires_in = body.get("interval"), body.get("expires_in")
    if not isinstance(device_code, str) or not isinstance(link, str) or not isinstance(interval, int) or not isinstance(expires_in, int):
        raise TadoError(f"tado° did not start a sign-in ({started.status})")
    out.write(f"Open this link, sign in to tado° and approve:\n\n    {link}\n\nWaiting...\n")
    out.flush()
    waited = 0
    while waited < expires_in:
        sleep(interval)
        waited += interval
        answer = http.post_form(TOKEN_URL, {"client_id": client_id, "grant_type": DEVICE_CODE_GRANT, "device_code": device_code})
        error = answer.body.get("error") if isinstance(answer.body, dict) else None
        if answer.status == HTTPStatus.BAD_REQUEST and error in STILL_WAITING:
            interval += SLOW_DOWN_EXTRA_SECONDS if error == SLOW_DOWN else 0
            continue
        token = answer.body.get("refresh_token") if answer.ok and isinstance(answer.body, dict) else None
        if not isinstance(token, str):
            raise TadoError(f"tado° refused the sign-in ({answer.status}, {error})")
        store.save(token)
        out.write("Signed in. The relay picks it up on its next poll.\n")
        return
    raise TadoError("the link expired before it was approved")


def main(environ: Mapping[str, str], out: TextIO) -> None:
    settings = TadoSettings.from_env(environ)
    sign_in(UrllibJsonHttp(HTTP_TIMEOUT_SECONDS), FileTokenStore(Path(settings.token_file)), settings.client_id, time.sleep, out)


if __name__ == "__main__":
    main(os.environ, sys.stdout)
