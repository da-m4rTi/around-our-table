"""Exercise the MCP Python SDK inside the disposable Compose test app."""

import asyncio
import os
from urllib.parse import parse_qs, urlsplit

import django
import httpx
from asgiref.sync import sync_to_async
from django.conf import settings
from django.test import Client
from mcp.client.auth import OAuthClientProvider
from mcp.shared.auth import OAuthClientMetadata

django.setup()
assert settings.TEST and os.environ.get("DB_HOST") == "db"
from django.contrib.auth import get_user_model
from oauth2_provider.models import Application

origin = settings.ORIGIN
resource = origin + "/mcp"
callback = "http://127.0.0.1:48953/callback"


class Storage:
    tokens = client = None

    async def get_tokens(self):
        return self.tokens

    async def set_tokens(self, tokens):
        self.tokens = tokens

    async def get_client_info(self):
        return self.client

    async def set_client_info(self, client):
        self.client = client


class TestTransport(httpx.AsyncHTTPTransport):
    async def handle_async_request(self, request):
        # Resolve only the test origin and preserve its Host header.
        assert str(request.url).startswith(origin + "/")
        original = request.url
        request.url = original.copy_with(host="127.0.0.1", port=8000)
        try:
            return await super().handle_async_request(request)
        finally:
            request.url = original


async def run():
    storage = Storage()
    returned = []

    @sync_to_async
    def approve(url):
        assert url.startswith(origin + "/oauth/authorize?")
        browser = Client(enforce_csrf_checks=True)
        browser.force_login(get_user_model().objects.get(username="alex"))
        csrf = browser.get("/api/state").json()["csrf"]
        preview = browser.get(url, HTTP_ACCEPT="application/json")
        assert preview.status_code == 200
        response = browser.post(
            url,
            {
                "nonce": preview.json()["nonce"],
                "decision": "allow",
                "scope": "planning",
            },
            HTTP_X_CSRFTOKEN=csrf,
        )
        assert response.status_code == 200
        redirect = response.json()["redirect"]
        assert redirect.startswith(callback + "?")
        args = parse_qs(urlsplit(redirect).query)
        returned.append((args["code"][0], args["state"][0]))

    async def receive():
        return returned[-1]

    provider = OAuthClientProvider(
        server_url=resource,
        client_metadata=OAuthClientMetadata(
            client_name="Test Native Agent",
            redirect_uris=[callback],
            grant_types=["authorization_code", "refresh_token"],
            response_types=["code"],
            token_endpoint_auth_method="none",
        ),
        storage=storage,
        redirect_handler=approve,
        callback_handler=receive,
    )
    try:
        async with httpx.AsyncClient(
            auth=provider,
            transport=TestTransport(),
            trust_env=False,
            headers={"Accept": "application/json, text/event-stream"},
        ) as client:
            previous = None
            for i in range(2):
                response = await client.post(
                    resource,
                    json={
                        "jsonrpc": "2.0",
                        "id": i,
                        "method": "tools/list",
                        "params": {},
                    },
                )
                assert response.status_code == 200, response.status_code
                assert len(returned) == 1
                assert storage.tokens.scope == "planning"
                assert storage.tokens.refresh_token
                if i:
                    assert storage.tokens.refresh_token != previous
                previous = storage.tokens.refresh_token
                provider.context.token_expiry_time = 1
    finally:
        if storage.client:
            await Application.objects.filter(
                client_id=storage.client.client_id
            ).adelete()
    print("PASS MCP SDK registration, browser authorization, scoped tools and refresh")


asyncio.run(run())
