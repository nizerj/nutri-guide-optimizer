"""Stdlib http.server serving the Nutri Guide Chrome UI and JSON API."""

from __future__ import annotations

import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
from typing import Mapping, Sequence
from urllib.parse import parse_qs, urlparse

from .catalog import FoodCatalog
from .grocery import build_aisle_shopping_list, suggest_substitutions
from .pantry import PantryInventory
from .planner import DailyTargets, optimize_meal_plan
from .recipes import load_recipes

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
}


def load_fixture_bundle():
    catalog = FoodCatalog.from_json(FIXTURES_DIR / "foods.json")
    pantry = PantryInventory.from_json(FIXTURES_DIR / "pantry.json")
    recipes = load_recipes(FIXTURES_DIR / "recipes.json", catalog)
    return catalog, pantry, recipes


def build_state_payload(
    days: int = 5,
    exclude_allergens: Sequence[str] | None = None,
    dietary_preference: str | None = None,
) -> dict:
    """Compute the full /api/state JSON payload with optimized plan, grocery list, and substitutions."""
    catalog, pantry, recipes = load_fixture_bundle()
    plan = optimize_meal_plan(recipes, pantry, catalog, days=days, targets=DailyTargets())
    shopping_list = build_aisle_shopping_list(plan["required_grams"], pantry, catalog)
    grocery_food_ids = [item["food_id"] for item in shopping_list["items"]]
    all_target_ids = grocery_food_ids + sorted(plan["required_grams"].keys())
    substitutions = suggest_substitutions(
        all_target_ids,
        catalog=catalog,
        pantry=pantry,
        exclude_allergens=exclude_allergens,
        dietary_preference=dietary_preference,
    )
    return {
        "reference_date": pantry.reference_date.isoformat(),
        "pantry": pantry.sorted_by_expiry(),
        "foods_count": len(catalog.all_items()),
        "recipes_count": len(recipes),
        "plan_result": plan,
        "grocery_list": shopping_list,
        "substitutions": substitutions,
    }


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


class NutriGuideHandler(BaseHTTPRequestHandler):
    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)

        if parsed.path == "/api/state":
            query = parse_qs(parsed.query)
            raw_days = query.get("days", ["5"])[0]
            try:
                days = max(1, min(14, int(raw_days)))
            except ValueError:
                return self._send_json(400, {"error": f"Invalid days parameter: {raw_days!r}"})

            raw_allergens = query.get("exclude_allergens", [""])[0]
            exclude_allergens = [a.strip() for a in raw_allergens.split(",") if a.strip()] or None
            dietary_pref = query.get("diet", query.get("dietary_preference", [None]))[0]
            return self._send_json(
                200,
                build_state_payload(
                    days=days,
                    exclude_allergens=exclude_allergens,
                    dietary_preference=dietary_pref,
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

    def log_message(self, format: str, *args) -> None:
        return


def create_server(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> HTTPServer:
    return HTTPServer((host, port), NutriGuideHandler)


def main(argv: Sequence[str] | None = None) -> None:
    host, port = parse_server_args(argv=argv)
    server = create_server(host=host, port=port)
    print(f"nutri-guide listening at http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
