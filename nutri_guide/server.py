"""Stdlib http.server serving the Nutri Guide Chrome UI and JSON API."""

from __future__ import annotations

import argparse
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import math
import os
from pathlib import Path
from typing import Mapping, Sequence
from urllib.parse import parse_qs, urlparse

from .catalog import FoodCatalog
from .grocery import (
    ANIMAL_MEAT_FOODS,
    build_aisle_shopping_list,
    get_aisle_for_food,
    suggest_substitutions,
)
from .pantry import PantryInventory, PantryItem
from .planner import DailyTargets, optimize_meal_plan
from .recipes import Recipe, load_recipes

ROOT_DIR = Path(__file__).resolve().parent.parent
FIXTURES_DIR = ROOT_DIR / "fixtures"
STATIC_DIR = ROOT_DIR / "static"

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 4103

MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
}


def load_fixture_bundle():
    catalog = FoodCatalog.from_json(FIXTURES_DIR / "foods.json")
    pantry = PantryInventory.from_json(FIXTURES_DIR / "pantry.json")
    recipes = load_recipes(FIXTURES_DIR / "recipes.json", catalog)
    return catalog, pantry, recipes


def _classify_expiry_urgency(days_remaining: int) -> str:
    if days_remaining < 0:
        return "expired"
    if days_remaining <= 2:
        return "use_first"
    if days_remaining <= 5:
        return "expiring_soon"
    return "fresh"


def _serialize_targets(targets: DailyTargets) -> dict:
    return {
        "kcal_min": targets.kcal_min,
        "kcal_max": targets.kcal_max,
        "kcal_target": round((targets.kcal_min + targets.kcal_max) / 2.0, 1),
        "protein_g_min": targets.protein_g_min,
        "fiber_g_min": targets.fiber_g_min,
        "sodium_mg_max": targets.sodium_mg_max,
        "iron_mg_min": targets.iron_mg_min,
        "vitamin_c_mg_min": targets.vitamin_c_mg_min,
        "budget_usd_max": targets.budget_usd_max,
    }


def _serialize_pantry(pantry: PantryInventory, catalog: FoodCatalog) -> list[dict]:
    rows = []
    for row in pantry.sorted_by_expiry():
        food = catalog.get(row["food_id"])
        rows.append(
            {
                **row,
                "name": food.name,
                "category": food.category,
                "aisle": get_aisle_for_food(food),
                "urgency": _classify_expiry_urgency(int(row["days_remaining"])),
            }
        )
    return rows


def _serialize_recipes(
    recipes: list[Recipe], pantry: PantryInventory, catalog: FoodCatalog
) -> dict[str, dict]:
    expiring_food_ids: set[str] = set()
    for row in pantry.sorted_by_expiry():
        urgency = _classify_expiry_urgency(int(row["days_remaining"]))
        if urgency in {"use_first", "expiring_soon"} and float(row["grams"]) > 0:
            expiring_food_ids.add(str(row["food_id"]))

    out: dict[str, dict] = {}
    for rec in recipes:
        ingredients_out = []
        expiring_ingredients: list[str] = []
        is_vegetarian = True
        for ing in rec.ingredients:
            food = catalog.get(ing.food_id)
            if ing.food_id in ANIMAL_MEAT_FOODS:
                is_vegetarian = False
            if ing.food_id in expiring_food_ids and food.name not in expiring_ingredients:
                expiring_ingredients.append(food.name)
            ingredients_out.append(
                {
                    "food_id": ing.food_id,
                    "name": food.name,
                    "category": food.category,
                    "aisle": get_aisle_for_food(food),
                    "amount": ing.amount,
                    "unit": ing.unit,
                    "grams": round(ing.grams, 2),
                    "grams_per_serving": round(ing.grams / rec.servings, 2),
                    "density_g_per_ml": food.density_g_per_ml,
                    "pantry_g": round(pantry.available_grams(ing.food_id), 2),
                    "is_expiring": ing.food_id in expiring_food_ids,
                }
            )
        out[rec.id] = {
            "id": rec.id,
            "name": rec.name,
            "meal_slot": rec.meal_slot,
            "servings": rec.servings,
            "prep_minutes": rec.prep_minutes,
            "tags": list(rec.tags),
            "is_vegetarian": is_vegetarian,
            "uses_expiring_items": len(expiring_ingredients) > 0,
            "expiring_ingredients": expiring_ingredients,
            "nutrients_per_serving": rec.nutrients_per_serving,
            "ingredients": ingredients_out,
        }
    return out


