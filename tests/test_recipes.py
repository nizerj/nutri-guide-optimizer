from pathlib import Path

from nutri_guide.catalog import FoodCatalog
from nutri_guide.recipes import load_recipes, parse_recipe

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"


def test_parse_recipe_scales_per_serving():
    catalog = FoodCatalog.from_json(FIXTURES / "foods.json")
    recipe = parse_recipe(
        {
            "id": "test-oat-bowl",
            "name": "Test Oats",
            "meal_slot": "breakfast",
            "servings": 2,
            "ingredients": [
                "200 g rolled_oats",
                "100 g banana",
            ],
        },
        catalog,
    )
    # Per serving: 100 g rolled_oats (379 kcal) + 50 g banana (44.5 kcal) = 423.5 kcal
    assert recipe.nutrients_per_serving["kcal"] == 423.5
    assert recipe.ingredient_grams_per_serving() == {"rolled_oats": 100.0, "banana": 50.0}


def test_fixture_recipes_load_cleanly():
    catalog = FoodCatalog.from_json(FIXTURES / "foods.json")
    recipes = load_recipes(FIXTURES / "recipes.json", catalog)
    assert len(recipes) >= 18
    for rec in recipes:
        assert rec.nutrients_per_serving["kcal"] > 100
        assert rec.nutrients_per_serving["cost_usd"] > 0
