"""Pantry inventory tracking with expiry dates and grocery list diffing."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
import json
from pathlib import Path

from .catalog import FoodCatalog


@dataclass
class PantryItem:
    food_id: str
    grams: float
    expires_on: date

    def days_until_expiry(self, reference_date: date) -> int:
        return (self.expires_on - reference_date).days


class PantryInventory:
    def __init__(self, items: list[PantryItem], reference_date: date | None = None) -> None:
        self.items = list(items)
        self.reference_date = reference_date or date(2026, 12, 10)

    @classmethod
    def from_json(cls, path: str | Path) -> PantryInventory:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        ref = date.fromisoformat(raw["reference_date"])
        items = [
            PantryItem(
                food_id=entry["food_id"],
                grams=float(entry["grams"]),
                expires_on=date.fromisoformat(entry["expires_on"]),
            )
            for entry in raw["items"]
        ]
        return cls(items, reference_date=ref)

    def available_grams(self, food_id: str) -> float:
        return round(
            sum(
                item.grams
                for item in self.items
                if item.food_id == food_id and item.days_until_expiry(self.reference_date) >= 0
            ),
            4,
        )

    def sorted_by_expiry(self) -> list[dict]:
        rows = []
        for item in sorted(self.items, key=lambda x: (x.expires_on, x.food_id)):
            rows.append(
                {
                    "food_id": item.food_id,
                    "grams": item.grams,
                    "expires_on": item.expires_on.isoformat(),
                    "days_remaining": item.days_until_expiry(self.reference_date),
                }
            )
        return rows

    def compute_grocery_list(
        self, required_grams: dict[str, float], catalog: FoodCatalog
    ) -> tuple[list[dict], float]:
        """Return (grocery_rows, total_estimated_cost_usd) for deficits over pantry stock."""
        grocery: list[dict] = []
        total_cost = 0.0

        for food_id, needed in sorted(required_grams.items()):
            on_hand = self.available_grams(food_id)
            to_buy = round(max(0.0, needed - on_hand), 2)
            if to_buy <= 0:
                continue
            food = catalog.get(food_id)
            est_cost = round((to_buy / 100.0) * food.price_per_100g, 2)
            total_cost += est_cost
            grocery.append(
                {
                    "food_id": food_id,
                    "name": food.name,
                    "needed_g": round(needed, 2),
                    "pantry_g": round(on_hand, 2),
                    "buy_g": to_buy,
                    "estimated_cost_usd": est_cost,
                }
            )

        return grocery, round(total_cost, 2)
