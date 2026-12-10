# Nutri Guide

English nutrition catalog, pantry expiry tracker, recipe unit converter, and meal-plan optimizer built with Python 3 stdlib (`http.server`) and `pytest`. Uses synthetic USDA-style nutrient tables.

## Implemented Baseline (v0.1)

- **Synthetic USDA-Style Food Catalog (`nutri_guide/catalog.py`, `fixtures/foods.json`)**: 20 staple foods tracking `kcal`, `protein_g`, `carbs_g`, `fat_g`, `fiber_g`, `sodium_mg`, `iron_mg`, `vitamin_c_mg`, `price_per_100g`, and `density_g_per_ml`.
- **Pantry Expiry Tracker & Grocery Diff (`nutri_guide/pantry.py`, `fixtures/pantry.json`)**: Tracks stock quantities and expiration dates, excludes expired stock, prioritizes expiring items, and computes net grocery deficits and estimated spend.
- **Recipe Parser & Unit Converter (`nutri_guide/units.py`, `nutri_guide/recipes.py`, `fixtures/recipes.json`)**: Parses ingredient lines (`g`, `kg`, `mg`, `oz`, `lb`, `ml`, `l`, `cup`, `tbsp`, `tsp`) with per-ingredient density bridging and aggregates per-serving nutrition.
- **Greedy Meal-Plan v0 & Target Checker (`nutri_guide/planner.py`)**: Builds multi-day breakfast/lunch/dinner/snack plans prioritizing pantry items nearing expiry and validates macro/micronutrient and budget bounds.
- **Interactive Chrome Dashboard (`nutri_guide/server.py`, `static/`)**: Python `http.server` serving live pantry expiry sorting, multi-day meal plans, nutrient-target diagnostics, and grocery lists.
- **Test Suite (`tests/`)**: `pytest` coverage across unit conversion, recipe parsing, pantry expiry/grocery diffing, target validation, and greedy meal planning.

## Running Locally

Start the local web UI server:

```bash
python3 -m nutri_guide.server
# Open http://127.0.0.1:4103 in Chrome
```

Run the test suite:

```bash
pytest
```

## Remaining 8+ Hour Roadmap (Hard Problem / C2)

1. **Dimensional Unit-Conversion Algebra Engine**: Full AST-based unit algebra supporting compound units (`kcal/100g`, `$/kg`, `g/ml`), density-aware ingredient bridging, and dimensional mismatch verification.
2. **Ingredient-Substitution Graph**: Weighted substitution graph modeling culinary role compatibility, allergen/dietary exclusions, and macro delta compensation.
3. **From-Scratch MILP Meal-Plan Solver**: Custom revised simplex + branch-and-bound integer/linear solver optimizing nutrition targets, grocery budget, pack-size rounding, and pantry expiry simultaneously.

### Done When

- From-scratch revised simplex + branch-and-bound MILP solver matches `scipy.optimize.milp` objective values within **0.01%** across **500** weekly meal-planning instances in **< 500 ms** total or per-instance benchmark budget.
- Unit algebra and substitution graph resolve 100% of multi-unit recipe conversions without unguarded implicit density assumptions.
