import json
import secrets
from io import StringIO

import pytest
from asgiref.sync import async_to_sync
from django.core.management import call_command
from django.test import Client

from kitchen.models import Household
from kitchen.tools import Verifier

pytestmark = pytest.mark.django_db


def post(c, s, action, **kw):
    return c.post(
        "/api/state",
        dict(
            action=action, version=s["version"], actor=s["actor"], week=s["key"], **kw
        ),
        content_type="application/json",
        HTTP_X_CSRFTOKEN=s["csrf"],
    )


def test_starter_display_and_shopping_ids(browser):
    c, s = browser
    recipe = s["recipes"][0]
    rid = recipe["id"]
    german = s["recipeTexts"]["de"][rid]
    assert german["name"] == "Rigatoni mit Ofentomaten"
    assert german["allergens"] == ["Gluten", "Milch"]
    assert german["ingredients"][1]["name"] == "Kirschtomaten"
    assert "recipeTexts" not in Household.objects.get().data
    s = post(
        c,
        s,
        "meal",
        meal={"day": s["key"], "slot": "Dinner", "recipe": rid, "people": [s["actor"]]},
    ).json()
    s = post(
        c, s, "manual", item={"name": "Cherry tomatoes", "unit": "g", "qty": 10}
    ).json()
    row = s["preview"][1]
    assert row["origins"] == [{"recipe": rid, "index": 1}, None]
    assert row["id"] == "cherry tomatoes|g"
    assert row["sources"] == [recipe["name"], "manual"]
    assert s["list"][0]["origins"] == [None]
    assert c.get("/api/state").json()["recipeTexts"] == s["recipeTexts"]


def test_agent_settings_require_a_signed_in_administrator(browser):
    c, s = browser
    assert "mcp" not in Client().get("/api/state").json()
    assert s["mcp"]["scopes"] == ["planning", "shopping", "chat"]
    s = post(c, s, "agent_create", name="Chef", grants=["planning"]).json()
    ident = s["agents"][0]["id"]
    for role in ["member", "planner", "managed"]:
        password = secrets.token_urlsafe(24)
        s = post(
            c,
            s,
            "person",
            role=role,
            username=role,
            password=password,
            profile={"name": role},
        ).json()
        other = Client(enforce_csrf_checks=True)
        if role == "managed":
            s = post(
                c, s, "household", tablet=True, slots=s["slots"], zone=s["zone"]
            ).json()
            other = c
            state = post(c, s, "switch", id=s["people"][-1]["id"]).json()
        else:
            assert other.login(username=role, password=password)
            state = other.get("/api/state").json()
        assert state["role"] == role
        assert "agents" not in state and "mcp" not in state
        for action in [
            "agent_create",
            "agent_update",
            "agent_rotate",
            "agent_token_create",
            "agent_token_rotate",
            "agent_webhook",
            "revoke",
        ]:
            result = post(
                other,
                state,
                action,
                id=ident,
                name="Test",
                grants=["chat"],
                role="admin",
            )
            assert result.status_code == 403
            assert "client_secret" not in result.json()


def test_agent_scope_and_name_validation(browser):
    c, s = browser
    for invalid in [
        [],
        ["admin"],
        ["chat", "chat"],
        ["planning", "unknown"],
        "chat",
        [None],
    ]:
        assert (
            post(c, s, "agent_create", name="Helper", grants=invalid).status_code == 400
        )
    assert post(c, s, "agent_create", name=" ", grants=["shopping"]).status_code == 400
    current = post(c, s, "agent_create", name=" Helper ", grants=["shopping"]).json()
    assert current["agents"][0]["application__name"] == "Helper"
    assert post(c, s, "agent_create", name="Second", grants=["chat"]).status_code == 409
    assert (
        post(c, current, "agent_create", name="helper", grants=["chat"]).status_code
        == 409
    )
    assert (
        post(
            c,
            current,
            "agent_update",
            id=current["agents"][0]["id"],
            name="Test",
            grants=[],
        ).status_code
        == 400
    )
    assert c.get("/api/state").json()["agents"] == current["agents"]


