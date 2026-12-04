"""Generated FastAPI router. DO NOT EDIT."""
from __future__ import annotations

from fastapi import APIRouter, Request, Response
from starlette.concurrency import run_in_threadpool
from pydantic import Field, StrictStr
from typing_extensions import Annotated
from server_browser_models.models.ban_list_request import BanListRequest
from server_browser_models.models.ban_list_response import BanListResponse
from server_browser_models.models.ban_status_response import BanStatusResponse
from server_browser_models.models.game_admission_request import GameAdmissionRequest
from server_browser_models.models.game_admission_response import GameAdmissionResponse
from server_browser_models.models.game_join_challenge_request import GameJoinChallengeRequest
from server_browser_models.models.game_join_challenge_response import GameJoinChallengeResponse
from server_browser_models.models.ip_list_request import IpListRequest
from server_browser_models.models.jwks_response import JwksResponse
from server_browser_models.models.registration_response import RegistrationResponse
from server_browser_models.models.server_list_response import ServerListResponse
from server_browser_models.models.server_registration_request import ServerRegistrationRequest
from server_browser_models.models.status_response import StatusResponse
from server_browser_models.models.update_registered_server import UpdateRegisteredServer
from server_browser_models.models.update_response import UpdateResponse
from server_browser_models.models.verified_list_response import VerifiedListResponse
from server_browser_server.apis.api_v1_api_base import BaseApiV1Api
from server_browser_server.runtime import ApiResponse, RequestContext
from server_browser_models import response_headers
from server_browser_fastapi.runtime import OperationThrottle, read_body, read_parameter, render_response

