from __future__ import annotations

import logging
import secrets
import threading
import hashlib
from contextlib import contextmanager
from datetime import datetime
from typing import Callable, Dict, List, Optional, Iterator
from ipaddress import IPv4Address, IPv6Address

from server_browser_backend.models.base_models import Server
from server_browser_backend.secured_resource import SecuredResource

logger = logging.getLogger(__name__)


class InvalidSecretKey(Exception):
    pass


class SecretKeyMissing(Exception):
    pass


class RegistryCapacity(Exception):
    """Registration budget exhausted; existing servers remain registered."""


class InvalidJoinRegistration(Exception):
    pass


class ServerList:
    """Maintains a map of servers keyed off their unique id.
    Servers are registered with a unique id and a secret key.
    Servers can update their information with the secret key.
    """

    def __init__(
        self,
        heartbeat_timeout: float = 65,
        *,
        max_servers: int = 1024,
        max_servers_per_ip: int = 16,
    ):
        if any(
            type(value) is not int or value <= 0
            for value in (max_servers, max_servers_per_ip)
        ):
            raise ValueError("Registry limits must be positive integers")
        self.servers: Dict[str, SecuredResource[Server]] = {}
        self.heartbeat_timeout = heartbeat_timeout
        self.max_servers = max_servers
        self.max_servers_per_ip = max_servers_per_ip
        self.servers_mutex = threading.Lock()

    def exists(self, server_id: str) -> bool:
        """Returns true if a server with the given id exists."""
        with self.servers_mutex:
            return server_id in self.servers

    @contextmanager
    def join_target(
        self,
        client_ip: IPv4Address | IPv6Address,
        target_ip: IPv4Address | IPv6Address,
        port: int,
    ) -> Iterator[tuple[str, bytes]]:
        """Hold registration identity stable through a bounded ticket-store write."""
        with self.servers_mutex:
            now = datetime.now().timestamp()
            matches = [
                (server_id, secured)
                for server_id, secured in self.servers.items()
                if secured.resource.last_heartbeat + self.heartbeat_timeout > now
                and secured.resource.address_for(client_ip) == target_ip
                and secured.resource.ports.game == port
            ]
            if len(matches) != 1:
                raise InvalidJoinRegistration()
            server_id, secured = matches[0]
            yield server_id, hashlib.sha256(secured.secret_key.encode()).digest()

    @contextmanager
    def join_registration(
        self, server_id: str, key: str, source_ip: IPv4Address | IPv6Address
    ) -> Iterator[bytes]:
        """Authenticate without renewing the lease; serialize with deletion/update."""
        with self.servers_mutex:
            secured = self.servers.get(server_id)
            if (
                secured is None
                or not secured.validate(key)
                or secured.resource.ip_address != source_ip
                or secured.resource.last_heartbeat + self.heartbeat_timeout
                <= datetime.now().timestamp()
            ):
                raise InvalidJoinRegistration()
            yield hashlib.sha256(secured.secret_key.encode()).digest()

    def register(self, server: Server) -> str:
        """Registers a server and returns a secret key."""
        with self.servers_mutex:
            current_time = datetime.now().timestamp()
            expired = self._process_heartbeat_timeouts(current_time)
            full = (
                len(self.servers) >= self.max_servers
                or sum(
                    value.resource.ip_address == server.ip_address
                    for value in self.servers.values()
                )
                >= self.max_servers_per_ip
            )
            if not full:
                key = secrets.token_hex(128)
                self.servers[server.unique_id] = SecuredResource(key, server)
        self._log_expired(expired, current_time)
        if full:
            raise RegistryCapacity("Server registration budget exhausted")
        return key

    def update(
        self, server_id: str, key: str, func: Callable[[Server], Server]
    ) -> Optional[Server]:
        """Updates a server with the given id and key."""
        with self.servers_mutex:
            secured_server = self.servers.get(server_id)
            if secured_server is None:
                return None
            result = secured_server.with_resource(key, func(secured_server.resource))

            if result is None:
                raise InvalidSecretKey()

            self.servers[server_id] = result

            return result.resource

    def delete(self, server_id: str, key: str) -> Optional[Server]:
        """Remove the server with the given id from the server list and return it."""
        with self.servers_mutex:
            server = self.servers.get(server_id)
            if server is None:
                return None

            if not server.validate(key):
                raise InvalidSecretKey()
            del self.servers[server_id]
            return server.resource

    def get(self, server_id: str) -> Optional[Server]:
        """Gets the server with the given id."""
        with self.servers_mutex:
            secured_server = self.servers.get(server_id)
            if secured_server is None:
                return None

            return secured_server.resource

    def get_all(self, *, include_unlisted: bool = False) -> List[Server]:
        """Return live listings; only lease management includes private entries."""
        with self.servers_mutex:
            current_time = datetime.now().timestamp()
            expired = self._process_heartbeat_timeouts(current_time)
            servers = [
                secured_server.resource for secured_server in self.servers.values()
                if include_unlisted or secured_server.resource.listed
            ]
        # Log outside the lock: a remote log sink must not block registry operations.
        self._log_expired(expired, current_time)
        return servers

    def _log_expired(self, expired: List[Server], current_time: float) -> None:
        for server in expired:
            logger.info(
                "Server registration expired server_id=%r name=%r ip=%s game_port=%s age_seconds=%.1f timeout_seconds=%s",
                server.unique_id,
                server.name,
                server.ip_address,
                server.ports.game,
                current_time - server.last_heartbeat,
                self.heartbeat_timeout,
            )

    def clear(self) -> None:
        """Clears all registered servers."""
        with self.servers_mutex:
            self.servers.clear()

    def _process_heartbeat_timeouts(self, current_time: float) -> List[Server]:
        """Remove expired records while the caller holds the registry lock."""
        expired = [
            server_id
            for server_id, server in self.servers.items()
            if server.resource.last_heartbeat + self.heartbeat_timeout < current_time
        ]
        return [self.servers.pop(server_id).resource for server_id in expired]
