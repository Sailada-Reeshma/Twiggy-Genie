import asyncio
import json
import os
import httpx

API_BASE = os.getenv("TWIGGY_API_BASE", "http://127.0.0.1:8000")
MCP_URL = os.getenv("TWIGGY_MCP_URL", "http://127.0.0.1:8001/mcp")
TOKEN = os.getenv("TWIGGY_EVAL_TOKEN", "tok_jOpIIy4TvNOXBv5GbznQNEIFDRqNntj2")


def check_http_hint(url: str) -> str:
    try:
        with httpx.Client(timeout=3.0) as client:
            r = client.get(url)
            return f"HTTP {r.status_code}"
    except Exception as exc:
        return f"unreachable ({exc})"


async def try_mcp_streamable() -> bool:
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    async with streamable_http_client(MCP_URL) as client_ctx:
        read, write = client_ctx[0], client_ctx[1]
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            print("[OK] MCP tools:", [t.name for t in tools.tools])

            profile = await session.call_tool("get_user_profile", {"token": TOKEN})
            print("[OK] MCP profile:", profile.content)

            restaurants = await session.call_tool(
                "search_restaurants",
                {"token": TOKEN, "city": "Bengaluru", "open_only": True},
            )
            print("[OK] MCP restaurants bytes:", len(json.dumps(restaurants.content, default=str)))
            return True


def verify_api_tools() -> None:
    headers = {"Authorization": f"Bearer {TOKEN}"}
    with httpx.Client(timeout=15.0) as client:
        health = client.get(f"{API_BASE}/health")
        health.raise_for_status()
        print("[OK] /health ->", health.json())

        me = client.get(f"{API_BASE}/api/me", headers=headers)
        me.raise_for_status()
        print("[OK] get_user_profile ->", me.json())

        rest = client.get(
            f"{API_BASE}/api/restaurants",
            params={"city": "Bengaluru", "open_only": True},
            headers=headers,
        )
        rest.raise_for_status()
        restaurants = rest.json().get("restaurants", [])
        print(f"[OK] search_restaurants -> {len(restaurants)} open restaurants")

        if restaurants:
            r_id = restaurants[0]["id"]
            menu = client.get(f"{API_BASE}/api/restaurants/{r_id}/menu", headers=headers)
            menu.raise_for_status()
            dishes = menu.json().get("dishes", [])
            print(f"[OK] get_menu ({r_id}) -> {len(dishes)} safe dishes")

        cart = client.get(f"{API_BASE}/api/cart", headers=headers)
        cart.raise_for_status()
        print("[OK] view_cart ->", cart.json())


async def main() -> None:
    print("API_BASE check:", check_http_hint(f"{API_BASE}/health"))
    print("MCP_URL check :", check_http_hint(MCP_URL))

    try:
        await try_mcp_streamable()
    except Exception as exc:
        print(f"[WARN] MCP streamable HTTP failed: {type(exc).__name__}: {exc}")
        print("[INFO] Falling back to direct API verification of MCP tool backing routes...")
        verify_api_tools()


if __name__ == "__main__":
    asyncio.run(main())