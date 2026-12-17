from datetime import UTC, datetime
from typing import Any

import pytest

from smartthings_relay.tado.auth import TadoError
from smartthings_relay.tado.client import API_URL, TadoClient, ZoneSample
from smartthings_relay.tado.http import Response
from tests.tado_fakes import FakeHttp, ok

ME = API_URL + "/me"
ZONES = API_URL + "/homes/123/zones"
STATES = API_URL + "/homes/123/zoneStates"
AT = "2026-07-22T14:00:00.000Z"


def client(url: str, answer: Response) -> tuple[TadoClient, FakeHttp]:
    http = FakeHttp({url: [answer]})
    return TadoClient(http), http


def test_finds_the_first_home() -> None:
    tado, http = client(ME, ok({"homes": [{"id": 123, "name": "Home"}, {"id": 456}]}))

    assert tado.home_id("token-1") == "123"
    assert http.gets == [(ME, "token-1")]


@pytest.mark.parametrize("body", [{"homes": []}, {"homes": "none"}, {}, {"homes": ["home"]}, {"homes": [{"name": "Home"}]}])
def test_complains_when_there_is_no_home(body: Any) -> None:
    with pytest.raises(TadoError, match="no home"):
        client(ME, ok(body))[0].home_id("token-1")


def test_complains_when_tado_answers_with_an_error() -> None:
    with pytest.raises(TadoError, match="/me answered 403"):
        client(ME, Response(403, None))[0].home_id("token-1")


def test_complains_when_the_answer_is_not_an_object() -> None:
    with pytest.raises(TadoError, match="JSON object"):
        client(ME, ok([]))[0].home_id("token-1")


def test_names_the_zones() -> None:
    tado, _ = client(ZONES, ok([{"id": 1, "name": "Sample room"}, {"id": 2}, {"name": "no id"}, "junk"]))

    assert tado.zone_names("token-1", "123") == {"1": "Sample room", "2": ""}


def test_complains_when_zones_are_not_a_list() -> None:
    with pytest.raises(TadoError, match="not a list"):
        client(ZONES, ok({}))[0].zone_names("token-1", "123")


def test_reads_each_zones_temperature_and_humidity() -> None:
    states = {
        "zoneStates": {
            "1": {
                "sensorDataPoints": {
                    "insideTemperature": {"celsius": 19.5, "fahrenheit": 67.1, "timestamp": AT},
                    "humidity": {"percentage": 55, "timestamp": AT},
                }
            },
            # Hot water: no sensors.
            "0": {"sensorDataPoints": {}},
            "2": {"sensorDataPoints": None},
            # Readings tado° sent in a shape it should not have are skipped.
            "3": {
                "sensorDataPoints": {
                    "insideTemperature": {"celsius": True, "timestamp": AT},
                    "humidity": {"percentage": 50, "timestamp": "yesterday"},
                }
            },
            "4": {"sensorDataPoints": {"insideTemperature": {"celsius": 20}, "humidity": "dry"}},
        }
    }
    tado, _ = client(STATES, ok(states))

    at = datetime(2026, 7, 22, 14, 0, tzinfo=UTC)
    assert tado.zone_samples("token-1", "123") == [
        ZoneSample("1", "temperature", 19.5, at),
        ZoneSample("1", "humidity", 55.0, at),
    ]


@pytest.mark.parametrize("body", [{}, {"zoneStates": []}])
def test_complains_when_zone_states_are_missing(body: Any) -> None:
    with pytest.raises(TadoError, match="zone states are missing"):
        client(STATES, ok(body))[0].zone_samples("token-1", "123")


def test_complains_when_a_zone_state_is_not_an_object() -> None:
    with pytest.raises(TadoError, match="JSON object"):
        client(STATES, ok({"zoneStates": {"1": "on"}}))[0].zone_samples("token-1", "123")
