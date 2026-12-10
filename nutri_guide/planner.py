"""Meal-plan optimizer (greedy + 1-swap/2-swap hill climbing) and nutrient-target checker."""

from __future__ import annotations

from dataclasses import dataclass
import math

from .catalog import FoodCatalog, NUTRIENT_FIELDS
from .pantry import PantryInventory
from .recipes import Recipe

MEAL_SLOTS: tuple[str, ...] = ("breakfast", "lunch", "dinner", "snack")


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


@dataclass(frozen=True)
class OptimizerWeights:
    kcal_weight: float = 1.0
    protein_weight: float = 1.2
    fiber_weight: float = 1.4
    budget_weight: float = 1.5
    pantry_weight: float = 2.0
    micronutrient_weight: float = 0.8
    variety_weight: float = 1.0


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


def _prepare_pantry_state(pantry: PantryInventory) -> tuple[dict[str, float], dict[str, float]]:
    remaining_pantry: dict[str, float] = {}
    pantry_urgency: dict[str, float] = {}
    for item in pantry.items:
        days_left = item.days_until_expiry(pantry.reference_date)
        if days_left < 0:
            continue
        remaining_pantry[item.food_id] = remaining_pantry.get(item.food_id, 0.0) + item.grams
        urgency = max(1.0, 10.0 - days_left)
        pantry_urgency[item.food_id] = max(pantry_urgency.get(item.food_id, 1.0), urgency)
    return remaining_pantry, pantry_urgency


def _build_greedy_schedule(
    recipes: list[Recipe],
    pantry: PantryInventory,
    days: int,
    targets: DailyTargets,
) -> list[list[Recipe]]:
    if not recipes:
        raise ValueError("recipes must not be empty")

    remaining_pantry, pantry_urgency = _prepare_pantry_state(pantry)
    schedule: list[list[Recipe]] = []
    recent_ids: list[str] = []

    for _ in range(days):
        day_totals = {field: 0.0 for field in NUTRIENT_FIELDS}
        day_totals["cost_usd"] = 0.0
        day_meals: list[Recipe] = []

        for slot in MEAL_SLOTS:
            candidates = [r for r in recipes if r.meal_slot == slot] or list(recipes)
            best = max(
                candidates,
                key=lambda r: _score_recipe_for_day(
                    r, day_totals, remaining_pantry, pantry_urgency, targets, recent_ids
                ),
            )
            day_meals.append(best)
            recent_ids.append(best.id)

            for key, val in best.nutrients_per_serving.items():
                day_totals[key] = round(day_totals[key] + val, 4)

            for food_id, grams in best.ingredient_grams_per_serving().items():
                if remaining_pantry.get(food_id, 0.0) > 0:
                    remaining_pantry[food_id] = max(0.0, remaining_pantry[food_id] - grams)

        schedule.append(day_meals)

    return schedule


