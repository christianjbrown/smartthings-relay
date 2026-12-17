"""Settings, all from the environment that docker-compose.yml hands the container."""

from collections.abc import Mapping
from dataclasses import dataclass

# Rooms are listed as "<device id>=<room>", separated by ROOM_SEPARATOR.
ROOM_SEPARATOR = ";"
ROOM_MARK = "="
LIST_SEPARATOR = ","
# TADO_ENABLED is one of these.
ENABLED = "true"
DISABLED = frozenset({"false", ""})


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class TadoSettings:
    # tado°'s public client id for its device code sign-in.
    client_id: str
    # Where the refresh token is kept, on a volume so it outlives the container.
    token_file: str
    poll_seconds: float
    # What the website calls each thermostat; its room comes from the tado° zone's name.
    label: str

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> "TadoSettings":
        try:
            return cls(
                client_id=_required(env, "TADO_CLIENT_ID"),
                token_file=_required(env, "TADO_TOKEN_FILE"),
                poll_seconds=_positive(_required(env, "TADO_POLL_SECONDS"), "TADO_POLL_SECONDS"),
                label=_required(env, "TADO_LABEL"),
            )
        except ValueError as error:
            raise ConfigError(str(error)) from error


@dataclass(frozen=True)
class Settings:
    listen_port: int
    # Where the batches go, and the secret it expects. Empty URL: log the batches instead.
    endpoint_url: str
    endpoint_secret: str
    send_seconds: float
    http_timeout_seconds: float
    # Each sensor's room by device id. The hub's drivers do not know rooms.
    rooms: dict[str, str]
    # Addresses allowed to post readings, normally just the hub. Empty for any.
    allowed_clients: frozenset[str]
    # Set when TADO_ENABLED is true.
    tado: TadoSettings | None

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> "Settings":
        endpoint_url = env.get("ENDPOINT_URL", "").strip()
        endpoint_secret = env.get("ENDPOINT_SECRET", "").strip()
        if endpoint_url and not endpoint_secret:
            raise ConfigError("ENDPOINT_SECRET is needed with ENDPOINT_URL")
        try:
            return cls(
                listen_port=int(_required(env, "LISTEN_PORT")),
                endpoint_url=endpoint_url,
                endpoint_secret=endpoint_secret,
                send_seconds=_positive(_required(env, "SEND_SECONDS"), "SEND_SECONDS"),
                http_timeout_seconds=_positive(_required(env, "HTTP_TIMEOUT_SECONDS"), "HTTP_TIMEOUT_SECONDS"),
                rooms=_rooms(env.get("ROOMS", "")),
                allowed_clients=frozenset(part.strip() for part in env.get("ALLOWED_CLIENTS", "").split(LIST_SEPARATOR) if part.strip()),
                tado=TadoSettings.from_env(env) if _enabled(env, "TADO_ENABLED") else None,
            )
        except ValueError as error:
            raise ConfigError(str(error)) from error


def _required(env: Mapping[str, str], key: str) -> str:
    value = env.get(key, "").strip()
    if not value:
        raise ValueError(f"missing setting: {key}")
    return value


def _enabled(env: Mapping[str, str], key: str) -> bool:
    value = env.get(key, "").strip().lower()
    if value == ENABLED:
        return True
    if value in DISABLED:
        return False
    raise ValueError(f"{key} must be {ENABLED} or false")


def _positive(value: str, key: str) -> float:
    number = float(value)
    if number <= 0:
        raise ValueError(f"{key} must be more than zero")
    return number


def _rooms(value: str) -> dict[str, str]:
    rooms: dict[str, str] = {}
    for entry in filter(None, (part.strip() for part in value.split(ROOM_SEPARATOR))):
        device_id, mark, room = entry.partition(ROOM_MARK)
        if not mark or not device_id.strip() or not room.strip():
            raise ValueError(f'ROOMS entries look like "<device id>{ROOM_MARK}<room>", not "{entry}"')
        rooms[device_id.strip()] = room.strip()
    return rooms
