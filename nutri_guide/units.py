"""Mass and volume unit converter with per-ingredient density lookup."""

from __future__ import annotations

import re

MASS_TO_GRAMS: dict[str, float] = {
    "g": 1.0,
    "gram": 1.0,
    "grams": 1.0,
    "kg": 1000.0,
    "kilogram": 1000.0,
    "kilograms": 1000.0,
    "mg": 0.001,
    "milligram": 0.001,
    "milligrams": 0.001,
    "oz": 28.3495,
    "ounce": 28.3495,
    "ounces": 28.3495,
    "lb": 453.592,
    "lbs": 453.592,
    "pound": 453.592,
    "pounds": 453.592,
}

VOLUME_TO_ML: dict[str, float] = {
    "ml": 1.0,
    "milliliter": 1.0,
    "milliliters": 1.0,
    "l": 1000.0,
    "liter": 1000.0,
    "liters": 1000.0,
    "cup": 236.588,
    "cups": 236.588,
    "tbsp": 14.7868,
    "tablespoon": 14.7868,
    "tablespoons": 14.7868,
    "tsp": 4.92892,
    "teaspoon": 4.92892,
    "teaspoons": 4.92892,
}

# Standard culinary bulk/liquid densities in grams per milliliter (g/ml).
INGREDIENT_DENSITIES_G_PER_ML: dict[str, float] = {
    # Grains & flours
    "rolled_oats": 0.38,
    "oats": 0.38,
    "oatmeal": 0.38,
    "steel_cut_oats": 0.68,
    "brown_rice": 0.80,
    "white_rice": 0.85,
    "rice": 0.82,
    "quinoa": 0.72,
    "flour": 0.53,
    "all_purpose_flour": 0.53,
    "whole_wheat_flour": 0.51,
    "almond_flour": 0.41,
    "whole_wheat_bread": 0.45,
    # Oils & fats
    "olive_oil": 0.91,
    "vegetable_oil": 0.92,
    "coconut_oil": 0.92,
    "oil": 0.91,
    "butter": 0.96,
    # Dairy & beverages
    "water": 1.00,
    "milk": 1.03,
    "whole_milk": 1.03,
    "skim_milk": 1.03,
    "almond_milk": 1.01,
    "oat_milk": 1.02,
    "soy_milk": 1.03,
    "greek_yogurt": 1.03,
    "yogurt": 1.03,
    # Sweeteners
    "honey": 1.42,
    "maple_syrup": 1.37,
    "sugar": 0.85,
    "brown_sugar": 0.93,
    # Legumes
    "legumes": 0.80,
    "red_lentils": 0.82,
    "lentils": 0.82,
    "black_beans": 0.78,
    "chickpeas": 0.77,
    "kidney_beans": 0.78,
    "pinto_beans": 0.79,
    # Proteins, nuts & produce
    "chicken_breast": 1.05,
    "salmon_fillet": 1.04,
    "eggs": 1.03,
    "firm_tofu": 1.02,
    "tofu": 1.02,
    "almonds": 0.60,
    "walnuts": 0.51,
    "pumpkin_seeds": 0.58,
    "sunflower_seeds": 0.56,
    "banana": 0.95,
    "blueberries": 0.62,
    "spinach": 0.13,
    "broccoli": 0.38,
    "bell_pepper": 0.62,
    "sweet_potato": 0.85,
}

_SORTED_DENSITY_KEYS: tuple[str, ...] = tuple(
    sorted(INGREDIENT_DENSITIES_G_PER_ML.keys(), key=len, reverse=True)
)


def normalize_unit(unit: str) -> str:
    return unit.strip().lower()


def normalize_ingredient_name(ingredient: str) -> str:
    """Normalize an ingredient name or food_id into snake_case lookup form."""
    return re.sub(r"[\s-]+", "_", ingredient.strip().lower()).strip("_")


def get_ingredient_density(ingredient: str | None = None, fallback: float = 1.0) -> float:
    """Return bulk density (g/ml) for an ingredient name or food_id, falling back cleanly."""
    if fallback <= 0:
        raise ValueError(f"Fallback density must be positive, got {fallback}")
    if ingredient is None or not ingredient.strip():
        return fallback

    norm = normalize_ingredient_name(ingredient)
    if norm in INGREDIENT_DENSITIES_G_PER_ML:
        return INGREDIENT_DENSITIES_G_PER_ML[norm]

    padded = f"_{norm}_"
    for key in _SORTED_DENSITY_KEYS:
        if f"_{key}_" in padded:
            return INGREDIENT_DENSITIES_G_PER_ML[key]

    return fallback


def convert_to_grams(
    amount: float,
    unit: str,
    density_g_per_ml: float | None = None,
    ingredient: str | None = None,
) -> float:
    """Convert a mass or volume measurement to grams.

    Volume units are converted to milliliters first, then scaled by an explicit
    ``density_g_per_ml`` or, when omitted, by the per-ingredient density lookup.
    """
    if amount < 0:
        raise ValueError(f"Quantity must be non-negative, got {amount}")

    effective_density = (
        get_ingredient_density(ingredient, fallback=1.0)
        if density_g_per_ml is None
        else density_g_per_ml
    )
    if effective_density <= 0:
        raise ValueError(f"Density must be positive, got {effective_density}")

    norm = normalize_unit(unit)
    if norm in MASS_TO_GRAMS:
        return round(amount * MASS_TO_GRAMS[norm], 4)
    if norm in VOLUME_TO_ML:
        ml = amount * VOLUME_TO_ML[norm]
        return round(ml * effective_density, 4)

    raise ValueError(f"Unsupported unit: {unit!r}")
