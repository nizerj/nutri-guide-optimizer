from datetime import date
import json
from pathlib import Path
import threading
import urllib.error
import urllib.request

import pytest

from nutri_guide.catalog import FoodCatalog, FoodItem
from nutri_guide.grocery import (
    build_aisle_shopping_list,
    consolidate_required_grams,
    get_aisle_for_food,
    suggest_substitutions,
    suggest_substitutions_for_food,
)
from nutri_guide.pantry import PantryInventory, PantryItem
from nutri_guide.planner import (
    DailyTargets,
    OptimizerWeights,
    optimize_meal_plan,
    score_meal_plan,
)
from nutri_guide.recipes import Recipe, RecipeIngredient, load_recipes
from nutri_guide.server import build_state_payload, create_server, parse_server_args, resolve_server_port
from nutri_guide.units import (
    INGREDIENT_DENSITIES_G_PER_ML,
    convert_to_grams,
    get_ingredient_density,
)

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"


def _make_recipe(
    recipe_id: str,
    slot: str,
    kcal: float,
    protein_g: float,
    fiber_g: float,
    cost_usd: float,
    ingredients: dict[str, float] | None = None,
) -> Recipe:
    ing_tuple = tuple(
        RecipeIngredient(food_id=fid, amount=grams, unit="g", grams=grams)
        for fid, grams in (ingredients or {}).items()
    )
    return Recipe(
        id=recipe_id,
        name=recipe_id,
        meal_slot=slot,
        servings=1,
        ingredients=ing_tuple,
        nutrients_per_serving={
            "kcal": kcal,
            "protein_g": protein_g,
            "carbs_g": 40.0,
            "fat_g": 10.0,
            "fiber_g": fiber_g,
            "sodium_mg": 300.0,
            "iron_mg": 4.0,
            "vitamin_c_mg": 30.0,
            "cost_usd": cost_usd,
        },
    )


def test_ingredient_density_lookup_and_volume_conversions():
    for key in ("oats", "rolled_oats", "brown_rice", "flour", "olive_oil", "milk", "honey", "legumes"):
        assert key in INGREDIENT_DENSITIES_G_PER_ML

    assert get_ingredient_density("Rolled Oats") == pytest.approx(0.38)
    assert get_ingredient_density("olive-oil") == pytest.approx(0.91)
    assert get_ingredient_density("honey") == pytest.approx(1.42)
    assert get_ingredient_density("unknown_exotic_spice", fallback=1.0) == pytest.approx(1.0)

    # 1 cup rolled oats (0.38 g/ml) vs 1 cup honey (1.42 g/ml)
    assert convert_to_grams(1, "cup", ingredient="rolled_oats") == pytest.approx(236.588 * 0.38, rel=1e-4)
    assert convert_to_grams(1, "cup", ingredient="honey") == pytest.approx(236.588 * 1.42, rel=1e-4)
    assert convert_to_grams(1, "cup", ingredient="flour") == pytest.approx(236.588 * 0.53, rel=1e-4)
    assert convert_to_grams(2, "tbsp", ingredient="olive_oil") == pytest.approx(2 * 14.7868 * 0.91, rel=1e-4)

    # Explicit density overrides lookup
    assert convert_to_grams(1, "cup", density_g_per_ml=1.0, ingredient="honey") == pytest.approx(236.588, rel=1e-4)


def test_optimize_meal_plan_fixtures_balances_targets_and_pantry():
    catalog = FoodCatalog.from_json(FIXTURES / "foods.json")
    pantry = PantryInventory.from_json(FIXTURES / "pantry.json")
    recipes = load_recipes(FIXTURES / "recipes.json", catalog)

    result = optimize_meal_plan(recipes, pantry, catalog, days=5, targets=DailyTargets())
    assert result["days"] == 5
    assert len(result["plan"]) == 5
    assert result["optimizer"]["strategy"] == "greedy_plus_local_search"
    assert result["optimizer"]["final_score"] >= result["optimizer"]["initial_score"]
    assert result["pantry_used_grams"] > 0

    for day in result["plan"]:
        assert [m["slot"] for m in day["meals"]] == ["breakfast", "lunch", "dinner", "snack"]
        assert 1800.0 <= day["totals"]["kcal"] <= 2300.0
        assert day["totals"]["protein_g"] >= 90.0
        assert day["totals"]["fiber_g"] >= 25.0
        assert day["totals"]["cost_usd"] <= 14.0
        assert day["target_report"]["all_targets_met"] is True


