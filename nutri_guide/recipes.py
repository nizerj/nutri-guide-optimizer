"""Recipe parser and per-serving nutrient calculator."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re

from .catalog import FoodCatalog, NUTRIENT_FIELDS
from .units import convert_to_grams

_LINE_RE = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s+([a-zA-Z]+)\s+([a-zA-Z0-9_-]+)\s*$")


@dataclass(frozen=True)
class RecipeIngredient:
    food_id: str
    amount: float
    unit: str
    grams: float


@dataclass(frozen=True)
class Recipe:
    id: str
    name: str
    meal_slot: str
    servings: int
    ingredients: tuple[RecipeIngredient, ...]
    nutrients_per_serving: dict[str, float]
    prep_minutes: int = 15
    tags: tuple[str, ...] = ()

    def ingredient_grams_per_serving(self) -> dict[str, float]:
        totals: dict[str, float] = {}
        for ing in self.ingredients:
            totals[ing.food_id] = totals.get(ing.food_id, 0.0) + (ing.grams / self.servings)
        return {k: round(v, 4) for k, v in totals.items()}


def parse_ingredient_line(line: str | dict, catalog: FoodCatalog) -> RecipeIngredient:
    if isinstance(line, dict):
        food_id = str(line["food_id"])
        amount = float(line["amount"])
        unit = str(line["unit"])
    else:
        match = _LINE_RE.match(str(line))
        if not match:
            raise ValueError(f"Could not parse ingredient line: {line!r}")
        amount = float(match.group(1))
        unit = match.group(2)
        food_id = match.group(3)

    food = catalog.get(food_id)
    grams = convert_to_grams(amount, unit, density_g_per_ml=food.density_g_per_ml)
    return RecipeIngredient(food_id=food_id, amount=amount, unit=unit, grams=grams)


def parse_recipe(raw: dict, catalog: FoodCatalog) -> Recipe:
    servings = int(raw.get("servings", 1))
    if servings <= 0:
        raise ValueError(f"Recipe servings must be positive, got {servings}")

    parsed_ingredients = tuple(parse_ingredient_line(entry, catalog) for entry in raw["ingredients"])
    totals = {field: 0.0 for field in NUTRIENT_FIELDS}
    totals["cost_usd"] = 0.0

    for ing in parsed_ingredients:
        food = catalog.get(ing.food_id)
        contrib = food.nutrients_for_grams(ing.grams)
        for key, val in contrib.items():
            totals[key] += val

    per_serving = {key: round(val / servings, 4) for key, val in totals.items()}
    prep_minutes = int(raw.get("prep_minutes", 15))
    tags = tuple(str(tag).strip().lower() for tag in raw.get("tags", []) if str(tag).strip())
    return Recipe(
        id=str(raw["id"]),
        name=str(raw["name"]),
        meal_slot=str(raw.get("meal_slot", "any")),
        servings=servings,
        ingredients=parsed_ingredients,
        nutrients_per_serving=per_serving,
        prep_minutes=prep_minutes,
        tags=tags,
    )


def load_recipes(path: str | Path, catalog: FoodCatalog) -> list[Recipe]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return [parse_recipe(entry, catalog) for entry in raw["recipes"]]
