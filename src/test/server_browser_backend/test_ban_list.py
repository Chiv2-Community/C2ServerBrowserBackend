import pytest

from server_browser_backend.ban_list import BanList
from server_browser_backend.ip_list import IpList
from server_browser_backend.playfab_id_list import PlayFabIDList


def make_ban_list(path):
    return BanList(
        IpList("key", str(path / "ban_list.txt")),
        PlayFabIDList("key", str(path / "playfab_ban_list.txt")),
    )


def test_mixed_ban_list_loads_existing_ip_file_and_persists_account_changes(tmp_path):
    path = tmp_path / "ban_list.txt"
    path.write_text("192.0.2.0/24\n2001:db8::/32", encoding="utf-8")
    bans = make_ban_list(tmp_path)
    before = path.read_bytes()
    assert bans.change_bans("key", [], ["abc123"], remove=False)

    reloaded = make_ban_list(tmp_path)
    assert reloaded.ips.contains("192.0.2.1")
    assert reloaded.playfab_ids.contains("aBc123")
    assert reloaded.snapshot("key") == (["192.0.2.0/24", "2001:db8::/32"], ["ABC123"])
    assert path.read_bytes() == before


@pytest.mark.parametrize("remove", [False, True])
def test_invalid_mixed_batch_does_not_change_bans(tmp_path, remove):
    path = tmp_path / "ban_list.txt"
    bans = make_ban_list(tmp_path)
    assert bans.change_bans("key", ["192.0.2.1"], ["abc"], remove=False)
    initial_file = path.read_bytes()
    initial_snapshot = bans.snapshot("key")

    with pytest.raises(ValueError):
        bans.change_bans("key", ["192.0.2.1", "192.0.2.2"], ["not-hex"], remove=remove)

    assert bans.snapshot("key") == initial_snapshot
    assert path.read_bytes() == initial_file
