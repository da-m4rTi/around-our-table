"""Browser commands. The session, not a browser-supplied role, identifies the actor."""

from zoneinfo import ZoneInfo

from django.contrib.auth.models import User
from django.contrib.sessions.models import Session
from django.utils import timezone
from pydantic import TypeAdapter

from . import jobs, starter
from . import planning as p
from . import shopping as cart
from .models import Asset
from .planning import check, clean, one, uid
from .schema import Event, Ingredient, Preferences, Recipe, Tags


def check_password_input(password, *, optional=False):
    check(
        isinstance(password, str)
        and (optional or bool(password))
        and len(password) <= 256,
        "password",
    )


def person(d, form, role):
    check(role in ("admin", "planner", "member", "managed"))
    data = Preferences.model_validate(form["profile"]).model_dump()
    check(
        all(old["name"].casefold() != data["name"].casefold() for old in d["people"]),
        "duplicate",
    )
    user = None
    if role != "managed":
        username = clean(form["username"], 100).casefold()
        password = form["password"]
        check(not User.objects.filter(username=username).exists(), "duplicate")
        check_password_input(password)
        user = User.objects.create_user(username=username, password=password)
    data.update(id=uid(), role=role, account=user.pk if user else None)
    d["people"].append(data)
    return data, user


def act(d, key, actor, role, form):
    w = p.week(d, key)
    action = form["action"]
    ident = form.get("id", "")
    if action in ("vote", "close", "suggest", "drop_candidate") and form.get(
        "occasion"
    ):
        w = p.ballot(d, key, form["occasion"])
    pid = actor["id"]
    can_plan = role in ("admin", "planner")
    if action in ("household", "person", "account_update"):
        check(role == "admin", "denied", 403)
    elif action in (
        "meal",
        "move",
        "remove",
        "unlock",
        "publish",
        "discard",
        "close",
        "drop_candidate",
        "approve",
        "resolve",
        "event",
        "remaining",
        "basic",
        "skip",
        "task_check",
        "cancel_request",
        "retry",
        "discard_offer",
    ):
        check(can_plan, "denied", 403)
    elif action in (
        "recipe",
        "manual",
        "remove_item",
        "tick",
        "profile",
        "suggest",
        "done_wish",
    ):
        check(role != "managed", "denied", 403)
    if action == "household":
        slots = TypeAdapter(Tags).validate_python(form["slots"])
        check(slots and len(slots) == len(set(slots)) and len(slots) <= 12)
        ZoneInfo(clean(form["zone"]))
        d.update(slots=slots, zone=form["zone"], tablet=form["tablet"] is True)
        if not d["tablet"]:
            d["tablet_epoch"] = uid()
    elif action == "person":
        person(d, form, form["role"])
    elif action == "account_update":
        target = one(d["people"], ident)
        check(target["account"] is not None)
        user = User.objects.get(pk=target["account"])
        new_role = form["role"]
        active = form["active"]
        username = clean(form["username"], 100).casefold()
        password = form["password"]
        check(new_role in ("admin", "planner", "member"))
        check(isinstance(active, bool))
        check_password_input(password, optional=True)
        check(
            not User.objects.filter(username=username).exclude(pk=user.pk).exists(),
            "duplicate",
        )
        if (
            target["role"] == "admin"
            and user.is_active
            and (new_role != "admin" or not active)
        ):
            other_ids = [
                person["account"]
                for person in d["people"]
                if person["role"] == "admin"
                and person["id"] != ident
                and person["account"] is not None
            ]
            check(
                User.objects.filter(pk__in=other_ids, is_active=True).exists(),
                "last_admin",
            )
        check(active or ident != pid, "self_deactivate")
        user.username = username
        if password:
            user.set_password(password)
        if user.is_active and not active:
            for session in Session.objects.filter(
                expire_date__gt=timezone.now()
            ).iterator():
                if session.get_decoded().get("_auth_user_id") == str(user.pk):
                    session.delete()
        user.is_active = active
        user.save()
        target["role"] = new_role
    elif action == "profile":
        target = one(d["people"], ident)
        check(role == "admin" or pid == ident, "denied", 403)
        values = Preferences.model_validate(form["profile"]).model_dump()
        check(
            all(
                old["id"] == ident
                or old["name"].casefold() != values["name"].casefold()
                for old in d["people"]
            ),
            "duplicate",
        )
        target.update(values)
    elif action == "wish":
        d["wishes"].append(
            dict(
                id=uid(),
                text=clean(form["text"]),
                person=pid,
                week=key,
                done=False,
                created=p.now(),
            )
        )
    elif action == "done_wish":
        wish = one(d["wishes"], ident)
        wish["done"] = not wish["done"]
    elif action == "recipe":
        r = Recipe.model_validate(form["recipe"]).model_dump()
        if r["image"].startswith("/api/photo/"):
            asset = Asset.objects.filter(pk=int(r["image"].rsplit("/", 1)[1])).first()
            check(asset and asset.visible_to(d, actor["account"]), "denied", 403)
        if ident:
            old = one(d["recipes"], ident)
            # Reviewing a translated starter must not change its stored language.
            if old["image"] == r["image"] and (lang := starter.language(old)):
                r.update(starter.translations(r).get(lang, {}))
            if any(
                m["recipe"] == ident for v in d["weeks"].values() for m in v["meals"]
            ):
                # Published meals always refer to the exact approved recipe.
                copy = p.add_recipe(d, r)
                old["archived"] = True
                return copy["id"]
            old.update(r, draft=False)
            return ident
        return p.add_recipe(d, r)["id"]
    elif action in ("favorite", "rate", "vote", "suggest", "drop_candidate"):
        r = one(d["recipes"], ident)
        if action == "favorite":
            fav = r["favorites"]
            fav.remove(pid) if pid in fav else fav.append(pid)
        elif action == "rate":
            check(form["value"] in (1, 2, 3, 4, 5))
            r["stars"][pid] = form["value"]
        elif action == "suggest":
            p.list_vote(d, w, ident, pid)
        elif action == "drop_candidate":
            w["board"].remove(ident)
            w["votes"].pop(ident, None)
        else:
            check(not w["closed"] and ident in w["board"], "closed", 409)
            v = form["value"]
            check(v in (-1, 0, 1, 2, None))
            votes = w["votes"].setdefault(ident, {})
            if v is None:
                votes.pop(pid, None)
            else:
                votes[pid] = v
    elif action == "close":
        w["closed"] = not w["closed"]
    elif action == "attendance":
        check(
            can_plan or (role != "managed" and form["entry"]["person"] == pid),
            "denied",
            403,
        )
        p.availability(d, key, form["entry"])
    elif action == "meal":
        return p.save_meal(d, key, form["meal"], ident)["id"]
    elif action == "move":
        p.move(d, key, ident, form["day"], form.get("swap"))
    elif action in ("remove", "unlock"):
        rows = p.begin(w)
        m = one(rows, ident)
        if action == "remove":
            rows.remove(m)
        else:
            m["locked"] = not m["locked"]
    elif action == "publish":
        p.publish(d, key)
    elif action == "discard":
        w["draft"] = None
    elif action == "remaining":
        p.set_remaining(d, key, ident, form["value"])
    elif action == "event":
        event = Event.model_validate(form["event"]).model_dump()
        p.monday(event["day"])
        from datetime import datetime

        for task in event["tasks"]:
            datetime.fromisoformat(task["when"])
        event["tasks"].sort(key=lambda task: task["when"])
        if ident:
            one(d["events"], ident).update(event)
        else:
            d["events"].append(dict(event, id=uid()))
    elif action == "task_check":
        e = one(d["events"], ident)
        todo = e["tasks"][int(form["index"])]
        todo["done"] = not todo["done"]
    elif action in ("manual", "basic"):
        row = Ingredient.model_validate(form["item"]).model_dump()
        rows = w["manual"] if action == "manual" else d["basics"]
        rows.append(dict(row, id=uid()))
    elif action == "remove_item":
        rows = w["manual"]
        if form.get("basic"):
            check(can_plan, "denied", 403)
            rows = d["basics"]
        rows.remove(one(rows, ident))
    elif action == "skip":
        one(d["basics"], ident)
        w["skip"].remove(ident) if ident in w["skip"] else w["skip"].append(ident)
    elif action == "tick":
        item = one(p.shopping(d, key), ident)
        w["checks"][ident] = 0 if item["done"] else item["qty"]
    elif action == "message":
        msg = jobs.message(d, pid, form["topic"], form["text"], form.get("reply", ""))
        if form.get("ask"):
            job = jobs.enqueue(d, key, "reply", msg["text"], msg["topic"])
            job["message"] = msg["id"]
    elif action == "request":
        kind = form["kind"]
        check(
            can_plan or (kind in ("suggest", "import", "reply") and role != "managed"),
            "denied",
            403,
        )
        photo = form.get("photo")
        if photo:
            check(
                kind == "import"
                and Asset.objects.filter(pk=photo, owner=actor["account"]).exists(),
                "denied",
                403,
            )
        jobs.enqueue(
            d,
            key,
            kind,
            clean(form["text"], 12000) if form.get("text") else "",
            clean(form.get("topic") or key, 160),
            photo,
        )
    elif action in ("retry", "cancel_request"):
        j = one(d["jobs"], ident)
        if action == "retry":
            check(j["state"] == "failed")
            j.update(state="pending", at=p.now())
        else:
            check(j["state"] in ("pending", "working"))
            j["state"] = "cancelled"
    elif action == "approve":
        cart.approve(d, key, form["client"], ident, form["refs"])
    elif action == "discard_offer":
        c = d["carts"][form["client"]]
        check(c.get("action", {}).get("status") not in ("sent", "uncertain"))
        c.pop("offer", None)
        if c.get("action", {}).get("status") == "ready":
            c["action"]["status"] = "changed"
    elif action == "resolve":
        a = d["carts"][form["client"]]["action"]
        check(a["id"] == ident and a["status"] == "uncertain")
        a["status"] = "closed"
    else:
        raise p.Problem()