@pytest.mark.django_db(transaction=True)
def test_admin_client_lifecycle(browser):
    from urllib.parse import urlencode

    from django.contrib.auth.hashers import check_password
    from oauth2_provider.models import Application

    c, s = browser
    created = post(c, s, "agent_create", name="Cook", grants=["planning", "chat"])
    assert created.status_code == 200 and "no-store" in created["Cache-Control"]
    s = created.json()
    config = s["result"]
    agent = s["agents"][0]
    assert agent["client_id"] == config["client_id"]
    assert agent["last_token"] is None
    assert config["resource"] == s["mcp"]["resource"]
    assert config["token_endpoint"] == s["mcp"]["token_endpoint"]
    assert config["scope"] == "planning chat"
    assert check_password(
        config["client_secret"], Application.objects.get().client_secret
    )
    saved = c.get("/api/state").content
    assert (
        b"client_secret" not in saved and config["client_secret"].encode() not in saved
    )
    assert not Household.objects.get().data.get("agents")

    def issue(credentials, scope):
        form = dict(credentials, grant_type="client_credentials", scope=scope)
        form.pop("token_endpoint")
        return c.post(
            "/oauth/token",
            urlencode(form),
            content_type="application/x-www-form-urlencoded",
        )

    verify = async_to_sync(Verifier().verify_token)
    token = issue(config, "chat").json()["access_token"]
    assert verify(token).scopes == ["chat"]
    assert c.get("/api/state").json()["agents"][0]["last_token"]
    s = post(
        c, s, "agent_update", id=agent["id"], name="Cart", grants=["shopping"]
    ).json()
    assert s["agents"][0]["grants"] == ["shopping"]
    assert s["agents"][0]["application__name"] == "Cart"
    assert s["result"] is None and verify(token) is None
    assert issue(config, "chat").status_code == 400
    token = issue(config, "shopping").json()["access_token"]
    s = post(c, s, "agent_rotate", id=agent["id"]).json()
    fresh = s["result"]
    assert fresh["client_id"] == config["client_id"] and fresh["scope"] == "shopping"
    assert fresh["client_secret"] != config["client_secret"]
    assert verify(token) is None and issue(config, "shopping").status_code in (400, 401)
    assert b"client_secret" not in c.get("/api/state").content
    token = issue(fresh, "shopping").json()["access_token"]
    assert verify(token).scopes == ["shopping"]
    assert post(c, s, "revoke", id=agent["id"]).json()["agents"] == []
    assert verify(token) is None


def test_csrf_and_stale(browser):
    c, s = browser
    assert (
        c.post(
            "/api/state", {"action": "wish"}, content_type="application/json"
        ).status_code
        == 403
    )
    assert post(c, s, "wish", text="Pizza").status_code == 200
    assert post(c, s, "wish", text="Duplicate").status_code == 409
    assert Client().get("/api/state").status_code == 401
    assert len(Household.objects.get().data["wishes"]) == 1


def test_shared_tablet(browser):
    c, s = browser
    s = post(c, s, "person", role="managed", profile={"name": "Child"}).json()
    s = post(
        c, s, "household", tablet=True, slots=["Dinner"], zone="Europe/Berlin"
    ).json()
    child = post(c, s, "switch", id=s["people"][1]["id"]).json()
    assert child["role"] == "managed"
    assert post(c, s, "wish", text="stale").status_code == 403
    assert post(c, child, "publish").status_code == 403
    assert post(c, child, "approve").status_code == 403
    again = post(c, child, "switch", id=s["actor"]).json()
    assert again["role"] == "managed" and "allergies" not in again["people"][0]
    assert post(c, again, "household").status_code == 403


def test_admin_manages_account_and_revokes_sessions(browser):
    c, s = browser
    old_password = "1234"
    new_password = "5678"
    response = post(
        c,
        s,
        "person",
        role="member",
        username="cook",
        password=old_password,
        profile={"name": "Cook"},
    )
    assert response.status_code == 200, response.json().get("error")
    s = response.json()
    target = s["people"][-1]
    assert target["username"] == "cook" and target["active"] is True
    other = Client(enforce_csrf_checks=True)
    assert other.login(username="cook", password=old_password)
    other_state = other.get("/api/state").json()
    assert all("username" not in p and "active" not in p for p in other_state["people"])
    assert (
        post(
            other,
            other_state,
            "account_update",
            id=target["id"],
            role="admin",
            username="cook",
            active=True,
            password="",
        ).status_code
        == 403
    )
    s = post(
        c,
        s,
        "account_update",
        id=target["id"],
        role="planner",
        username="chef",
        active=True,
        password=new_password,
    ).json()
    assert s["people"][-1]["role"] == "planner"
    assert not Client().login(username="cook", password=old_password)
    assert not Client().login(username="chef", password=old_password)
    assert other.get("/api/state").status_code == 401
    assert other.login(username="chef", password=new_password)
    s = post(
        c,
        s,
        "account_update",
        id=target["id"],
        role="planner",
        username="chef",
        active=False,
        password="",
    ).json()
    assert not s["people"][-1]["active"]
    s = post(
        c,
        s,
        "account_update",
        id=target["id"],
        role="planner",
        username="chef",
        active=True,
        password="",
    ).json()
    assert other.get("/api/state").status_code == 401
    assert other.login(username="chef", password=new_password)


