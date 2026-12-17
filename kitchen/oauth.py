"""MCP discovery, native client registration and household consent."""

import json
import re
import secrets
import time
from datetime import timedelta
from urllib.parse import parse_qs, urlencode, urlsplit

from django.conf import settings
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt, csrf_protect
from django.views.decorators.http import require_http_methods, require_POST
from oauth2_provider.exceptions import OAuthToolkitError
from oauth2_provider.models import Application
from oauth2_provider.oauth2_backends import OAuthLibCore
from oauth2_provider.views import TokenView
from rest_framework.throttling import SimpleRateThrottle

from . import agents, views
from .models import Agent, Household

RESOURCE = settings.ORIGIN + "/mcp"
SCOPES = list(settings.OAUTH2_PROVIDER["SCOPES"])
BROWSER_GRANTS = ["authorization_code", "refresh_token"]
AUTH_PARAMS = {
    "client_id",
    "redirect_uri",
    "state",
    "response_type",
    "resource",
    "scope",
    "code_challenge",
    "code_challenge_method",
}


def metadata(request):
    return JsonResponse(
        {
            "issuer": settings.ORIGIN,
            "authorization_endpoint": settings.ORIGIN + "/oauth/authorize",
            "registration_endpoint": settings.ORIGIN + "/oauth/register",
            "token_endpoint": settings.ORIGIN + "/oauth/token",
            "response_types_supported": ["code"],
            "grant_types_supported": [*BROWSER_GRANTS, "client_credentials"],
            "scopes_supported": SCOPES,
            "code_challenge_methods_supported": ["S256"],
            "authorization_response_iss_parameter_supported": True,
            "token_endpoint_auth_methods_supported": [
                "none",
                "client_secret_basic",
                "client_secret_post",
            ],
        }
    )


def error(code="invalid_request", status=400):
    return JsonResponse({"error": code}, status=status)


def safe_callback(uri):
    # Native apps listen on loopback. Hosted dashboards must be explicitly trusted.
    if not isinstance(uri, str) or not re.fullmatch(
        r"[a-zA-Z0-9._~:/\[\]-]{1,512}", uri
    ):
        return False
    try:
        parts = urlsplit(uri)
        port = parts.port
    except ValueError:
        return False
    if parts.scheme == "https":
        return bool(parts.hostname) and uri in settings.MCP_REDIRECT_URIS
    return (
        parts.scheme == "http"
        and bool(port)
        and parts.netloc
        in {f"{host}:{port}" for host in ("127.0.0.1", "[::1]", "localhost")}
    )


class RegistrationThrottle(SimpleRateThrottle):
    rate = "15/min"

    def get_cache_key(self, request, view):
        return "mcp-register:" + request.META.get("REMOTE_ADDR", "")


@csrf_exempt
@never_cache
@require_POST
def register(request):
    """RFC 7591 subset for public clients. No login, tokens or access at this stage."""
    if request.headers.get("Origin", settings.ORIGIN) != settings.ORIGIN:
        return error("invalid_request", 403)
    if not RegistrationThrottle().allow_request(request, None):
        return error("temporarily_unavailable", 429)
    if request.content_type != "application/json" or len(request.body) > 8192:
        return error("invalid_client_metadata")
    try:
        body = json.loads(request.body)
    except (ValueError, RecursionError):
        return error("invalid_client_metadata")
    if not isinstance(body, dict):
        return error("invalid_client_metadata")
    uris = body.get("redirect_uris")
    if not isinstance(uris, list) or len(uris) != 1 or not safe_callback(uris[0]):
        return error("invalid_redirect_uri")
    name = body.get("client_name", "Assistant")
    grants = body.get("grant_types", ["authorization_code"])
    if (
        not isinstance(name, str)
        or not name.strip()
        or len(name) > 100
        or not name.isprintable()
        or body.get("token_endpoint_auth_method") != "none"
        or body.get("response_types", ["code"]) != ["code"]
        or grants not in (["authorization_code"], BROWSER_GRANTS, BROWSER_GRANTS[::-1])
    ):
        return error("invalid_client_metadata")

    # A pending registration must never reserve a household name or displace a client.
    with transaction.atomic():
        pending = Application.objects.filter(
            registration_source=Application.RegistrationSource.DCR, agent__isnull=True
        )
        stale = pending.filter(created__lt=timezone.now() - timedelta(days=1))
        # Lock first and recheck approval before deletion.
        ids = list(stale.select_for_update(of=("self",)).values_list("pk", flat=True))
        if ids:
            pending.filter(pk__in=ids).delete()
        if pending.count() >= 256:
            return error("temporarily_unavailable", 429)
        app = Application.objects.create(
            name=name.strip(),
            client_type=Application.CLIENT_PUBLIC,
            client_secret="",
            authorization_grant_type=Application.GRANT_AUTHORIZATION_CODE,
            redirect_uris=uris[0],
            registration_source=Application.RegistrationSource.DCR,
        )
    return JsonResponse(
        {
            "client_id": app.client_id,
            "client_name": app.name,
            "redirect_uris": uris,
            "response_types": ["code"],
            "grant_types": BROWSER_GRANTS,
            "token_endpoint_auth_method": "none",
        },
        status=201,
    )


def public_clients():
    return Application.objects.filter(
        client_type=Application.CLIENT_PUBLIC,
        authorization_grant_type=Application.GRANT_AUTHORIZATION_CODE,
        registration_source=Application.RegistrationSource.DCR,
    )


