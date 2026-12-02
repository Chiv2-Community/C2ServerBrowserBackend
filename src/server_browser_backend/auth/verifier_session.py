"""Single-flight acquisition of the backend verifier's own PlayFab session."""

from __future__ import annotations

import threading
import time
from typing import Callable


class SessionUnavailable(Exception):
    """Session acquisition failed; never includes provider credentials."""


def valid_session(value: object) -> bool:
    return (
        isinstance(value, str)
        and 1 <= len(value) <= 8192
        and all(33 <= ord(char) <= 126 for char in value)
    )


class ManagedVerifierSession:
    """Re-login on demand, periodically or after explicit session rejection.

    Idle services do not log in. Concurrent requests share one acquisition.
    Failed proactive refreshes retain the old ticket until PlayFab rejects it.
    Neither a refresh failure nor a cooldown makes a rejected ticket reusable.
    """

    def __init__(
        self,
        acquire: Callable[[], str],
        *,
        refresh_seconds: float = 3600,
        retry_seconds: float = 30,
        clock: Callable[[], float] = time.monotonic,
        initial_ticket: str | None = None,
        initial_age: float = 0,
    ):
        if not 60 <= refresh_seconds <= 21600 or not 1 <= retry_seconds <= 300:
            raise ValueError("Invalid verifier session refresh policy")
        if initial_ticket is not None and not valid_session(initial_ticket):
            raise ValueError("Invalid initial verifier session")
        self._acquire = acquire
        self._refresh_seconds = refresh_seconds
        self._retry_seconds = retry_seconds
        self._clock = clock
        self._lock = threading.Lock()
        self._ticket = initial_ticket
        self._refresh_at = (
            clock() + max(0, refresh_seconds - initial_age) if initial_ticket else 0.0
        )
        self._retry_at = 0.0

    def ticket(self) -> str:
        with self._lock:
            now = self._clock()
            if now >= self._refresh_at and now >= self._retry_at:
                try:
                    ticket = self._acquire()
                    if not valid_session(ticket):
                        raise SessionUnavailable()
                except Exception:
                    self._retry_at = self._clock() + self._retry_seconds
                    if self._ticket is None:
                        raise SessionUnavailable("Verifier login unavailable") from None
                else:
                    self._ticket = ticket
                    self._refresh_at = self._clock() + self._refresh_seconds
                    self._retry_at = 0.0
            if self._ticket is None:
                raise SessionUnavailable("Verifier login unavailable")
            return self._ticket

    def invalidate(self, rejected: str, *, cooldown: bool = False) -> None:
        with self._lock:
            # A late failure for an old request must not evict a newer session.
            if self._ticket == rejected:
                self._ticket = None
                self._refresh_at = 0.0
                if cooldown:
                    self._retry_at = self._clock() + self._retry_seconds
