# Test server listings with a mock host

The mock registers the three entries in [servers.json](assets/servers.json)
and sends heartbeats every 60 seconds. It doesn't run a game or test player admission.

1. Start the [local backend](../README.md#try-the-browser-locally) and confirm
   its list is empty. Leave it running.
2. In a second terminal, from the repository root:

   ```sh
   cd mock
   uv run --locked --python 3.12 python src/mock_chiv2_host/mock_host.py --host 127.0.0.1 --port 8080
   ```

   Pass the backend's actual port. The mock defaults to 80 for HTTP or 443
   with `--tls`. Its default fixture path is relative to `mock/`.
3. Look for three registration messages with distinct IDs. In a third terminal,
   run `curl -fsS http://127.0.0.1:8080/api/v1/servers`. Expect three entries
   named `Mock Host 1`. After a minute, the backend should log successful
   `POST` requests ending in `/heartbeat`.
4. Stop the mock with Ctrl+C, then stop the backend. If you leave the backend
   running, registrations expire after heartbeats stop.

Use `--file path/to/servers.json` for other fixtures. From `mock/`, `./ci.sh`
runs the mypy type checker.
