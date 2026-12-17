import pytest

from smartthings_relay.config import ConfigError, Settings, TadoSettings

ENV = {
    "LISTEN_PORT": "8099",
    "ENDPOINT_URL": "https://example.com/readings",
    "ENDPOINT_SECRET": "secret",
    "SEND_SECONDS": "300",
    "HTTP_TIMEOUT_SECONDS": "10",
    "ROOMS": "sensor-1 = Sample room ; sensor-2=Other room;",
    "ALLOWED_CLIENTS": "192.0.2.10, 192.0.2.11,",
}


def test_reads_every_setting() -> None:
    settings = Settings.from_env(ENV)

    assert settings.listen_port == 8099
    assert settings.endpoint_url == "https://example.com/readings"
    assert settings.endpoint_secret == "secret"
    assert settings.send_seconds == 300
    assert settings.http_timeout_seconds == 10
    assert settings.rooms == {"sensor-1": "Sample room", "sensor-2": "Other room"}
    assert settings.allowed_clients == frozenset({"192.0.2.10", "192.0.2.11"})
    assert settings.tado is None


TADO_ENV = {
    "TADO_ENABLED": "True",
    "TADO_CLIENT_ID": "client-1",
    "TADO_TOKEN_FILE": "/data/token",
    "TADO_POLL_SECONDS": "1800",
    "TADO_LABEL": "Thermostat",
}


def test_reads_the_tado_settings_when_it_is_enabled() -> None:
    settings = Settings.from_env({**ENV, **TADO_ENV})

    assert settings.tado == TadoSettings("client-1", "/data/token", 1800, "Thermostat")
    assert Settings.from_env({**ENV, **TADO_ENV, "TADO_ENABLED": "false"}).tado is None


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"TADO_ENABLED": "yes"}, "TADO_ENABLED must be true or false"),
        ({"TADO_CLIENT_ID": ""}, "missing setting: TADO_CLIENT_ID"),
        ({"TADO_POLL_SECONDS": "-1"}, "TADO_POLL_SECONDS must be more than zero"),
    ],
)
def test_refuses_bad_tado_settings(overrides: dict[str, str], message: str) -> None:
    with pytest.raises(ConfigError, match=message):
        Settings.from_env({**ENV, **TADO_ENV, **overrides})


def test_optional_settings_can_be_left_out() -> None:
    settings = Settings.from_env({"LISTEN_PORT": "8099", "SEND_SECONDS": "300", "HTTP_TIMEOUT_SECONDS": "10"})

    assert settings.endpoint_url == ""
    assert settings.rooms == {}
    assert settings.allowed_clients == frozenset()


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"ENDPOINT_SECRET": ""}, "ENDPOINT_SECRET is needed with ENDPOINT_URL"),
        ({"LISTEN_PORT": ""}, "missing setting: LISTEN_PORT"),
        ({"LISTEN_PORT": "port"}, "invalid literal"),
        ({"SEND_SECONDS": "0"}, "SEND_SECONDS must be more than zero"),
        ({"ROOMS": "sensor-1"}, 'ROOMS entries look like "<device id>=<room>", not "sensor-1"'),
        ({"ROOMS": "=Sample room"}, "ROOMS entries look like"),
        ({"ROOMS": "sensor-1="}, "ROOMS entries look like"),
    ],
)
def test_refuses_bad_settings(overrides: dict[str, str], message: str) -> None:
    with pytest.raises(ConfigError, match=message):
        Settings.from_env({**ENV, **overrides})
