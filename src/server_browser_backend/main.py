from __future__ import annotations

import logging
import secrets
import time
from os import environ
from pathlib import Path

from server_browser_backend.application import Application
from server_browser_backend.admission_mode import AdmissionMode
from server_browser_backend.auth.game_identity import PlayFabIdentityVerifier
from server_browser_backend.auth.game_join import GameJoinService
from server_browser_backend.auth.signing import SigningKeys
from server_browser_backend.auth.steam_login import SteamSessionLogin
from server_browser_backend.auth.steamio_login import SteamioSessionLogin
from server_browser_backend.auth.verifier_credentials import (
    read_credentials,
    session_file,
)
from server_browser_backend.auth.verifier_session import (
    ManagedVerifierSession,
    SessionUnavailable,
    valid_session,
)
from server_browser_backend.env import show_registered_ips
from server_browser_backend.ban_list import BanList
from server_browser_backend.ip_list import IpList
from server_browser_backend.playfab_id_list import PlayFabIDList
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


def _configured_verifier_session() -> str | ManagedVerifierSession:
    static = environ.get("GAME_JOIN_VERIFIER_SESSION_TICKET")
    library = environ.get("GAME_JOIN_VERIFIER_STEAM_LIBRARY")
    token_file = environ.get("GAME_JOIN_VERIFIER_STEAM_REFRESH_TOKEN_FILE")
    verifier_id = environ.get("GAME_JOIN_VERIFIER_PLAYFAB_ID")
    if environ.get("STEAM_SESSION_FILE") and (static or library or token_file):
        raise ValueError(
            "Configure either STEAM_SESSION_FILE or another verifier provider"
        )
    if library and token_file:
        raise ValueError("Configure either native Steam or headless steamio login")
    if static:
        if library or token_file:
            raise ValueError("Managed login requires a PlayFab ID and no static session")
        if verifier_id or not valid_session(static):
            raise ValueError(
                "A static verifier session must be valid and not use a managed account ID"
            )
        return static
    interval = environ.get("GAME_JOIN_VERIFIER_REFRESH_SECONDS", "3600")
    if library or token_file:
        if not verifier_id:
            raise ValueError("Managed login requires a PlayFab ID")
        return ManagedVerifierSession(
            (
                SteamioSessionLogin(Path(token_file), verifier_id)
                if token_file
                else SteamSessionLogin(Path(library or ""), verifier_id)
            ),
            refresh_seconds=float(interval),
        )
    try:
        path = session_file()
        saved = read_credentials(path)
        if verifier_id and saved["playfab_id"] != verifier_id.upper():
            raise SessionUnavailable()
        return ManagedVerifierSession(
            SteamioSessionLogin(path, saved["playfab_id"], stored_session=True),
            refresh_seconds=float(interval),
            initial_ticket=saved["playfab_session_ticket"],
            initial_age=max(0, time.time() - saved["updated_at"]),
        )
    except SessionUnavailable:
        raise ValueError(
            "No verifier session available. Run server-browser-login with STEAM_SESSION_FILE "
            "or pass --admission-mode disabled."
        ) from None


def create_default_app(*, no_playfab_validation: bool = False, no_playfab_verify: bool = False) -> Application:
    """Compatibility adapter for existing factory keyword callers."""
    return _create_app(AdmissionMode.from_flags(
        no_playfab_validation=no_playfab_validation, no_playfab_verify=no_playfab_verify,
    ))


def _create_app(mode: AdmissionMode) -> Application:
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
    ban_list = BanList(
        IpList(admin_key, str(config_dir / "ban_list.txt")),
        PlayFabIDList(admin_key, str(config_dir / "playfab_ban_list.txt")),
    )
    verified_list = IpList(admin_key, str(config_dir / "verified_list.txt"))
    policy = RequestPolicy(ban_list.ips, verified_list)
    # Admission keys belong to this service process, just like registrations.
    # Never reload an old private key after a restart.
    game_signing = SigningKeys()
    game_join = None
    if mode is not AdmissionMode.DISABLED:
        audience = environ.get("GAME_JOIN_AUDIENCE")
        if not audience:
            raise ValueError("Game admission issuance requires --game-join-audience")
        session = _configured_verifier_session() if mode is AdmissionMode.VERIFIED else None
        game_join = GameJoinService(
            server_list,
            PlayFabIdentityVerifier(session) if session is not None else None,
            audience,
            signing=game_signing,
            ban_list=ban_list,
        )
        if isinstance(session, ManagedVerifierSession):
            session.ticket()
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
        playfab_validation=mode is AdmissionMode.VERIFIED,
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


def create_unvalidated_app() -> Application:
    return _create_app(AdmissionMode.DISABLED)


def create_offline_admission_app() -> Application:
    logger.warning("Offline admission: PlayFab account IDs are self-claimed")
    return _create_app(AdmissionMode.SELF_SIGNED)