def _serialize_schedule(
    schedule: list[list[Recipe]],
    pantry: PantryInventory,
    catalog: FoodCatalog,
    targets: DailyTargets,
) -> dict:
    required_grams: dict[str, float] = {}
    pantry_used_by_food: dict[str, float] = {}
    remaining_pantry, _ = _prepare_pantry_state(pantry)
    plan_days: list[dict] = []

    for day_idx, day_meals in enumerate(schedule, start=1):
        day_totals = {field: 0.0 for field in NUTRIENT_FIELDS}
        day_totals["cost_usd"] = 0.0
        meals_out: list[dict] = []

        for slot, recipe in zip(MEAL_SLOTS, day_meals):
            meals_out.append(
                {
                    "slot": slot,
                    "recipe_id": recipe.id,
                    "name": recipe.name,
                    "nutrients": recipe.nutrients_per_serving,
                }
            )
            for key, val in recipe.nutrients_per_serving.items():
                day_totals[key] = round(day_totals[key] + val, 4)

            for food_id, grams in recipe.ingredient_grams_per_serving().items():
                required_grams[food_id] = round(required_grams.get(food_id, 0.0) + grams, 4)
                avail = remaining_pantry.get(food_id, 0.0)
                if avail > 0:
                    used = min(avail, grams)
                    pantry_used_by_food[food_id] = round(
                        pantry_used_by_food.get(food_id, 0.0) + used, 2
                    )
                    remaining_pantry[food_id] = max(0.0, avail - used)

        plan_days.append(
            {
                "day": day_idx,
                "meals": meals_out,
                "totals": day_totals,
                "target_report": check_nutrient_targets(day_totals, targets),
            }
        )

    grocery_list, grocery_cost = pantry.compute_grocery_list(required_grams, catalog)
    total_plan_cost = round(sum(d["totals"]["cost_usd"] for d in plan_days), 2)
    total_pantry_used = round(sum(pantry_used_by_food.values()), 2)

    return {
        "days": len(schedule),
        "plan": plan_days,
        "required_grams": required_grams,
        "grocery_list": grocery_list,
        "grocery_cost_usd": grocery_cost,
        "total_plan_cost_usd": total_plan_cost,
        "pantry_used_grams": total_pantry_used,
        "pantry_used_by_food": pantry_used_by_food,
    }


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
    schedule = _build_greedy_schedule(recipes, pantry, days, targets)
    return _serialize_schedule(schedule, pantry, catalog, targets)


def _prepare_pantry_lots(pantry: PantryInventory) -> tuple[dict[str, list[tuple[int, float]]], dict[str, float]]:
    lots_by_food: dict[str, list[tuple[int, float]]] = {}
    available_by_food: dict[str, float] = {}
    for item in sorted(pantry.items, key=lambda x: (x.expires_on, x.food_id)):
        days_left = item.days_until_expiry(pantry.reference_date)
        if days_left < 0 or item.grams <= 0:
            continue
        lots_by_food.setdefault(item.food_id, []).append((days_left, item.grams))
        available_by_food[item.food_id] = available_by_food.get(item.food_id, 0.0) + item.grams
    return lots_by_food, available_by_food


