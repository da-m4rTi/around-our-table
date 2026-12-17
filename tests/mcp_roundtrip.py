"""Run inside the disposable Compose test app, after its first household setup."""

import io
import json
import os
import secrets

import django
import httpx
from django.core.management import call_command

django.setup()
from urllib.parse import urlsplit

from django.conf import settings

from kitchen.models import Agent

assert settings.TEST and os.environ.get("DB_HOST") == "db"
out = io.StringIO()
agent_name = "test-" + secrets.token_hex(4)
call_command("agent", agent_name, "planning", "chat", stdout=out)
cfg = json.loads(out.getvalue())
try:
    with httpx.Client(
        base_url="http://127.0.0.1:8000",
        trust_env=False,
        headers={
            "Host": urlsplit(settings.ORIGIN).netloc,
            "Accept": "application/json, text/event-stream",
        },
    ) as client:
        assert client.post("/mcp", json={}).status_code == 401
        auth = client.post(
            "/oauth/token",
            data=dict(
                grant_type="client_credentials",
                scope=cfg["scope"],
                resource=cfg["resource"],
            ),
            auth=(cfg["client_id"], cfg["client_secret"]),
        )
        assert auth.status_code == 200, auth.status_code
        client.headers.update(
            {"Authorization": "Bearer " + auth.json()["access_token"]}
        )

        def rpc(method, params):
            answer = client.post(
                "/mcp",
                json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
            )
            assert answer.status_code == 200, answer.status_code
            raw = answer.json()
            assert "result" in raw, raw.get("error", {}).get("code")
            return raw["result"]

        init = rpc(
            "initialize",
            dict(
                protocolVersion="2025-11-25",
                capabilities={},
                clientInfo={"name": "Test", "version": "1"},
            ),
        )
        client.headers.update({"MCP-Protocol-Version": init["protocolVersion"]})
        tools = rpc("tools/list", {})["tools"]
        assert "propose_plan" in [t["name"] for t in tools]

        def call(name, **args):
            res = rpc("tools/call", dict(name=name, arguments=args))
            assert not res.get("isError"), name
            return res.get("structuredContent") or json.loads(res["content"][0]["text"])

        key = "2030-01-07"
        data = call("get_planning_context", week=key)
        assert len(data["data"]["members"]) == 3
        assert call("get_shopping_list", week=key) == {"error": "denied"}
        rid = data["data"]["recipes"][0]["id"]
        assert call(
            "submit_meal_suggestions", week=key, version=data["version"], recipes=[rid]
        )["data"] == [rid]
        assert (
            call(
                "submit_meal_suggestions",
                week=key,
                version=data["version"],
                recipes=[rid],
            )["error"]
            == "stale"
        )
        data = call("get_planning_context", week=key)
        message = call(
            "post_message",
            topic="family",
            text="Dinner suggestion",
            version=data["version"],
        )["data"]
        assert message["name"] == agent_name
        print(
            "PASS OAuth / MCP / named agent messages",
            init["protocolVersion"],
            len(tools),
            "tools, planning write, stale and wrong scope blocked",
        )
finally:
    Agent.objects.get(application__client_id=cfg["client_id"]).application.delete()
