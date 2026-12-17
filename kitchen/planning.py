"""Household rules shared by HTTP and MCP. No network calls here."""

import secrets
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from .schema import Availability, Meal, Recipe
from .starter import translations


class Problem(Exception):
    def __init__(self, code="invalid", status=400, details=None):
        self.code, self.status, self.details = code, status, details
        super().__init__(code)


def check(value, code="invalid", status=400, details=None):
    if not value:
        raise Problem(code, status, details)


def uid():
    return secrets.token_hex(10)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def clean(v, limit=500):
    check(isinstance(v, str) and 0 < len(v.strip()) <= limit)
    return v.strip()


def one(items, key):
    result = next((x for x in items if x["id"] == key), None)
    check(result, "missing", 404)
    return result


def monday(day):
    day = date.fromisoformat(day)
    return (day - timedelta(days=day.weekday())).isoformat()


def week(d, key):
    check(monday(key) == key)
    return d["weeks"].setdefault(
        key,
        dict(
            meals=[],
            draft=None,
            board=[],
            votes={},
            attendance=[],
            manual=[],
            checks={},
            skip=[],
            closed=False,
        ),
    )


def add_recipe(d, raw, draft=False):
    r = Recipe.model_validate(raw).model_dump()
    if draft:
        r.update(reviewed=False, image="")
    r.update(id=uid(), draft=draft, stars={}, favorites=[], created=now())
    d["recipes"].append(r)
    return r


def list_vote(d, w, rid, actor=None):
    r = one(d["recipes"], rid)
    check(not w["closed"] and not r["draft"], "closed", 409)
    if rid not in w["board"]:
        w["board"].append(rid)
        w.setdefault("sponsors", {})[rid] = actor


def ballot(d, key, event=""):
    w = week(d, key)
    if not event:
        return w
    info = one(d["events"], event)
    start = date.fromisoformat(key)
    check(
        any(event_day(info, (start + timedelta(days=i)).isoformat()) for i in range(7)),
        "event",
    )
    return w.setdefault("ballots", {}).setdefault(
        event, dict(board=[], votes={}, closed=False)
    )


def ranking(d, key, event=""):
    w = ballot(d, key, event)
    results = []
    for rid in w["board"]:
        votes = w["votes"].get(rid, {})
        sponsor = w.get("sponsors", {}).get(rid)
        last = max(
            (
                m["day"]
                for k, old in d["weeks"].items()
                if k < key
                for m in old["meals"]
                if m["recipe"] == rid
                or (sponsor and old.get("sponsors", {}).get(m["recipe"]) == sponsor)
            ),
            default="",
        )
        results.append(
            dict(recipe=rid, score=sum(votes.values()), votes=votes, last=last)
        )
    return sorted(results, key=lambda row: (-row["score"], row["last"]))


def present(p, w, day, slot):
    available = (
        date.fromisoformat(day).weekday() not in p["away"] and slot not in p["missing"]
    )
    entries = [
        a
        for a in w["attendance"]
        if a["day"] == day and a["person"] == p["id"] and a["slot"] in ("", slot)
    ]
    if entries:
        available = sorted(entries, key=lambda a: bool(a["slot"]))[-1]["present"]
    return available


def availability(d, key, raw, agent=False):
    a = Availability.model_validate(raw).model_dump()
    one(d["people"], a["person"])
    check(monday(a["day"]) == key)
    w = week(d, key)
    for old in w["attendance"][:]:
        if (
            agent
            and not old["agent"]
            and not old["slot"]
            and old["person"] == a["person"]
            and old["day"] == a["day"]
        ):
            raise Problem("locked", 409)
        if all(old[k] == a[k] for k in ("day", "person", "slot")):
            check(not agent or old["agent"], "locked", 409)
            w["attendance"].remove(old)
    w["attendance"].append(dict(a, agent=agent))


# Normalize common labels across the two supported languages. The ingredient
# review remains necessary for ambiguous foods and unlisted traces.
LABELS = [
    ("milk", "milch", "lactose", "laktose", "dairy"),
    ("peanut", "peanuts", "erdnuss", "erdnüsse"),
    ("tree nuts", "nuts", "schalenfrüchte", "nüsse"),
    ("eggs", "egg", "eier", "ei"),
    ("soy", "soya", "soja"),
    ("fish", "fisch"),
    ("shellfish", "krebstiere", "crustaceans"),
    ("sesame", "sesam"),
    ("celery", "sellerie"),
    ("mustard", "senf"),
    ("wheat", "weizen", "gluten"),
    ("lupin", "lupine"),
    ("sulfites", "sulphites", "sulfite"),
    ("molluscs", "weichtiere"),
]


