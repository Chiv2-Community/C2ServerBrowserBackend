"""Default server entrypoint; validation is enabled unless explicitly disabled."""

import argparse
import os

from server_browser_backend.admission_mode import AdmissionMode


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the server-browser backend.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--no-playfab-validation",
        action="store_true",
        help="Disable PlayFab-backed game admission; no verifier session is required.",
    )
    mode.add_argument("--no-playfab-verify", action="store_true",
                      help="Issue signed admissions for self-claimed accounts (isolated testing only).")
    parser.add_argument(
        "--game-join-audience",
        metavar="URL",
        help="Canonical public backend URL used as the admission issuer (required unless admission is disabled).",
    )
    args, extra = parser.parse_known_args()
    admission_mode = AdmissionMode.from_flags(
        no_playfab_validation=args.no_playfab_validation, no_playfab_verify=args.no_playfab_verify,
    )
    if admission_mode is not AdmissionMode.DISABLED and not args.game_join_audience:
        parser.error("admission issuance requires --game-join-audience URL")
    # Pass CLI configuration to Uvicorn's worker factories, replacing inherited values.
    os.environ["GAME_JOIN_AUDIENCE"] = args.game_join_audience or ""
    if admission_mode is AdmissionMode.VERIFIED:
        from server_browser_backend.main import _configured_verifier_session

        try:
            _configured_verifier_session()
        except ValueError:
            parser.exit(
                1,
                "Verifier session unavailable. Run server-browser-login using STEAM_SESSION_FILE "
                "or pass --no-playfab-validation.\n",
            )
    factory = {
        AdmissionMode.VERIFIED: "create_default_app",
        AdmissionMode.SELF_CLAIMED: "create_offline_admission_app",
        AdmissionMode.DISABLED: "create_unvalidated_app",
    }[admission_mode]
    os.execvp(
        "uvicorn",
        [
            "uvicorn",
            f"server_browser_backend.main:{factory}",
            "--factory",
            "--host",
            os.environ.get("UVICORN_HOST", "0.0.0.0"),
            "--port",
            os.environ.get("UVICORN_PORT", "8080"),
            "--workers",
            os.environ.get("UVICORN_WORKERS", "1"),
            "--log-level",
            os.environ.get("UVICORN_LOG_LEVEL", "info"),
            "--timeout-keep-alive",
            os.environ.get("UVICORN_KEEP_ALIVE", "5"),
            "--no-proxy-headers",
            *extra,
        ],
    )


if __name__ == "__main__":
    main()
