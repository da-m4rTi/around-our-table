import pytest

from kitchen import actions, jobs
from kitchen import planning as p
from kitchen import shopping as cart
from kitchen.models import initial
from kitchen.schema import Preferences, Recipe
from kitchen.starter import seed, translations

W = "2026-12-14"
T = "2026-12-15"


@pytest.fixture
def home():
    d = initial()
    d["people"] = [
        dict(Preferences(name=n).model_dump(), id=n, role="member")
        for n in ("A", "B", "C")
    ]
    seed(d, "en")
    for r in d["recipes"]:
        r["reviewed"] = True
    return d


def cook(d, day=W, **kwargs):
    row = dict(
        day=day,
        slot="Dinner",
        recipe=d["recipes"][0]["id"],
        people=["A", "B"],
        portions=4,
    )
    row.update(kwargs)
    return p.save_meal(d, W, row)


@pytest.mark.parametrize(("source", "target"), [("en", "de"), ("de", "en")])
def test_starter_texts_in_both_languages(source, target):
    original, expected = {"recipes": []}, {"recipes": []}
    seed(original, source)
    seed(expected, target)
    for recipe, other in zip(original["recipes"], expected["recipes"], strict=True):
        fields = translations(recipe)[target]
        assert set(fields) == {"name", "ingredients", "steps", "tags", "allergens"}
        assert all(other[key] == value for key, value in fields.items())
        assert recipe["name"] != other["name"]


def test_starter_review_uses_original_storage_language(home):
    recipe = home["recipes"][0]
    recipe["reviewed"] = False
    recipe["favorites"] = ["A"]
    recipe["stars"] = {"A": 5}
    form = {k: recipe[k] for k in Recipe.model_fields}
    form.update(translations(recipe)["de"], reviewed=True)
    form["ingredients"][1]["qty"] = 700
    actions.act(
        home,
        W,
        home["people"][0],
        "member",
        {"action": "recipe", "id": recipe["id"], "recipe": form},
    )
    assert recipe["reviewed"] and recipe["favorites"] == ["A"]
    assert recipe["stars"] == {"A": 5}
    assert recipe["name"] == "Roasted tomato rigatoni"
    assert recipe["ingredients"][1]["name"] == "Cherry tomatoes"
    assert translations(recipe)["de"]["ingredients"][1] == {
        "name": "Kirschtomaten",
        "qty": 700,
        "unit": "g",
    }


def test_starter_edits_stay_in_their_own_words(home):
    recipe = home["recipes"][0]
    assert translations(dict(recipe, source="My cookbook")) == {}
    assert translations(dict(recipe, name="Grandma's rigatoni")) == {}
    assert translations(dict(recipe, steps=["My custom method"])) == {}
    recipe["ingredients"][1]["name"] = "Courgettes"
    assert not translations(recipe)
    assert not translations(dict(recipe, ingredients=recipe["ingredients"][:-1]))


def test_shopping_and_leftovers(home):
    m = cook(home)
    cook(home, T, kind="leftovers", source=m["id"], portions=2)
    assert not p.shopping(home, W)
    p.publish(home, W)
    assert len(p.week(home, W)["meals"]) == 2
    assert p.shopping(home, W)[0]["qty"] == 400
    p.set_remaining(home, W, m["id"], 1)
    assert "remains" in p.issues(home, W).values()


def test_cannot_double_reserve(home):
    src = cook(home)
    for day in [T, "2026-12-16"]:
        cook(home, day, kind="leftovers", source=src["id"], portions=2)
    with pytest.raises(p.Problem, match="blocked"):
        p.publish(home, W)


def test_units_and_larger_requirements(home):
    w = p.week(home, W)
    w["manual"] = [
        dict(name="Rigatoni", qty=0.1, unit="kg"),
        dict(name="Rigatoni", qty=1, unit="box"),
    ]
    first = p.shopping(home, W)[0]
    actions.act(
        home, W, home["people"][0], "member", dict(action="tick", id=first["id"])
    )
    assert p.shopping(home, W)[0]["done"]
    cook(home)
    p.publish(home, W)
    items = p.shopping(home, W)
    assert (items[0]["qty"], items[0]["done"], items[0]["covered"]) == (500, False, 100)
    assert len(items) == 6
    assert any(i["unit"] == "box" for i in items)


@pytest.mark.parametrize(
    "rule,value",
    [
        ("diet", "vegan"),
        ("allergies", ["milk"]),
        ("allergies", ["Milch"]),
        ("avoid", ["tomato"]),
        ("avoid", ["Kirschtomaten"]),
    ],
)
def test_parent_and_agent_cannot_bypass(home, rule, value):
    home["people"][0][rule] = value
    m = cook(home)
    assert p.issues(home, W)[m["id"]] == "conflict"
    with pytest.raises(p.Problem, match="blocked"):
        p.publish(home, W)


