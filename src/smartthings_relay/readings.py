"""Readings, and the latest of each waiting to go to the cloud."""

import threading
from dataclasses import dataclass
from datetime import datetime

TEMPERATURE = "temperature"
HUMIDITY = "humidity"
MEASUREMENTS = frozenset({TEMPERATURE, HUMIDITY})


@dataclass(frozen=True)
class Reading:
    device_id: str
    # What the hub calls the sensor; empty when the driver did not say.
    label: str
    measurement: str
    value: float
    # When it reached the relay. Drivers send readings the moment they arrive, so this is
    # when the sensor reported it, give or take a second.
    at: datetime
    # The room, when the source knows it. ROOMS in the settings wins over it.
    room: str = ""


class Pending:
    """The newest reading of each measurement from each sensor, until the cloud has it.

    The receiver adds to it from its own threads while the sender takes from it, so every
    change happens under a lock.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._latest: dict[tuple[str, str], Reading] = {}

    def put(self, reading: Reading) -> None:
        with self._lock:
            self._latest[reading.device_id, reading.measurement] = reading

    def snapshot(self) -> list[Reading]:
        with self._lock:
            return list(self._latest.values())

    def clear(self, sent: list[Reading]) -> None:
        """Forget what was sent, keeping anything newer that arrived while it was going."""
        with self._lock:
            for reading in sent:
                key = reading.device_id, reading.measurement
                if self._latest.get(key) == reading:
                    del self._latest[key]
