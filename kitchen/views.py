import json
import secrets
from datetime import datetime
from io import BytesIO
from pathlib import Path
from zoneinfo import ZoneInfo

from django.conf import settings
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.db import IntegrityError, transaction
from django.http import FileResponse, HttpResponse, JsonResponse
from django.middleware.csrf import get_token, rotate_token
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods
from PIL import Image, ImageOps
from rest_framework.throttling import SimpleRateThrottle

from . import actions, agents, jobs, webhooks
from . import planning as p
from . import shopping as cart
from .models import Asset, Household
from .starter import seed, translations


class AccessThrottle(SimpleRateThrottle):
    scope = "access"

    def get_cache_key(self, request, view):
        return "login:" + request.META.get("REMOTE_ADDR", "")


def current(request, d):
    if request.user.is_authenticated:
        for actor in d["people"]:
            if actor["account"] == request.user.pk:
                return actor, actor["role"]
    if (
        d["tablet"]
        and request.session.get("device")
        and request.session.get("epoch") == d.get("tablet_epoch")
    ):
        return p.one(d["people"], request.session["device"]), "managed"
    raise p.Problem("login", 401)


def state(request, h, key=None):
    if h is None:
        return {"setup": True}
    d = h.data
    actor, role = current(request, d)
    today = datetime.now(ZoneInfo(d["zone"])).date().isoformat()
    key = key or p.monday(today)
    w = p.week(d, key)
    jobs.expire_jobs(d)
    members = []
    accounts = (
        {
            user.pk: user
            for user in User.objects.filter(
                pk__in=[
                    person["account"] for person in d["people"] if person["account"]
                ]
            )
        }
        if role == "admin"
        else {}
    )
    for person in d["people"]:
        row = {k: v for k, v in person.items() if k != "account"}
        if role == "admin" and person["account"] is not None:
            user = accounts[person["account"]]
            row.update(username=user.username, active=user.is_active)
        if role not in ("admin", "planner") and (role == "managed" or actor != person):
            row = {
                k: row[k]
                for k in (
                    "id",
                    "name",
                    "avatar",
                    "language",
                    "portion",
                    "away",
                    "missing",
                )
            }
        members.append(row)
    recipe_texts = {}
    for recipe in d["recipes"]:
        for lang, fields in translations(recipe).items():
            recipe_texts.setdefault(lang, {})[recipe["id"]] = fields
    job_rows = d["jobs"][-60:]
    notifications = webhooks.task_status([job["id"] for job in job_rows])
    message_rows = d["messages"][-500:]
    message_notifications = webhooks.task_status(
        ["message:" + message["id"] for message in message_rows]
    )
    result = dict(
        version=h.version,
        actor=actor["id"],
        role=role,
        today=today,
        zone=d["zone"],
        key=key,
        people=members,
        slots=d["slots"],
        tablet=d["tablet"],
        recipes=d["recipes"],
        recipeTexts=recipe_texts,
        events=d["events"],
        wishes=[item for item in d["wishes"] if item["week"] == key],
        week=w,
        issues=p.issues(d, key),
        publishedIssues=p.issues(d, key, False),
        ranking=p.ranking(d, key),
        list=p.shopping(d, key, include_origins=True),
        preview=p.shopping(d, key, True, include_origins=True),
        basics=d["basics"],
        remaining=d.get("remaining", {}),
        previous=[
            m
            for k, v in d["weeks"].items()
            if k < key
            for m in v["meals"]
            if m["kind"] == "cook"
        ],
        messages=[
            {
                **message,
                "webhook": message_notifications.get("message:" + message["id"]),
            }
            for message in message_rows
        ],
        jobs=[
            {
                **{k: j[k] for k in ("id", "kind", "state", "at", "topic", "week")},
                "webhook": notifications.get(j["id"]),
            }
            for j in job_rows
        ],
        carts={k: cart.expire(v) for k, v in d["carts"].items()},
    )
    if role == "admin":
        result.update(agents.admin_state())
    if role == "managed":
        result["events"] = [
            dict(e, guests=[{"name": g["name"]} for g in e["guests"]])
            for e in result["events"]
        ]
    return result


def access(request, form):
    mode = form["action"]
    if mode in ("login", "setup"):
        p.check(AccessThrottle().allow_request(request, None), "slow", 429)
    if mode == "login":
        user = authenticate(
            request,
            username=p.clean(form["username"], 100).casefold(),
            password=form["password"],
        )
        p.check(user, "credentials", 403)
        request.session.flush()
        login(request, user)
        return Household.objects.get(pk=1)
    if mode == "setup":
        p.check(not Household.objects.exists(), "stale", 409)
        token = (
            Path("/run/secrets/setup").read_text().strip()
            if not settings.TEST
            else "local-test"
        )
        p.check(
            token and secrets.compare_digest(form["code"].encode(), token.encode()),
            "credentials",
            403,
        )
        h = Household(pk=1)
        actor, user = actions.person(h.data, form, "admin")
        if actor["language"] == "de":
            h.data["slots"] = ["Abendessen"]
        if form.get("starter"):
            seed(h.data, actor["language"])
        h.save(force_insert=True)
        login(request, user)
        return h


