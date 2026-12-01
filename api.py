import json
from random import choice
from secrets import token_hex
from time import monotonic
from threading import Lock

from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.db import IntegrityError
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.urls import path
from django.views.decorators.http import require_GET, require_POST

from game import Match

matches = {}
rooms = {}
lock = Lock()


def read_payload(request):
    payload = json.loads(request.body)
    if not isinstance(payload, dict):
        raise ValueError("Expected a JSON object.")
    return payload


@require_GET
def status(request):
    return JsonResponse({"game": "Rock Papers Scissors Shoot", "status": "ready"})


def account_state(request):
    return JsonResponse({
        "username": request.user.get_username() if request.user.is_authenticated else None,
        "csrf": get_token(request),
    })


@require_GET
def account_status(request):
    return account_state(request)


@require_POST
def account(request):
    if request.content_type != "application/json":
        return JsonResponse({"error": "Expected JSON."}, status=415)
    try:
        payload = read_payload(request)
    except ValueError:
        return JsonResponse({"error": "Expected a JSON object."}, status=400)
    action = payload.get("action")
    if action == "logout":
        with lock:
            matches.pop(request.session.session_key, None)
        logout(request)
        return account_state(request)
    if action not in ("register", "login") or request.user.is_authenticated:
        return JsonResponse({"error": "That account action is unavailable."}, status=400)
    if action == "register":
        form = UserCreationForm(payload)
    else:
        form = AuthenticationForm(request, payload)
    if not form.is_valid():
        message = next(iter(form.errors.values()))[0]
        return JsonResponse({"error": message}, status=400)
    previous_session = request.session.session_key
    if action == "register":
        try:
            user = form.save()
        except IntegrityError:
            return JsonResponse({"error": "That username is already taken."}, status=409)
    else:
        user = form.get_user()
    login(request, user)
    with lock:
        matches.pop(previous_session, None)
    return account_state(request)


@require_POST
def move(request):
    if request.content_type != "application/json":
        return JsonResponse({"error": "Expected JSON."}, status=415)
    try:
        payload = read_payload(request)
        action = payload.get("action")
        key = request.session.session_key
        if action == "new":
            call = payload.get("call")
            if call not in ("Heads", "Tails"):
                raise ValueError("Call Heads or Tails.")
            if key is None:
                request.session.create()
                key = request.session.session_key
        with lock:
            if action == "new":
                matches[key] = Match(call)
            elif key not in matches:
                raise ValueError("Start a match first.")
            else:
                match = matches[key]
                match.expire_clock()
                if action != "clock" and match.phase != "over":
                    match.act(action, payload.get("index"))
                    match.reset_clock()
            return JsonResponse(matches[key].snapshot())
    except ValueError as error:
        return JsonResponse({"error": str(error)}, status=400)


@require_POST
def online_toss(request):
    if request.content_type != "application/json":
        return JsonResponse({"error": "Expected JSON."}, status=415)
    try:
        payload = read_payload(request)
        action = payload.get("action")
        if action not in ("host", "join", "status", "call"):
            raise ValueError("Unknown coin-toss action.")
        if request.session.session_key is None:
            request.session.create()
        player = request.session.session_key
        with lock:
            now = monotonic()
            for code in [code for code, room in rooms.items() if room["expires"] <= now]:
                del rooms[code]
            if action == "host":
                code = token_hex(4).upper()
                while code in rooms:
                    code = token_hex(4).upper()
                rooms[code] = {"players": [player], "caller": None, "result": None,
                               "expires": now + 300}
            else:
                code = payload.get("code")
                if not isinstance(code, str) or code not in rooms:
                    raise ValueError("Room not found. Ask the host for a new code.")
            room = rooms[code]
            if action == "join" and player not in room["players"]:
                if len(room["players"]) == 2:
                    raise ValueError("That room is full.")
                room["players"].append(player)
                room["caller"] = choice(room["players"])
            if player not in room["players"]:
                raise ValueError("Join the room first.")
            if action == "call":
                call = payload.get("call")
                if player != room["caller"] or room["result"] or call not in ("Heads", "Tails"):
                    raise ValueError("That coin call is unavailable.")
                result = choice(("Heads", "Tails"))
                room["result"] = result
                room["first"] = player if result == call else next(
                    member for member in room["players"] if member != player
                )
            return JsonResponse({"code": code, "paired": room["caller"] is not None,
                                 "caller": room["caller"] == player, "result": room["result"],
                                 "first": room.get("first") == player})
    except ValueError as error:
        return JsonResponse({"error": str(error)}, status=400)


urlpatterns = [
    path("", status),
    path("api/account/", account_status),
    path("api/account/action/", account),
    path("api/move/", move),
    path("api/online-toss/", online_toss),
]
