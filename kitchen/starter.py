"""Built-in recipe texts. Existing households only store one language."""


def _catalog(lang):
    recipes = {}

    def t(en, de):
        return de if lang == "de" else en

    def add(image, title, minutes, ingredients, steps, allergens, diet):
        recipes[image] = {
            "name": title,
            "image": image,
            "serves": 4,
            "minutes": minutes,
            "ingredients": [
                {"name": n, "qty": q, "unit": u} for n, q, u in ingredients
            ],
            "steps": steps,
            "allergens": allergens,
            "diet": diet,
            "source": "Around Our Table",
            "tags": [t("Family", "Familie")],
        }

    milk = t("Milk", "Milch")
    g = t("Gluten", "Gluten")
    pc = t("pcs", "Stück")
    tomato = t("Cherry tomatoes", "Kirschtomaten")
    basil = t("Basil", "Basilikum")
    oil = t("Olive oil", "Olivenöl")
    add(
        "pasta",
        t("Roasted tomato rigatoni", "Rigatoni mit Ofentomaten"),
        30,
        [
            ("Rigatoni", 400, "g"),
            (tomato, 600, "g"),
            (oil, 40, "ml"),
            (basil, 20, "g"),
            (t("Vegetarian hard cheese", "Vegetarischer Hartkäse"), 60, "g"),
        ],
        [
            t(
                "Halve the tomatoes and roast with oil at 210 °C for 20 minutes.",
                "Tomaten halbieren und mit Öl bei 210 °C 20 Minuten rösten.",
            ),
            t(
                "Boil the pasta according to the package. Reserve a little cooking water.",
                "Nudeln nach Packungsanweisung kochen. Etwas Kochwasser zurückbehalten.",
            ),
            t(
                "Toss together with cooking water and serve with basil and grated cheese.",
                "Mit etwas Kochwasser vermischen und mit Basilikum und geriebenem Käse servieren.",
            ),
        ],
        [g, milk],
        "vegetarian",
    )
    add(
        "soup",
        t("Carrot & ginger soup", "Karotten-Ingwer-Suppe"),
        35,
        [
            (t("Carrots", "Karotten"), 800, "g"),
            (t("Ginger", "Ingwer"), 20, "g"),
            (t("Coconut milk", "Kokosmilch"), 400, "ml"),
            (t("Water", "Wasser"), 600, "ml"),
            (t("Pumpkin seeds", "Kürbiskerne"), 30, "g"),
        ],
        [
            t(
                "Chop carrots and ginger. Simmer in water for 25 minutes.",
                "Karotten und Ingwer schneiden. 25 Minuten in Wasser köcheln.",
            ),
            t(
                "Blend in coconut milk and serve with toasted seeds.",
                "Mit Kokosmilch pürieren und mit gerösteten Kernen servieren.",
            ),
        ],
        [],
        "vegan",
    )
    add(
        "pizza",
        t("Garden margherita", "Pizza Margherita"),
        25,
        [
            (t("Pizza dough", "Pizzateig"), 800, "g"),
            (t("Passata", "Passierte Tomaten"), 250, "ml"),
            ("Mozzarella", 250, "g"),
            (basil, 20, "g"),
        ],
        [
            t(
                "Stretch the dough into four pizzas and top with passata and mozzarella.",
                "Teig zu vier Pizzen formen und mit Tomaten und Mozzarella belegen.",
            ),
            t(
                "Bake at 240 °C until golden, about 12 minutes. Add basil.",
                "Bei 240 °C ungefähr 12 Minuten goldbraun backen. Mit Basilikum servieren.",
            ),
        ],
        [g, milk],
        "vegetarian",
    )
    add(
        "salad",
        t("Lemon chickpea salad", "Kichererbsen-Zitronen-Salat"),
        15,
        [
            (t("Cooked chickpeas", "Gekochte Kichererbsen"), 500, "g"),
            (tomato, 300, "g"),
            (t("Cucumber", "Gurke"), 1, pc),
            ("Feta", 150, "g"),
            (t("Lemon", "Zitrone"), 1, pc),
            (oil, 30, "ml"),
        ],
        [
            t(
                "Dice cucumber, tomatoes and feta. Add drained chickpeas.",
                "Gurke, Tomaten und Feta würfeln. Abgetropfte Kichererbsen zugeben.",
            ),
            t("Dress with lemon juice and oil.", "Mit Zitronensaft und Öl anmachen."),
        ],
        [milk],
        "vegetarian",
    )
    add(
        "pancakes",
        t("Berry pancakes", "Beeren-Pfannkuchen"),
        20,
        [
            (t("Wheat flour", "Weizenmehl"), 250, "g"),
            (milk, 300, "ml"),
            (t("Eggs", "Eier"), 2, pc),
            (t("Berries", "Beeren"), 200, "g"),
            (t("Butter", "Butter"), 30, "g"),
        ],
        [
            t(
                "Whisk flour, milk and eggs into a batter.",
                "Mehl, Milch und Eier zum Teig verrühren.",
            ),
            t(
                "Cook small pancakes in butter until set on both sides. Serve with berries.",
                "Kleine Pfannkuchen in Butter beidseitig durchbacken. Mit Beeren servieren.",
            ),
        ],
        [g, milk, t("Egg", "Ei")],
        "vegetarian",
    )
    return recipes


CATALOG = {lang: _catalog(lang) for lang in ("en", "de")}
TEXT_FIELDS = ("name", "steps", "tags", "allergens")


def seed(d, lang):
    from .planning import add_recipe

    for recipe in CATALOG[lang].values():
        add_recipe(d, recipe)


def language(recipe):
    """Recognize original text, including pre-localization installations."""
    for lang, catalog in CATALOG.items():
        template = catalog.get(recipe.get("image"))
        if not template or recipe.get("source") != template["source"]:
            continue
        if not all(recipe[k] == template[k] for k in TEXT_FIELDS):
            continue
        items = recipe["ingredients"]
        original = template["ingredients"]
        if len(items) == len(original) and all(
            (a["name"], a["unit"]) == (b["name"], b["unit"])
            for a, b in zip(items, original)
        ):
            return lang


def translations(recipe):
    """Overlay only the other language, preserving the household's quantities."""
    original = language(recipe)
    if not original:
        return {}
    target = "de" if original == "en" else "en"
    template = CATALOG[target][recipe["image"]]
    fields = {k: template[k][:] for k in TEXT_FIELDS}
    fields["ingredients"] = [
        dict(label, qty=item["qty"])
        for label, item in zip(
            template["ingredients"], recipe["ingredients"], strict=True
        )
    ]
    return {target: fields}
