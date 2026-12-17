import time

from .planning import check, clean, now, one, uid

TASKS = {
    "suggest": "planning",
    "plan": "planning",
    "leftovers": "planning",
    "import": "planning",
    "menu": "planning",
    "basket": "shopping",
    "reply": "chat",
}


def message(d, author, topic, text, reply="", agent=False, author_name=""):
    if reply:
        check(one(d["messages"], reply)["topic"] == topic)
    msg = dict(
        id=uid(),
        at=now(),
        author=author,
        topic=clean(topic, 160),
        text=clean(text, 5000),
        reply=reply,
        agent=agent,
    )
    if agent and author_name:
        msg["name"] = clean(author_name, 100)
    d["messages"].append(msg)
    return msg


def enqueue(d, key, kind, text="", topic="", photo=None):
    check(kind in TASKS)
    if kind == "basket":
        text, topic = "", ""
    job = dict(
        id=uid(),
        week=key,
        kind=kind,
        scope=TASKS[kind],
        text=text,
        topic=topic,
        photo=photo,
        at=now(),
        state="pending",
    )
    d["jobs"].append(job)
    return job


def take(d, client, grants, task_id=None):
    for j in d["jobs"]:
        if (
            (task_id is None or j["id"] == task_id)
            and j["scope"] in grants
            and j["state"] == "pending"
        ):
            j.update(state="working", agent=client, expires=int(time.time()) + 900)
            return j


def finish(d, client, ident, failed):
    j = one(d["jobs"], ident)
    check(
        j["state"] == "working" and j["agent"] == client and j["expires"] > time.time(),
        "stale",
        409,
    )
    j.update(state="failed" if failed else "complete", finished=now())


def expire_jobs(d):
    for j in d["jobs"]:
        if j["state"] == "working" and j["expires"] <= time.time():
            j["state"] = "failed"
