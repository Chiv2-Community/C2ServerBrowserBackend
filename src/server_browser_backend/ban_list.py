from collections.abc import Iterable
from dataclasses import dataclass

from server_browser_backend.auth.game_identity import normalize_playfab_id
from server_browser_backend.ip_address import canonical_network
from server_browser_backend.ip_list import IpList
from server_browser_backend.playfab_id_list import PlayFabIDList


class Banned(Exception):
    pass


class InvalidBanIp(ValueError):
    pass


@dataclass(frozen=True)
class BanList:
    ips: IpList
    playfab_ids: PlayFabIDList

    def validate(self, key: str) -> bool:
        return self.ips.validate(key) and self.playfab_ids.validate(key)

    def change_bans(
        self, key: str, ips: Iterable[str], playfab_ids: Iterable[str], *, remove: bool
    ) -> bool:
        if not self.validate(key):
            return False
        try:
            networks = {canonical_network(ip) for ip in ips}
        except ValueError as error:
            raise InvalidBanIp() from error
        accounts = {normalize_playfab_id(playfab_id) for playfab_id in playfab_ids}
        return (
            (not networks or self.ips.change_entries(key, networks, remove=remove))
            and (not accounts or self.playfab_ids.change_entries(key, accounts, remove=remove))
        )

    def snapshot(self, key: str) -> tuple[list[str], list[str]]:
        return (
            sorted(map(str, self.ips.get_all(key))),
            sorted(self.playfab_ids.get_all(key)),
        )
