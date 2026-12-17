import json
import secrets
from io import StringIO

import pytest
from asgiref.sync import async_to_sync
from django.core.cache import cache
from django.core.management import call_command
from django.test import Client

from kitchen.models import Household
from kitchen.tools import Verifier

pytestmark = pytest.mark.django_db


@pytest.fixture
def browser():
    cache.clear()
    c = Client(enforce_csrf_checks=True)
    token = c.get("/api/state").json()["csrf"]
    resp = c.post(
        "/api/state",
        dict(
            action="setup",
            username="test-admin",
            password=secrets.token_urlsafe(24),
            code="local-test",
            profile={"name": "Parent"},
            starter=True,
        ),
        content_type="application/json",
        HTTP_X_CSRFTOKEN=token,
    )
    assert resp.status_code == 200
    return c, resp.json()


def post(c, s, action, **kw):
    return c.post(
        "/api/state",
        dict(
            action=action, version=s["version"], actor=s["actor"], week=s["key"], **kw
        ),
        content_type="application/json",
        HTTP_X_CSRFTOKEN=s["csrf"],
    )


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
