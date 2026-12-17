"""MCP browser authorization with an independent, native public client."""

import base64
import hashlib
import secrets
from urllib.parse import parse_qs, urlencode, urlsplit

import pytest
from asgiref.sync import async_to_sync
from django.conf import settings
from django.db import transaction
from django.test import Client
from oauth2_provider.models import Application, Grant

from kitchen.agents import create, manage
from kitchen.models import Agent, Household
from kitchen.tools import Verifier

pytestmark = pytest.mark.django_db

CALLBACK = "http://127.0.0.1:48231/callback"
RESOURCE = settings.ORIGIN + "/mcp"
JSON = {"HTTP_ACCEPT": "application/json"}


def register(callback=CALLBACK, **kw):
    return Client(enforce_csrf_checks=True).post(
        "/oauth/register",
        {
            "client_name": "Kitchen assistant",
            "redirect_uris": [callback],
            "token_endpoint_auth_method": "none",
            "response_types": ["code"],
            "grant_types": ["authorization_code", "refresh_token"],
            **kw,
        },
        content_type="application/json",
    )


def native_request():
    registration = register()
    assert registration.status_code == 201
    info = registration.json()
    assert "client_secret" not in info and info["token_endpoint_auth_method"] == "none"
    verifier = secrets.token_urlsafe(42)
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
        .decode()
        .rstrip("=")
    )
    return verifier, {
        "client_id": info["client_id"],
        "response_type": "code",
        "redirect_uri": CALLBACK,
        "state": secrets.token_hex(16),
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "resource": RESOURCE,
        "scope": "planning shopping chat",
    }


def url(query):
    return "/oauth/authorize?" + urlencode(query)


def decide(browser, query, scopes, decision="allow"):
    c, state = browser
    preview = c.get(url(query), **JSON)
    assert preview.status_code == 200
    return c.post(
        url(query),
        {"nonce": preview.json()["nonce"], "decision": decision, "scope": scopes},
        HTTP_X_CSRFTOKEN=state["csrf"],
        **JSON,
    )


def token(**form):
    return Client(enforce_csrf_checks=True).post(
        "/oauth/token",
        urlencode(form),
        content_type="application/x-www-form-urlencoded",
    )


def test_dcr_only_local_or_explicitly_trusted(browser, settings):
    remote = "https://assistant.example/api/mcp/oauth/callback/menu"
    for target in [
        "http://192.168.10.1:8000/callback",
        "https://localhost.evil.example:5011/",
        "http://127.0.0.1:8000@evil.example/",
        "http://localhost:9000/#evil",
        "http://localhost:0/",
        "http://localhost:70000",
        "javascript:alert(1)",
        remote,
    ]:
        assert register(target).status_code == 400
    assert register(token_endpoint_auth_method="client_secret_basic").status_code == 400
    assert register(grant_types=["client_credentials"]).status_code == 400
    settings.MCP_REDIRECT_URIS = [remote]
    assert register(remote).status_code == 201
    assert (
        register("http://localhost:9191/api/mcp/oauth/callback/menu").status_code == 201
    )
    assert not Agent.objects.exists()


def test_only_admin_with_bound_consent(browser):
    c, state = browser
    _, query = native_request()
    assert Client().get(url(query), **JSON).status_code == 403
    for changes in [
        {"code_challenge_method": "plain"},
        {"code_challenge": ""},
        {"redirect_uri": CALLBACK + "/other"},
        {"resource": "https://other.example/mcp"},
        {"state": ""},
        {"scope": "unknown"},
    ]:
        assert c.get(url({**query, **changes}), **JSON).status_code == 400
    assert c.get(url(query) + "&scope=shopping", **JSON).status_code == 400
    nonce = c.get(url(query), **JSON).json()["nonce"]
    form = {"nonce": nonce, "scope": "chat", "decision": "allow"}
    assert c.post(url(query), form, **JSON).status_code == 403
    assert (
        c.post(
            url(dict(query, state="other")),
            form,
            HTTP_X_CSRFTOKEN=state["csrf"],
            **JSON,
        ).status_code
        == 403
    )
    preview = c.get(url(query), **JSON).json()
    session = c.session
    session["mcp_consent"][-1] = 0
    session.save()
    assert (
        c.post(
            url(query),
            dict(form, nonce=preview["nonce"]),
            HTTP_X_CSRFTOKEN=state["csrf"],
            **JSON,
        ).status_code
        == 403
    )
    assert decide(browser, dict(query, scope="chat"), ["shopping"]).status_code == 400
    assert decide(browser, query, []).status_code == 400
    denied = decide(browser, query, [], "deny")
    assert parse_qs(urlsplit(denied.json()["redirect"]).query) == {
        "error": ["access_denied"],
        "iss": [settings.ORIGIN],
        "state": [query["state"]],
    }
    assert not Agent.objects.exists() and not Grant.objects.exists()


