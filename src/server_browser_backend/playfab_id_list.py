from server_browser_backend.auth.game_identity import normalize_playfab_id
from server_browser_backend.persistent_list import PersistentList


class PlayFabIDList(PersistentList[str]):
    def __init__(self, key: str, path: str):
        super().__init__(key, path, normalize_playfab_id)

    def contains(self, playfab_id: str) -> bool:
        try:
            return normalize_playfab_id(playfab_id) in self._entries.resource
        except ValueError:
            return False