def _evaluate_schedule(
    schedule: list[list[Recipe]],
    lots_by_food: dict[str, list[tuple[int, float]]],
    available_by_food: dict[str, float],
    recipe_ingredients: dict[str, dict[str, float]],
    price_per_100g: dict[str, float],
    targets: DailyTargets,
    weights: OptimizerWeights,
    slot_candidate_counts: tuple[int, ...],
) -> float:
    total_score = 0.0
    kcal_mid = (targets.kcal_min + targets.kcal_max) / 2.0
    days = len(schedule)

    # Mutable lot consumption pointers: food_id -> [lot_idx, remaining_in_current_lot]
    lot_cursors: dict[str, list[float]] = {
        food_id: [0, lots[0][1]] for food_id, lots in lots_by_food.items()
    }
    required_grams: dict[str, float] = {}
    slot_recipe_counts: list[dict[str, int]] = [{} for _ in MEAL_SLOTS]

    for day_idx, day_meals in enumerate(schedule):
        kcal = 0.0
        protein_g = 0.0
        fiber_g = 0.0
        sodium_mg = 0.0
        iron_mg = 0.0
        vitamin_c_mg = 0.0
        cost_usd = 0.0

        for slot_idx, recipe in enumerate(day_meals):
            nutr = recipe.nutrients_per_serving
            kcal += nutr["kcal"]
            protein_g += nutr["protein_g"]
            fiber_g += nutr["fiber_g"]
            sodium_mg += nutr["sodium_mg"]
            iron_mg += nutr["iron_mg"]
            vitamin_c_mg += nutr["vitamin_c_mg"]
            cost_usd += nutr["cost_usd"]

            counts = slot_recipe_counts[slot_idx]
            counts[recipe.id] = counts.get(recipe.id, 0) + 1

            for food_id, needed in recipe_ingredients[recipe.id].items():
                required_grams[food_id] = required_grams.get(food_id, 0.0) + needed
                lots = lots_by_food.get(food_id)
                if not lots:
                    continue
                cursor = lot_cursors[food_id]
                to_consume = needed
                while to_consume > 1e-9 and cursor[0] < len(lots):
                    lot_idx = int(cursor[0])
                    lot_days_left = lots[lot_idx][0]
                    lot_rem = cursor[1]
                    used = min(to_consume, lot_rem)
                    urgency = max(1.0, 12.0 - lot_days_left)
                    before_expiry_mult = 1.5 if day_idx <= lot_days_left else 0.7
                    total_score += (
                        (used / 100.0) * urgency * before_expiry_mult * 2.5 * weights.pantry_weight
                    )
                    to_consume -= used
                    lot_rem -= used
                    if lot_rem <= 1e-9:
                        cursor[0] = lot_idx + 1
                        cursor[1] = lots[lot_idx + 1][1] if (lot_idx + 1) < len(lots) else 0.0
                    else:
                        cursor[1] = lot_rem

        kcal_deficit = max(0.0, targets.kcal_min - kcal)
        kcal_excess = max(0.0, kcal - targets.kcal_max)
        kcal_violation = 500.0 if (kcal_deficit > 1e-9 or kcal_excess > 1e-9) else 0.0
        kcal_score = -(
            kcal_violation
            + 12.0 * (kcal_deficit / 100.0)
            + 12.0 * (kcal_excess / 100.0)
            + 0.8 * (abs(kcal - kcal_mid) / 100.0)
        ) * weights.kcal_weight

        protein_deficit = max(0.0, targets.protein_g_min - protein_g)
        protein_violation = 500.0 if protein_deficit > 1e-9 else 0.0
        protein_score = (
            -protein_violation
            - 2.0 * protein_deficit
            + 0.15 * min(protein_g, targets.protein_g_min + 30.0)
        ) * weights.protein_weight

        fiber_deficit = max(0.0, targets.fiber_g_min - fiber_g)
        fiber_violation = 500.0 if fiber_deficit > 1e-9 else 0.0
        fiber_score = (
            -fiber_violation
            - 2.5 * fiber_deficit
            + 0.25 * min(fiber_g, targets.fiber_g_min + 15.0)
        ) * weights.fiber_weight

        sodium_excess = max(0.0, sodium_mg - targets.sodium_mg_max)
        iron_deficit = max(0.0, targets.iron_mg_min - iron_mg)
        vit_c_deficit = max(0.0, targets.vitamin_c_mg_min - vitamin_c_mg)
        micro_violations = (
            int(sodium_excess > 1e-9) + int(iron_deficit > 1e-9) + int(vit_c_deficit > 1e-9)
        )
        micro_score = -(
            500.0 * micro_violations
            + 0.02 * sodium_excess
            + 2.0 * iron_deficit
            + 0.25 * vit_c_deficit
        ) * weights.micronutrient_weight

        budget_excess = max(0.0, cost_usd - targets.budget_usd_max)
        budget_violation = 500.0 if budget_excess > 1e-9 else 0.0
        budget_score = -(
            budget_violation + 10.0 * budget_excess + 1.5 * cost_usd
        ) * weights.budget_weight

        total_score += kcal_score + protein_score + fiber_score + micro_score + budget_score

    # Net grocery cost penalty (rewarding plans whose ingredients fit pantry stock)
    net_grocery_cost = 0.0
    for food_id, needed in required_grams.items():
        to_buy = max(0.0, needed - available_by_food.get(food_id, 0.0))
        if to_buy > 0:
            net_grocery_cost += (to_buy / 100.0) * price_per_100g.get(food_id, 0.0)
    total_score -= 0.8 * weights.budget_weight * (net_grocery_cost / max(1, days))

    # Variety penalty across consecutive days and excessive repetition
    for day_idx in range(1, days):
        for slot_idx in range(len(MEAL_SLOTS)):
            if slot_candidate_counts[slot_idx] > 1:
                if schedule[day_idx][slot_idx].id == schedule[day_idx - 1][slot_idx].id:
                    total_score -= 3.0 * weights.variety_weight

    for slot_idx, counts in enumerate(slot_recipe_counts):
        num_cands = slot_candidate_counts[slot_idx]
        if num_cands <= 1:
            continue
        allowed = max(1, math.ceil(days / num_cands))
        for used_count in counts.values():
            if used_count > allowed:
                total_score -= 1.0 * weights.variety_weight * (used_count - allowed)

    return total_score


