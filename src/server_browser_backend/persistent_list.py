import os
import tempfile
from pathlib import Path
from threading import RLock
from typing import Callable, FrozenSet, Generic, Iterable, Iterator, Optional, Set, Sized, TypeVar

from server_browser_backend.secured_resource import SecuredResource

T = TypeVar("T")


class PersistentList(Sized, Iterable[T], Generic[T]):
    _entries: SecuredResource[FrozenSet[T]]

    def __init__(self, key: str, path: str, parse: Callable[[str], T]):
        self._path = Path(path)
        self._parse = parse
        self._mutation_lock = RLock()
        self._entries = SecuredResource(key, frozenset())

        load_result = self.load(key)

        if load_result is None:
            raise ValueError(f"Invalid entries in {self._path.name}.")
        elif not load_result:
            raise ValueError(f"Failed to load {self._path.name}.")

    def __iter__(self) -> Iterator[T]:
        return iter(self._entries.resource)

    def __len__(self) -> int:
        return len(self._entries.resource)

    def _commit(
        self, result: Optional[SecuredResource[FrozenSet[T]]]
    ) -> bool:
        """Writer lock required; publish only after replacing the complete file."""
        if result is None:
            return False
        path = self._path
        descriptor, temporary = tempfile.mkstemp(
            prefix=f".{path.name}-", dir=path.parent
        )
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                stream.write("\n".join(sorted(str(entry) for entry in result.resource)))
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
            self._entries = result
            # Once replaced, memory must agree even if directory fsync fails.
            if os.name == "posix":
                directory = os.open(path.parent, os.O_RDONLY)
                try:
                    os.fsync(directory)
                finally:
                    os.close(directory)
        finally:
            Path(temporary).unlink(missing_ok=True)
        return True

    def load(self, key: str) -> Optional[bool]:
        if not self.validate(key):
            return None
        with self._mutation_lock:
            try:
                if not self._path.exists():
                    return True
                # Close before replacement, including on Windows.
                with self._path.open(encoding="utf-8") as stream:
                    lines = stream.readlines()
                return self.add_all(key, (line.strip() for line in lines))
            except IOError:
                return False

    def validate(self, key: str) -> bool:
        return self._entries.validate(key)

    def save(self, key: str) -> None:
        if not self.validate(key):
            raise ValueError("Invalid secret key.")
        with self._mutation_lock:
            self._commit(self._entries)

    def add(self, key: str, entry: str) -> Optional[bool]:
        return self.add_all(key, [entry])

    def add_all(self, key: str, entries: Iterable[str]) -> Optional[bool]:
        return self._change(key, entries, remove=False)

    def remove(self, key: str, entry: str) -> Optional[bool]:
        return self.remove_all(key, [entry])

    def remove_all(self, key: str, entries: Iterable[str]) -> Optional[bool]:
        return self._change(key, entries, remove=True)

    def _change(
        self, key: str, entries: Iterable[str], *, remove: bool
    ) -> Optional[bool]:
        # Reject invalid credentials before consuming the input iterable.
        if not self.validate(key):
            return None

        try:
            parsed = {self._parse(entry) for entry in entries}
        except ValueError:
            return None

        return self.change_entries(key, parsed, remove=remove)

    def change_entries(
        self, key: str, entries: set[T], *, remove: bool
    ) -> bool:
        """Apply entries already validated by the caller."""
        with self._mutation_lock:
            current = self._entries.resource
            updated = current.difference(entries) if remove else current.union(entries)
            result = self._entries.with_resource(key, updated)
            return self._commit(result)

    def clear(self, key: str) -> bool:
        with self._mutation_lock:
            result = self._entries.with_resource(key, frozenset())
            return self._commit(result)

    def get_all(self, key: str) -> Set[T]:
        if not self.validate(key):
            raise ValueError("Invalid secret key.")

        return set(self)
