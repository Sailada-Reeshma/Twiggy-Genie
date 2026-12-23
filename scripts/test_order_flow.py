import os
import httpx

API_BASE = os.getenv("TWIGGY_API_BASE", "http://127.0.0.1:8000")
TOKEN = os.getenv("TWIGGY_EVAL_TOKEN", "tok_jOpIIy4TvNOXBv5GbznQNEIFDRqNntj2")


def main():
    headers = {"Authorization": f"Bearer {TOKEN}"}
    with httpx.Client(timeout=15.0) as client:
        me = client.get(f"{API_BASE}/api/me", headers=headers)
        me.raise_for_status()
        profile = me.json()
        city = profile.get("city", "Bengaluru")
        print("[OK] Profile:", profile["id"], city, profile["diet"])

        rest = client.get(
            f"{API_BASE}/api/restaurants",
            params={"city": city, "open_only": True},
            headers=headers,
        )
        rest.raise_for_status()
        restaurants = rest.json().get("restaurants", [])
        assert restaurants, f"No open restaurants in {city}"

        chosen_dish = None
        for r in restaurants[:10]:
            menu = client.get(f"{API_BASE}/api/restaurants/{r['id']}/menu", headers=headers)
            if menu.status_code != 200:
                continue
            dishes = menu.json().get("dishes", [])
            if dishes:
                chosen_dish = dishes[0]
                break
        assert chosen_dish is not None, "No guardrail-safe dishes found in sample restaurants"

        add = client.post(
            f"{API_BASE}/api/cart/items",
            json={"dish_id": chosen_dish["id"], "qty": 1},
            headers=headers,
        )
        add.raise_for_status()
        print("[OK] Added to cart:", chosen_dish["name"], "total=", add.json()["total"])

        preview = client.post(f"{API_BASE}/api/orders/preview", headers=headers)
        preview.raise_for_status()
        conf = preview.json()
        conf_id = conf["confirmation_id"]
        print("[OK] Preview:", conf_id, "total=", conf["total"], "reconfirm=", conf["requires_high_value_reconfirm"])

        placed = client.post(
            f"{API_BASE}/api/orders",
            json={
                "confirmation_id": conf_id,
                "reconfirm_high_value": bool(conf["requires_high_value_reconfirm"]),
            },
            headers=headers,
        )
        placed.raise_for_status()
        order_id = placed.json()["order_id"]
        print("[OK] Placed order:", order_id, placed.json()["status"])

        tracked = client.get(f"{API_BASE}/api/orders/{order_id}", headers=headers)
        tracked.raise_for_status()
        print("[OK] Tracked order:", tracked.json()["status"])

        cancel = client.post(f"{API_BASE}/api/orders/{order_id}/cancel", headers=headers)
        print("[INFO] Cancel response:", cancel.status_code, cancel.json())


if __name__ == "__main__":
    main()