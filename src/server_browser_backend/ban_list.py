from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from threading import Lock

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
    _publication_lock: Lock = field(
        default_factory=Lock, init=False, repr=False, compare=False
    )

    def require_unbanned(self, source: str, playfab_id: str) -> None:
        if self.playfab_ids.contains(playfab_id) or self.ips.contains(source):
            raise Banned()

    @contextmanager
    def admission(self, source: str, playfab_id: str) -> Iterator[None]:
        """Serialize the final ban decision and admission publication with admin writes."""
        with self._publication_lock:
            self.require_unbanned(source, playfab_id)
            yield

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
        # Acquire before either list's writer lock; writers never acquire join locks.
        with self._publication_lock:
            return (
                (not networks or self.ips.change_entries(key, networks, remove=remove))
                and (not accounts or self.playfab_ids.change_entries(key, accounts, remove=remove))
            )

    def snapshot(self, key: str) -> tuple[list[str], list[str]]:
        with self._publication_lock:
            ips = self.ips.get_all(key)
            playfab_ids = self.playfab_ids.get_all(key)
        return sorted(map(str, ips)), sorted(playfab_ids)
