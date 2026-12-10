"""Synthetic USDA-style food and nutrient catalog (per 100 g)."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path

NUTRIENT_FIELDS: tuple[str, ...] = (
    "kcal",
    "protein_g",
    "carbs_g",
    "fat_g",
    "fiber_g",
    "sodium_mg",
    "iron_mg",
    "vitamin_c_mg",
)


@dataclass(frozen=True)
class FoodItem:
    id: str
    name: str
    category: str
    kcal: float
    protein_g: float
    carbs_g: float
    fat_g: float
    fiber_g: float
    sodium_mg: float
    iron_mg: float
    vitamin_c_mg: float
    price_per_100g: float
    density_g_per_ml: float = 1.0

    def nutrients_for_grams(self, grams: float) -> dict[str, float]:
        factor = grams / 100.0
        result = {field: round(getattr(self, field) * factor, 4) for field in NUTRIENT_FIELDS}
        result["cost_usd"] = round(self.price_per_100g * factor, 4)
        return result


class FoodCatalog:
    def __init__(self, items: list[FoodItem]) -> None:
        self._items: dict[str, FoodItem] = {item.id: item for item in items}

    @classmethod
    def from_json(cls, path: str | Path) -> FoodCatalog:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        items = [FoodItem(**entry) for entry in raw["foods"]]
        return cls(items)

    def get(self, food_id: str) -> FoodItem:
        if food_id not in self._items:
            raise KeyError(f"Unknown food_id: {food_id!r}")
        return self._items[food_id]

    def all_items(self) -> list[FoodItem]:
        return list(self._items.values())
