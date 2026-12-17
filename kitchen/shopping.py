"""External baskets. An approval authorizes exactly one additive attempt."""

import hashlib
import json
import time

from .planning import check, issues, now, shopping, uid
from .schema import Basket, Product


def digest(data):
    return hashlib.sha256(
        json.dumps(
            data, sort_keys=True, ensure_ascii=True, separators=(",", ":")
        ).encode()
    ).hexdigest()


def baseline(basket):
    return digest({**basket, "items": sorted(basket["items"], key=lambda i: i["ref"])})


def validate(items):
    check(len({i["ref"] for i in items}) == len(items), "duplicate")


def snapshot(d, client, raw):
    basket = Basket.model_validate(raw).model_dump()
    validate(basket["items"])
    c = d["carts"].setdefault(client, {})
    previous = c.get("fingerprint")
    c.update(basket=basket, at=now(), seen=time.time(), fingerprint=baseline(basket))
    action = c.get("action")
    if action and action["status"] in ("sent", "uncertain"):
        quantities = {i["ref"]: i["qty"] for i in basket["items"]}
        verified = (
            action["ref"] == basket["ref"]
            and action["provider"] == basket["provider"]
            and quantities == action["expected"]
        )
        action["status"] = "verified" if verified else "uncertain"
    elif previous != c["fingerprint"]:
        c.pop("offer", None)
        if action and action["status"] == "ready":
            action["status"] = "changed"
    return c["fingerprint"]


def fresh(c):
    check(c.get("basket") and time.time() - c["seen"] < 180, "stale_cart", 409)


def propose(d, key, client, fingerprint, items):
    c = d["carts"].get(client, {})
    fresh(c)
    check(c["fingerprint"] == fingerprint, "stale_cart", 409)
    check(
        c.get("action", {}).get("status") not in ("ready", "sent", "uncertain"),
        "busy",
        409,
    )
    products = [Product.model_validate(i).model_dump() for i in items]
    validate(products)
    lines = shopping(d, key)
    check(
        0 < len(products) <= 200
        and all(
            i["line"] in {l["id"] for l in lines if not l["done"]} for i in products
        )
    )
    check(len({i["line"] for i in products}) == len(products), "duplicate")
    c["offer"] = dict(
        id=uid(),
        week=key,
        lines=digest(lines),
        products=products,
        fingerprint=fingerprint,
    )
    return c["offer"]["id"]


def valid(d, c):
    fresh(c)
    o = c.get("offer")
    check(
        o
        and o["fingerprint"] == c["fingerprint"]
        and o["lines"] == digest(shopping(d, o["week"])),
        "stale_cart",
        409,
    )
    check(not issues(d, o["week"], False), "blocked", 409)


def approve(d, key, client, offer, refs):
    c = d["carts"].get(client, {})
    valid(d, c)
    o = c["offer"]
    check(
        o["week"] == key and o["id"] == offer and isinstance(refs, list) and refs,
        "stale_cart",
        409,
    )
    check(
        c.get("action", {}).get("status") not in ("ready", "sent", "uncertain"),
        "busy",
        409,
    )
    cart = c["basket"]
    expected = {i["ref"]: i["qty"] for i in cart["items"]}
    selected = []
    for item in o["products"]:
        if item["ref"] in refs:
            delta = item["qty"] - expected.get(item["ref"], 0)
            check(item["available"] and 0 < delta <= 50, "quantity")
            expected[item["ref"]] = item["qty"]
            selected.append(dict(item, delta=delta))
    check(len(selected) == len(refs))
    c["action"] = dict(
        id=uid(),
        week=key,
        status="ready",
        expires=int(time.time()) + 180,
        expected=expected,
        items=selected,
        provider=cart["provider"],
        ref=cart["ref"],
        fingerprint=o["fingerprint"],
    )


def claim(d, client, live):
    c = d["carts"].get(client, {})
    a = c.get("action")
    if not a or a["status"] != "ready":
        return None
    valid(d, c)
    basket = Basket.model_validate(live).model_dump()
    if baseline(basket) != a["fingerprint"] or a["expires"] <= time.time():
        a["status"] = "changed"
        snapshot(d, client, basket)
        c.pop("offer", None)
        return False
    a["status"] = "sent"
    c.pop("offer", None)
    return a.copy()


def expire(c):
    a = c.get("action", {})
    if a.get("expires", 0) <= time.time():
        if a.get("status") == "sent":
            a["status"] = "uncertain"
        elif a.get("status") == "ready":
            a["status"] = "changed"
    return c
