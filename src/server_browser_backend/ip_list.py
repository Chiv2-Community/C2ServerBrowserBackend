from ipaddress import IPv4Network, IPv6Network

from server_browser_backend.ip_address import canonical_network
from server_browser_backend.persistent_list import PersistentList


class IpList(PersistentList[IPv4Network | IPv6Network]):
    def __init__(self, key: str, ip_list_path: str):
        self.ip_list_path = ip_list_path
        super().__init__(key, ip_list_path, canonical_network)

    def contains(self, ip_str: str) -> bool:
        try:
            ip = canonical_network(ip_str)
        except ValueError:
            return False
        return any(ip.overlaps(network) for network in self)
