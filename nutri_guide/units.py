"""Basic mass and volume unit converter with per-ingredient density support."""

from __future__ import annotations

MASS_TO_GRAMS: dict[str, float] = {
    "g": 1.0,
    "gram": 1.0,
    "grams": 1.0,
    "kg": 1000.0,
    "mg": 0.001,
    "oz": 28.3495,
    "lb": 453.592,
}

VOLUME_TO_ML: dict[str, float] = {
    "ml": 1.0,
    "l": 1000.0,
    "liter": 1000.0,
    "cup": 236.588,
    "cups": 236.588,
    "tbsp": 14.7868,
    "tsp": 4.92892,
}


def normalize_unit(unit: str) -> str:
    return unit.strip().lower()


def convert_to_grams(amount: float, unit: str, density_g_per_ml: float = 1.0) -> float:
    """Convert a mass or volume measurement to grams.

    Volume units are converted to milliliters first, then scaled by density_g_per_ml.
    """
    if amount < 0:
        raise ValueError(f"Quantity must be non-negative, got {amount}")
    if density_g_per_ml <= 0:
        raise ValueError(f"Density must be positive, got {density_g_per_ml}")

    norm = normalize_unit(unit)
    if norm in MASS_TO_GRAMS:
        return round(amount * MASS_TO_GRAMS[norm], 4)
    if norm in VOLUME_TO_ML:
        ml = amount * VOLUME_TO_ML[norm]
        return round(ml * density_g_per_ml, 4)

    raise ValueError(f"Unsupported unit: {unit!r}")
