"""Administration of external MCP agents."""

import secrets
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import F, Max
from django.utils import timezone
from oauth2_provider.models import (
    AccessToken,
    Application,
    Grant,
    RefreshToken,
    set_token_value,
)

from .models import Agent
from .planning import check, clean

ACTIONS = {
    "agent_create",
    "agent_update",
    "agent_rotate",
    "agent_token_create",
    "agent_token_rotate",
    "agent_webhook",
    "revoke",
}
BEARER_LIFETIME = timedelta(days=365)


def endpoints():
    return {
        "resource": settings.ORIGIN + "/mcp",
        "token_endpoint": settings.ORIGIN + "/oauth/token",
    }


def admin_state():
    # Allowlist the public fields. Never include secret hashes or bearer tokens.
    clients = (
        Agent.objects.values(
            "id",
            "grants",
            "is_bearer",
            "webhook_url",
            "application__name",
            "application__client_type",
            client_id=F("application__client_id"),
        )
        .annotate(
            last_token=Max("application__accesstoken__created"),
            expires_at=Max("application__accesstoken__expires"),
        )
        .order_by("id")
    )
    clients = list(clients)
    configured = set(
        Agent.objects.filter(webhook_secret__gt="").values_list("pk", flat=True)
    )
    for client in clients:
        client["webhook_configured"] = client["id"] in configured
    return {
        "agents": clients,
        "mcp": {
            **endpoints(),
            "issuer": settings.ORIGIN,
            "scopes": list(settings.OAUTH2_PROVIDER["SCOPES"]),
            "bearer_days": BEARER_LIFETIME.days,
            "token_lifetime": settings.OAUTH2_PROVIDER["ACCESS_TOKEN_EXPIRE_SECONDS"],
        },
    }


def validate(name, grants, application_id=None):
    name = clean(name, 100)
    check(name.isprintable())
    check(
        isinstance(grants, list)
        and grants
        and all(
            isinstance(s, str) and s in settings.OAUTH2_PROVIDER["SCOPES"]
            for s in grants
        )
        and len(set(grants)) == len(grants)
    )
    check(
        not Application.objects.filter(agent__isnull=False, name__iexact=name)
        .exclude(pk=application_id)
        .exists(),
        "duplicate",
        409,
    )
    return name


def credentials(agent, secret):
    return {
        **endpoints(),
        "client_id": agent.application.client_id,
        "client_secret": secret,
        "scope": " ".join(agent.grants),
    }


def issue_bearer(agent):
    """Use the same hashed storage and MCP audience check as OAuth access tokens."""
    check(agent.is_bearer)
    AccessToken.objects.filter(application_id=agent.application_id).delete()
    raw = "aot_" + secrets.token_urlsafe(48)
    token = AccessToken(
        application_id=agent.application_id,
        expires=timezone.now() + BEARER_LIFETIME,
        scope=" ".join(agent.grants),
        resource=[endpoints()["resource"]],
    )
    set_token_value(token, raw)
    token.save()
    return {"bearer_token": raw, "expires_at": token.expires}


@transaction.atomic
def create(name, grants, *, bearer=False):
    name = validate(name, grants)
    secret = secrets.token_urlsafe(48)
    app = Application.objects.create(
        name=name,
        client_type=Application.CLIENT_CONFIDENTIAL,
        authorization_grant_type=Application.GRANT_CLIENT_CREDENTIALS,
        client_secret=secret,
    )
    agent = Agent.objects.create(application=app, grants=grants, is_bearer=bearer)
    # A direct token holder never receives this application's OAuth credentials.
    return issue_bearer(agent) if bearer else credentials(agent, secret)


def replace_grants(agent, grants):
    agent.grants = grants
    agent.save(update_fields=["grants"])
    if agent.is_bearer:
        AccessToken.objects.filter(application_id=agent.application_id).update(
            scope=" ".join(grants)
        )
        return
    for model in (Grant, RefreshToken, AccessToken):
        model.objects.filter(application_id=agent.application_id).delete()


def manage(form):
    """Called after the browser's admin, version and household lock checks."""
    action = form["action"]
    if action in ("agent_create", "agent_token_create"):
        return create(
            form["name"], form["grants"], bearer=action == "agent_token_create"
        )

    ident = form["id"]
    check(type(ident) is int and 0 < ident < 2**63)
    agent = (
        Agent.objects.select_for_update()
        .select_related("application")
        .filter(pk=ident)
        .first()
    )
    check(agent, "stale", 409)
    app = agent.application
    if action == "revoke":
        app.delete()
    elif action == "agent_token_rotate":
        return issue_bearer(agent)
    elif action == "agent_rotate":
        check(
            not agent.is_bearer and app.client_type == Application.CLIENT_CONFIDENTIAL
        )
        secret = secrets.token_urlsafe(48)
        app.client_secret = secret
        app.save(update_fields=["client_secret", "updated"])
        AccessToken.objects.filter(application=app).delete()
        return credentials(agent, secret)
    elif action == "agent_update":
        grants = form["grants"]
        app.name = validate(form["name"], grants, app.pk)
        app.save(update_fields=["name", "updated"])
        if set(grants) != set(agent.grants):
            replace_grants(agent, grants)
    elif action == "agent_webhook":
        from .webhooks import configure

        configure(agent, form.get("webhook_url", ""), form.get("webhook_secret", ""))