def terms(label):
    import re

    words = set(re.findall(r"[^\W_]+", label.casefold()))
    words.add(label.casefold())
    for aliases in LABELS:
        if words.intersection(aliases):
            words.update(aliases)
    return words


def conflict(r, p):
    levels = ["any", "vegetarian", "vegan"]
    if levels.index(r["diet"]) < levels.index(p["diet"]):
        return True
    content = " / ".join(
        name
        for text in (r, *translations(r).values())
        for name in text["allergens"] + [i["name"] for i in text["ingredients"]]
    ).casefold()
    declared = terms(content)
    return any(
        s.casefold() in declared or (len(s) >= 3 and s.casefold() in content)
        for s in p["allergies"] + p["avoid"]
    )


def menu(w):
    return w["meals"] if w["draft"] is None else w["draft"]


def begin(w):
    if w["draft"] is None:
        w["draft"] = deepcopy(w["meals"])
    return w["draft"]


def save_meal(d, key, raw, ident="", agent=False):
    w = week(d, key)
    m = Meal.model_validate(raw).model_dump()
    check(monday(m["day"]) == key)
    if m["event"]:
        e = one(d["events"], m["event"])
        check(event_day(e, m["day"]), "event")
    else:
        check(m["slot"] in d["slots"], "slot")
    if m["cook"]:
        one(d["people"], m["cook"])
    check(len(m["people"]) == len(set(m["people"])))
    for person in m["people"]:
        one(d["people"], person)
    rows = begin(w)
    if ident:
        old = one(rows, ident)
        check(not agent or not old["locked"], "locked", 409)
        rows.remove(old)
    if m["kind"] == "cook":
        check(not one(d["recipes"], m["recipe"])["draft"], "review")
        m["source"] = ""
    elif m["kind"] == "leftovers":
        check(m["source"] and m["source"] != ident)
        source = one(
            rows + [s for k, v in d["weeks"].items() if k < key for s in v["meals"]],
            m["source"],
        )
        check(source["kind"] == "cook" and source["day"] < m["day"], "remains")
        m["recipe"] = source["recipe"]
    else:
        m.update(recipe="", source="", people=[])
    if m["kind"] in ("cook", "leftovers"):
        check(m["people"] or m["event"], "empty")
    for row in rows:
        if (
            row["day"] == m["day"]
            and row["slot"] == m["slot"]
            and row["event"] == m["event"]
        ):
            check(
                m["people"]
                and row["people"]
                and not set(row["people"]).intersection(m["people"]),
                "occupied",
                409,
            )
    m.update(id=ident or uid(), locked=not agent)
    rows.append(m)
    return m


def event_day(event, day):
    return event["day"] == day or (
        event["annual"] and event["day"][5:] == day[5:] and event["day"] < day
    )


def portions(d, m):
    guests = len(one(d["events"], m["event"])["guests"]) if m["event"] else 0
    return guests + sum(one(d["people"], i)["portion"] for i in m["people"])


def set_remaining(d, key, ident, value, agent=False):
    meal = one(week(d, key)["meals"], ident)
    check(
        meal["kind"] == "cook"
        and type(value) in (float, int)
        and 0 <= value <= meal["portions"]
    )
    left = d.setdefault("remaining", {})
    check(not agent or left.get(ident, {}).get("agent", True), "locked", 409)
    left[ident] = dict(qty=value, agent=agent, recipe=meal["recipe"], day=meal["day"])


