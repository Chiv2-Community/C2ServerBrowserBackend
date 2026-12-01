from __future__ import annotations

import logging
import secrets
from os import environ
from pathlib import Path

from server_browser_backend.application import Application
from server_browser_backend.auth.game_identity import PlayFabIdentityVerifier
from server_browser_backend.auth.game_join import GameJoinService
from server_browser_backend.auth.signing import SigningKeys
from server_browser_backend.auth.steam_login import SteamSessionLogin
from server_browser_backend.auth.steamio_login import SteamioSessionLogin
from server_browser_backend.auth.verifier_session import ManagedVerifierSession
from server_browser_backend.env import show_registered_ips
from server_browser_backend.ip_list import IpList
from server_browser_backend.logging_config import configure_logging
from server_browser_backend.routes.api_v1 import BrowserApi
from server_browser_backend.routes.chiv2_compat import CompatibilityApi
from server_browser_backend.routes.shared import RequestPolicy
from server_browser_backend.server_list import ServerList

logger = logging.getLogger(__name__)

configure_logging(
    graylog_host=environ.get("GRAYLOG_HOST"),
    graylog_port=int(environ.get("GRAYLOG_PORT", 12201)),
)


def create_default_app() -> Application:
    """Composition root: read configuration and construct one shared service graph."""
    admin_key = environ.get("ADMIN_KEY", secrets.token_urlsafe(128))
    if "ADMIN_KEY" not in environ:
        logger.warning(
            "ADMIN_KEY is not configured; using a generated process-local admin key"
        )
    config_dir = Path(environ.get("CONFIG_DIR", "config"))
    server_list = ServerList(
        heartbeat_timeout=65,
        max_servers=int(environ.get("MAX_REGISTERED_SERVERS", "1024")),
        max_servers_per_ip=int(environ.get("MAX_REGISTERED_SERVERS_PER_IP", "16")),
    )
    ban_list = IpList(admin_key, str(config_dir / "ban_list.txt"))
    verified_list = IpList(admin_key, str(config_dir / "verified_list.txt"))
    policy = RequestPolicy(ban_list, verified_list)
    verifier_session: str | ManagedVerifierSession | None = environ.get(
        "GAME_JOIN_VERIFIER_SESSION_TICKET"
    )
    steam_library = environ.get("GAME_JOIN_VERIFIER_STEAM_LIBRARY")
    steam_token_file = environ.get("GAME_JOIN_VERIFIER_STEAM_REFRESH_TOKEN_FILE")
    verifier_id = environ.get("GAME_JOIN_VERIFIER_PLAYFAB_ID")
    if steam_library and steam_token_file:
        raise ValueError("Configure either native Steam or headless steamio login")
    if bool(steam_library or steam_token_file) != bool(verifier_id):
        raise ValueError(
            "Managed verifier login requires a Steam credential source and PlayFab ID"
        )
    if steam_library or steam_token_file:
        if verifier_session:
            raise ValueError(
                "Configure either managed verifier login or a static session"
            )
        verifier_session = ManagedVerifierSession(
            (
                SteamioSessionLogin(Path(steam_token_file), verifier_id or "")
                if steam_token_file
                else SteamSessionLogin(Path(steam_library or ""), verifier_id or "")
            ),
            refresh_seconds=float(
                environ.get("GAME_JOIN_VERIFIER_REFRESH_SECONDS", "3600")
            ),
        )
    audience = environ.get("GAME_JOIN_AUDIENCE")
    # Admission keys belong to this service process, just like registrations.
    # Never reload an old private key after a restart.
    game_signing = SigningKeys()
    if bool(verifier_session) != bool(audience):
        raise ValueError(
            "Game join validation requires both an independent verifier session and GAME_JOIN_AUDIENCE"
        )
    game_join = (
        GameJoinService(
            server_list,
            PlayFabIdentityVerifier(verifier_session or ""),
            audience or "",
            signing=game_signing,
        )
        if verifier_session and audience
        else None
    )
    motd_directory = Path(__file__).resolve().parent / "assets/motd"
    if not motd_directory.exists():
        motd_directory = Path(__file__).resolve().parents[2] / "assets/motd"
    debug_mode = environ.get("DEBUG_MODE", "false").lower() == "true"
    application = Application(
        BrowserApi(
            server_list=server_list,
            ban_list=ban_list,
            verified_list=verified_list,
            policy=policy,
            show_registered_ips=show_registered_ips,
            game_join=game_join,
            game_signing_keys=game_signing,
        ),
        CompatibilityApi(
            server_list=server_list, policy=policy, motd_directory=motd_directory
        ),
        debug_mode=debug_mode,
        trusted_proxies=tuple(
            value.strip()
            for value in environ.get(
                "TRUSTED_PROXY_CIDRS", "127.0.0.1/32,::1/128"
            ).split(",")
            if value.strip()
        ),
    )
    logger.info(
        "Backend services initialized config_dir=%r heartbeat_timeout_seconds=%s debug_mode=%s",
        str(config_dir),
        server_list.heartbeat_timeout,
        debug_mode,
    )
    return application


app = create_default_app()
