"""Default server entrypoint; validation is enabled unless explicitly disabled."""

import argparse
import os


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
    args, extra = parser.parse_known_args()
    if args.no_playfab_verify and not os.environ.get("GAME_JOIN_AUDIENCE"):
        parser.error("--no-playfab-verify requires GAME_JOIN_AUDIENCE")
    if not (args.no_playfab_validation or args.no_playfab_verify):
        from server_browser_backend.main import _configured_verifier_session

        try:
            _configured_verifier_session()
            if not os.environ.get("GAME_JOIN_AUDIENCE"):
                raise ValueError()
        except ValueError:
            parser.exit(
                1,
                "Verifier session unavailable. Run server-browser-login using STEAM_SESSION_FILE "
                "and configure GAME_JOIN_AUDIENCE, or pass --no-playfab-validation.\n",
            )
    factory = (
        "create_unvalidated_app" if args.no_playfab_validation else "create_default_app"
    )
    if args.no_playfab_verify:
        factory = "create_offline_admission_app"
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
