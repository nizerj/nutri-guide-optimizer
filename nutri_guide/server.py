"""Stdlib http.server serving the Nutri Guide Chrome UI and JSON API."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .catalog import FoodCatalog
from .pantry import PantryInventory
from .planner import DailyTargets, build_greedy_meal_plan
from .recipes import load_recipes

ROOT_DIR = Path(__file__).resolve().parent.parent
FIXTURES_DIR = ROOT_DIR / "fixtures"
STATIC_DIR = ROOT_DIR / "static"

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
        catalog, pantry, recipes = load_fixture_bundle()

        if parsed.path == "/api/state":
            query = parse_qs(parsed.query)
            days = max(1, min(14, int(query.get("days", ["5"])[0])))
            plan = build_greedy_meal_plan(recipes, pantry, catalog, days=days, targets=DailyTargets())
            return self._send_json(
                200,
                {
                    "reference_date": pantry.reference_date.isoformat(),
                    "pantry": pantry.sorted_by_expiry(),
                    "foods_count": len(catalog.all_items()),
                    "recipes_count": len(recipes),
                    "plan_result": plan,
                },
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


def main() -> None:
    server = HTTPServer(("127.0.0.1", 4103), NutriGuideHandler)
    print("nutri-guide listening at http://127.0.0.1:4103")
    server.serve_forever()


if __name__ == "__main__":
    main()
