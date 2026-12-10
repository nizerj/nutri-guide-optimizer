from pathlib import Path

from nutri_guide.catalog import FoodCatalog
from nutri_guide.pantry import PantryInventory
from nutri_guide.planner import DailyTargets, build_greedy_meal_plan, check_nutrient_targets
from nutri_guide.recipes import load_recipes

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"


def test_check_nutrient_targets_flags_deficits_and_overshoots():
    targets = DailyTargets(kcal_min=1800, kcal_max=2200, protein_g_min=90)
    passing = check_nutrient_targets(
        {
            "kcal": 2000,
            "protein_g": 110,
            "fiber_g": 30,
            "sodium_mg": 1500,
            "iron_mg": 12,
            "vitamin_c_mg": 90,
            "cost_usd": 10.0,
        },
        targets,
    )
    assert passing["all_targets_met"] is True

    failing = check_nutrient_targets(
        {
            "kcal": 1400,
            "protein_g": 50,
            "fiber_g": 15,
            "sodium_mg": 2800,
            "iron_mg": 5,
            "vitamin_c_mg": 20,
            "cost_usd": 20.0,
        },
        targets,
    )
    assert failing["all_targets_met"] is False
    assert all(not check["ok"] for check in failing["checks"].values())


def test_build_greedy_meal_plan_uses_pantry_and_generates_grocery_list():
    catalog = FoodCatalog.from_json(FIXTURES / "foods.json")
    pantry = PantryInventory.from_json(FIXTURES / "pantry.json")
    recipes = load_recipes(FIXTURES / "recipes.json", catalog)

    result = build_greedy_meal_plan(recipes, pantry, catalog, days=5)
    assert result["days"] == 5
    assert len(result["plan"]) == 5
    for day in result["plan"]:
        assert [m["slot"] for m in day["meals"]] == ["breakfast", "lunch", "dinner", "snack"]
        assert day["totals"]["kcal"] > 1200
        assert day["totals"]["protein_g"] > 70
    assert result["total_plan_cost_usd"] > 0
    assert isinstance(result["grocery_list"], list)
