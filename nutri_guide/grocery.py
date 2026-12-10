"""Consolidated aisle-grouped shopping list and culinary ingredient substitutions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .catalog import FoodCatalog, FoodItem
from .pantry import PantryInventory

AISLE_ORDER: tuple[str, ...] = (
    "Produce",
    "Bakery",
    "Dairy & Eggs",
    "Meat & Seafood",
    "Plant Proteins & Refrigerated",
    "Grains & Legumes",
    "Nuts, Seeds & Snacks",
    "Oils & Pantry Staples",
    "Other",
)

CATEGORY_TO_AISLE: dict[str, str] = {
    "vegetable": "Produce",
    "fruit": "Produce",
    "bakery": "Bakery",
    "dairy": "Dairy & Eggs",
    "protein": "Meat & Seafood",
    "legume": "Grains & Legumes",
    "grain": "Grains & Legumes",
    "nut": "Nuts, Seeds & Snacks",
    "seed": "Nuts, Seeds & Snacks",
    "fat": "Oils & Pantry Staples",
}

FOOD_AISLE_OVERRIDES: dict[str, str] = {
    "eggs": "Dairy & Eggs",
    "oat_milk": "Dairy & Eggs",
    "chicken_breast": "Meat & Seafood",
    "salmon_fillet": "Meat & Seafood",
    "turkey_breast": "Meat & Seafood",
    "canned_tuna": "Meat & Seafood",
    "firm_tofu": "Plant Proteins & Refrigerated",
    "tofu": "Plant Proteins & Refrigerated",
    "whole_wheat_bread": "Bakery",
    "peanut_butter": "Oils & Pantry Staples",
}

FOOD_ALIASES: dict[str, str] = {
    "tofu": "firm_tofu",
    "oats": "rolled_oats",
    "lentils": "red_lentils",
    "rice": "brown_rice",
}

FOOD_ALLERGENS: dict[str, frozenset[str]] = {
    "greek_yogurt": frozenset({"dairy"}),
    "milk": frozenset({"dairy"}),
    "cottage_cheese": frozenset({"dairy"}),
    "eggs": frozenset({"egg"}),
    "salmon_fillet": frozenset({"fish"}),
    "canned_tuna": frozenset({"fish"}),
    "firm_tofu": frozenset({"soy"}),
    "almonds": frozenset({"tree_nut"}),
    "walnuts": frozenset({"tree_nut"}),
    "peanut_butter": frozenset({"peanut"}),
    "whole_wheat_bread": frozenset({"gluten"}),
    "whole_wheat_pasta": frozenset({"gluten"}),
}

ANIMAL_MEAT_FOODS: frozenset[str] = frozenset(
    {"chicken_breast", "salmon_fillet", "turkey_breast", "canned_tuna"}
)
ANIMAL_PRODUCT_FOODS: frozenset[str] = frozenset(
    {
        "chicken_breast",
        "salmon_fillet",
        "turkey_breast",
        "canned_tuna",
        "eggs",
        "greek_yogurt",
        "milk",
        "cottage_cheese",
        "honey",
    }
)

# Synthetic USDA-style reference summaries (per 100 g) for common curated substitutes
# that may not be present in every catalog fixture.
REFERENCE_FOOD_INFO: dict[str, dict[str, float | str]] = {
    "chickpeas": {
        "name": "Cooked Chickpeas",
        "kcal": 164.0,
        "protein_g": 8.9,
        "fiber_g": 7.6,
        "price_per_100g": 0.42,
    },
    "kale": {
        "name": "Fresh Kale",
        "kcal": 35.0,
        "protein_g": 2.9,
        "fiber_g": 4.1,
        "price_per_100g": 0.95,
    },
    "pumpkin_seeds": {
        "name": "Roasted Pumpkin Seeds",
        "kcal": 559.0,
        "protein_g": 30.2,
        "fiber_g": 6.0,
        "price_per_100g": 1.40,
    },
    "sunflower_seeds": {
        "name": "Sunflower Seeds",
        "kcal": 584.0,
        "protein_g": 20.8,
        "fiber_g": 8.6,
        "price_per_100g": 0.95,
    },
    "oat_milk": {
        "name": "Unsweetened Oat Milk",
        "kcal": 48.0,
        "protein_g": 1.0,
        "fiber_g": 0.8,
        "price_per_100g": 0.35,
    },
    "avocado_oil": {
        "name": "Avocado Oil",
        "kcal": 884.0,
        "protein_g": 0.0,
        "fiber_g": 0.0,
        "price_per_100g": 1.95,
    },
    "cottage_cheese": {
        "name": "Low-Fat Cottage Cheese",
        "kcal": 82.0,
        "protein_g": 11.1,
        "fiber_g": 0.0,
        "price_per_100g": 0.85,
    },
    "walnuts": {
        "name": "Raw Walnuts",
        "kcal": 654.0,
        "protein_g": 15.2,
        "fiber_g": 6.7,
        "price_per_100g": 1.85,
    },
}


@dataclass(frozen=True)
class SubstitutionRule:
    substitute_id: str
    ratio: float
    culinary_role: str
    notes: str


SUBSTITUTION_GRAPH: dict[str, tuple[SubstitutionRule, ...]] = {
    "quinoa": (
        SubstitutionRule(
            "brown_rice",
            1.0,
            "whole_grain_base",
            "1:1 dry grain swap; milder flavor and lower cost with slightly less protein.",
        ),
        SubstitutionRule(
            "rolled_oats",
            1.0,
            "whole_grain_base",
            "Works in warm breakfast grain bowls with faster cooking time.",
        ),
    ),
    "brown_rice": (
        SubstitutionRule(
            "quinoa",
            1.0,
            "whole_grain_base",
            "1:1 dry grain swap providing higher protein, iron, and fiber.",
        ),
        SubstitutionRule(
            "sweet_potato",
            2.2,
            "complex_carb_side",
            "Use 2.2x roasted sweet potato cubes as a hearty complex-carb side.",
        ),
    ),
    "firm_tofu": (
        SubstitutionRule(
            "chickpeas",
            1.1,
            "plant_protein",
            "Soy-free legume swap; roast or pan-sear with spices for grain bowls and skillets.",
        ),
        SubstitutionRule(
            "black_beans",
            1.1,
            "plant_protein",
            "Soy-free high-fiber legume swap suitable for skillets and tacos.",
        ),
        SubstitutionRule(
            "red_lentils",
            0.45,
            "plant_protein",
            "Use 0.45x dry red lentils simmered until tender for stews and curries.",
        ),
    ),
    "chickpeas": (
        SubstitutionRule(
            "firm_tofu",
            0.9,
            "plant_protein",
            "Higher-protein, lower-carb plant swap; press and sear cubes.",
        ),
        SubstitutionRule(
            "black_beans",
            1.0,
            "legume",
            "1:1 cooked legume swap with comparable protein and fiber.",
        ),
        SubstitutionRule(
            "red_lentils",
            0.45,
            "legume",
            "Use 0.45x dry red lentils simmered into hearty stews or bowls.",
        ),
    ),
    "black_beans": (
        SubstitutionRule(
            "chickpeas",
            1.0,
            "legume",
            "1:1 cooked legume swap with firmer bite.",
        ),
        SubstitutionRule(
            "red_lentils",
            0.45,
            "legume",
            "Use 0.45x dry lentils simmered for stews and skillets.",
        ),
        SubstitutionRule(
            "firm_tofu",
            0.9,
            "plant_protein",
            "Higher-protein soy swap for skillets and grain bowls.",
        ),
    ),
    "red_lentils": (
        SubstitutionRule(
            "black_beans",
            2.2,
            "legume",
            "Use 2.2x cooked black beans in place of dry lentils.",
        ),
        SubstitutionRule(
            "chickpeas",
            2.2,
            "legume",
            "Use 2.2x cooked chickpeas in hearty stews and bowls.",
        ),
    ),
    "chicken_breast": (
        SubstitutionRule(
            "firm_tofu",
            1.1,
            "centerpiece_protein",
            "Plant-based protein swap; marinate and sear for bowls.",
        ),
        SubstitutionRule(
            "salmon_fillet",
            1.0,
            "centerpiece_protein",
            "1:1 seafood swap adding beneficial fats.",
        ),
        SubstitutionRule(
            "chickpeas",
            1.5,
            "plant_protein",
            "Pantry legume swap adding fiber with zero animal protein.",
        ),
    ),
    "salmon_fillet": (
        SubstitutionRule(
            "chicken_breast",
            1.0,
            "centerpiece_protein",
            "1:1 leaner protein swap at lower grocery cost.",
        ),
        SubstitutionRule(
            "firm_tofu",
            1.1,
            "plant_protein",
            "Plant-based glazed or roasted dinner swap.",
        ),
    ),
    "spinach": (
        SubstitutionRule(
            "broccoli",
            1.0,
            "green_vegetable",
            "1:1 green vegetable swap rich in vitamin C and fiber.",
        ),
        SubstitutionRule(
            "kale",
            1.0,
            "leafy_green",
            "1:1 leafy green swap; saute 1-2 minutes longer to soften.",
        ),
    ),
    "broccoli": (
        SubstitutionRule(
            "spinach",
            1.0,
            "green_vegetable",
            "1:1 green vegetable swap with higher iron density.",
        ),
        SubstitutionRule(
            "bell_pepper",
            1.0,
            "non_starchy_vegetable",
            "1:1 crisp vegetable swap maintaining high vitamin C.",
        ),
    ),
    "bell_pepper": (
        SubstitutionRule(
            "broccoli",
            1.0,
            "non_starchy_vegetable",
            "1:1 crisp vegetable swap rich in vitamin C.",
        ),
        SubstitutionRule(
            "spinach",
            1.0,
            "green_vegetable",
            "Quick-wilting vegetable swap for scrambles and skillets.",
        ),
    ),
    "greek_yogurt": (
        SubstitutionRule(
            "cottage_cheese",
            1.0,
            "cultured_dairy",
            "1:1 high-protein cultured dairy swap; whip smooth if desired.",
        ),
        SubstitutionRule(
            "firm_tofu",
            0.9,
            "creamy_protein",
            "Dairy-free blended protein swap for bowls.",
        ),
    ),
    "milk": (
        SubstitutionRule(
            "oat_milk",
            1.0,
            "pouring_liquid",
            "1:1 dairy-free milk swap for oats and bowls.",
        ),
        SubstitutionRule(
            "greek_yogurt",
            0.5,
            "dairy_base",
            "Thin 1:1 with water for a thicker, higher-protein oat base.",
        ),
    ),
    "rolled_oats": (
        SubstitutionRule(
            "quinoa",
            0.9,
            "breakfast_grain",
            "Naturally gluten-free warm porridge base with complete protein.",
        ),
        SubstitutionRule(
            "brown_rice",
            0.9,
            "whole_grain",
            "Naturally gluten-free warm grain bowl base.",
        ),
    ),
    "almonds": (
        SubstitutionRule(
            "pumpkin_seeds",
            1.0,
            "crunchy_topping",
            "Tree-nut-free seed topping with higher protein.",
        ),
        SubstitutionRule(
            "sunflower_seeds",
            1.0,
            "crunchy_topping",
            "Tree-nut-free budget-friendly crunchy topping.",
        ),
        SubstitutionRule(
            "walnuts",
            1.0,
            "nut_topping",
            "1:1 tree-nut swap with softer texture.",
        ),
    ),
    "banana": (
        SubstitutionRule(
            "blueberries",
            1.0,
            "fruit_topping",
            "1:1 lower-sugar fruit topping swap.",
        ),
    ),
    "blueberries": (
        SubstitutionRule(
            "banana",
            1.0,
            "fruit_topping",
            "1:1 budget-friendly naturally sweet fruit swap.",
        ),
    ),
    "sweet_potato": (
        SubstitutionRule(
            "brown_rice",
            0.45,
            "complex_carb_side",
            "Use 0.45x dry brown rice cooked as a filling starch side.",
        ),
        SubstitutionRule(
            "quinoa",
            0.45,
            "complex_carb_side",
            "Use 0.45x dry quinoa for higher protein and iron.",
        ),
    ),
    "whole_wheat_bread": (
        SubstitutionRule(
            "rolled_oats",
            0.75,
            "grain_side",
            "Whole-grain side with much lower sodium.",
        ),
        SubstitutionRule(
            "brown_rice",
            0.7,
            "grain_side",
            "Naturally gluten-free, low-sodium grain base.",
        ),
    ),
    "olive_oil": (
        SubstitutionRule(
            "avocado_oil",
            1.0,
            "cooking_oil",
            "1:1 neutral high-heat cooking oil swap.",
        ),
    ),
}


def get_aisle_for_food(food: FoodItem) -> str:
    """Return the supermarket aisle name for a catalog FoodItem."""
    if food.id in FOOD_AISLE_OVERRIDES:
        return FOOD_AISLE_OVERRIDES[food.id]
    return CATEGORY_TO_AISLE.get(food.category.strip().lower(), "Other")


def consolidate_required_grams(
    requirements: dict[str, float] | Iterable[dict[str, float]],
) -> dict[str, float]:
    """Merge one or more ``{food_id: grams}`` mappings into a consolidated total."""
    merged: dict[str, float] = {}
    sources = [requirements] if isinstance(requirements, dict) else list(requirements)
    for src in sources:
        for food_id, grams in src.items():
            if grams <= 0:
                continue
            merged[food_id] = round(merged.get(food_id, 0.0) + float(grams), 4)
    return merged


def build_aisle_shopping_list(
    required_grams: dict[str, float] | Iterable[dict[str, float]],
    pantry: PantryInventory,
    catalog: FoodCatalog,
) -> dict:
    """Generate a consolidated, aisle-grouped shopping list subtracting valid pantry stock."""
    consolidated = consolidate_required_grams(required_grams)
    aisle_buckets: dict[str, list[dict]] = {}
    covered_by_pantry: list[dict] = []

    for food_id, needed in sorted(consolidated.items()):
        food = catalog.get(food_id)
        on_hand = pantry.available_grams(food_id)
        to_buy = round(max(0.0, needed - on_hand), 2)
        if to_buy <= 0:
            covered_by_pantry.append(
                {
                    "food_id": food_id,
                    "name": food.name,
                    "needed_g": round(needed, 2),
                    "pantry_g": round(on_hand, 2),
                }
            )
            continue

        aisle = get_aisle_for_food(food)
        est_cost = round((to_buy / 100.0) * food.price_per_100g, 2)
        aisle_buckets.setdefault(aisle, []).append(
            {
                "food_id": food_id,
                "name": food.name,
                "category": food.category,
                "aisle": aisle,
                "needed_g": round(needed, 2),
                "pantry_g": round(on_hand, 2),
                "buy_g": to_buy,
                "estimated_cost_usd": est_cost,
            }
        )

    ordered_aisle_names = [a for a in AISLE_ORDER if a in aisle_buckets] + sorted(
        a for a in aisle_buckets if a not in AISLE_ORDER
    )

    aisles_out: list[dict] = []
    flat_items: list[dict] = []
    for aisle_name in ordered_aisle_names:
        items = sorted(aisle_buckets[aisle_name], key=lambda row: row["name"])
        subtotal = round(sum(row["estimated_cost_usd"] for row in items), 2)
        aisles_out.append(
            {
                "aisle": aisle_name,
                "item_count": len(items),
                "subtotal_usd": subtotal,
                "items": items,
            }
        )
        flat_items.extend(items)

    return {
        "aisles": aisles_out,
        "items": flat_items,
        "covered_by_pantry": covered_by_pantry,
        "total_items": len(flat_items),
        "total_buy_grams": round(sum(row["buy_g"] for row in flat_items), 2),
        "total_estimated_cost_usd": round(sum(row["estimated_cost_usd"] for row in flat_items), 2),
    }


def _food_profile(food_id: str, catalog: FoodCatalog | None) -> tuple[dict[str, float | str] | None, bool]:
    if catalog is not None:
        try:
            item = catalog.get(food_id)
            return (
                {
                    "name": item.name,
                    "kcal": item.kcal,
                    "protein_g": item.protein_g,
                    "fiber_g": item.fiber_g,
                    "price_per_100g": item.price_per_100g,
                },
                True,
            )
        except KeyError:
            pass
    if food_id in REFERENCE_FOOD_INFO:
        return REFERENCE_FOOD_INFO[food_id], False
    return None, False


def _is_safe_substitute(
    substitute_id: str,
    excluded: set[str],
    dietary_preference: str | None,
) -> bool:
    allergens = FOOD_ALLERGENS.get(substitute_id, frozenset())
    if allergens & excluded:
        return False

    if dietary_preference:
        pref = dietary_preference.strip().lower().replace("-", "_")
        if pref == "vegan" and substitute_id in ANIMAL_PRODUCT_FOODS:
            return False
        if pref == "vegetarian" and substitute_id in ANIMAL_MEAT_FOODS:
            return False
        if pref == "dairy_free" and "dairy" in allergens:
            return False
        if pref == "soy_free" and "soy" in allergens:
            return False
        if pref == "gluten_free" and "gluten" in allergens:
            return False
        if pref == "nut_free" and "tree_nut" in allergens:
            return False

    return True


def suggest_substitutions_for_food(
    food_id: str,
    catalog: FoodCatalog | None = None,
    pantry: PantryInventory | None = None,
    exclude_allergens: Iterable[str] | None = None,
    dietary_preference: str | None = None,
) -> list[dict]:
    """Return safe culinary substitution suggestions for a single ingredient."""
    canonical = FOOD_ALIASES.get(food_id.strip().lower(), food_id.strip().lower())
    rules = SUBSTITUTION_GRAPH.get(canonical, ())
    if not rules:
        return []

    excluded = {a.strip().lower() for a in (exclude_allergens or ())}
    base_profile, _ = _food_profile(canonical, catalog)
    suggestions: list[dict] = []

    for rule in rules:
        if not _is_safe_substitute(rule.substitute_id, excluded, dietary_preference):
            continue

        sub_profile, in_catalog = _food_profile(rule.substitute_id, catalog)
        sub_name = (
            str(sub_profile["name"])
            if sub_profile is not None
            else rule.substitute_id.replace("_", " ").title()
        )
        pantry_g = round(pantry.available_grams(rule.substitute_id), 2) if pantry is not None else 0.0
        in_pantry = pantry_g > 0

        kcal_delta = None
        protein_delta = None
        cost_delta = None
        if base_profile is not None and sub_profile is not None:
            kcal_delta = round(float(sub_profile["kcal"]) - float(base_profile["kcal"]), 2)
            protein_delta = round(
                float(sub_profile["protein_g"]) - float(base_profile["protein_g"]), 2
            )
            cost_delta = round(
                float(sub_profile["price_per_100g"]) - float(base_profile["price_per_100g"]), 2
            )

        suggestions.append(
            {
                "substitute_id": rule.substitute_id,
                "substitute_name": sub_name,
                "ratio": rule.ratio,
                "culinary_role": rule.culinary_role,
                "in_catalog": in_catalog,
                "in_pantry": in_pantry,
                "pantry_g": pantry_g,
                "allergens": sorted(FOOD_ALLERGENS.get(rule.substitute_id, frozenset())),
                "kcal_delta_per_100g": kcal_delta,
                "protein_delta_per_100g": protein_delta,
                "cost_delta_per_100g": cost_delta,
                "notes": rule.notes,
            }
        )

    suggestions.sort(
        key=lambda row: (not row["in_pantry"], not row["in_catalog"], -row["pantry_g"], row["substitute_id"])
    )
    return suggestions


def suggest_substitutions(
    food_ids: Iterable[str],
    catalog: FoodCatalog | None = None,
    pantry: PantryInventory | None = None,
    exclude_allergens: Iterable[str] | None = None,
    dietary_preference: str | None = None,
) -> dict[str, list[dict]]:
    """Return a ``{food_id: [suggestions]}`` map for ingredients with safe substitutions."""
    results: dict[str, list[dict]] = {}
    for food_id in food_ids:
        if food_id in results:
            continue
        items = suggest_substitutions_for_food(
            food_id,
            catalog=catalog,
            pantry=pantry,
            exclude_allergens=exclude_allergens,
            dietary_preference=dietary_preference,
        )
        if items:
            results[food_id] = items
    return results