def _serialize_catalog_foods(catalog: FoodCatalog) -> list[dict]:
    items = sorted(catalog.all_items(), key=lambda f: f.name)
    return [
        {
            "id": food.id,
            "name": food.name,
            "category": food.category,
            "aisle": get_aisle_for_food(food),
            "kcal": food.kcal,
            "protein_g": food.protein_g,
            "carbs_g": food.carbs_g,
            "fat_g": food.fat_g,
            "fiber_g": food.fiber_g,
            "price_per_100g": food.price_per_100g,
            "density_g_per_ml": food.density_g_per_ml,
        }
        for food in items
    ]


def build_state_payload(
    days: int = 5,
    exclude_allergens: Sequence[str] | None = None,
    dietary_preference: str | None = None,
    targets: DailyTargets | None = None,
    pantry: PantryInventory | None = None,
    catalog: FoodCatalog | None = None,
    recipes: list[Recipe] | None = None,
) -> dict:
    """Compute the full /api/state JSON payload with optimized plan, grocery list, and substitutions."""
    if catalog is None or pantry is None or recipes is None:
        loaded_catalog, loaded_pantry, loaded_recipes = load_fixture_bundle()
        catalog = catalog or loaded_catalog
        pantry = pantry or loaded_pantry
        recipes = recipes or loaded_recipes

    active_targets = targets or DailyTargets()
    plan = optimize_meal_plan(recipes, pantry, catalog, days=days, targets=active_targets)
    shopping_list = build_aisle_shopping_list(plan["required_grams"], pantry, catalog)
    grocery_food_ids = [item["food_id"] for item in shopping_list["items"]]
    recipe_food_ids = [ing.food_id for rec in recipes for ing in rec.ingredients]
    all_target_ids = sorted(
        set(grocery_food_ids) | set(plan["required_grams"].keys()) | set(recipe_food_ids)
    )
    substitutions = suggest_substitutions(
        all_target_ids,
        catalog=catalog,
        pantry=pantry,
        exclude_allergens=exclude_allergens,
        dietary_preference=dietary_preference,
    )
    return {
        "reference_date": pantry.reference_date.isoformat(),
        "days": days,
        "targets": _serialize_targets(active_targets),
        "filters": {
            "exclude_allergens": list(exclude_allergens or []),
            "dietary_preference": dietary_preference,
        },
        "pantry": _serialize_pantry(pantry, catalog),
        "foods": _serialize_catalog_foods(catalog),
        "foods_count": len(catalog.all_items()),
        "recipes_count": len(recipes),
        "recipes": _serialize_recipes(recipes, pantry, catalog),
        "plan_result": plan,
        "grocery_list": shopping_list,
        "substitutions": substitutions,
    }