@pytest.mark.parametrize("password", ["", "a" * 257])
def test_new_account_requires_a_password_within_size_limit(browser, password):
    c, s = browser
    response = post(
        c,
        s,
        "person",
        role="member",
        username="cook",
        password=password,
        profile={"name": "Cook"},
    )
    assert response.status_code == 400
    assert response.json()["error"] == "password"


def test_account_management_preserves_an_active_admin(browser):
    c, s = browser
    admin = s["people"][0]
    for role, active in [("member", True), ("admin", False)]:
        response = post(
            c,
            s,
            "account_update",
            id=admin["id"],
            role=role,
            username=admin["username"],
            active=active,
            password="",
        )
        assert response.status_code == 400
        assert response.json()["error"] == "last_admin"
    s = post(c, s, "person", role="managed", profile={"name": "Child"}).json()
    assert (
        post(
            c,
            s,
            "account_update",
            id=s["people"][-1]["id"],
            role="admin",
            username="child",
            active=True,
            password="",
        ).status_code
        == 400
    )
    password = secrets.token_urlsafe(24)
    s = post(
        c,
        s,
        "person",
        role="admin",
        username="second",
        password=password,
        profile={"name": "Other admin"},
    ).json()
    response = post(
        c,
        s,
        "account_update",
        id=admin["id"],
        role="admin",
        username="second",
        active=True,
        password="",
    )
    assert response.status_code == 400
    assert response.json()["error"] == "duplicate"
    s = post(
        c,
        s,
        "account_update",
        id=admin["id"],
        role="member",
        username=admin["username"],
        active=True,
        password="",
    ).json()
    assert s["role"] == "member"


def test_admin_can_change_own_password_without_losing_session(browser):
    c, s = browser
    admin = s["people"][0]
    password = secrets.token_urlsafe(24)
    response = post(
        c,
        s,
        "account_update",
        id=admin["id"],
        role="admin",
        username=admin["username"],
        active=True,
        password=password,
    )
    assert response.status_code == 200
    assert c.get("/api/state").status_code == 200
    assert Client().login(username=admin["username"], password=password)


# The MCP adapter closes database connections between requests. A test-wide
# rollback transaction would keep a closed PostgreSQL connection pinned.
@pytest.mark.django_db(transaction=True)
def test_oauth_client_credentials(browser):
    c, s = browser
    out = StringIO()
    call_command("agent", "chef", "planning", stdout=out)
    cred = json.loads(out.getvalue())
    url = "/oauth/token"
    args = {k: cred[k] for k in ("client_id", "client_secret", "scope", "resource")}
    args.update(grant_type="client_credentials")
    from urllib.parse import urlencode

    def issue(params):
        return c.post(
            url, urlencode(params), content_type="application/x-www-form-urlencoded"
        )

    assert issue(dict(args, scope="shopping")).status_code == 400
    assert issue(dict(args, resource="https://invalid.example/mcp")).status_code == 400
    token = issue(args)
    assert token.status_code == 200, token.json().get("error")
    from oauth2_provider.models import AccessToken

    assert AccessToken.objects.get().token == ""
    verify = async_to_sync(Verifier().verify_token)
    assert verify(token.json()["access_token"]).scopes == ["planning"]
    state = c.get("/api/state").json()
    assert post(c, state, "revoke", id=state["agents"][0]["id"]).status_code == 200
    assert verify(token.json()["access_token"]) is None


