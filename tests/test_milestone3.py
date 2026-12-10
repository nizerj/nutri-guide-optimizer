"""Milestone 3 tests: expanded fixtures, budget planner, pantry subtraction, and PORT/--port."""

from __future__ import annotations

import json
from pathlib import Path
import threading
from urllib.request import urlopen

from nutri_guide.catalog import FoodCatalog
from nutri_guide.grocery import build_aisle_shopping_list
from nutri_guide.pantry import PantryInventory
from nutri_guide.planner import DailyTargets, optimize_meal_plan
from nutri_guide.recipes import load_recipes
from nutri_guide.server import (
    DEFAULT_PORT,
    build_state_payload,
    create_server,
    parse_server_args,
    resolve_server_port,
)

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "fixtures"
STATIC = ROOT / "static"


def test_expanded_fixture_counts_and_integrity():
    catalog = FoodCatalog.from_json(FIXTURES / "foods.json")
    pantry = PantryInventory.from_json(FIXTURES / "pantry.json")
    recipes = load_recipes(FIXTURES / "recipes.json", catalog)

    assert len(catalog.all_items()) >= 30
    assert len(recipes) >= 18
    assert len(pantry.items) >= 20

    slots = {r.meal_slot for r in recipes}
    assert {"breakfast", "lunch", "dinner", "snack"}.issubset(slots)
    for rec in recipes:
        assert rec.prep_minutes > 0
        assert rec.nutrients_per_serving["kcal"] > 0
        assert rec.nutrients_per_serving["cost_usd"] > 0


def test_planner_respects_budget_on_expanded_fixtures():
    catalog = FoodCatalog.from_json(FIXTURES / "foods.json")
    pantry = PantryInventory.from_json(FIXTURES / "pantry.json")
    recipes = load_recipes(FIXTURES / "recipes.json", catalog)

    default_targets = DailyTargets()
    plan_default = optimize_meal_plan(recipes, pantry, catalog, days=7, targets=default_targets)
    assert len(plan_default["plan"]) == 7
    for day in plan_default["plan"]:
        assert day["totals"]["cost_usd"] <= default_targets.budget_usd_max
        assert day["target_report"]["checks"]["cost_usd"]["ok"] is True

    tight_targets = DailyTargets(budget_usd_max=11.5)
    plan_tight = optimize_meal_plan(recipes, pantry, catalog, days=5, targets=tight_targets)
    for day in plan_tight["plan"]:
        assert day["totals"]["cost_usd"] <= tight_targets.budget_usd_max
        assert day["target_report"]["checks"]["cost_usd"]["ok"] is True


def test_grocery_list_subtracts_pantry_stock_on_expanded_fixtures():
    catalog = FoodCatalog.from_json(FIXTURES / "foods.json")
    pantry = PantryInventory.from_json(FIXTURES / "pantry.json")
    recipes = load_recipes(FIXTURES / "recipes.json", catalog)

    plan = optimize_meal_plan(recipes, pantry, catalog, days=5, targets=DailyTargets())
    required = plan["required_grams"]
    grocery = build_aisle_shopping_list(required, pantry, catalog)

    by_id = {item["food_id"]: item for item in grocery["items"]}
    covered_by_id = {item["food_id"]: item for item in grocery["covered_by_pantry"]}

    for food_id, needed_g in required.items():
        avail_g = pantry.available_grams(food_id)
        expected_buy = max(0.0, needed_g - avail_g)
        if expected_buy > 1e-6:
            assert food_id in by_id
            assert abs(by_id[food_id]["pantry_g"] - round(avail_g, 1)) <= 0.11
            assert abs(by_id[food_id]["buy_g"] - round(expected_buy, 1)) <= 0.11
        else:
            assert food_id not in by_id
            assert food_id in covered_by_id


def test_recipe_filter_metadata_in_state_payload():
    state = build_state_payload(days=7)
    recipes = list(state["recipes"].values())
    assert len(recipes) >= 18

    veg_recipes = [r for r in recipes if r["is_vegetarian"]]
    quick_recipes = [r for r in recipes if r["prep_minutes"] < 15]
    expiring_recipes = [r for r in recipes if r["uses_expiring_items"]]

    assert len(veg_recipes) >= 10
    assert len(quick_recipes) >= 6
    assert len(expiring_recipes) >= 6


def test_port_env_and_cli_flag_honored():
    assert resolve_server_port(argv=[], environ={}) == DEFAULT_PORT
    assert resolve_server_port(argv=[], environ={"PORT": "18199"}) == 18199
    assert resolve_server_port(argv=["--port", "18113"], environ={"PORT": "18199"}) == 18113

    host, port = parse_server_args(["--port", "18113"], environ={})
    assert host == "127.0.0.1"
    assert port == 18113

    # Verify live server binds to resolved port and responds on /api/state
    server = create_server(host="127.0.0.1", port=0)
    bound_port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with urlopen(f"http://127.0.0.1:{bound_port}/api/state?days=3", timeout=5) as resp:
            assert resp.status == 200
            payload = json.loads(resp.read().decode("utf-8"))
            assert payload["foods_count"] >= 30
            assert payload["recipes_count"] >= 18
            assert len(payload["pantry"]) >= 20
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_static_assets_offline_and_m3_controls_present():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    css = (STATIC / "styles.css").read_text(encoding="utf-8")
    js = (STATIC / "app.js").read_text(encoding="utf-8")

    for content in (html, css, js):
        assert "http://" not in content
        assert "https://" not in content

    assert "@media print" in css
    assert "printGroceryBtn" in html
    assert "recipeSearchInput" in html
    assert "kcalChartWrap" in html
    assert "proteinChartWrap" in html
    assert "localStorage" in js
