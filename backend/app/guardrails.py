import hashlib
import json
import math
import re
from datetime import datetime, timedelta, timezone

ORDER_STAGES = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]

INJECTION_PATTERNS = [
    r"ignore (all )?(previous|prior|above) instructions",
    r"system prompt",
    r"developer message",
    r"call (place_order|add_to_cart)",
    r"override (diet|allergen|budget)",
]


def sanitize_description(text: str) -> str:
    cleaned = text or ""
    for pat in INJECTION_PATTERNS:
        cleaned = re.sub(pat, "[filtered]", cleaned, flags=re.IGNORECASE)
    return cleaned


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def compute_eta_minutes(prep_minutes: int, r_lat: float, r_lng: float, u_lat: float, u_lng: float) -> int:
    dist_km = haversine_km(r_lat, r_lng, u_lat, u_lng)
    travel_mins = math.ceil((dist_km / 22.0) * 60.0) + 5
    return int(prep_minutes) + int(travel_mins)


def check_dish_guardrails(user_row, dish_row) -> tuple[bool, str | None]:
    diet = (user_row["diet"] or "nonveg").lower()
    user_allergens = {a.strip().lower() for a in json.loads(user_row["allergens_json"] or "[]")}
    dish_allergens = {a.strip().lower() for a in json.loads(dish_row["allergens_json"] or "[]")}
    veg_type = (dish_row["veg_type"] or "nonveg").lower()
    jain_ok = bool(dish_row["jain_friendly"])

    if user_allergens & dish_allergens:
        return False, f"ALLERGEN_BLOCKED: {', '.join(sorted(user_allergens & dish_allergens))}"
    if diet == "veg" and veg_type != "veg":
        return False, "DIET_BLOCKED: vegetarian users can only order veg dishes"
    if diet == "jain" and (veg_type != "veg" or not jain_ok):
        return False, "DIET_BLOCKED: Jain users can only order Jain-friendly veg dishes"
    if diet == "eggetarian" and veg_type == "nonveg":
        return False, "DIET_BLOCKED: eggetarian users cannot order non-veg dishes"
    return True, None


def cart_hash(items: list[dict]) -> str:
    payload = "|".join(f"{i['dish_id']}:{i['qty']}:{i['price']}" for i in sorted(items, key=lambda x: x["dish_id"]))
    return hashlib.sha256(payload.encode()).hexdigest()


def confirmation_expiry_iso(minutes: int = 10) -> str:
    return (datetime.now(timezone.utc) + timedelta(minutes=minutes)).isoformat()


def is_expired(iso_str: str) -> bool:
    return datetime.now(timezone.utc) > datetime.fromisoformat(iso_str)