@pytest.mark.django_db(transaction=True)
def test_authorize_refresh_revoke_and_preserve_legacy(browser):
    original = create("Kitchen assistant", ["chat"])
    verifier, query = native_request()
    response = decide(browser, query, ["planning"])
    assert response.status_code == 200, response.json().get("error")
    callback = response.json()["redirect"]
    assert callback.startswith(CALLBACK + "?")
    returned = parse_qs(urlsplit(callback).query)
    assert returned["state"] == [query["state"]] and returned["iss"] == [
        settings.ORIGIN
    ]
    public = Agent.objects.get(application__client_id=query["client_id"])
    assert (
        public.grants == ["planning"]
        and public.application.name == "Kitchen assistant (2)"
    )
    assert Grant.objects.get().resource == [RESOURCE]
    assert decide(browser, query, ["shopping"]).status_code == 400
    exchange = {
        "grant_type": "authorization_code",
        "client_id": query["client_id"],
        "resource": RESOURCE,
        "code": returned["code"][0],
        "redirect_uri": CALLBACK,
        "code_verifier": verifier,
    }
    for changes in [
        {"code_verifier": secrets.token_urlsafe(42)},
        {"redirect_uri": CALLBACK + "/new"},
        {"resource": RESOURCE + "/bad"},
    ]:
        assert token(**{**exchange, **changes}).status_code == 400
    issued = token(**exchange)
    assert issued.status_code == 200, issued.json().get("error")
    assert token(**exchange).status_code == 400
    tokens = issued.json()
    verify = async_to_sync(Verifier().verify_token)
    assert verify(tokens["access_token"]).scopes == ["planning"]
    refresh = {
        "grant_type": "refresh_token",
        "client_id": query["client_id"],
        "refresh_token": tokens["refresh_token"],
        "resource": RESOURCE,
    }
    assert token(**refresh, scope="chat").status_code == 400
    result = token(**refresh)
    assert result.status_code == 200, result.json().get("error")
    renewed = result.json()
    assert renewed["refresh_token"] != tokens["refresh_token"]
    assert verify(renewed["access_token"]).scopes == ["planning"]
    with transaction.atomic():
        manage({"action": "revoke", "id": public.pk})
    assert not verify(renewed["access_token"])
    assert (
        token(**dict(refresh, refresh_token=renewed["refresh_token"])).status_code
        == 400
    )
    assert Application.objects.get().client_id == original["client_id"]
    assert token(grant_type="client_credentials", **original).status_code == 200


def test_non_admin_and_shared_session_cannot_approve(browser):
    c, state = browser
    _, query = native_request()
    nonce = c.get(url(query), **JSON).json()["nonce"]
    h = Household.objects.get(pk=1)
    h.data["people"][0]["role"] = "planner"
    h.commit()
    assert c.get(url(query), **JSON).status_code == 403
    assert (
        c.post(
            url(query),
            {"decision": "allow", "scope": "planning", "nonce": nonce},
            HTTP_X_CSRFTOKEN=state["csrf"],
            **JSON,
        ).status_code
        == 403
    )
    h.data["people"][0]["role"] = "admin"
    h.data["tablet"] = True
    h.commit()
    c.logout()
    session = c.session
    session["device"] = state["actor"]
    session["epoch"] = h.data.get("tablet_epoch")
    session.save()
    assert c.get("/api/state").json()["role"] == "managed"
    assert c.get(url(query), **JSON).status_code == 403
    assert not Agent.objects.exists()


def test_browser_rights_change_closes_tokens_and_codes(browser):
    from oauth2_provider.models import AccessToken, RefreshToken

    from kitchen.planning import Problem

    verifier, query = native_request()
    granted = decide(browser, query, ["planning", "shopping"]).json()
    code = parse_qs(urlsplit(granted["redirect"]).query)["code"][0]
    assert (
        token(
            grant_type="authorization_code",
            client_id=query["client_id"],
            code=code,
            code_verifier=verifier,
            redirect_uri=CALLBACK,
            resource=RESOURCE,
        ).status_code
        == 200
    )
    agent = Agent.objects.get()
    with pytest.raises(Problem):
        manage({"action": "agent_rotate", "id": agent.pk})
    assert token(
        grant_type="client_credentials", client_id=query["client_id"], client_secret=""
    ).status_code in (400, 401)
    assert AccessToken.objects.exists() and RefreshToken.objects.exists()
    assert decide(browser, query, ["planning"]).status_code == 200
    assert not AccessToken.objects.exists() and not RefreshToken.objects.exists()
    assert Grant.objects.get().scope == "planning"
    manage(
        {
            "action": "agent_update",
            "grants": ["chat"],
            "name": agent.application.name,
            "id": agent.pk,
        }
    )
    assert not Grant.objects.exists()
    assert decide(browser, query, ["planning"]).status_code == 400