def test_optimize_meal_plan_two_swap_escapes_greedy_trap():
    catalog = FoodCatalog(
        [
            FoodItem("base_food", "Base Food", "grain", 200, 10, 30, 5, 5, 50, 2, 10, 1.0),
        ]
    )
    pantry = PantryInventory([], reference_date=date(2026, 12, 10))
    targets = DailyTargets(
        kcal_min=1950.0,
        kcal_max=2100.0,
        protein_g_min=90.0,
        fiber_g_min=25.0,
        iron_mg_min=0.0,
        vitamin_c_mg_min=0.0,
        budget_usd_max=15.0,
    )

    recipes = [
        _make_recipe("b_fixed", "breakfast", kcal=900, protein_g=35, fiber_g=8, cost_usd=2.0, ingredients={"base_food": 100}),
        _make_recipe("l_heavy", "lunch", kcal=800, protein_g=30, fiber_g=8, cost_usd=1.5, ingredients={"base_food": 100}),
        _make_recipe("l_light", "lunch", kcal=600, protein_g=30, fiber_g=8, cost_usd=2.0, ingredients={"base_food": 100}),
        _make_recipe("d_light", "dinner", kcal=250, protein_g=25, fiber_g=8, cost_usd=5.0, ingredients={"base_food": 100}),
        _make_recipe("d_heavy", "dinner", kcal=500, protein_g=25, fiber_g=8, cost_usd=1.5, ingredients={"base_food": 100}),
        _make_recipe("s_fixed", "snack", kcal=100, protein_g=10, fiber_g=4, cost_usd=0.5, ingredients={"base_food": 50}),
    ]

    result = optimize_meal_plan(
        recipes,
        pantry,
        catalog,
        days=1,
        targets=targets,
        weights=OptimizerWeights(budget_weight=2.0),
    )

    chosen_ids = {m["slot"]: m["recipe_id"] for m in result["plan"][0]["meals"]}
    assert chosen_ids["lunch"] == "l_light"
    assert chosen_ids["dinner"] == "d_heavy"
    assert result["optimizer"]["two_swaps_accepted"] >= 1
    assert result["optimizer"]["final_score"] > result["optimizer"]["initial_score"]
    assert result["total_plan_cost_usd"] == pytest.approx(6.0, rel=1e-4)

    # Confirm score_meal_plan agrees on the serialized schedule
    by_id = {r.id: r for r in recipes}
    sched = [[by_id[m["recipe_id"]] for m in result["plan"][0]["meals"]]]
    assert score_meal_plan(sched, pantry, catalog, targets=targets, weights=OptimizerWeights(budget_weight=2.0)) == pytest.approx(
        result["optimizer"]["final_score"], rel=1e-4
    )


def test_aisle_grouped_shopping_list_and_pantry_subtraction():
    catalog = FoodCatalog.from_json(FIXTURES / "foods.json")
    pantry = PantryInventory.from_json(FIXTURES / "pantry.json")

    merged = consolidate_required_grams(
        [
            {"chicken_breast": 400.0, "rolled_oats": 200.0},
            {"chicken_breast": 350.0, "salmon_fillet": 300.0, "rolled_oats": 200.0, "spinach": 350.0},
        ]
    )
    assert merged["chicken_breast"] == 750.0
    assert merged["rolled_oats"] == 400.0

    shopping = build_aisle_shopping_list(merged, pantry, catalog)
    # Pantry has 900g rolled_oats >= 400g needed
    covered_ids = {row["food_id"] for row in shopping["covered_by_pantry"]}
    assert "rolled_oats" in covered_ids

    by_id = {row["food_id"]: row for row in shopping["items"]}
    assert "rolled_oats" not in by_id
    assert by_id["chicken_breast"]["buy_g"] == 250.0  # 750 - 500
    assert by_id["salmon_fillet"]["buy_g"] == 300.0
    assert by_id["spinach"]["buy_g"] == 70.0  # 350 - 280

    aisle_names = [section["aisle"] for section in shopping["aisles"]]
    assert "Produce" in aisle_names
    assert "Meat & Seafood" in aisle_names
    assert aisle_names.index("Produce") < aisle_names.index("Meat & Seafood")
    assert get_aisle_for_food(catalog.get("firm_tofu")) == "Plant Proteins & Refrigerated"
    assert shopping["total_items"] == len(shopping["items"]) == 3


