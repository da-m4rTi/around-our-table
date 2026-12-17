import secrets

import pytest
from django.core.cache import cache
from django.test import Client


@pytest.fixture
def browser():
    cache.clear()
    c = Client(enforce_csrf_checks=True)
    token = c.get("/api/state").json()["csrf"]
    resp = c.post(
        "/api/state",
        {
            "action": "setup",
            "username": "test-admin",
            "password": secrets.token_urlsafe(24),
            "code": "local-test",
            "profile": {"name": "Parent"},
            "starter": True,
        },
        content_type="application/json",
        HTTP_X_CSRFTOKEN=token,
    )
    assert resp.status_code == 200
    return c, resp.json()
