"""Outbox delivery for configured Hermes webhook routes."""

import base64
import hashlib
import hmac
import ipaddress
import json
import logging
import re
import socket
import uuid
from datetime import timedelta
from urllib.parse import urlsplit

import httpx
from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import Agent, WebhookDelivery
from .planning import check

logger = logging.getLogger(__name__)
MAX_ATTEMPTS = 5
LEASE = timedelta(seconds=30)
HERMES_ROUTE = re.compile(r"/(?:p/[A-Za-z0-9._-]+/)?webhooks/[A-Za-z0-9._-]+/?")
PRIVATE_IPV4 = tuple(
    ipaddress.ip_network(network)
    for network in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
)


def _cipher():
    key = hashlib.sha256(
        ("around-our-table webhook secret:" + settings.SECRET_KEY).encode()
    ).digest()
    return Fernet(base64.urlsafe_b64encode(key))


def encrypt_secret(secret):
    return _cipher().encrypt(secret.encode()).decode()


def decrypt_secret(secret):
    try:
        return _cipher().decrypt(secret.encode()).decode()
    except InvalidToken as exc:
        raise ValueError(
            "Webhook secret cannot be decrypted; configure it again"
        ) from exc


def validate_url(url):
    check(isinstance(url, str) and len(url) <= 2048)
    parsed = urlsplit(url)
    check(
        parsed.scheme in ("https", "http")
        and parsed.hostname
        and not parsed.username
        and not parsed.password
        and not parsed.query
        and not parsed.fragment,
        "webhook_url",
    )
    try:
        check(parsed.port is None or 0 < parsed.port < 65536, "webhook_url")
    except ValueError:
        check(False, "webhook_url")
    if parsed.scheme == "http":
        try:
            address = ipaddress.ip_address(parsed.hostname)
        except ValueError:
            check(False, "webhook_url")
        check(
            address.version == 4
            and any(address in network for network in PRIVATE_IPV4)
            and parsed.port == 8644
            and HERMES_ROUTE.fullmatch(parsed.path),
            "webhook_url",
        )
    return url


def configure(agent, url, secret):
    check(isinstance(url, str) and isinstance(secret, str))
    url = url.strip()
    if not url:
        agent.webhook_url = ""
        agent.webhook_secret = ""
    else:
        validate_url(url)
        if secret:
            check(32 <= len(secret) <= 512, "webhook_secret")
            agent.webhook_secret = encrypt_secret(secret)
        else:
            check(bool(agent.webhook_secret), "webhook_secret")
        agent.webhook_url = url
    agent.save(update_fields=["webhook_url", "webhook_secret"])


def queue_task(task):
    """Create durable notifications for connected agents allowed to claim a task."""
    for agent in Agent.objects.filter(webhook_url__gt=""):
        if task["scope"] not in agent.grants:
            continue
        delivery_id = uuid.uuid4()
        payload = {
            "event_type": "aot.task.available",
            "delivery_id": str(delivery_id),
            "task_id": task["id"],
            "kind": task["kind"],
            "scope": task["scope"],
        }
        if task.get("message"):
            payload["message_id"] = task["message"]
        WebhookDelivery.objects.create(
            id=delivery_id,
            agent=agent,
            task_id=task["id"],
            payload=payload,
            next_attempt=timezone.now(),
        )


def queue_message(message):
    """Notify chat agents about a message without exposing its text."""
    for agent in Agent.objects.filter(webhook_url__gt=""):
        if "chat" not in agent.grants:
            continue
        delivery_id = uuid.uuid4()
        WebhookDelivery.objects.create(
            id=delivery_id,
            agent=agent,
            task_id="message:" + message["id"],
            payload={
                "event_type": "aot.message.available",
                "delivery_id": str(delivery_id),
                "message_id": message["id"],
                "topic": message["topic"],
            },
            next_attempt=timezone.now(),
        )


def task_status(task_ids):
    statuses = {}
    priority = {"sent": 0, "pending": 1, "failed": 2}
    for task_id, state in WebhookDelivery.objects.filter(
        task_id__in=task_ids
    ).values_list("task_id", "state"):
        state = (
            "pending"
            if state in (WebhookDelivery.State.PENDING, WebhookDelivery.State.WORKING)
            else state
        )
        current = statuses.get(task_id)
        if current is None or priority[state] > priority[current]:
            statuses[task_id] = state
    return statuses


