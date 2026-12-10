# Nutri Guide

English nutrition catalog, pantry expiry tracker, recipe unit converter, and meal-plan optimizer built with Python 3 stdlib (`http.server`) and `pytest`. Uses synthetic USDA-style nutrient tables.

## Implemented

- **Expanded Synthetic USDA-Style Food Catalog (`nutri_guide/catalog.py`, `fixtures/foods.json`)**: 36 everyday foods tracking `kcal`, `protein_g`, `carbs_g`, `fat_g`, `fiber_g`, `sodium_mg`, `iron_mg`, `vitamin_c_mg`, `price_per_100g`, and `density_g_per_ml`.
- **Pantry Expiry Tracker & Grocery Diff (`nutri_guide/pantry.py`, `nutri_guide/grocery.py`, `fixtures/pantry.json`)**: 22 pantry items with expiry urgency sorting, aisle-grouped net grocery deficits after subtracting valid pantry stock, and culinary substitutions.
- **Recipe Parser, Unit Converter & Metadata (`nutri_guide/units.py`, `nutri_guide/recipes.py`, `fixtures/recipes.json`)**: 20 recipes across breakfast, lunch, dinner, and snack with density-bridged unit conversion (`g`, `kg`, `mg`, `oz`, `lb`, `ml`, `l`, `cup`, `tbsp`, `tsp`), prep times, dietary flags, and expiring-ingredient indicators.
- **Meal-Plan Optimizer & Target Checker (`nutri_guide/planner.py`)**: Builds multi-day plans prioritizing expiring pantry items and validates macro/micronutrient and daily budget bounds.
- **Interactive Dashboard & Milestone 3 UI (`nutri_guide/server.py`, `static/`)**:
  - **Weekly Nutrition Chart**: SVG bar charts of daily calories (`kcal`) and protein (`g`) plotted against horizontal target lines.
  - **Recipe Explorer**: Live search input plus filter toggles for **Vegetarian**, **Under 15 min**, and **Uses Expiring Items**, opening the full recipe breakdown modal.
  - **Printable Grocery Checklist**: Dedicated `@media print` stylesheet, **Print** button, and checkbox states persisted in `localStorage`.
  - **Configurable Port**: Honors `--port` CLI flag and `PORT` environment variable (default `4103`).
- **Test Suite (`tests/`)**: `pytest` coverage across unit conversion, recipe parsing, expanded fixture counts, budget enforcement on expanded data, pantry subtraction in grocery lists, `PORT`/`--port` handling, and optimizer/UI checks.

## Running Locally

Start the local web UI server:

```bash
python3 -m nutri_guide.server --port 4103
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
