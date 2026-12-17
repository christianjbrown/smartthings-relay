"""Asks tado° for its thermostats' readings and passes on any new ones."""

import logging
import threading
from collections.abc import Callable

from smartthings_relay.readings import Pending, Reading
from smartthings_relay.tado.auth import SignedOut, TadoAuth, TadoError
from smartthings_relay.tado.client import TadoClient, ZoneSample

DEVICE_ID_PREFIX = "tado"
SIGN_IN_COMMAND = "docker compose run --rm relay python -m smartthings_relay.tado.login"


class TadoPoller:
    def __init__(self, auth: TadoAuth, client: TadoClient, pending: Pending, label: str, logger: logging.Logger) -> None:
        self._auth = auth
        self._client = client
        self._pending = pending
        self._label = label
        self._logger = logger
        self._home_id: str | None = None
        self._zone_names: dict[str, str] = {}
        # When each zone's measurement was last passed on, so an unchanged one is not sent twice.
        self._passed_on: dict[tuple[str, str], object] = {}

    def poll(self) -> None:
        try:
            samples = self._samples()
        except SignedOut as error:
            self._logger.error("tado°: %s. Sign in again with: %s", error, SIGN_IN_COMMAND)
            return
        except (TadoError, OSError) as error:
            self._logger.warning("tado°: could not read the thermostats, trying again next time: %s", error)
            return
        for sample in samples:
            self._pass_on(sample)

    def _samples(self) -> list[ZoneSample]:
        token = self._auth.access_token()
        if self._home_id is None:
            self._home_id = self._client.home_id(token)
        samples = self._client.zone_samples(token, self._home_id)
        if any(sample.zone_id not in self._zone_names for sample in samples):
            self._zone_names = self._client.zone_names(token, self._home_id)
        return samples

    def _pass_on(self, sample: ZoneSample) -> None:
        key = sample.zone_id, sample.measurement
        if self._passed_on.get(key) == sample.at:
            return
        self._passed_on[key] = sample.at
        device_id = f"{DEVICE_ID_PREFIX}-{self._home_id}-{sample.zone_id}"
        room = self._zone_names.get(sample.zone_id, "")
        self._pending.put(Reading(device_id, self._label, sample.measurement, sample.value, sample.at, room))
        self._logger.info("tado° %s %s = %s", room, sample.measurement, sample.value)


def poll_until_stopped(poll: Callable[[], None], seconds: float, stop: threading.Event) -> threading.Thread:
    """Polls straight away, then every so many seconds, on its own thread."""

    def run() -> None:
        poll()
        while not stop.wait(seconds):
            poll()

    thread = threading.Thread(target=run, name="tado-poller", daemon=True)
    thread.start()
    return thread