def _parse_optimize_params(
    payload: dict,
    default_days: int,
    base_targets: DailyTargets,
    default_allergens: Sequence[str] | None = None,
    default_diet: str | None = None,
) -> tuple[int, DailyTargets, list[str] | None, str | None]:
    raw_days = payload.get("days")
    if raw_days is None:
        raw_days = default_days
    if isinstance(raw_days, bool):
        raise ValueError(f"Invalid days value: {raw_days!r}")
    days = int(raw_days)
    if not (1 <= days <= 14):
        raise ValueError(f"days must be between 1 and 14, got {days}")

    if payload.get("kcal_min") is not None or payload.get("kcal_max") is not None:
        kcal_min = float(payload["kcal_min"] if payload.get("kcal_min") is not None else base_targets.kcal_min)
        kcal_max = float(payload["kcal_max"] if payload.get("kcal_max") is not None else base_targets.kcal_max)
    elif payload.get("kcal_target") is not None or payload.get("kcal") is not None:
        kcal_val = float(payload["kcal_target"] if payload.get("kcal_target") is not None else payload["kcal"])
        if not math.isfinite(kcal_val) or kcal_val <= 0:
            raise ValueError(f"kcal_target must be positive, got {kcal_val}")
        kcal_min = max(800.0, round(kcal_val - 250.0, 1))
        kcal_max = round(kcal_val + 250.0, 1)
    else:
        kcal_min = base_targets.kcal_min
        kcal_max = base_targets.kcal_max

    if not (math.isfinite(kcal_min) and math.isfinite(kcal_max)) or kcal_min <= 0 or kcal_max < kcal_min:
        raise ValueError(f"Invalid calorie range: [{kcal_min}, {kcal_max}]")

    def _first_present(keys: tuple[str, ...], fallback: float) -> float:
        for key in keys:
            if key in payload and payload[key] is not None:
                return float(payload[key])
        return fallback

    protein_g_min = _first_present(("protein_g_min", "protein_g", "protein"), base_targets.protein_g_min)
    fiber_g_min = _first_present(("fiber_g_min", "fiber_g", "fiber"), base_targets.fiber_g_min)
    sodium_mg_max = _first_present(("sodium_mg_max", "sodium_mg"), base_targets.sodium_mg_max)
    iron_mg_min = _first_present(("iron_mg_min", "iron_mg"), base_targets.iron_mg_min)
    vitamin_c_mg_min = _first_present(("vitamin_c_mg_min", "vitamin_c_mg"), base_targets.vitamin_c_mg_min)
    budget_usd_max = _first_present(("budget_usd_max", "budget_usd", "budget"), base_targets.budget_usd_max)

    if protein_g_min < 0 or fiber_g_min < 0 or sodium_mg_max < 0 or iron_mg_min < 0 or vitamin_c_mg_min < 0:
        raise ValueError("Nutrient target bounds must be non-negative")
    if budget_usd_max <= 0:
        raise ValueError(f"budget_usd_max must be positive, got {budget_usd_max}")

    targets = DailyTargets(
        kcal_min=kcal_min,
        kcal_max=kcal_max,
        protein_g_min=protein_g_min,
        fiber_g_min=fiber_g_min,
        sodium_mg_max=sodium_mg_max,
        iron_mg_min=iron_mg_min,
        vitamin_c_mg_min=vitamin_c_mg_min,
        budget_usd_max=budget_usd_max,
    )

    if "exclude_allergens" in payload:
        raw_allergens = payload["exclude_allergens"]
        if raw_allergens is None:
            allergens = None
        elif isinstance(raw_allergens, str):
            allergens = [a.strip() for a in raw_allergens.split(",") if a.strip()] or None
        elif isinstance(raw_allergens, list):
            allergens = [str(a).strip() for a in raw_allergens if str(a).strip()] or None
        else:
            raise ValueError("exclude_allergens must be a list or comma-separated string")
    else:
        allergens = list(default_allergens) if default_allergens else None

    if "dietary_preference" in payload or "diet" in payload:
        raw_diet = payload.get("dietary_preference", payload.get("diet"))
        diet = str(raw_diet).strip() if raw_diet else None
        if diet == "":
            diet = None
    else:
        diet = default_diet

    return days, targets, allergens, diet


def _apply_pantry_mutation(payload: dict, pantry: PantryInventory, catalog: FoodCatalog) -> PantryInventory:
    action = str(payload.get("action", "")).strip().lower()
    if not action:
        if "items" in payload:
            action = "replace"
        elif "food_id" in payload:
            action = "add"
        else:
            raise ValueError("Missing 'action' or 'food_id' in pantry request")

    if action == "reset":
        fresh = PantryInventory.from_json(FIXTURES_DIR / "pantry.json")
        pantry.items = fresh.items
        pantry.reference_date = fresh.reference_date
        return pantry

    if action == "replace":
        raw_items = payload.get("items")
        if not isinstance(raw_items, list):
            raise ValueError("'items' must be a list for replace action")
        new_items: list[PantryItem] = []
        for entry in raw_items:
            if not isinstance(entry, dict):
                raise ValueError("Each pantry item must be an object")
            food_id = str(entry.get("food_id", "")).strip()
            catalog.get(food_id)
            grams = float(entry["grams"])
            if not math.isfinite(grams) or grams < 0:
                raise ValueError(f"grams must be non-negative, got {grams}")
            expires_on = date.fromisoformat(str(entry["expires_on"]).strip())
            if grams > 0:
                new_items.append(PantryItem(food_id=food_id, grams=round(grams, 2), expires_on=expires_on))
        pantry.items = new_items
        return pantry

    if action == "add":
        food_id = str(payload.get("food_id", "")).strip()
        catalog.get(food_id)
        grams = float(payload["grams"])
        if not math.isfinite(grams) or grams <= 0:
            raise ValueError(f"grams must be positive when adding a pantry item, got {grams}")
        expires_on = date.fromisoformat(str(payload["expires_on"]).strip())
        for existing in pantry.items:
            if existing.food_id == food_id and existing.expires_on == expires_on:
                existing.grams = round(existing.grams + grams, 2)
                return pantry
        pantry.items.append(PantryItem(food_id=food_id, grams=round(grams, 2), expires_on=expires_on))
        return pantry

    if action == "update":
        target_item: PantryItem | None = None
        if "food_id" in payload:
            food_id = str(payload["food_id"]).strip()
            catalog.get(food_id)
            orig_exp_raw = payload.get("original_expires_on", payload.get("expires_on"))
            if orig_exp_raw is not None:
                orig_exp = date.fromisoformat(str(orig_exp_raw).strip())
                for item in pantry.items:
                    if item.food_id == food_id and item.expires_on == orig_exp:
                        target_item = item
                        break
            else:
                for item in pantry.items:
                    if item.food_id == food_id:
                        target_item = item
                        break
        elif "index" in payload:
            idx = int(payload["index"])
            sorted_items = sorted(pantry.items, key=lambda x: (x.expires_on, x.food_id))
            if 0 <= idx < len(sorted_items):
                target_item = sorted_items[idx]
        else:
            raise ValueError("update requires 'food_id' or 'index'")

        if target_item is None:
            raise LookupError("Matching pantry item not found")

        if "grams" in payload:
            new_grams = float(payload["grams"])
            if not math.isfinite(new_grams) or new_grams < 0:
                raise ValueError(f"grams must be non-negative, got {new_grams}")
            if new_grams == 0:
                pantry.items = [item for item in pantry.items if item is not target_item]
                return pantry
            target_item.grams = round(new_grams, 2)

        if "new_expires_on" in payload and payload["new_expires_on"]:
            target_item.expires_on = date.fromisoformat(str(payload["new_expires_on"]).strip())
        return pantry

    if action == "remove":
        food_id = str(payload.get("food_id", "")).strip()
        if not food_id:
            raise ValueError("remove requires 'food_id'")
        exp_raw = payload.get("expires_on")
        before_count = len(pantry.items)
        if exp_raw is not None:
            exp_date = date.fromisoformat(str(exp_raw).strip())
            pantry.items = [
                item for item in pantry.items if not (item.food_id == food_id and item.expires_on == exp_date)
            ]
        else:
            pantry.items = [item for item in pantry.items if item.food_id != food_id]
        if len(pantry.items) == before_count:
            raise LookupError("Matching pantry item not found")
        return pantry

    raise ValueError(f"Unsupported pantry action: {action!r}")


