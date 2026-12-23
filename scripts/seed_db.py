import json
import os
import sys

sys.path.insert(0, os.path.abspath("."))
from backend.app.db import get_conn, init_db

DATA_DIR = "data/extracted"

def main():
    init_db()
    with open(os.path.join(DATA_DIR, "restaurants.json"), encoding="utf-8") as f:
        restaurants = json.load(f)
    with open(os.path.join(DATA_DIR, "dishes.json"), encoding="utf-8") as f:
        dishes = json.load(f)

    with get_conn() as conn:
        for r in restaurants:
            conn.execute(
                """
                INSERT OR REPLACE INTO restaurants
                (id, name, city, cuisine, description, lat, lng, rating, open_hours, is_open, price_band)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    r["id"], r["name"], r["city"], r["cuisine"],
                    r.get("description", ""), float(r["lat"]), float(r["lng"]),
                    float(r["rating"]), r.get("open_hours", "09:00-23:00"),
                    1 if r.get("is_open", True) else 0, int(r.get("price_band", 2)),
                ),
            )
        for d in dishes:
            allergens = d.get("allergens") or []
            if isinstance(allergens, str):
                allergens = [a.strip() for a in allergens.split(";") if a.strip()]
            conn.execute(
                """
                INSERT OR REPLACE INTO dishes
                (id, restaurant_id, name, veg_type, jain_friendly, spice_level, allergens_json, price, prep_minutes, rating)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    d["id"], d["restaurant_id"], d["name"], str(d["veg_type"]).lower(),
                    1 if d.get("jain_friendly", False) else 0, int(d.get("spice_level", 1)),
                    json.dumps([a.lower() for a in allergens]), int(d["price"]),
                    int(d.get("prep_minutes", 15)), float(d.get("rating", 4.0)),
                ),
            )
    print(f"Seeded {len(restaurants)} restaurants and {len(dishes)} dishes.")

if __name__ == "__main__":
    main()