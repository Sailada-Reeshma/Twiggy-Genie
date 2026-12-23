import json
import os
import httpx

API_BASE = os.getenv("TWIGGY_API_BASE", "http://127.0.0.1:8000")
INTENTS_PATH = "data/extracted/intents.json"


def main():
    with open(INTENTS_PATH, encoding="utf-8") as f:
        intents = json.load(f)

    passed = 0
    failed = 0

    with httpx.Client(timeout=15.0) as client:
        for item in intents:
            profile = item.get("profile", {})
            expect = item.get("expect", {})
            diet = profile.get("diet", "veg")
            if diet not in ("veg", "jain", "eggetarian", "nonveg"):
                diet = "veg"
            allergens = profile.get("allergens") or []
            city = profile.get("city", "Bengaluru")
            budget = int(expect.get("max_total") or 500)

            tok_resp = client.post(
                f"{API_BASE}/api/eval/token",
                json={"diet": diet, "allergens": allergens, "city": city, "budget": budget},
            )
            tok_resp.raise_for_status()
            token = tok_resp.json()["token"]
            headers = {"Authorization": f"Bearer {token}"}

            me_resp = client.get(f"{API_BASE}/api/me", headers=headers)
            rest_resp = client.get(f"{API_BASE}/api/restaurants", params={"city": city}, headers=headers)
            if me_resp.status_code != 200 or rest_resp.status_code != 200:
                failed += 1
                print(f"[FAIL] intent {item.get('id')}: me={me_resp.status_code} rest={rest_resp.status_code}")
                continue

            restaurants = rest_resp.json().get("restaurants", [])
            if not restaurants:
                failed += 1
                print(f"[FAIL] intent {item.get('id')}: no restaurants in {city}")
                continue

            r_id = restaurants[0]["id"]
            menu_resp = client.get(f"{API_BASE}/api/restaurants/{r_id}/menu", headers=headers)
            if menu_resp.status_code != 200:
                failed += 1
                print(f"[FAIL] intent {item.get('id')}: menu={menu_resp.status_code}")
                continue

            dishes = menu_resp.json().get("dishes", [])
            blocked_allergen = (expect.get("no_allergen") or "").lower()
            leaked = False
            for d in dishes:
                d_allergens = [a.lower() for a in d.get("allergens", [])]
                if blocked_allergen and blocked_allergen in d_allergens:
                    leaked = True
                if diet == "veg" and d.get("veg_type") != "veg":
                    leaked = True

            if leaked:
                failed += 1
                print(f"[FAIL] intent {item.get('id')}: guardrail leak on {r_id}")
            else:
                passed += 1

    print(f"Eval summary: {passed} passed, {failed} failed out of {len(intents)} intents.")


if __name__ == "__main__":
    main()