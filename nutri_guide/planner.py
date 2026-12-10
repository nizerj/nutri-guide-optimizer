"""Greedy meal-plan v0 builder and nutrient-target checker."""

from __future__ import annotations

from dataclasses import dataclass

from .catalog import FoodCatalog, NUTRIENT_FIELDS
from .pantry import PantryInventory
from .recipes import Recipe


@dataclass(frozen=True)
class DailyTargets:
    kcal_min: float = 1800.0
    kcal_max: float = 2300.0
    protein_g_min: float = 90.0
    fiber_g_min: float = 25.0
    sodium_mg_max: float = 2300.0
    iron_mg_min: float = 8.0
    vitamin_c_mg_min: float = 65.0
    budget_usd_max: float = 14.0


def check_nutrient_targets(daily_nutrients: dict[str, float], targets: DailyTargets) -> dict:
    checks = {
        "kcal": {
            "actual": round(daily_nutrients.get("kcal", 0.0), 2),
            "min": targets.kcal_min,
            "max": targets.kcal_max,
            "ok": targets.kcal_min <= daily_nutrients.get("kcal", 0.0) <= targets.kcal_max,
        },
        "protein_g": {
            "actual": round(daily_nutrients.get("protein_g", 0.0), 2),
            "min": targets.protein_g_min,
            "max": None,
            "ok": daily_nutrients.get("protein_g", 0.0) >= targets.protein_g_min,
        },
        "fiber_g": {
            "actual": round(daily_nutrients.get("fiber_g", 0.0), 2),
            "min": targets.fiber_g_min,
            "max": None,
            "ok": daily_nutrients.get("fiber_g", 0.0) >= targets.fiber_g_min,
        },
        "sodium_mg": {
            "actual": round(daily_nutrients.get("sodium_mg", 0.0), 2),
            "min": None,
            "max": targets.sodium_mg_max,
            "ok": daily_nutrients.get("sodium_mg", 0.0) <= targets.sodium_mg_max,
        },
        "iron_mg": {
            "actual": round(daily_nutrients.get("iron_mg", 0.0), 2),
            "min": targets.iron_mg_min,
            "max": None,
            "ok": daily_nutrients.get("iron_mg", 0.0) >= targets.iron_mg_min,
        },
        "vitamin_c_mg": {
            "actual": round(daily_nutrients.get("vitamin_c_mg", 0.0), 2),
            "min": targets.vitamin_c_mg_min,
            "max": None,
            "ok": daily_nutrients.get("vitamin_c_mg", 0.0) >= targets.vitamin_c_mg_min,
        },
        "cost_usd": {
            "actual": round(daily_nutrients.get("cost_usd", 0.0), 2),
            "min": None,
            "max": targets.budget_usd_max,
            "ok": daily_nutrients.get("cost_usd", 0.0) <= targets.budget_usd_max,
        },
    }
    return {
        "all_targets_met": all(entry["ok"] for entry in checks.values()),
        "checks": checks,
    }


def _score_recipe_for_day(
    recipe: Recipe,
    current_totals: dict[str, float],
    remaining_pantry: dict[str, float],
    pantry_urgency: dict[str, float],
    targets: DailyTargets,
    recent_ids: list[str],
) -> float:
    nutr = recipe.nutrients_per_serving
    kcal_mid = (targets.kcal_min + targets.kcal_max) / 2.0
    projected_kcal = current_totals["kcal"] + nutr["kcal"]

    # Reward pantry usage weighted by expiry urgency
    pantry_bonus = 0.0
    for food_id, g in recipe.ingredient_grams_per_serving().items():
        avail = remaining_pantry.get(food_id, 0.0)
        if avail > 0:
            used = min(avail, g)
            pantry_bonus += (used / 100.0) * pantry_urgency.get(food_id, 1.0)

    protein_gap = max(0.0, targets.protein_g_min - current_totals["protein_g"])
    protein_gain = min(protein_gap, nutr["protein_g"])
    fiber_gap = max(0.0, targets.fiber_g_min - current_totals["fiber_g"])
    fiber_gain = min(fiber_gap, nutr["fiber_g"])

    overshoot_penalty = max(0.0, projected_kcal - targets.kcal_max) * 0.05
    repeat_penalty = 8.0 if recipe.id in recent_ids[-2:] else 0.0
    cost_penalty = nutr["cost_usd"] * 0.6

    return (
        pantry_bonus * 4.0
        + protein_gain * 0.45
        + fiber_gain * 0.6
        + (0.02 * nutr["kcal"] if projected_kcal <= kcal_mid else 0.0)
        - overshoot_penalty
        - repeat_penalty
        - cost_penalty
    )


def build_greedy_meal_plan(
    recipes: list[Recipe],
    pantry: PantryInventory,
    catalog: FoodCatalog,
    days: int = 5,
    targets: DailyTargets | None = None,
) -> dict:
    """Greedy v0 multi-day meal plan selecting breakfast, lunch, dinner, and snack."""
    if days <= 0:
        raise ValueError(f"days must be positive, got {days}")
    targets = targets or DailyTargets()

    remaining_pantry: dict[str, float] = {}
    pantry_urgency: dict[str, float] = {}
    for item in pantry.items:
        days_left = item.days_until_expiry(pantry.reference_date)
        if days_left < 0:
            continue
        remaining_pantry[item.food_id] = remaining_pantry.get(item.food_id, 0.0) + item.grams
        urgency = max(1.0, 10.0 - days_left)
        pantry_urgency[item.food_id] = max(pantry_urgency.get(item.food_id, 1.0), urgency)

    slots = ("breakfast", "lunch", "dinner", "snack")
    required_grams: dict[str, float] = {}
    plan_days: list[dict] = []
    recent_ids: list[str] = []

    for day_idx in range(1, days + 1):
        day_totals = {field: 0.0 for field in NUTRIENT_FIELDS}
        day_totals["cost_usd"] = 0.0
        meals = []

        for slot in slots:
            candidates = [r for r in recipes if r.meal_slot == slot] or list(recipes)
            best = max(
                candidates,
                key=lambda r: _score_recipe_for_day(
                    r, day_totals, remaining_pantry, pantry_urgency, targets, recent_ids
                ),
            )
            meals.append(
                {
                    "slot": slot,
                    "recipe_id": best.id,
                    "name": best.name,
                    "nutrients": best.nutrients_per_serving,
                }
            )
            recent_ids.append(best.id)

            for key, val in best.nutrients_per_serving.items():
                day_totals[key] = round(day_totals[key] + val, 4)

            for food_id, grams in best.ingredient_grams_per_serving().items():
                required_grams[food_id] = round(required_grams.get(food_id, 0.0) + grams, 4)
                if remaining_pantry.get(food_id, 0.0) > 0:
                    remaining_pantry[food_id] = max(0.0, remaining_pantry[food_id] - grams)

        plan_days.append(
            {
                "day": day_idx,
                "meals": meals,
                "totals": day_totals,
                "target_report": check_nutrient_targets(day_totals, targets),
            }
        )

    grocery_list, grocery_cost = pantry.compute_grocery_list(required_grams, catalog)
    total_plan_cost = round(sum(d["totals"]["cost_usd"] for d in plan_days), 2)

    return {
        "days": days,
        "plan": plan_days,
        "required_grams": required_grams,
        "grocery_list": grocery_list,
        "grocery_cost_usd": grocery_cost,
        "total_plan_cost_usd": total_plan_cost,
    }