@never_cache
@require_http_methods(["GET", "POST"])
@csrf_protect
def api(request):
    result = None
    try:
        if request.method == "GET":
            h = Household.objects.filter(pk=1).first()
            response = state(request, h, request.GET.get("week"))
        else:
            p.check(request.content_type == "application/json")
            form = json.loads(request.body)
            name = form["action"]
            with transaction.atomic():
                if name == "logout":
                    logout(request)
                    response = {"login": True}
                elif name in ("setup", "login"):
                    h = access(request, form)
                    response = state(request, h)
                else:
                    h = Household.lock()
                    d = h.data
                    actor, role = current(request, d)
                    p.check(
                        form["actor"] == actor["id"] and form["version"] == h.version,
                        "stale",
                        409,
                    )
                    key = form["week"]
                    jobs.expire_jobs(d)
                    for c in d["carts"].values():
                        cart.expire(c)
                    if name == "switch":
                        p.check(
                            d["tablet"]
                            and (
                                role in ("admin", "planner")
                                or request.session.get("device")
                            ),
                            "denied",
                            403,
                        )
                        target = p.one(d["people"], form["id"])
                        logout(request)
                        request.session.cycle_key()
                        request.session["device"] = target["id"]
                        request.session["epoch"] = d.get("tablet_epoch")
                        rotate_token(request)
                    elif name in agents.ACTIONS:
                        p.check(role == "admin", "denied", 403)
                        result = agents.manage(form)
                        h.commit()
                    else:
                        previous_jobs = {
                            job["id"]: job["state"] for job in d["jobs"]
                        }
                        previous_messages = {msg["id"] for msg in d["messages"]}
                        result = actions.act(d, key, actor, role, form)
                        if (
                            name == "account_update"
                            and form["id"] == actor["id"]
                            and form["password"]
                        ):
                            update_session_auth_hash(
                                request, User.objects.get(pk=actor["account"])
                            )
                        for job in d["jobs"]:
                            if (
                                job["state"] == "pending"
                                and previous_jobs.get(job["id"]) != "pending"
                            ):
                                webhooks.queue_task(job)
                        task_messages = {
                            job["message"]
                            for job in d["jobs"]
                            if job.get("message")
                        }
                        for message in d["messages"]:
                            if (
                                message["id"] not in previous_messages
                                and not message["agent"]
                                and message["id"] not in task_messages
                            ):
                                webhooks.queue_message(message)
                        h.commit()
                    response = state(request, h, key)
        return JsonResponse(dict(response, csrf=get_token(request), result=result))
    except p.Problem as exc:
        return JsonResponse(
            {"error": exc.code, "details": exc.details, "csrf": get_token(request)},
            status=exc.status,
        )
    except (
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        IndexError,
        OverflowError,
        IntegrityError,
        RecursionError,
    ):
        return JsonResponse(
            {"error": "invalid", "csrf": get_token(request)}, status=400
        )


@never_cache
@csrf_protect
@require_http_methods(["POST", "GET"])
def photo(request, pk=None):
    h = get_object_or_404(Household, pk=1)
    try:
        person, role = current(request, h.data)
        if pk and request.method == "GET":
            asset = get_object_or_404(Asset, pk=pk)
            account = person["account"] if role != "managed" else None
            p.check(asset.visible_to(h.data, account), "denied", 403)
            return FileResponse(asset.file.open(), content_type="image/jpeg")
        p.check(request.method == "POST" and role != "managed", "denied", 403)
        upload = request.FILES["image"]
        p.check(upload.size <= 8 * 1024 * 1024)
        img = Image.open(upload, formats=["JPEG", "PNG", "WEBP"])
        p.check(img.width * img.height <= 20000000)
        img = ImageOps.exif_transpose(img)
        img.thumbnail((2000, 2000))
        out = BytesIO()
        img.convert("RGB").save(out, format="JPEG", quality=88)
        a = Asset.objects.create(
            owner=person["account"],
            file=ContentFile(out.getvalue(), name=p.uid() + ".jpg"),
        )
        return JsonResponse(dict(id=a.pk, url=f"/api/photo/{a.pk}"))
    except p.Problem as exc:
        return JsonResponse({"error": exc.code}, status=exc.status)
    except (KeyError, ValueError, OSError, Image.DecompressionBombError):
        return JsonResponse({"error": "photo"}, status=400)


@never_cache
def index(request):
    page = HttpResponse(
        (settings.BASE / "web/dist/index.html").read_bytes(), content_type="text/html"
    )
    page["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; frame-ancestors 'none'; base-uri 'none'; object-src 'none'; form-action 'self'"
    )
    return page


def health(request):
    Household.objects.exists()
    return JsonResponse({"ok": True})