def score_meal_plan(
    schedule: list[list[Recipe]],
    pantry: PantryInventory,
    catalog: FoodCatalog,
    targets: DailyTargets | None = None,
    weights: OptimizerWeights | None = None,
    candidates_by_slot: dict[str, list[Recipe]] | None = None,
) -> float:
    """Evaluate a multi-day meal schedule under the multi-objective scoring function."""
    if not schedule:
        raise ValueError("schedule must not be empty")
    targets = targets or DailyTargets()
    weights = weights or OptimizerWeights()

    lots_by_food, available_by_food = _prepare_pantry_lots(pantry)
    recipe_ingredients: dict[str, dict[str, float]] = {}
    price_per_100g: dict[str, float] = {}

    for day_meals in schedule:
        for recipe in day_meals:
            if recipe.id not in recipe_ingredients:
                ings = recipe.ingredient_grams_per_serving()
                recipe_ingredients[recipe.id] = ings
                for food_id in ings:
                    if food_id not in price_per_100g:
                        price_per_100g[food_id] = catalog.get(food_id).price_per_100g

    if candidates_by_slot is not None:
        slot_candidate_counts = tuple(len(candidates_by_slot.get(slot, ())) for slot in MEAL_SLOTS)
    else:
        slot_candidate_counts = tuple(2 for _ in MEAL_SLOTS)

    return round(
        _evaluate_schedule(
            schedule=schedule,
            lots_by_food=lots_by_food,
            available_by_food=available_by_food,
            recipe_ingredients=recipe_ingredients,
            price_per_100g=price_per_100g,
            targets=targets,
            weights=weights,
            slot_candidate_counts=slot_candidate_counts,
        ),
        6,
    )