def parse_server_args(
    argv: Sequence[str] | None = None,
    environ: Mapping[str, str] | None = None,
    default_host: str = DEFAULT_HOST,
    default_port: int = DEFAULT_PORT,
) -> tuple[str, int]:
    """Resolve ``(host, port)`` from CLI flags (--host, --port) and environment (HOST, PORT)."""
    env = os.environ if environ is None else environ
    parser = argparse.ArgumentParser(description="Run the Nutri Guide HTTP server.")
    parser.add_argument("--host", default=None, help=f"Bind host (default: {default_host})")
    parser.add_argument("-p", "--port", type=int, default=None, help=f"Listen port (default: {default_port})")
    args = parser.parse_args(list(argv) if argv is not None else None)

    host = args.host or env.get("HOST") or default_host

    if args.port is not None:
        port = args.port
    elif env.get("PORT", "").strip():
        raw_port = env["PORT"].strip()
        try:
            port = int(raw_port)
        except ValueError as exc:
            raise ValueError(f"Invalid PORT environment variable: {raw_port!r}") from exc
    else:
        port = default_port

    if not (1 <= port <= 65535):
        raise ValueError(f"Port must be between 1 and 65535, got {port}")

    return host, port


def resolve_server_port(
    argv: Sequence[str] | None = None,
    environ: Mapping[str, str] | None = None,
    default_port: int = DEFAULT_PORT,
) -> int:
    """Resolve the listen port from --port CLI flag, PORT env var, or default."""
    _, port = parse_server_args(argv=argv, environ=environ, default_port=default_port)
    return port


class NutriGuideServer(HTTPServer):
    """HTTPServer holding live in-memory pantry, catalog, recipes, and optimizer targets."""

    def __init__(self, server_address: tuple[str, int], RequestHandlerClass: type[BaseHTTPRequestHandler]):
        super().__init__(server_address, RequestHandlerClass)
        self.catalog, self.pantry, self.recipes = load_fixture_bundle()
        self.current_days: int = 7
        self.current_targets: DailyTargets = DailyTargets()
        self.exclude_allergens: list[str] | None = None
        self.dietary_preference: str | None = None