def unique_name(name):
    candidate = name
    suffix = 1
    while Agent.objects.filter(application__name__iexact=candidate).exists():
        suffix += 1
        candidate = f"{name[:92]} ({suffix})"
    return candidate


@never_cache
@csrf_protect
@require_http_methods(["GET", "POST"])
def authorize(request):
    # The login form stays on the authorization URL. The SPA fetches the actual
    # consent details separately, with the authenticated same-origin session.
    if request.method == "GET" and request.headers.get("Accept") != "application/json":
        return views.index(request)
    if not request.user.is_authenticated:
        return error("access_denied", 403)
    q = request.GET
    requested = q.get("scope", " ".join(SCOPES)).split()
    if (
        set(q) - AUTH_PARAMS
        or any(len(q.getlist(k)) != 1 for k in q)
        or not re.fullmatch(r"[a-zA-Z0-9._~-]{1,255}", q.get("client_id", ""))
        or q.get("response_type") != "code"
        or q.get("resource") != RESOURCE
        or q.get("code_challenge_method") != "S256"
        or not re.fullmatch(r"[A-Za-z0-9_-]{43}", q.get("code_challenge", ""))
        or not re.fullmatch(r"[!-~]{1,512}", q.get("state", ""))
        or not requested
        or not set(requested) <= set(SCOPES)
        or not safe_callback(q.get("redirect_uri"))
    ):
        return error()

    with transaction.atomic():
        h = Household.lock()
        if not any(
            person["account"] == request.user.pk and person["role"] == "admin"
            for person in h.data["people"]
        ):
            return error("access_denied", 403)
        app = (
            public_clients()
            .select_for_update()
            .filter(
                client_id=q.get("client_id"),
                redirect_uris=q["redirect_uri"],
            )
            .first()
        )
        if not app:
            return error("invalid_client")
        agent = Agent.objects.filter(application=app).first()
        allowed = [
            s for s in SCOPES if s in requested and (not agent or s in agent.grants)
        ]
        binding = [request.user.pk, request.get_full_path(), app.name, allowed]
        if request.method == "GET":
            nonce = secrets.token_urlsafe(24)
            request.session["mcp_consent"] = [nonce, binding, time.time() + 600]
            return JsonResponse(
                {
                    "name": app.name,
                    "callback": q["redirect_uri"],
                    "scopes": allowed,
                    "nonce": nonce,
                }
            )

        consent = request.session.pop("mcp_consent", None)
        if (
            not consent
            or consent[0] != request.POST.get("nonce")
            or consent[1] != binding
            or time.time() >= consent[2]
        ):
            return error("invalid_request", 403)
        callback = q["redirect_uri"]
        if request.POST.get("decision") == "deny":
            params = {
                "state": q["state"],
                "iss": settings.ORIGIN,
                "error": "access_denied",
            }
            return JsonResponse({"redirect": callback + "?" + urlencode(params)})
        selected = request.POST.getlist("scope")
        if (
            request.POST.get("decision") != "allow"
            or not selected
            or not set(selected) <= set(allowed)
            or len(selected) != len(set(selected))
        ):
            return error("invalid_scope")
        if not agent:
            app.name = unique_name(app.name)
            app.save(update_fields=["name", "updated"])
            Agent.objects.create(application=app, grants=selected)
            h.commit()
        elif set(selected) != set(agent.grants):
            # A narrower re-approval also ends any older, broader session.
            agents.replace_grants(agent, selected)
            h.commit()
        credentials = {k: q[k] for k in q if k not in ("scope", "resource")}
        credentials["resource"] = [RESOURCE]
        try:
            uri, _, _, status = OAuthLibCore().create_authorization_response(
                request,
                scopes=selected,
                credentials=credentials,
                allow=True,
            )
        except OAuthToolkitError:
            uri = None
        if (
            not uri
            or status != 302
            or not uri.startswith(callback + "?")
            or not parse_qs(urlsplit(uri).query).get("code")
        ):
            transaction.set_rollback(True)
            return error()
        return JsonResponse({"redirect": uri})


@csrf_exempt
@never_cache
@require_POST
def token(request):
    form = request.POST
    if request.GET or form.getlist("resource") not in ([], [RESOURCE]):
        return error("invalid_target")
    if any(len(form.getlist(k)) != 1 for k in form):
        return error()
    grant = form.get("grant_type")
    if grant == "client_credentials":
        return TokenView.as_view()(request)
    if grant not in BROWSER_GRANTS:
        return error("unsupported_grant_type")
    if (
        request.headers.get("Authorization")
        or "client_secret" in form
        or not re.fullmatch(r"[a-zA-Z0-9._~-]{1,255}", form.get("client_id", ""))
    ):
        return error("invalid_client")
    with transaction.atomic():
        # Serialize exchanges for this client, including single-use codes and refreshes.
        app = (
            public_clients()
            .select_for_update()
            .filter(client_id=form.get("client_id"))
            .first()
        )
        if not app or not Agent.objects.filter(application=app).exists():
            return error("invalid_client")
        if grant == "authorization_code" and (
            form.get("redirect_uri") != app.redirect_uris
            or not safe_callback(app.redirect_uris)
            or not re.fullmatch(
                r"[a-zA-Z0-9._~-]{43,128}", form.get("code_verifier", "")
            )
        ):
            return error("invalid_grant")
        return TokenView.as_view()(request)
