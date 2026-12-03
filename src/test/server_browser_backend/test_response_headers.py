"""Backend and framework responses use the same generated header codec."""
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from server_browser_client.runtime import decode_response
from server_browser_fastapi.runtime import apply_framework_headers, render_response
from server_browser_models.models import JwksResponse, NoStore, PlayFabValidation, PolicyExposure, StatusResponse
from server_browser_models.response_headers import FrameworkResponseHeaders, GetServersHeaders, JwksHeaders
from server_browser_models.runtime import contract
from server_browser_server.runtime import ApiResponse


@pytest.mark.parametrize("enabled", [True, False])
def test_policy_covers_endpoint_and_framework_responses(app_factory, monkeypatch, enabled):
    app = app_factory(playfab_validation=enabled)
    with TestClient(app, raise_server_exceptions=False) as client:
        cases = [
            ("GET", "/api/v1/servers", 200),
            ("GET", "/api/v1/auth/jwks.json", 200),
            ("POST", "/api/v1/auth/challenge", 400),
            ("GET", "/absent", 404),
            ("OPTIONS", "/api/v1/servers", 200),
            ("OPTIONS", "/absent", 404),
            ("PATCH", "/api/v1/servers", 405),
        ]
        for method, path, status in cases:
            response = client.request(method, path)
            assert response.status_code == status
            assert response.headers.get_list("X-PlayFab-Validation") == [
                "enabled" if enabled else "disabled"
            ]
            assert response.headers.get_list("Access-Control-Expose-Headers") == ["X-PlayFab-Validation"]
            if path == "/api/v1/auth/jwks.json":
                assert response.headers["Cache-Control"] == "no-store"
            if path == "/api/v1/servers" and method == "GET":
                decoded = decode_response("get_servers", response)
                assert decoded.typed_headers.play_fab_validation == (
                    PlayFabValidation.ENABLED if enabled else PlayFabValidation.DISABLED
                )
                assert decoded.typed_headers.access_control_expose_headers == PolicyExposure.X_MINUS_PLAY_FAB_MINUS_VALIDATION
        monkeypatch.setattr(app.browser_api, "get_servers", Mock(side_effect=RuntimeError("failure")))
        response = client.get("/api/v1/servers")
        assert response.status_code == 500
        assert response.headers.get_list("X-PlayFab-Validation") == ["enabled" if enabled else "disabled"]
        assert response.headers.get_list("Access-Control-Expose-Headers") == ["X-PlayFab-Validation"]


def test_framework_codec_replaces_all_case_insensitive_duplicates():
    message = {
        "type": "http.response.start", "status": 404,
        "headers": [
            (b"X-PlayFab-Validation", b"enabled"), (b"x-playfab-validation", b"unknown"),
            (b"access-control-expose-headers", b"stale"),
            (b"Access-Control-Expose-Headers", b"stale"), (b"vary", b"Origin"),
        ],
    }
    headers = FrameworkResponseHeaders(
        play_fab_validation=PlayFabValidation.DISABLED,
        access_control_expose_headers=PolicyExposure.X_MINUS_PLAY_FAB_MINUS_VALIDATION,
    )
    apply_framework_headers(message, headers)
    apply_framework_headers(message, headers)
    assert message["headers"] == [
        (b"vary", b"Origin"), (b"x-playfab-validation", b"disabled"),
        (b"access-control-expose-headers", b"X-PlayFab-Validation"),
    ]


def test_server_renderer_uses_typed_status_specific_headers():
    response = render_response(ApiResponse(
        JwksResponse(keys=[]),
        headers=JwksHeaders(cache_control=NoStore.NO_MINUS_STORE, play_fab_validation=PlayFabValidation.DISABLED),
    ), "jwks")
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["X-PlayFab-Validation"] == "disabled"
    error = render_response(ApiResponse(
        StatusResponse(status="error", message="failure"), status=503,
        headers=JwksHeaders(play_fab_validation=PlayFabValidation.ENABLED),
    ), "jwks")
    assert error.headers["X-PlayFab-Validation"] == "enabled"
    assert "Cache-Control" not in error.headers
    with pytest.raises(ValueError, match="status"):
        render_response(ApiResponse("failure", status=503, headers=JwksHeaders(cache_control=NoStore.NO_MINUS_STORE)))
    with pytest.raises(ValueError, match="operation"):
        render_response(ApiResponse("failure", headers=GetServersHeaders()), "jwks")


def test_contract_declares_framework_headers_on_every_response():
    spec = contract()
    common = spec["x-framework-response-headers"]
    assert set(common) == {"X-PlayFab-Validation", "Access-Control-Expose-Headers"}
    for path in spec["paths"].values():
        for operation in path.values():
            for response in operation["responses"].values():
                assert all(response["headers"][name] == declaration for name, declaration in common.items())
