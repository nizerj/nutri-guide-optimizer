"""Nutri Guide: clean nutrition catalog, pantry expiry tracker, and meal-plan optimizer."""

from .catalog import FoodCatalog, FoodItem, NUTRIENT_FIELDS
from .grocery import (
    build_aisle_shopping_list,
    get_aisle_for_food,
    suggest_substitutions,
    suggest_substitutions_for_food,
)
from .pantry import PantryInventory, PantryItem
from .planner import (
    DailyTargets,
    OptimizerWeights,
    build_greedy_meal_plan,
    check_nutrient_targets,
    optimize_meal_plan,
    score_meal_plan,
)
from .recipes import Recipe, RecipeIngredient, parse_ingredient_line, parse_recipe
from .units import INGREDIENT_DENSITIES_G_PER_ML, convert_to_grams, get_ingredient_density

__all__ = [
    "DailyTargets",
    "FoodCatalog",
    "FoodItem",
    "INGREDIENT_DENSITIES_G_PER_ML",
    "NUTRIENT_FIELDS",
    "OptimizerWeights",
    "PantryInventory",
    "PantryItem",
    "Recipe",
    "RecipeIngredient",
    "build_aisle_shopping_list",
    "build_greedy_meal_plan",
    "check_nutrient_targets",
    "convert_to_grams",
    "get_aisle_for_food",
    "get_ingredient_density",
    "optimize_meal_plan",
    "parse_ingredient_line",
    "parse_recipe",
    "score_meal_plan",
    "suggest_substitutions",
    "suggest_substitutions_for_food",
]
