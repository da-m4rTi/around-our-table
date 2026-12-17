"""Shared validation for browser forms and agent input."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
Tags = Annotated[list[Name], Field(max_length=60)]
Count = Annotated[float, Field(gt=0, le=500, allow_inf_nan=False)]
Day = Annotated[str, StringConstraints(pattern=r"^\d{4}-\d{2}-\d{2}$")]
Note = Annotated[str, StringConstraints(max_length=2000)]
Amount = Annotated[float, Field(gt=0, le=1000000, allow_inf_nan=False)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Preferences(Input):
    name: Name
    avatar: str = Field(default="🌿", max_length=8)
    language: Literal["de", "en"] = "en"
    diet: Literal["any", "vegetarian", "vegan"] = "any"
    allergies: Tags = []
    avoid: Tags = []
    likes: Tags = []
    dislikes: Tags = []
    portion: Count = 1
    away: list[Annotated[int, Field(ge=0, le=6)]] = Field(default=[], max_length=7)
    missing: Tags = []


class Ingredient(Input):
    name: Name
    qty: Amount
    unit: Name


class Recipe(Input):
    name: Name
    serves: Count
    minutes: int = Field(ge=1, le=10080)
    ingredients: list[Ingredient] = Field(min_length=1, max_length=120)
    steps: list[
        Annotated[
            str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
        ]
    ] = Field(min_length=1, max_length=100)
    tags: Tags = []
    allergens: Tags = []
    diet: Literal["any", "vegetarian", "vegan"] = "any"
    source: Note = ""
    variants: Note = ""
    image: str = Field(
        default="",
        pattern=r"^(|pasta|pizza|soup|salad|pancakes|/api/photo/[1-9][0-9]{0,15})$",
    )
    reviewed: bool = False


class Meal(Input):
    day: Day
    slot: Name
    kind: Literal["cook", "leftovers", "out", "away", "open", "spontaneous"] = "cook"
    recipe: str = ""
    people: Tags = []
    portions: Count = 1
    cook: str = ""
    source: str = ""
    event: str = ""
    note: Note = ""
    variant: Name | None = None


class Guest(Input):
    name: Name
    diet: Literal["any", "vegetarian", "vegan"] = "any"
    allergies: Tags = []
    avoid: Tags = []


class Preparation(Input):
    name: Name
    when: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$")
    owner: str = ""
    done: bool = False


class Event(Input):
    name: Name
    day: Day
    annual: bool = False
    guests: list[Guest] = Field(default=[], max_length=200)
    tasks: list[Preparation] = Field(default=[], max_length=200)
    notes: Note = ""


class Availability(Input):
    day: Day
    person: Name
    present: bool
    slot: str = Field(default="", max_length=100)


class Product(Input):
    ref: Name
    name: Name
    unit: Name
    qty: int = Field(strict=True, ge=1, le=999)
    price: int = Field(strict=True, ge=0, le=100000000)
    available: bool = True
    line: str = Field(default="", max_length=240)
    alternatives: Tags = []


class Basket(Input):
    provider: Name
    ref: Name
    currency: str = Field(pattern="^[A-Z]{3}$")
    items: list[Product] = Field(max_length=500)
    total: int | None = Field(default=None, ge=0, le=100000000)
    window: str = Field(default="", max_length=160)