def _safe_destination(url):
    parsed = urlsplit(validate_url(url))
    if parsed.scheme == "http":
        return
    host = parsed.hostname
    try:
        addresses = socket.getaddrinfo(
            host, parsed.port or 443, type=socket.SOCK_STREAM
        )
    except OSError as exc:
        raise ValueError("Webhook hostname did not resolve") from exc
    if not addresses:
        raise ValueError("Webhook hostname did not resolve")
    for address in addresses:
        ip = ipaddress.ip_address(address[4][0].split("%")[0])
        if not ip.is_global:
            raise ValueError("Webhook must resolve only to public IP addresses")


def _claim():
    now = timezone.now()
    with transaction.atomic():
        WebhookDelivery.objects.filter(
            state=WebhookDelivery.State.WORKING,
            attempts__gte=MAX_ATTEMPTS,
            locked_until__lte=now,
        ).update(
            state=WebhookDelivery.State.FAILED,
            locked_until=None,
            last_error="Delivery attempts exhausted",
        )
        delivery = (
            WebhookDelivery.objects.select_for_update(skip_locked=True)
            .select_related("agent")
            .filter(
                next_attempt__lte=now,
                attempts__lt=MAX_ATTEMPTS,
            )
            .filter(
                Q(state=WebhookDelivery.State.PENDING)
                | Q(state=WebhookDelivery.State.WORKING, locked_until__lte=now)
            )
            .order_by("created_at")
            .first()
        )
        if delivery is None:
            return None
        delivery.state = WebhookDelivery.State.WORKING
        delivery.attempts += 1
        delivery.locked_until = now + LEASE
        delivery.save(update_fields=["state", "attempts", "locked_until"])
        return (
            delivery.pk,
            delivery.agent.webhook_url,
            delivery.agent.webhook_secret,
            delivery.payload,
        )


def _finish(delivery_id, *, status=None, error="", retry=True):
    now = timezone.now()
    with transaction.atomic():
        delivery = WebhookDelivery.objects.select_for_update().get(pk=delivery_id)
        delivery.response_code = status
        delivery.last_error = error[:255]
        delivery.locked_until = None
        if not error:
            delivery.state = WebhookDelivery.State.SENT
        elif not retry or delivery.attempts >= MAX_ATTEMPTS:
            delivery.state = WebhookDelivery.State.FAILED
        else:
            delivery.state = WebhookDelivery.State.PENDING
            delivery.next_attempt = now + timedelta(
                seconds=5 * 2 ** (delivery.attempts - 1)
            )
        delivery.save(
            update_fields=[
                "state",
                "next_attempt",
                "locked_until",
                "last_error",
                "response_code",
            ]
        )
    if error:
        logger.error(
            "Webhook delivery %s failed (attempt %s): %s",
            delivery_id,
            delivery.attempts,
            error,
        )


def deliver_one():
    claimed = _claim()
    if claimed is None:
        return False
    delivery_id, url, encrypted_secret, payload = claimed
    try:
        if not url or not encrypted_secret:
            raise ValueError("Webhook configuration was removed")
        _safe_destination(url)
        secret = decrypt_secret(encrypted_secret)
        body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode()
        timestamp = str(int(timezone.now().timestamp()))
        signature = hmac.new(
            secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256
        ).hexdigest()
        response = httpx.post(
            url,
            content=body,
            headers={
                "Content-Type": "application/json",
                "X-Webhook-Timestamp": timestamp,
                "X-Webhook-Signature-V2": signature,
            },
            timeout=5,
            follow_redirects=False,
            trust_env=False,
        )
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        code = exc.response.status_code
        permanent = 400 <= code < 500 and code not in (408, 429)
        _finish(
            delivery_id,
            status=code,
            error=f"HTTP {code}",
            retry=not permanent,
        )
    except (httpx.RequestError, ValueError) as exc:
        _finish(delivery_id, error=f"{type(exc).__name__}: {exc}")
    else:
        _finish(delivery_id, status=response.status_code)
    return True
