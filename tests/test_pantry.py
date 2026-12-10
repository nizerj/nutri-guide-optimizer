from datetime import date
from pathlib import Path

from nutri_guide.catalog import FoodCatalog
from nutri_guide.pantry import PantryInventory, PantryItem

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"


def test_pantry_ignores_expired_stock_and_sorts_by_expiry():
    pantry = PantryInventory(
        [
            PantryItem("spinach", 200.0, date(2026, 12, 12)),
            PantryItem("spinach", 100.0, date(2026, 12, 8)),  # expired vs 12-10
            PantryItem("rolled_oats", 500.0, date(2027, 1, 1)),
        ],
        reference_date=date(2026, 12, 10),
    )

    assert pantry.available_grams("spinach") == 200.0
    sorted_rows = pantry.sorted_by_expiry()
    assert sorted_rows[0]["days_remaining"] == -2
    assert sorted_rows[-1]["food_id"] == "rolled_oats"


def test_compute_grocery_list_subtracts_pantry():
    catalog = FoodCatalog.from_json(FIXTURES / "foods.json")
    pantry = PantryInventory.from_json(FIXTURES / "pantry.json")
    # Fixture has 500g chicken_breast and 0g salmon_fillet
    grocery, total_cost = pantry.compute_grocery_list(
        {"chicken_breast": 750.0, "salmon_fillet": 300.0, "rolled_oats": 400.0},
        catalog,
    )
    by_id = {row["food_id"]: row for row in grocery}
    assert "rolled_oats" not in by_id  # 900g available >= 400g needed
    assert by_id["chicken_breast"]["buy_g"] == 250.0
    assert by_id["salmon_fillet"]["buy_g"] == 300.0
    assert total_cost > 0
