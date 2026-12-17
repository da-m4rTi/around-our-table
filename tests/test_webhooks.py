import hashlib
import hmac
import json
import socket

import pytest
from asgiref.sync import async_to_sync
from mcp.server.auth.provider import AccessToken

from kitchen import tools
from kitchen.models import Agent, Household, WebhookDelivery
from kitchen.webhooks import _safe_destination, deliver_one, task_status

pytestmark = pytest.mark.django_db


def post(client, state, action, **values):
    return client.post(
        "/api/state",
        dict(
            action=action,
            version=state["version"],
            actor=state["actor"],
            week=state["key"],
            **values,
        ),
        content_type="application/json",
        HTTP_X_CSRFTOKEN=state["csrf"],
    )


def test_queued_task_is_sent_as_signed_hermes_event(browser, monkeypatch):
    client, state = browser
    state = post(
        client, state, "agent_create", name="Dinner Helper", grants=["planning"]
    ).json()
    agent = state["agents"][0]
    secret = "correct horse battery staple " * 2
    state = post(
        client,
        state,
        "agent_webhook",
        id=agent["id"],
        webhook_url="https://hermes.example.com/webhooks/around-our-table",
        webhook_secret=secret,
    ).json()

    saved = Agent.objects.get(pk=agent["id"])
    assert saved.webhook_secret != secret
    assert state["agents"][0]["webhook_configured"]
    assert secret.encode() not in client.get("/api/state").content

    response = post(
        client,
        state,
        "request",
        kind="suggest",
        text="Please suggest a dinner",
        topic=state["key"],
    )
    assert response.status_code == 200
    task = response.json()["jobs"][-1]
    delivery = WebhookDelivery.objects.get(task_id=task["id"])
    assert delivery.state == WebhookDelivery.State.PENDING
    assert delivery.payload["event_type"] == "aot.task.available"
    assert delivery.payload["kind"] == "suggest"
    assert "Please suggest" not in json.dumps(delivery.payload)

    monkeypatch.setattr(
        "kitchen.webhooks.socket.getaddrinfo",
        lambda *args, **kwargs: [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", 443))
        ],
    )
    captured = {}

    class Response:
        status_code = 202

        def raise_for_status(self):
            pass

    def fake_post(url, **kwargs):
        captured.update(kwargs)
        assert url == saved.webhook_url
        return Response()

    monkeypatch.setattr("kitchen.webhooks.httpx.post", fake_post)
    assert deliver_one()

    body = captured["content"]
    timestamp = captured["headers"]["X-Webhook-Timestamp"]
    expected = hmac.new(
        secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256
    ).hexdigest()
    assert captured["headers"]["X-Webhook-Signature-V2"] == expected
    delivery.refresh_from_db()
    assert delivery.state == WebhookDelivery.State.SENT
    assert task_status([task["id"]]) == {task["id"]: "sent"}


def test_agents_without_matching_scope_are_not_notified(browser):
    client, state = browser
    state = post(
        client, state, "agent_create", name="Chat only", grants=["chat"]
    ).json()
    agent = state["agents"][0]
    state = post(
        client,
        state,
        "agent_webhook",
        id=agent["id"],
        webhook_url="https://hermes.example.com/webhooks/chat-only",
        webhook_secret="s" * 40,
    ).json()
    state = post(
        client,
        state,
        "request",
        kind="suggest",
        text="Suggest something",
        topic=state["key"],
    ).json()
    task_id = state["jobs"][-1]["id"]
    assert not WebhookDelivery.objects.filter(task_id=task_id).exists()
    assert task_status([task_id]) == {}