def test_culinary_substitutions_and_safety_filters():
    catalog = FoodCatalog.from_json(FIXTURES / "foods.json")
    pantry = PantryInventory.from_json(FIXTURES / "pantry.json")

    quinoa_subs = suggest_substitutions_for_food("quinoa", catalog=catalog, pantry=pantry)
    assert any(s["substitute_id"] == "brown_rice" for s in quinoa_subs)

    rice_subs = suggest_substitutions_for_food("brown_rice", catalog=catalog, pantry=pantry)
    assert any(s["substitute_id"] == "quinoa" for s in rice_subs)

    tofu_subs = suggest_substitutions_for_food("tofu", catalog=catalog, pantry=pantry)
    assert any(s["substitute_id"] == "chickpeas" for s in tofu_subs)

    chickpea_subs = suggest_substitutions_for_food("chickpeas", catalog=catalog, pantry=pantry)
    assert any(s["substitute_id"] == "firm_tofu" for s in chickpea_subs)

    # Allergen safety filtering
    soy_free = suggest_substitutions_for_food(
        "chickpeas", catalog=catalog, pantry=pantry, exclude_allergens=["soy"]
    )
    assert all(s["substitute_id"] != "firm_tofu" for s in soy_free)

    nut_free_almonds = suggest_substitutions_for_food(
        "almonds", catalog=catalog, pantry=pantry, exclude_allergens=["tree_nut"]
    )
    assert all(s["substitute_id"] != "walnuts" for s in nut_free_almonds)
    assert any(s["substitute_id"] == "pumpkin_seeds" for s in nut_free_almonds)

    # Dietary filtering
    vegan_salmon = suggest_substitutions_for_food(
        "salmon_fillet", catalog=catalog, pantry=pantry, dietary_preference="vegan"
    )
    assert all(s["substitute_id"] != "chicken_breast" for s in vegan_salmon)
    assert any(s["substitute_id"] == "firm_tofu" for s in vegan_salmon)

    batch = suggest_substitutions(["quinoa", "firm_tofu"], catalog=catalog, pantry=pantry)
    assert set(batch.keys()) == {"quinoa", "firm_tofu"}


def test_server_port_resolution_and_api_state():
    assert resolve_server_port(argv=[], environ={}) == 4103
    assert resolve_server_port(argv=[], environ={"PORT": "4500"}) == 4500
    assert resolve_server_port(argv=["--port", "4999"], environ={"PORT": "4500"}) == 4999
    host, port = parse_server_args(argv=["--host", "0.0.0.0", "-p", "8080"], environ={})
    assert host == "0.0.0.0"
    assert port == 8080

    with pytest.raises(ValueError, match="Port"):
        resolve_server_port(argv=["--port", "70000"], environ={})
    with pytest.raises(ValueError, match="PORT"):
        resolve_server_port(argv=[], environ={"PORT": "not-a-port"})

    payload = build_state_payload(days=3)
    assert payload["plan_result"]["days"] == 3
    assert "aisles" in payload["grocery_list"]
    assert isinstance(payload["substitutions"], dict)
    assert len(payload["substitutions"]) > 0

    server = create_server("127.0.0.1", 0)
    bound_port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{bound_port}/api/state?days=3", timeout=5) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode("utf-8"))
        assert data["plan_result"]["days"] == 3
        assert "aisles" in data["grocery_list"]
        assert "substitutions" in data

        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(f"http://127.0.0.1:{bound_port}/api/state?days=abc", timeout=5)
        assert exc_info.value.code == 400
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
