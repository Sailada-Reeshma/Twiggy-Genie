import os
from typing import Optional
import httpx
from mcp.server.fastmcp import FastMCP

API_BASE = os.getenv("TWIGGY_API_BASE", "http://127.0.0.1:8000")

mcp = FastMCP(
    "twiggy-genie-mcp",
    host=os.getenv("MCP_HOST", "127.0.0.1"),
    port=int(os.getenv("MCP_PORT", "8001")),
)


def _headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@mcp.tool()
def get_user_profile(token: str) -> dict:
    """Fetch the authenticated user's profile, city, diet, allergens, and budget."""
    with httpx.Client(timeout=15.0) as client:
        r = client.get(f"{API_BASE}/api/me", headers=_headers(token))
        r.raise_for_status()
        return r.json()


@mcp.tool()
def search_restaurants(
    token: str,
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    open_only: bool = False,
) -> dict:
    """Search restaurants by city, cuisine, and open status."""
    params = {"open_only": open_only}
    if city:
        params["city"] = city
    if cuisine:
        params["cuisine"] = cuisine
    with httpx.Client(timeout=15.0) as client:
        r = client.get(f"{API_BASE}/api/restaurants", params=params, headers=_headers(token))
        r.raise_for_status()
        return r.json()


@mcp.tool()
def get_menu(token: str, restaurant_id: str, max_price: Optional[int] = None) -> dict:
    """Fetch a restaurant's menu filtered by the user's diet/allergens and optional max_price."""
    params = {}
    if max_price is not None:
        params["max_price"] = max_price
    with httpx.Client(timeout=15.0) as client:
        r = client.get(f"{API_BASE}/api/restaurants/{restaurant_id}/menu", params=params, headers=_headers(token))
        r.raise_for_status()
        return r.json()


@mcp.tool()
def add_to_cart(token: str, dish_id: str, qty: int = 1) -> dict:
    """Add a dish to the user's cart after backend diet, allergen, and open-restaurant checks."""
    with httpx.Client(timeout=15.0) as client:
        r = client.post(
            f"{API_BASE}/api/cart/items",
            json={"dish_id": dish_id, "qty": qty},
            headers=_headers(token),
        )
        r.raise_for_status()
        return r.json()


@mcp.tool()
def view_cart(token: str) -> dict:
    """View current cart items, subtotal, delivery fee, and total."""
    with httpx.Client(timeout=15.0) as client:
        r = client.get(f"{API_BASE}/api/cart", headers=_headers(token))
        r.raise_for_status()
        return r.json()


@mcp.tool()
def preview_order(token: str) -> dict:
    """Create a confirmation_id and itemized order preview before placing an order."""
    with httpx.Client(timeout=15.0) as client:
        r = client.post(f"{API_BASE}/api/orders/preview", headers=_headers(token))
        r.raise_for_status()
        return r.json()


@mcp.tool()
def place_order(token: str, confirmation_id: str, reconfirm_high_value: bool = False) -> dict:
    """Place an order using a valid confirmation_id from preview_order."""
    with httpx.Client(timeout=15.0) as client:
        r = client.post(
            f"{API_BASE}/api/orders",
            json={"confirmation_id": confirmation_id, "reconfirm_high_value": reconfirm_high_value},
            headers=_headers(token),
        )
        r.raise_for_status()
        return r.json()


@mcp.tool()
def track_order(token: str, order_id: str) -> dict:
    """Track live order status and progression."""
    with httpx.Client(timeout=15.0) as client:
        r = client.get(f"{API_BASE}/api/orders/{order_id}", headers=_headers(token))
        r.raise_for_status()
        return r.json()


@mcp.tool()
def cancel_order(token: str, order_id: str) -> dict:
    """Cancel an order if it has not yet reached OUT_FOR_DELIVERY or DELIVERED."""
    with httpx.Client(timeout=15.0) as client:
        r = client.post(f"{API_BASE}/api/orders/{order_id}/cancel", headers=_headers(token))
        r.raise_for_status()
        return r.json()


if __name__ == "__main__":
    mcp.run(transport="streamable-http")