def test_shared_chat_message_wakes_chat_agent_without_sending_text(browser):
    client, state = browser
    state = post(
        client, state, "agent_create", name="Chat helper", grants=["chat"]
    ).json()
    agent = state["agents"][0]
    state = post(
        client,
        state,
        "agent_webhook",
        id=agent["id"],
        webhook_url="https://hermes.example.com/webhooks/chat-helper",
        webhook_secret="s" * 40,
    ).json()
    state = post(
        client,
        state,
        "message",
        topic="family",
        text="Could you help us choose dinner?",
    ).json()

    message = state["messages"][-1]
    assert message["webhook"] == "pending"
    delivery = WebhookDelivery.objects.get(agent_id=agent["id"])
    assert delivery.payload["event_type"] == "aot.message.available"
    assert delivery.payload["message_id"] == message["id"]
    assert delivery.payload["topic"] == "family"
    assert "choose dinner" not in json.dumps(delivery.payload)

    state = post(
        client,
        state,
        "message",
        topic="family",
        text="Please answer this one.",
        ask=True,
    ).json()
    task = state["jobs"][-1]
    task_delivery = WebhookDelivery.objects.get(task_id=task["id"])
    assert task_delivery.payload["event_type"] == "aot.task.available"
    assert task_delivery.payload["message_id"] == state["messages"][-1]["id"]
    assert WebhookDelivery.objects.count() == 2


def test_private_hermes_route_is_accepted(browser):
    client, state = browser
    state = post(client, state, "agent_create", name="Hermes", grants=["chat"]).json()
    agent = state["agents"][0]
    url = "http://192.168.178.27:8644/p/einkauf/webhooks/around-our-table"
    state = post(
        client,
        state,
        "agent_webhook",
        id=agent["id"],
        webhook_url=url,
        webhook_secret="s" * 40,
    ).json()

    assert state["agents"][0]["webhook_url"] == url
    _safe_destination(url)


@pytest.mark.django_db(transaction=True)
def test_webhook_claim_targets_exact_task_and_preserves_polling(browser, monkeypatch):
    client, state = browser
    for kind in ("reply", "reply", "suggest"):
        state = post(client, state, "request", kind=kind).json()
    older, target, out_of_scope = (job["id"] for job in state["jobs"])
    auth = AccessToken(token="test", client_id="test-agent", scopes=["chat"])
    monkeypatch.setattr(tools, "get_access_token", lambda: auth)
    claim = async_to_sync(tools.claim_task)

    claimed = claim(task_id=target)
    assert claimed["data"]["id"] == target
    assert claimed["data"]["state"] == "working"
    for unavailable in (target, out_of_scope, "missing"):
        assert claim(task_id=unavailable) == {
            "version": claimed["version"],
            "data": None,
        }
    assert claim()["data"]["id"] == older


@pytest.mark.parametrize(
    "url",
    [
        "http://hermes.example.com:8644/webhooks/route",
        "http://192.168.178.27:8080/webhooks/route",
        "http://127.0.0.1:8644/webhooks/route",
        "http://192.168.178.27:8644/admin",
    ],
)
def test_other_private_http_targets_remain_rejected(browser, url):
    client, state = browser
    state = post(client, state, "agent_create", name="Insecure", grants=["chat"]).json()
    agent = state["agents"][0]
    response = post(
        client,
        state,
        "agent_webhook",
        id=agent["id"],
        webhook_url="http://hermes.example.com/webhooks/insecure",
        webhook_secret="s" * 40,
    )
    assert response.status_code == 400
    assert not Agent.objects.get(pk=agent["id"]).webhook_url


def test_agent_chat_name_is_preserved_in_shared_message(browser):
    client, state = browser
    state = post(
        client, state, "agent_create", name="Dinner Helper", grants=["chat"]
    ).json()
    agent = Agent.objects.get(pk=state["agents"][0]["id"])
    data = Household.objects.get().data
    from kitchen.jobs import message
    from kitchen.tools import agent_name

    msg = message(
        data,
        str(agent.pk),
        "family",
        "Dinner is ready.",
        agent=True,
        author_name=agent_name(str(agent.pk)),
    )
    assert msg["name"] == "Dinner Helper"