def optimize_meal_plan(
    recipes: list[Recipe],
    pantry: PantryInventory,
    catalog: FoodCatalog,
    days: int = 5,
    targets: DailyTargets | None = None,
    weights: OptimizerWeights | None = None,
    max_iterations: int = 100,
) -> dict:
    """Multi-objective meal-plan optimizer using greedy initialization + 1-swap/2-swap hill climbing."""
    if days <= 0:
        raise ValueError(f"days must be positive, got {days}")
    if not recipes:
        raise ValueError("recipes must not be empty")

    targets = targets or DailyTargets()
    weights = weights or OptimizerWeights()

    candidates_by_slot: dict[str, list[Recipe]] = {
        slot: ([r for r in recipes if r.meal_slot == slot] or list(recipes))
        for slot in MEAL_SLOTS
    }
    slot_candidate_counts = tuple(len(candidates_by_slot[slot]) for slot in MEAL_SLOTS)

    lots_by_food, available_by_food = _prepare_pantry_lots(pantry)
    recipe_ingredients: dict[str, dict[str, float]] = {}
    price_per_100g: dict[str, float] = {}
    for recipe in recipes:
        ings = recipe.ingredient_grams_per_serving()
        recipe_ingredients[recipe.id] = ings
        for food_id in ings:
            if food_id not in price_per_100g:
                price_per_100g[food_id] = catalog.get(food_id).price_per_100g

    def _eval(sched: list[list[Recipe]]) -> float:
        return _evaluate_schedule(
            schedule=sched,
            lots_by_food=lots_by_food,
            available_by_food=available_by_food,
            recipe_ingredients=recipe_ingredients,
            price_per_100g=price_per_100g,
            targets=targets,
            weights=weights,
            slot_candidate_counts=slot_candidate_counts,
        )

    schedule = _build_greedy_schedule(recipes, pantry, days, targets)
    current_score = _eval(schedule)
    initial_score = current_score
    one_swaps = 0
    two_swaps = 0
    iterations = 0
    num_slots = len(MEAL_SLOTS)

    while iterations < max_iterations:
        iterations += 1
        best_score = current_score
        best_one_swap: tuple[int, int, Recipe] | None = None

        # 1-swap neighborhood: replace a single (day, slot) assignment
        for d in range(days):
            for s in range(num_slots):
                orig = schedule[d][s]
                for cand in candidates_by_slot[MEAL_SLOTS[s]]:
                    if cand.id == orig.id:
                        continue
                    schedule[d][s] = cand
                    sc = _eval(schedule)
                    if sc > best_score + 1e-6:
                        best_score = sc
                        best_one_swap = (d, s, cand)
                schedule[d][s] = orig

        if best_one_swap is not None:
            d, s, cand = best_one_swap
            schedule[d][s] = cand
            current_score = best_score
            one_swaps += 1
            continue

        # 2-swap neighborhood:
        # (a) cross-day swap within the same slot (reorders pantry consumption & variety)
        best_two_swap: tuple | None = None
        for s in range(num_slots):
            for d1 in range(days):
                for d2 in range(d1 + 1, days):
                    r1 = schedule[d1][s]
                    r2 = schedule[d2][s]
                    if r1.id == r2.id:
                        continue
                    schedule[d1][s], schedule[d2][s] = r2, r1
                    sc = _eval(schedule)
                    if sc > best_score + 1e-6:
                        best_score = sc
                        best_two_swap = ("cross", d1, s, d2, r2, r1)
                    schedule[d1][s], schedule[d2][s] = r1, r2

        # (b) same-day pair replacement across two distinct slots
        for d in range(days):
            for s1 in range(num_slots):
                orig1 = schedule[d][s1]
                cands1 = candidates_by_slot[MEAL_SLOTS[s1]][:8]
                for s2 in range(s1 + 1, num_slots):
                    orig2 = schedule[d][s2]
                    cands2 = candidates_by_slot[MEAL_SLOTS[s2]][:8]
                    for c1 in cands1:
                        if c1.id == orig1.id:
                            continue
                        schedule[d][s1] = c1
                        for c2 in cands2:
                            if c2.id == orig2.id:
                                continue
                            schedule[d][s2] = c2
                            sc = _eval(schedule)
                            if sc > best_score + 1e-6:
                                best_score = sc
                                best_two_swap = ("pair", d, s1, c1, s2, c2)
                        schedule[d][s2] = orig2
                schedule[d][s1] = orig1

        if best_two_swap is not None:
            if best_two_swap[0] == "cross":
                _, d1, s, d2, new1, new2 = best_two_swap
                schedule[d1][s] = new1
                schedule[d2][s] = new2
            else:
                _, d, s1, c1, s2, c2 = best_two_swap
                schedule[d][s1] = c1
                schedule[d][s2] = c2
            current_score = best_score
            two_swaps += 1
        else:
            break

    result = _serialize_schedule(schedule, pantry, catalog, targets)
    result["optimizer"] = {
        "strategy": "greedy_plus_local_search",
        "initial_score": round(initial_score, 4),
        "final_score": round(current_score, 4),
        "improvement": round(current_score - initial_score, 4),
        "iterations": iterations,
        "one_swaps_accepted": one_swaps,
        "two_swaps_accepted": two_swaps,
    }
    return result
