"""The few tado° API calls the relay makes."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from smartthings_relay.readings import HUMIDITY, TEMPERATURE
from smartthings_relay.tado.auth import TadoError
from smartthings_relay.tado.http import JsonHttp

API_URL = "https://my.tado.com/api/v2"
# Where each measurement sits in a zone's sensorDataPoints, and the field with its value.
SENSOR_FIELDS = {TEMPERATURE: ("insideTemperature", "celsius"), HUMIDITY: ("humidity", "percentage")}
TIMESTAMP_FIELD = "timestamp"


@dataclass(frozen=True)
class ZoneSample:
    zone_id: str
    measurement: str
    value: float
    # When tado° says the thermostat measured it.
    at: datetime


class TadoClient:
    def __init__(self, http: JsonHttp) -> None:
        self._http = http

    def home_id(self, token: str) -> str:
        homes = _dict(self._get(token, "/me")).get("homes")
        if not isinstance(homes, list) or not homes or not isinstance(homes[0], dict) or "id" not in homes[0]:
            raise TadoError("the account has no home")
        return str(homes[0]["id"])

    def zone_names(self, token: str, home_id: str) -> dict[str, str]:
        zones = self._get(token, f"/homes/{home_id}/zones")
        if not isinstance(zones, list):
            raise TadoError("zones are not a list")
        return {str(zone["id"]): str(zone.get("name", "")) for zone in zones if isinstance(zone, dict) and "id" in zone}

    def zone_samples(self, token: str, home_id: str) -> list[ZoneSample]:
        """Every zone's latest temperature and humidity, in one call."""
        states = _dict(self._get(token, f"/homes/{home_id}/zoneStates")).get("zoneStates")
        if not isinstance(states, dict):
            raise TadoError("zone states are missing")
        samples: list[ZoneSample] = []
        for zone_id, state in states.items():
            points = _dict(state).get("sensorDataPoints")
            samples += [sample for measurement in SENSOR_FIELDS if (sample := _sample(str(zone_id), measurement, points)) is not None]
        return samples

    def _get(self, token: str, path: str) -> Any:
        answer = self._http.get(API_URL + path, token)
        if not answer.ok:
            raise TadoError(f"{path} answered {answer.status}")
        return answer.body


def _dict(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise TadoError("expected a JSON object")
    return value


def _sample(zone_id: str, measurement: str, points: Any) -> ZoneSample | None:
    """A zone's reading of one measurement, or None when the zone does not measure it."""
    point_name, value_field = SENSOR_FIELDS[measurement]
    point = points.get(point_name) if isinstance(points, dict) else None
    if not isinstance(point, dict):
        return None
    value, at = point.get(value_field), point.get(TIMESTAMP_FIELD)
    if isinstance(value, bool) or not isinstance(value, int | float) or not isinstance(at, str):
        return None
    try:
        return ZoneSample(zone_id, measurement, float(value), datetime.fromisoformat(at))
    except ValueError:
        return None
