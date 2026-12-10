"""Nutri Guide: clean nutrition catalog, pantry expiry tracker, and meal-plan optimizer."""

from .catalog import FoodCatalog, FoodItem, NUTRIENT_FIELDS
from .pantry import PantryInventory, PantryItem
from .planner import DailyTargets, build_greedy_meal_plan, check_nutrient_targets
from .recipes import Recipe, RecipeIngredient, parse_ingredient_line, parse_recipe
from .units import convert_to_grams

__all__ = [
    "DailyTargets",
    "FoodCatalog",
    "FoodItem",
    "NUTRIENT_FIELDS",
    "PantryInventory",
    "PantryItem",
    "Recipe",
    "RecipeIngredient",
    "build_greedy_meal_plan",
    "check_nutrient_targets",
    "convert_to_grams",
    "parse_ingredient_line",
    "parse_recipe",
]