def test_review_and_manual_lock(home):
    r = home["recipes"][0]
    draft = p.add_recipe(
        home,
        {
            k: r[k]
            for k in ["name", "minutes", "ingredients", "serves", "steps", "reviewed"]
        },
        True,
    )
    assert not draft["reviewed"] and draft["draft"]
    with pytest.raises(p.Problem, match="review"):
        cook(home, recipe=draft["id"])
    m = cook(home)
    with pytest.raises(p.Problem, match="locked"):
        p.save_meal(home, W, dict(day=W, slot="Dinner", kind="away"), m["id"], True)


def test_attendance(home):
    home["people"][0]["away"] = [0]
    m = cook(home)
    assert p.issues(home, W)[m["id"]] == "absent"
    a = dict(person="A", day=W, present=True)
    p.availability(home, W, a)
    with pytest.raises(p.Problem, match="locked"):
        p.availability(home, W, dict(a, present=False), True)
    p.publish(home, W)


def test_no_meal_for_empty_household(home):
    with pytest.raises(p.Problem, match="empty"):
        cook(home, people=[])
    cook(home, kind="away")
    p.publish(home, W)
    assert p.shopping(home, W) == []


def test_swap_and_discard(home):
    a = cook(home)
    b = cook(home, T)
    p.publish(home, W)
    p.move(home, W, a["id"], T, b["id"])
    w = p.week(home, W)
    assert [m["day"] for m in w["draft"]] == [T, W]
    assert [m["day"] for m in w["meals"]] == [W, T]


def test_tally_abstention_and_close(home):
    r = home["recipes"][0]["id"]
    w = p.week(home, W)
    p.list_vote(home, w, r)
    for person, value in zip(home["people"], [2, -1]):
        actions.act(home, W, person, "managed", dict(action="vote", id=r, value=value))
    assert p.ranking(home, W)[0]["score"] == 1
    actions.act(
        home, W, home["people"][1], "managed", dict(action="vote", id=r, value=None)
    )
    assert p.ranking(home, W)[0]["score"] == 2
    w["closed"] = True
    with pytest.raises(p.Problem, match="closed"):
        actions.act(
            home, W, home["people"][0], "managed", dict(action="vote", id=r, value=0)
        )


def test_event_guest_conflict(home):
    home["events"].append(
        dict(
            id="party",
            day="2025-12-14",
            annual=True,
            guests=[dict(diet="any", allergies=["Gluten"], avoid=[])],
        )
    )
    m = cook(home, event="party", slot="First")
    assert p.issues(home, W)[m["id"]] == "conflict"


def test_job_lease(home):
    j = jobs.enqueue(home, W, "plan")
    assert not jobs.take(home, "x", ["shopping"])
    assert jobs.take(home, "agent", ["planning"]) == j
    assert not jobs.take(home, "agent", ["planning"])
    with pytest.raises(p.Problem):
        jobs.finish(home, "other", j["id"], False)
    jobs.finish(home, "agent", j["id"], False)
    assert j["state"] == "complete"


def basket(home):
    cook(home)
    p.publish(home, W)
    prod = dict(ref="p", name="Pasta", unit="250g", price=250, qty=1)
    live = dict(ref="abc", provider="Demo", currency="EUR", items=[prod])
    fp = cart.snapshot(home, "shop", live)
    item = dict(prod, qty=2, line=p.shopping(home, W)[0]["id"])
    offer = cart.propose(home, W, "shop", fp, [item])
    cart.approve(home, W, "shop", offer, ["p"])
    return live, offer


def test_external_action_once(home):
    live, offer = basket(home)
    with pytest.raises(p.Problem, match="busy"):
        cart.approve(home, W, "shop", offer, ["p"])
    assert cart.claim(home, "shop", live)["items"][0]["delta"] == 1
    assert not cart.claim(home, "shop", live)
    cart.snapshot(home, "shop", live)
    assert home["carts"]["shop"]["action"]["status"] == "uncertain"
    assert not cart.claim(home, "shop", live)
    live["items"][0]["qty"] = 2
    cart.snapshot(home, "shop", live)
    assert home["carts"]["shop"]["action"]["status"] == "verified"


def test_changed_price_aborts(home):
    live, _ = basket(home)
    live["items"][0]["price"] += 1
    assert not cart.claim(home, "shop", live)
    assert home["carts"]["shop"]["action"]["status"] == "changed"


def test_changed_list_aborts(home):
    live, _ = basket(home)
    p.week(home, W)["manual"].append(dict(name="Oats", qty=1, unit="kg"))
    with pytest.raises(p.Problem, match="stale_cart"):
        cart.claim(home, "shop", live)


def test_separate_occasion_ballots(home):
    home["events"].append(dict(id="party", day=W, annual=True, guests=[]))
    recipe = home["recipes"][0]["id"]
    commands = dict(id=recipe, occasion="party")
    for action in ["suggest", "vote"]:
        actions.act(
            home,
            W,
            home["people"][0],
            "member",
            dict(action=action, value=2, **commands),
        )
    assert p.ranking(home, W) == []
    assert p.ranking(home, W, "party")[0]["score"] == 2
    assert not p.ranking(home, "2027-12-13", "party")