def create_router(implementation: BaseApiV1Api) -> APIRouter:
    router = APIRouter()

    @router.api_route("/api/v1/auth/jwks.json", methods=["GET"] + (["HEAD"] if "GET" == "GET" else []), operation_id="jwks", response_model=None)
    async def jwks(request: Request) -> Response:
        context = RequestContext(client_ip=request.client.host if request.client is not None else "None")
        await run_in_threadpool(implementation.before_operation, context, "jwks")
        result = await run_in_threadpool(implementation.jwks, context)
        return render_response(result, "jwks")
    throttle_issue_game_admission = OperationThrottle(5)

    @router.api_route("/api/v1/auth/token", methods=["POST"] + (["HEAD"] if "POST" == "GET" else []), operation_id="issue_game_admission", response_model=None)
    async def issue_game_admission(request: Request) -> Response:
        context = RequestContext(client_ip=request.client.host if request.client is not None else "None")
        await run_in_threadpool(implementation.before_operation, context, "issue_game_admission")
        retry_after = throttle_issue_game_admission.retry_after(context.client_ip)
        if retry_after is not None:
            return render_response(ApiResponse(
                StatusResponse(status="rate_limited", message="Request limit exceeded"),
                429,
                headers=response_headers.IssueGameAdmissionHeaders(retry_after=retry_after),
            ), "issue_game_admission")
        game_admission_request = GameAdmissionRequest.from_json(await read_body(request))
        result = await run_in_threadpool(implementation.issue_game_admission, context, game_admission_request=game_admission_request)
        return render_response(result, "issue_game_admission")
    throttle_begin_game_join_challenge = OperationThrottle(5)

    @router.api_route("/api/v1/auth/challenge", methods=["POST"] + (["HEAD"] if "POST" == "GET" else []), operation_id="begin_game_join_challenge", response_model=None)
    async def begin_game_join_challenge(request: Request) -> Response:
        context = RequestContext(client_ip=request.client.host if request.client is not None else "None")
        await run_in_threadpool(implementation.before_operation, context, "begin_game_join_challenge")
        retry_after = throttle_begin_game_join_challenge.retry_after(context.client_ip)
        if retry_after is not None:
            return render_response(ApiResponse(
                StatusResponse(status="rate_limited", message="Request limit exceeded"),
                429,
                headers=response_headers.BeginGameJoinChallengeHeaders(retry_after=retry_after),
            ), "begin_game_join_challenge")
        game_join_challenge_request = GameJoinChallengeRequest.from_json(await read_body(request))
        result = await run_in_threadpool(implementation.begin_game_join_challenge, context, game_join_challenge_request=game_join_challenge_request)
        return render_response(result, "begin_game_join_challenge")

    @router.api_route("/api/v1/swagger.yaml", methods=["GET"] + (["HEAD"] if "GET" == "GET" else []), operation_id="send_swagger", response_model=None)
    async def send_swagger(request: Request) -> Response:
        context = RequestContext(client_ip=request.client.host if request.client is not None else "None")
        await run_in_threadpool(implementation.before_operation, context, "send_swagger")
        result = await run_in_threadpool(implementation.send_swagger, context)
        return render_response(result, "send_swagger")

    @router.api_route("/api/v1/servers", methods=["GET"] + (["HEAD"] if "GET" == "GET" else []), operation_id="get_servers", response_model=None)
    async def get_servers(request: Request) -> Response:
        context = RequestContext(client_ip=request.client.host if request.client is not None else "None")
        await run_in_threadpool(implementation.before_operation, context, "get_servers")
        result = await run_in_threadpool(implementation.get_servers, context)
        return render_response(result, "get_servers")
    throttle_register = OperationThrottle(5)

    @router.api_route("/api/v1/servers", methods=["POST"] + (["HEAD"] if "POST" == "GET" else []), operation_id="register", response_model=None)
    async def register(request: Request) -> Response:
        context = RequestContext(client_ip=request.client.host if request.client is not None else "None")
        await run_in_threadpool(implementation.before_operation, context, "register")
        retry_after = throttle_register.retry_after(context.client_ip)
        if retry_after is not None:
            return render_response(ApiResponse(
                StatusResponse(status="rate_limited", message="Request limit exceeded"),
                429,
                headers=response_headers.RegisterHeaders(retry_after=retry_after),
            ), "register")
        server_registration_request = ServerRegistrationRequest.from_json(await read_body(request))
        result = await run_in_threadpool(implementation.register, context, server_registration_request=server_registration_request)
        return render_response(result, "register")
    throttle_register_unlisted = OperationThrottle(5)

    @router.api_route("/api/v1/admission/servers", methods=["POST"] + (["HEAD"] if "POST" == "GET" else []), operation_id="register_unlisted", response_model=None)
    async def register_unlisted(request: Request) -> Response:
        context = RequestContext(client_ip=request.client.host if request.client is not None else "None")
        await run_in_threadpool(implementation.before_operation, context, "register_unlisted")
        retry_after = throttle_register_unlisted.retry_after(context.client_ip)
        if retry_after is not None:
            return render_response(ApiResponse(
                StatusResponse(status="rate_limited", message="Request limit exceeded"),
                429,
                headers=response_headers.RegisterUnlistedHeaders(retry_after=retry_after),
            ), "register_unlisted")
        server_registration_request = ServerRegistrationRequest.from_json(await read_body(request))
        result = await run_in_threadpool(implementation.register_unlisted, context, server_registration_request=server_registration_request)
        return render_response(result, "register_unlisted")

    @router.api_route("/api/v1/servers/{server_id}", methods=["PUT"] + (["HEAD"] if "PUT" == "GET" else []), operation_id="update", response_model=None)
    async def update(request: Request) -> Response:
        context = RequestContext(client_ip=request.client.host if request.client is not None else "None")
        await run_in_threadpool(implementation.before_operation, context, "update")
        update_registered_server = UpdateRegisteredServer.from_json(await read_body(request))
        x_chiv2_server_browser_key = read_parameter("update", "header", "X-CHIV2-SERVER-BROWSER-KEY", request.headers.get("X-CHIV2-SERVER-BROWSER-KEY"), application_validated=True)
        server_id = read_parameter("update", "path", "server_id", request.path_params.get("server_id"))
        result = await run_in_threadpool(implementation.update, context, x_chiv2_server_browser_key=x_chiv2_server_browser_key, server_id=server_id, update_registered_server=update_registered_server)
        return render_response(result, "update")

    @router.api_route("/api/v1/servers/{server_id}", methods=["DELETE"] + (["HEAD"] if "DELETE" == "GET" else []), operation_id="delete_server", response_model=None)
    async def delete_server(request: Request) -> Response:
        context = RequestContext(client_ip=request.client.host if request.client is not None else "None")
        await run_in_threadpool(implementation.before_operation, context, "delete_server")
        x_chiv2_server_browser_key = read_parameter("delete_server", "header", "X-CHIV2-SERVER-BROWSER-KEY", request.headers.get("X-CHIV2-SERVER-BROWSER-KEY"), application_validated=True)
        server_id = read_parameter("delete_server", "path", "server_id", request.path_params.get("server_id"))
        result = await run_in_threadpool(implementation.delete_server, context, x_chiv2_server_browser_key=x_chiv2_server_browser_key, server_id=server_id)
        return render_response(result, "delete_server")
    throttle_heartbeat = OperationThrottle(60)

    @router.api_route("/api/v1/servers/{server_id}/heartbeat", methods=["POST"] + (["HEAD"] if "POST" == "GET" else []), operation_id="heartbeat", response_model=None)
    async def heartbeat(request: Request) -> Response:
        context = RequestContext(client_ip=request.client.host if request.client is not None else "None")
        await run_in_threadpool(implementation.before_operation, context, "heartbeat")
        retry_after = throttle_heartbeat.retry_after(context.client_ip)
        if retry_after is not None:
            return render_response(ApiResponse(
                StatusResponse(status="rate_limited", message="Request limit exceeded"),
                429,
                headers=response_headers.HeartbeatHeaders(retry_after=retry_after),
            ), "heartbeat")
        x_chiv2_server_browser_key = read_parameter("heartbeat", "header", "X-CHIV2-SERVER-BROWSER-KEY", request.headers.get("X-CHIV2-SERVER-BROWSER-KEY"), application_validated=True)
        server_id = read_parameter("heartbeat", "path", "server_id", request.path_params.get("server_id"))
        result = await run_in_threadpool(implementation.heartbeat, context, x_chiv2_server_browser_key=x_chiv2_server_browser_key, server_id=server_id)
        return render_response(result, "heartbeat")

    @router.api_route("/api/v1/check-banned/{ip}", methods=["GET"] + (["HEAD"] if "GET" == "GET" else []), operation_id="check_banned", response_model=None)
    async def check_banned(request: Request) -> Response:
        context = RequestContext(client_ip=request.client.host if request.client is not None else "None")
        await run_in_threadpool(implementation.before_operation, context, "check_banned")
        ip = read_parameter("check_banned", "path", "ip", request.path_params.get("ip"))
        result = await run_in_threadpool(implementation.check_banned, context, ip=ip)
        return render_response(result, "check_banned")

    @router.api_route("/api/v1/admin/ban-list", methods=["GET"] + (["HEAD"] if "GET" == "GET" else []), operation_id="get_ban_list", response_model=None)
    async def get_ban_list(request: Request) -> Response:
        context = RequestContext(client_ip=request.client.host if request.client is not None else "None")
        await run_in_threadpool(implementation.before_operation, context, "get_ban_list")
        x_chiv2_server_browser_admin_key = read_parameter("get_ban_list", "header", "X-CHIV2-SERVER-BROWSER-ADMIN-KEY", request.headers.get("X-CHIV2-SERVER-BROWSER-ADMIN-KEY"), application_validated=True)
        result = await run_in_threadpool(implementation.get_ban_list, context, x_chiv2_server_browser_admin_key=x_chiv2_server_browser_admin_key)
        return render_response(result, "get_ban_list")

    @router.api_route("/api/v1/admin/ban-list", methods=["PUT"] + (["HEAD"] if "PUT" == "GET" else []), operation_id="add_to_ban_list", response_model=None)
    async def add_to_ban_list(request: Request) -> Response:
        context = RequestContext(client_ip=request.client.host if request.client is not None else "None")
        await run_in_threadpool(implementation.before_operation, context, "add_to_ban_list")
        ban_list_request = BanListRequest.from_json(await read_body(request))
        x_chiv2_server_browser_admin_key = read_parameter("add_to_ban_list", "header", "X-CHIV2-SERVER-BROWSER-ADMIN-KEY", request.headers.get("X-CHIV2-SERVER-BROWSER-ADMIN-KEY"), application_validated=True)
        result = await run_in_threadpool(implementation.add_to_ban_list, context, x_chiv2_server_browser_admin_key=x_chiv2_server_browser_admin_key, ban_list_request=ban_list_request)
        return render_response(result, "add_to_ban_list")

    @router.api_route("/api/v1/admin/ban-list", methods=["DELETE"] + (["HEAD"] if "DELETE" == "GET" else []), operation_id="remove_from_ban_list", response_model=None)
    async def remove_from_ban_list(request: Request) -> Response:
        context = RequestContext(client_ip=request.client.host if request.client is not None else "None")
        await run_in_threadpool(implementation.before_operation, context, "remove_from_ban_list")
        ban_list_request = BanListRequest.from_json(await read_body(request))
        x_chiv2_server_browser_admin_key = read_parameter("remove_from_ban_list", "header", "X-CHIV2-SERVER-BROWSER-ADMIN-KEY", request.headers.get("X-CHIV2-SERVER-BROWSER-ADMIN-KEY"), application_validated=True)
        result = await run_in_threadpool(implementation.remove_from_ban_list, context, x_chiv2_server_browser_admin_key=x_chiv2_server_browser_admin_key, ban_list_request=ban_list_request)
        return render_response(result, "remove_from_ban_list")

    @router.api_route("/api/v1/admin/verified-list", methods=["GET"] + (["HEAD"] if "GET" == "GET" else []), operation_id="get_verified_list", response_model=None)
    async def get_verified_list(request: Request) -> Response:
        context = RequestContext(client_ip=request.client.host if request.client is not None else "None")
        await run_in_threadpool(implementation.before_operation, context, "get_verified_list")
        x_chiv2_server_browser_admin_key = read_parameter("get_verified_list", "header", "X-CHIV2-SERVER-BROWSER-ADMIN-KEY", request.headers.get("X-CHIV2-SERVER-BROWSER-ADMIN-KEY"), application_validated=True)
        result = await run_in_threadpool(implementation.get_verified_list, context, x_chiv2_server_browser_admin_key=x_chiv2_server_browser_admin_key)
        return render_response(result, "get_verified_list")

    @router.api_route("/api/v1/admin/verified-list", methods=["PUT"] + (["HEAD"] if "PUT" == "GET" else []), operation_id="add_to_verified_list", response_model=None)
    async def add_to_verified_list(request: Request) -> Response:
        context = RequestContext(client_ip=request.client.host if request.client is not None else "None")
        await run_in_threadpool(implementation.before_operation, context, "add_to_verified_list")
        ip_list_request = IpListRequest.from_json(await read_body(request))
        x_chiv2_server_browser_admin_key = read_parameter("add_to_verified_list", "header", "X-CHIV2-SERVER-BROWSER-ADMIN-KEY", request.headers.get("X-CHIV2-SERVER-BROWSER-ADMIN-KEY"), application_validated=True)
        result = await run_in_threadpool(implementation.add_to_verified_list, context, x_chiv2_server_browser_admin_key=x_chiv2_server_browser_admin_key, ip_list_request=ip_list_request)
        return render_response(result, "add_to_verified_list")

    @router.api_route("/api/v1/admin/verified-list", methods=["DELETE"] + (["HEAD"] if "DELETE" == "GET" else []), operation_id="remove_from_verified_list", response_model=None)
    async def remove_from_verified_list(request: Request) -> Response:
        context = RequestContext(client_ip=request.client.host if request.client is not None else "None")
        await run_in_threadpool(implementation.before_operation, context, "remove_from_verified_list")
        ip_list_request = IpListRequest.from_json(await read_body(request))
        x_chiv2_server_browser_admin_key = read_parameter("remove_from_verified_list", "header", "X-CHIV2-SERVER-BROWSER-ADMIN-KEY", request.headers.get("X-CHIV2-SERVER-BROWSER-ADMIN-KEY"), application_validated=True)
        result = await run_in_threadpool(implementation.remove_from_verified_list, context, x_chiv2_server_browser_admin_key=x_chiv2_server_browser_admin_key, ip_list_request=ip_list_request)
        return render_response(result, "remove_from_verified_list")

    return router