def test_private_photo_until_owner_shares(browser, tmp_path, settings):
    from io import BytesIO

    from django.core.files.uploadedfile import SimpleUploadedFile
    from PIL import Image

    from kitchen.schema import Recipe

    settings.MEDIA_ROOT = tmp_path
    owner, s = browser
    password = secrets.token_urlsafe(24)
    s = post(
        owner,
        s,
        "person",
        role="member",
        username="cook",
        password=password,
        profile={"name": "Other"},
    ).json()
    other = Client(enforce_csrf_checks=True)
    assert other.login(username="cook", password=password)
    other_state = other.get("/api/state").json()
    upload = BytesIO()
    Image.new("RGB", (10, 10)).save(upload, format="PNG")
    pic = owner.post(
        "/api/photo",
        {"image": SimpleUploadedFile("sample.png", upload.getvalue())},
        HTTP_X_CSRFTOKEN=s["csrf"],
    ).json()
    url = pic["url"]
    assert owner.get(url).status_code == 200
    assert Client().get(url).status_code == 401
    assert other.get(url).status_code == 403
    item = {key: s["recipes"][0][key] for key in Recipe.model_fields}
    item["image"] = url
    assert post(other, other_state, "recipe", recipe=item).status_code == 403
    assert (
        post(other, other_state, "request", kind="import", photo=pic["id"]).status_code
        == 403
    )
    assert post(owner, s, "recipe", recipe=item).status_code == 200
    assert other.get(url).status_code == 200


@pytest.mark.django_db(transaction=True)
def test_direct_bearer_lifecycle_and_isolation(browser):
    from datetime import timedelta
    from hashlib import sha256

    from django.utils import timezone
    from oauth2_provider.models import AccessToken

    from kitchen.scopes import AgentScopes

    c, s = browser
    assert post(c, s, "agent_token_create", name="Helper", grants=[]).status_code == 400
    assert (
        post(c, s, "agent_token_create", name="Helper", grants=["admin"]).status_code
        == 400
    )
    s = post(c, s, "agent_create", name="Legacy", grants=["chat"]).json()
    legacy = s["agents"][0]
    assert post(c, s, "agent_token_rotate", id=legacy["id"]).status_code == 400

    reply = post(c, s, "agent_token_create", name="Helper", grants=["planning"])
    assert reply.status_code == 200 and "no-store" in reply["Cache-Control"]
    s = reply.json()
    agent = s["agents"][-1]
    result = s["result"]
    assert set(result) == {"bearer_token", "expires_at"}
    raw = result["bearer_token"]
    assert raw.startswith("aot_") and len(raw) >= 60
    assert agent["is_bearer"] and agent["expires_at"] == result["expires_at"]
    assert not legacy["is_bearer"]
    stored = AccessToken.objects.get()
    assert (
        stored.token == "" and stored.token_checksum == sha256(raw.encode()).hexdigest()
    )
    assert stored.resource == [s["mcp"]["resource"]]
    assert timedelta(days=364) < stored.expires - timezone.now() <= timedelta(days=365)
    assert AgentScopes().get_available_scopes(stored.application) == []
    state = c.get("/api/state").content
    assert all(
        x.encode() not in state
        for x in [raw, stored.token_checksum, "bearer_token", "client_secret"]
    )
    assert raw not in json.dumps(Household.objects.get().data)
    assert post(c, s, "agent_rotate", id=agent["id"]).status_code == 400
    verify = async_to_sync(Verifier().verify_token)
    assert verify(raw).scopes == ["planning"] and verify(raw).client_id == str(
        agent["id"]
    )
    assert verify(raw + "wrong") is None
    s = post(
        c, s, "agent_update", id=agent["id"], name="Helper", grants=["shopping"]
    ).json()
    assert s["result"] is None
    assert verify(raw).scopes == ["shopping"]
    s = post(c, s, "agent_token_rotate", id=agent["id"]).json()
    replacement = s["result"]["bearer_token"]
    assert verify(raw) is None and verify(replacement).scopes == ["shopping"]
    assert AccessToken.objects.count() == 1
    s = post(c, s, "revoke", id=agent["id"]).json()
    assert verify(replacement) is None
    assert s["agents"] == [legacy]


@pytest.mark.django_db(transaction=True)
def test_direct_bearer_expiry_and_target(browser):
    from django.utils import timezone
    from oauth2_provider.models import AccessToken

    c, s = browser
    s = post(c, s, "agent_token_create", name="Helper", grants=["chat"]).json()
    raw = s["result"]["bearer_token"]
    verify = async_to_sync(Verifier().verify_token)
    assert verify(raw).scopes == ["chat"]
    AccessToken.objects.update(resource=["https://other.example/mcp"])
    assert verify(raw) is None
    AccessToken.objects.update(resource=[s["mcp"]["resource"]], expires=timezone.now())
    assert verify(raw) is None
    s = post(c, s, "agent_token_rotate", id=s["agents"][0]["id"]).json()
    assert verify(s["result"]["bearer_token"]).scopes == ["chat"]