def issues(d, key, draft=True):
    """Check proposed week against published weeks, including future reservations."""
    w = week(d, key)
    rows = menu(w) if draft else w["meals"]
    allrows = [
        m for k, v in d["weeks"].items() for m in (rows if k == key else v["meals"])
    ]
    sources = {m["id"]: m for m in allrows if m["kind"] == "cook"}
    errors = {}
    for m in rows:
        if not m["recipe"]:
            continue
        r = one(d["recipes"], m["recipe"])
        guests = []
        if m["event"]:
            event = one(d["events"], m["event"])
            if not event_day(event, m["day"]):
                errors[m["id"]] = "event"
            guests = event["guests"]
        members = [one(d["people"], id) for id in m["people"]]
        if not r["reviewed"]:
            errors[m["id"]] = "review"
        if not members + guests or portions(d, m) > m["portions"] + 1e-6:
            errors[m["id"]] = "portions"
        if any(not present(p, w, m["day"], m["slot"]) for p in members):
            errors[m["id"]] = "absent"
        if any(conflict(r, p) for p in members + guests):
            errors[m["id"]] = "conflict"

    for m in sorted(allrows, key=lambda x: x["day"]):
        if m["kind"] != "leftovers":
            continue
        src = sources.get(m["source"])
        if (
            m not in rows
            and not (src and src in rows)
            and m["source"] not in [s["id"] for s in w["meals"]]
        ):
            continue
        links = [
            l
            for l in allrows
            if l["source"] == m["source"] and l["kind"] == "leftovers"
        ]
        used = sum(l["portions"] for l in links)
        if src:
            actual = d.get("remaining", {}).get(src["id"])
            available = (
                actual["qty"]
                if actual
                and (actual["recipe"], actual["day"]) == (src["recipe"], src["day"])
                else src["portions"] - portions(d, src)
            )
        if (
            not src
            or src["day"] >= m["day"]
            or src["recipe"] != m["recipe"]
            or used > available + 1e-6
        ):
            errors[m["id"]] = "remains"
    return errors


def publish(d, key):
    w = week(d, key)
    check(w["draft"] is not None, "missing")
    errors = issues(d, key)
    check(not errors, "blocked", 409, errors)
    w.update(meals=w["draft"], draft=None, closed=True, published=now())
    for meal in w["meals"]:
        if meal["event"] in w.get("ballots", {}):
            w["ballots"][meal["event"]]["closed"] = True


def move(d, key, ident, day, swap=None):
    w = week(d, key)
    check(monday(day) == key)
    rows = begin(w)
    m = one(rows, ident)
    check(not m["event"], "event")
    if swap:
        other = one(rows, swap)
        check(other["day"] == day and not other["event"] and other["slot"] == m["slot"])
        other.update(day=m["day"], locked=True)
    m.update(day=day, locked=True)
    for item in rows:
        for alt in rows:
            if item != alt and (item["day"], item["slot"], item["event"]) == (
                alt["day"],
                alt["slot"],
                alt["event"],
            ):
                check(
                    item["people"]
                    and alt["people"]
                    and not set(item["people"]).intersection(alt["people"]),
                    "occupied",
                    409,
                )


UNITS = {"kg": ("g", 1000), "g": ("g", 1), "l": ("ml", 1000), "ml": ("ml", 1)}


def shopping(d, key, draft=False, *, include_origins=False):
    w = week(d, key)
    groups = {}

    def add(i, source, scale=Decimal(1), origin=None):
        unit, factor = UNITS.get(i["unit"].lower(), (i["unit"], 1))
        ident = i["name"].casefold() + "|" + unit
        row = groups.setdefault(
            ident, dict(id=ident, name=i["name"], unit=unit, qty=Decimal(0), sources=[])
        )
        row["qty"] += Decimal(str(i["qty"])) * factor * scale
        row["sources"].append(source)
        if include_origins:
            # Browser labels can change without altering line IDs or basket hashes.
            row.setdefault("origins", []).append(origin)

    for m in menu(w) if draft else w["meals"]:
        if m["kind"] == "cook":
            r = one(d["recipes"], m["recipe"])
            for index, i in enumerate(r["ingredients"]):
                add(
                    i,
                    r["name"],
                    Decimal(str(m["portions"])) / Decimal(str(r["serves"])),
                    {"recipe": r["id"], "index": index} if include_origins else None,
                )
    for b in d["basics"]:
        if b["id"] not in w["skip"]:
            add(b, "basic")
    for extra in w["manual"]:
        add(extra, "manual")
    for row in groups.values():
        row["qty"] = max(0.00001, float(round(row["qty"], 5)))
        row["done"] = w["checks"].get(row["id"], 0) >= row["qty"]
        row["covered"] = w["checks"].get(row["id"], 0)
    return list(groups.values())
