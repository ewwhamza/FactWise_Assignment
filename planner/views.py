import json
from functools import wraps
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from planner.exceptions import ConflictError, NotFoundError, ValidationError
from planner.services import ProjectBoardImpl, TeamImpl, UserImpl

user_service = UserImpl()
team_service = TeamImpl()
board_service = ProjectBoardImpl()


def json_endpoint(func):
    @wraps(func)
    def wrapper(request, *args, **kwargs):
        try:
            raw_body = request.body.decode("utf-8") if request.body else "{}"
            response_str = func(request, raw_body, *args, **kwargs)
            return HttpResponse(response_str, content_type="application/json", status=200)
        except NotFoundError as exc:
            return JsonResponse({"error": str(exc)}, status=404)
        except ConflictError as exc:
            return JsonResponse({"error": str(exc)}, status=409)
        except ValidationError as exc:
            return JsonResponse({"error": str(exc)}, status=400)
        except Exception as exc:
            return JsonResponse({"error": f"Internal server error: {exc}"}, status=500)

    return wrapper


# --- User Endpoints ---
@csrf_exempt
@require_http_methods(["POST"])
@json_endpoint
def create_user_view(request, raw_body):
    return user_service.create_user(raw_body)


@require_http_methods(["GET"])
@json_endpoint
def list_users_view(request, raw_body):
    return user_service.list_users()


@csrf_exempt
@require_http_methods(["POST", "GET"])
@json_endpoint
def describe_user_view(request, raw_body):
    if request.method == "GET" and "id" in request.GET:
        raw_body = json.dumps({"id": request.GET["id"]})
    return user_service.describe_user(raw_body)


@csrf_exempt
@require_http_methods(["PUT", "PATCH", "POST"])
@json_endpoint
def update_user_view(request, raw_body):
    return user_service.update_user(raw_body)


@csrf_exempt
@require_http_methods(["POST", "GET"])
@json_endpoint
def get_user_teams_view(request, raw_body):
    if request.method == "GET" and "id" in request.GET:
        raw_body = json.dumps({"id": request.GET["id"]})
    return user_service.get_user_teams(raw_body)


# --- Team Endpoints ---
@csrf_exempt
@require_http_methods(["POST"])
@json_endpoint
def create_team_view(request, raw_body):
    return team_service.create_team(raw_body)


@require_http_methods(["GET"])
@json_endpoint
def list_teams_view(request, raw_body):
    return team_service.list_teams()


@csrf_exempt
@require_http_methods(["POST", "GET"])
@json_endpoint
def describe_team_view(request, raw_body):
    if request.method == "GET" and "id" in request.GET:
        raw_body = json.dumps({"id": request.GET["id"]})
    return team_service.describe_team(raw_body)


@csrf_exempt
@require_http_methods(["PUT", "PATCH", "POST"])
@json_endpoint
def update_team_view(request, raw_body):
    return team_service.update_team(raw_body)


@csrf_exempt
@require_http_methods(["POST"])
@json_endpoint
def add_users_to_team_view(request, raw_body):
    return team_service.add_users_to_team(raw_body)


@csrf_exempt
@require_http_methods(["POST"])
@json_endpoint
def remove_users_from_team_view(request, raw_body):
    return team_service.remove_users_from_team(raw_body)


@csrf_exempt
@require_http_methods(["POST", "GET"])
@json_endpoint
def list_team_users_view(request, raw_body):
    if request.method == "GET" and "id" in request.GET:
        raw_body = json.dumps({"id": request.GET["id"]})
    return team_service.list_team_users(raw_body)


# --- Board & Task Endpoints ---
@csrf_exempt
@require_http_methods(["POST"])
@json_endpoint
def create_board_view(request, raw_body):
    return board_service.create_board(raw_body)


@csrf_exempt
@require_http_methods(["POST"])
@json_endpoint
def close_board_view(request, raw_body):
    return board_service.close_board(raw_body)


@csrf_exempt
@require_http_methods(["POST"])
@json_endpoint
def add_task_view(request, raw_body):
    return board_service.add_task(raw_body)


@csrf_exempt
@require_http_methods(["PUT", "PATCH", "POST"])
@json_endpoint
def update_task_status_view(request, raw_body):
    return board_service.update_task_status(raw_body)


@csrf_exempt
@require_http_methods(["POST", "GET"])
@json_endpoint
def list_boards_view(request, raw_body):
    if request.method == "GET" and "id" in request.GET:
        raw_body = json.dumps({"id": request.GET["id"]})
    return board_service.list_boards(raw_body)


@csrf_exempt
@require_http_methods(["POST"])
@json_endpoint
def export_board_view(request, raw_body):
    return board_service.export_board(raw_body)