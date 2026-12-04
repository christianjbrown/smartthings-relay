from datetime import UTC, datetime

from smartthings_relay.readings import Pending, Reading

AT = datetime(2026, 7, 22, 14, 0, tzinfo=UTC)
LATER = datetime(2026, 7, 22, 14, 5, tzinfo=UTC)


def reading(device_id: str = "sensor-1", measurement: str = "temperature", value: float = 21.5, at: datetime = AT) -> Reading:
    return Reading(device_id, "Sample sensor", measurement, value, at)


def test_keeps_only_the_newest_of_each_measurement_from_each_sensor() -> None:
    pending = Pending()
    pending.put(reading(value=20.0))
    pending.put(reading(value=21.0, at=LATER))
    pending.put(reading(measurement="humidity", value=50.0))
    pending.put(reading(device_id="sensor-2", value=19.0))

    assert pending.snapshot() == [
        reading(value=21.0, at=LATER),
        reading(measurement="humidity", value=50.0),
        reading(device_id="sensor-2", value=19.0),
    ]


def test_clear_forgets_what_was_sent_but_keeps_what_arrived_since() -> None:
    pending = Pending()
    pending.put(reading())
    pending.put(reading(measurement="humidity", value=50.0))
    sent = pending.snapshot()
    pending.put(reading(value=22.0, at=LATER))

    pending.clear(sent)

    assert pending.snapshot() == [reading(value=22.0, at=LATER)]
