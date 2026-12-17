import stat
from pathlib import Path

from smartthings_relay.tado.tokens import FileTokenStore


def test_nothing_is_stored_before_signing_in(tmp_path: Path) -> None:
    assert FileTokenStore(tmp_path / "token").load() is None


def test_an_empty_file_counts_as_nothing(tmp_path: Path) -> None:
    (tmp_path / "token").write_text("\n")

    assert FileTokenStore(tmp_path / "token").load() is None


def test_saves_and_loads_the_token_readable_only_by_its_owner(tmp_path: Path) -> None:
    store = FileTokenStore(tmp_path / "token")

    store.save("refresh-1")
    store.save("refresh-2")

    assert store.load() == "refresh-2"
    assert stat.S_IMODE((tmp_path / "token").stat().st_mode) == 0o600
    assert [path.name for path in tmp_path.iterdir()] == ["token"]