class NutriGuideHandler(BaseHTTPRequestHandler):
    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict:
        raw_len = self.headers.get("Content-Length", "0")
        try:
            length = int(raw_len)
        except ValueError as exc:
            raise ValueError(f"Invalid Content-Length header: {raw_len!r}") from exc
        if length < 0 or length > 1_048_576:
            raise ValueError(f"Invalid request payload size: {length}")
        body_bytes = self.rfile.read(length) if length > 0 else b"{}"
        try:
            parsed = json.loads(body_bytes.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError(f"Invalid JSON body: {exc}") from exc
        if not isinstance(parsed, dict):
            raise ValueError("Request JSON body must be an object")
        return parsed

    def _get_server_bundle(self):
        if hasattr(self.server, "pantry") and hasattr(self.server, "catalog") and hasattr(self.server, "recipes"):
            return self.server.catalog, self.server.pantry, self.server.recipes
        return load_fixture_bundle()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)

        if parsed.path == "/api/state":
            query = parse_qs(parsed.query)
            default_days = str(getattr(self.server, "current_days", 5))
            raw_days = query.get("days", [default_days])[0]
            try:
                days = max(1, min(14, int(raw_days)))
            except ValueError:
                return self._send_json(400, {"error": f"Invalid days parameter: {raw_days!r}"})

            raw_allergens = query.get("exclude_allergens", [""])[0]
            exclude_allergens = [a.strip() for a in raw_allergens.split(",") if a.strip()] or getattr(
                self.server, "exclude_allergens", None
            )
            dietary_pref = query.get("diet", query.get("dietary_preference", [None]))[0] or getattr(
                self.server, "dietary_preference", None
            )
            catalog, pantry, recipes = self._get_server_bundle()
            targets = getattr(self.server, "current_targets", DailyTargets())
            return self._send_json(
                200,
                build_state_payload(
                    days=days,
                    exclude_allergens=exclude_allergens,
                    dietary_preference=dietary_pref,
                    targets=targets,
                    pantry=pantry,
                    catalog=catalog,
                    recipes=recipes,
                ),
            )

        rel = "index.html" if parsed.path == "/" else parsed.path.lstrip("/")
        target = (STATIC_DIR / rel).resolve()
        if not str(target).startswith(str(STATIC_DIR.resolve())) or not target.is_file():
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"Not found")
            return

        data = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", MIME_TYPES.get(target.suffix, "application/octet-stream"))
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        try:
            body = self._read_json_body()
        except ValueError as exc:
            return self._send_json(400, {"error": str(exc)})

        catalog, pantry, recipes = self._get_server_bundle()
        base_days = getattr(self.server, "current_days", 7)
        base_targets = getattr(self.server, "current_targets", DailyTargets())
        base_allergens = getattr(self.server, "exclude_allergens", None)
        base_diet = getattr(self.server, "dietary_preference", None)

        if parsed.path == "/api/optimize":
            try:
                days, targets, allergens, diet = _parse_optimize_params(
                    body,
                    default_days=base_days,
                    base_targets=base_targets,
                    default_allergens=base_allergens,
                    default_diet=base_diet,
                )
            except (TypeError, ValueError, KeyError) as exc:
                return self._send_json(400, {"error": str(exc)})

            if hasattr(self.server, "current_targets"):
                self.server.current_days = days
                self.server.current_targets = targets
                self.server.exclude_allergens = allergens
                self.server.dietary_preference = diet

            return self._send_json(
                200,
                build_state_payload(
                    days=days,
                    exclude_allergens=allergens,
                    dietary_preference=diet,
                    targets=targets,
                    pantry=pantry,
                    catalog=catalog,
                    recipes=recipes,
                ),
            )

        if parsed.path == "/api/pantry":
            try:
                _apply_pantry_mutation(body, pantry, catalog)
            except LookupError as exc:
                return self._send_json(404, {"error": str(exc)})
            except (TypeError, ValueError, KeyError) as exc:
                return self._send_json(400, {"error": str(exc)})

            try:
                days, targets, allergens, diet = _parse_optimize_params(
                    body,
                    default_days=base_days,
                    base_targets=base_targets,
                    default_allergens=base_allergens,
                    default_diet=base_diet,
                )
            except (TypeError, ValueError, KeyError) as exc:
                return self._send_json(400, {"error": str(exc)})

            if hasattr(self.server, "current_targets"):
                self.server.current_days = days
                self.server.current_targets = targets
                self.server.exclude_allergens = allergens
                self.server.dietary_preference = diet

            return self._send_json(
                200,
                build_state_payload(
                    days=days,
                    exclude_allergens=allergens,
                    dietary_preference=diet,
                    targets=targets,
                    pantry=pantry,
                    catalog=catalog,
                    recipes=recipes,
                ),
            )

        return self._send_json(404, {"error": f"Unknown endpoint: {parsed.path}"})

    def log_message(self, format: str, *args) -> None:
        return


def create_server(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> HTTPServer:
    return NutriGuideServer((host, port), NutriGuideHandler)


def main(argv: Sequence[str] | None = None) -> None:
    host, port = parse_server_args(argv=argv)
    server = create_server(host=host, port=port)
    print(f"nutri-guide listening at http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
