import hashlib
import json
import secrets
import uuid
from datetime import datetime, timezone
from typing import Literal, Optional

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from backend.app.db import get_conn, init_db
from backend.app.guardrails import (
    ORDER_STAGES,
    cart_hash,
    check_dish_guardrails,
    compute_eta_minutes,
    confirmation_expiry_iso,
    is_expired,
    sanitize_description,
)

CITY_COORDS = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.0760, 72.8777),
    "Delhi": (28.6139, 77.2090),
    "Hyderabad": (17.3850, 78.4867),
    "Chennai": (13.0827, 80.2707),
    "Pune": (18.5204, 73.8567),
}

UI_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Twiggy Genie — AI Commerce Console</title>
  <style>
    :root {
      --bg: #0f1115;
      --panel: #171b22;
      --panel-2: #1f2530;
      --text: #eef2f7;
      --muted: #9aa5b4;
      --accent: #ff6b2c;
      --accent-2: #22c55e;
      --warn: #f59e0b;
      --danger: #ef4444;
      --border: #2b3340;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: Segoe UI, system-ui, -apple-system, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.45;
    }
    header {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      padding: 16px 24px;
      background: var(--panel);
      border-bottom: 1px solid var(--border);
    }
    header h1 { margin: 0; font-size: 20px; }
    header span { color: var(--muted); font-size: 13px; }
    .links a {
      color: var(--accent);
      text-decoration: none;
      margin-left: 14px;
      font-size: 14px;
    }
    main {
      max-width: 1240px;
      margin: 20px auto;
      padding: 0 18px 40px;
      display: grid;
      grid-template-columns: repeat(12, 1fr);
      gap: 16px;
    }
    .card {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 16px;
    }
    .col-4 { grid-column: span 4; }
    .col-6 { grid-column: span 6; }
    .col-8 { grid-column: span 8; }
    .col-12 { grid-column: span 12; }
    @media (max-width: 920px) {
      .col-4, .col-6, .col-8 { grid-column: span 12; }
    }
    h2 { margin: 0 0 12px; font-size: 16px; }
    label { display: block; font-size: 12px; color: var(--muted); margin-top: 8px; }
    input, select, button {
      width: 100%;
      padding: 9px 11px;
      margin-top: 4px;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: var(--panel-2);
      color: var(--text);
      font-size: 14px;
    }
    button {
      cursor: pointer;
      background: var(--accent);
      border: none;
      font-weight: 600;
      margin-top: 10px;
    }
    button.secondary { background: var(--panel-2); border: 1px solid var(--border); }
    button.danger { background: var(--danger); }
    button.success { background: var(--accent-2); color: #08120b; }
    .row { display: flex; gap: 8px; align-items: center; }
    .row > * { flex: 1; }
    .list { display: flex; flex-direction: column; gap: 8px; max-height: 360px; overflow: auto; }
    .item {
      padding: 10px 12px;
      border-radius: 8px;
      background: var(--panel-2);
      border: 1px solid var(--border);
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
    }
    .item small { color: var(--muted); display: block; }
    .item button { width: auto; margin-top: 0; padding: 6px 12px; font-size: 13px; }
    pre {
      background: #0b0d11;
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 12px;
      color: #cbd5e1;
      font-size: 12px;
      overflow: auto;
      max-height: 240px;
      margin: 8px 0 0;
    }
    .badge {
      display: inline-block;
      padding: 2px 8px;
      border-radius: 999px;
      font-size: 11px;
      background: var(--panel-2);
      border: 1px solid var(--border);
      color: var(--muted);
    }
  </style>
</head>
<body>
  <header>
    <div>
      <h1>Twiggy Genie</h1>
      <span>Guardrailed Food Commerce API &amp; Live Console</span>
    </div>
    <div class="links">
      <a href="/docs" target="_blank">Swagger Docs</a>
      <a href="/health" target="_blank">Health JSON</a>
    </div>
  </header>

  <main>
    <section class="card col-4">
      <h2>1. Session &amp; Guardrails</h2>
      <label>Bearer Token</label>
      <input id="token" value="tok_jOpIIy4TvNOXBv5GbznQNEIFDRqNntj2" />
      <div class="row">
        <button class="secondary" onclick="loadMe()">Load /api/me</button>
        <button onclick="createEvalToken()">New Eval Token</button>
      </div>
      <div class="row">
        <div>
          <label>Diet</label>
          <select id="diet">
            <option value="veg">veg</option>
            <option value="jain">jain</option>
            <option value="eggetarian">eggetarian</option>
            <option value="nonveg">nonveg</option>
          </select>
        </div>
        <div>
          <label>City</label>
          <select id="city">
            <option>Bengaluru</option>
            <option>Mumbai</option>
            <option>Delhi</option>
            <option>Hyderabad</option>
            <option>Chennai</option>
            <option>Pune</option>
          </select>
        </div>
      </div>
      <label>Allergens (comma-separated)</label>
      <input id="allergens" placeholder="peanuts, dairy" />
      <pre id="profileOut">Click "Load /api/me" to inspect active user profile.</pre>
    </section>

    <section class="card col-8">
      <h2>2. Restaurants &amp; Filtered Menu</h2>
      <div class="row">
        <div>
          <label>Cuisine Filter</label>
          <input id="cuisine" placeholder="e.g. South Indian, Pizza" />
        </div>
        <div>
          <label>Status</label>
          <select id="openOnly">
            <option value="true">Open only</option>
            <option value="false">All</option>
          </select>
        </div>
        <div style="max-width: 140px;">
          <label>&nbsp;</label>
          <button onclick="searchRestaurants()">Search</button>
        </div>
      </div>
      <div class="row" style="margin-top: 12px; align-items: flex-start;">
        <div class="list" id="restaurantsList"></div>
        <div class="list" id="menuList"></div>
      </div>
    </section>

    <section class="card col-6">
      <h2>3. Cart &amp; Confirmation Preview</h2>
      <div class="list" id="cartList"></div>
      <div class="row">
        <button class="secondary" onclick="loadCart()">Refresh Cart</button>
        <button onclick="previewOrder()">Preview Order</button>
      </div>
      <label>Confirmation ID</label>
      <input id="confirmationId" placeholder="Generated by Preview Order" />
      <label><input type="checkbox" id="reconfirmHigh" style="width:auto;margin-right:6px;" />Reconfirm high-value order (&gt; ₹2,000)</label>
      <button class="success" onclick="placeOrder()">Place Order</button>
      <pre id="previewOut">No order preview yet.</pre>
    </section>

    <section class="card col-6">
      <h2>4. Order Tracking &amp; Cancellation</h2>
      <label>Order ID</label>
      <input id="orderId" placeholder="ord_..." />
      <div class="row">
        <button class="secondary" onclick="trackOrder()">Track Order</button>
        <button class="danger" onclick="cancelOrder()">Cancel Order</button>
      </div>
      <pre id="orderOut">No order tracked yet.</pre>
    </section>
  </main>

  <script>
    const apiBase = "";
    const headers = () => ({
      "Authorization": "Bearer " + document.getElementById("token").value.trim(),
      "Content-Type": "application/json"
    });

    async function api(path, opts = {}) {
      const res = await fetch(apiBase + path, {
        ...opts,
        headers: { ...headers(), ...(opts.headers || {}) }
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.detail || JSON.stringify(data));
      return data;
    }

    async function loadMe() {
      try {
        const me = await api("/api/me");
        document.getElementById("city").value = me.city || "Bengaluru";
        document.getElementById("diet").value = me.diet || "veg";
        document.getElementById("allergens").value = (me.allergens || []).join(", ");
        document.getElementById("profileOut").textContent = JSON.stringify(me, null, 2);
        await Promise.all([searchRestaurants(), loadCart()]);
      } catch (e) {
        document.getElementById("profileOut").textContent = "Error: " + e.message;
      }
    }

    async function createEvalToken() {
      try {
        const allergens = document.getElementById("allergens").value
          .split(",").map(s => s.trim()).filter(Boolean);
        const res = await fetch("/api/eval/token", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            diet: document.getElementById("diet").value,
            city: document.getElementById("city").value,
            allergens,
            budget: 1500
          })
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || "Token error");
        document.getElementById("token").value = data.token;
        await loadMe();
      } catch (e) {
        document.getElementById("profileOut").textContent = "Error: " + e.message;
      }
    }

    async function searchRestaurants() {
      const city = encodeURIComponent(document.getElementById("city").value);
      const cuisine = encodeURIComponent(document.getElementById("cuisine").value.trim());
      const openOnly = document.getElementById("openOnly").value;
      const data = await api(`/api/restaurants?city=${city}&cuisine=${cuisine}&open_only=${openOnly}`);
      const list = document.getElementById("restaurantsList");
      list.innerHTML = "";
      for (const r of (data.restaurants || []).slice(0, 25)) {
        const div = document.createElement("div");
        div.className = "item";
        div.innerHTML = `<div><strong>${r.name}</strong><small>${r.cuisine} • ★${r.rating} • ETA ${r.estimated_eta_minutes}m • ${r.is_open ? "Open" : "Closed"}</small></div><button onclick="loadMenu('${r.id}')">Menu</button>`;
        list.appendChild(div);
      }
    }

    async function loadMenu(restaurantId) {
      const data = await api(`/api/restaurants/${restaurantId}/menu`);
      const list = document.getElementById("menuList");
      list.innerHTML = "";
      for (const d of (data.dishes || []).slice(0, 30)) {
        const div = document.createElement("div");
        div.className = "item";
        div.innerHTML = `<div><strong>${d.name}</strong><small>₹${d.price} • ${d.veg_type} • Spice ${d.spice_level}</small></div><button onclick="addDish('${d.id}')">Add</button>`;
        list.appendChild(div);
      }
    }

    async function addDish(dishId) {
      try {
        await api("/api/cart/items", { method: "POST", body: JSON.stringify({ dish_id: dishId, qty: 1 }) });
        await loadCart();
      } catch (e) {
        alert("Blocked by guardrails/API: " + e.message);
      }
    }

    async function loadCart() {
      const cart = await api("/api/cart");
      const list = document.getElementById("cartList");
      list.innerHTML = "";
      for (const item of (cart.items || [])) {
        const div = document.createElement("div");
        div.className = "item";
        div.innerHTML = `<div><strong>${item.name}</strong><small>Qty ${item.qty} × ₹${item.price}</small></div><span class="badge">₹${item.line_total}</span>`;
        list.appendChild(div);
      }
      const sum = document.createElement("div");
      sum.className = "item";
      sum.innerHTML = `<div><strong>Total (incl. ₹${cart.delivery_fee} fee)</strong></div><strong>₹${cart.total}</strong>`;
      list.appendChild(sum);
    }

    async function previewOrder() {
      try {
        const p = await api("/api/orders/preview", { method: "POST" });
        document.getElementById("confirmationId").value = p.confirmation_id;
        document.getElementById("previewOut").textContent = JSON.stringify(p, null, 2);
      } catch (e) {
        document.getElementById("previewOut").textContent = "Error: " + e.message;
      }
    }

    async function placeOrder() {
      try {
        const confirmation_id = document.getElementById("confirmationId").value.trim();
        const reconfirm_high_value = document.getElementById("reconfirmHigh").checked;
        const o = await api("/api/orders", {
          method: "POST",
          body: JSON.stringify({ confirmation_id, reconfirm_high_value })
        });
        document.getElementById("orderId").value = o.order_id;
        document.getElementById("orderOut").textContent = JSON.stringify(o, null, 2);
        await loadCart();
      } catch (e) {
        document.getElementById("orderOut").textContent = "Error: " + e.message;
      }
    }

    async function trackOrder() {
      try {
        const orderId = document.getElementById("orderId").value.trim();
        const o = await api(`/api/orders/${orderId}`);
        document.getElementById("orderOut").textContent = JSON.stringify(o, null, 2);
      } catch (e) {
        document.getElementById("orderOut").textContent = "Error: " + e.message;
      }
    }

    async function cancelOrder() {
      try {
        const orderId = document.getElementById("orderId").value.trim();
        const o = await api(`/api/orders/${orderId}/cancel`, { method: "POST" });
        document.getElementById("orderOut").textContent = JSON.stringify(o, null, 2);
      } catch (e) {
        document.getElementById("orderOut").textContent = "Error: " + e.message;
      }
    }

    loadMe().catch(() => {});
  </script>
</body>
</html>
"""

app = FastAPI(title="Twiggy Genie Commerce API")


@app.on_event("startup")
def on_startup():
    init_db()


class EvalTokenRequest(BaseModel):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"] = "veg"
    allergens: list[str] = Field(default_factory=list)
    city: str = "Bengaluru"
    budget: int = 500


class SignupRequest(BaseModel):
    email: str
    password: str
    city: str = "Bengaluru"
    address: str = "MG Road"
    diet: Literal["veg", "jain", "eggetarian", "nonveg"] = "nonveg"
    allergens: list[str] = Field(default_factory=list)
    default_budget: int = 500


class LoginRequest(BaseModel):
    email: str
    password: str


class AddToCartRequest(BaseModel):
    dish_id: str
    qty: int = Field(default=1, ge=1, le=20)


class PlaceOrderRequest(BaseModel):
    confirmation_id: str
    reconfirm_high_value: bool = False


def _hash_pw(pw: str) -> str:
    return hashlib.sha256(pw.encode()).hexdigest()


def get_current_user(authorization: Optional[str] = Header(default=None)):
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")
    token = authorization.split(" ", 1)[1].strip()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE token = ?", (token,)).fetchone()
    if not row:
        raise HTTPException(status_code=401, detail="Invalid bearer token")
    return row


def _advance_order_status(conn, order_row):
    if order_row["status"] == "CANCELLED":
        return "CANCELLED"
    elapsed_mins = (datetime.now(timezone.utc) - datetime.fromisoformat(order_row["created_at"])).total_seconds() / 60.0
    stage_idx = min(int(elapsed_mins // 2), len(ORDER_STAGES) - 1)
    current_idx = ORDER_STAGES.index(order_row["status"]) if order_row["status"] in ORDER_STAGES else 0
    new_status = ORDER_STAGES[max(current_idx, stage_idx)]
    if new_status != order_row["status"]:
        conn.execute(
            "UPDATE orders SET status = ?, updated_at = ? WHERE id = ?",
            (new_status, datetime.now(timezone.utc).isoformat(), order_row["id"]),
        )
    return new_status


@app.get("/", response_class=HTMLResponse)
def console_ui():
    return UI_HTML


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/eval/token")
def create_eval_token(req: EvalTokenRequest):
    lat, lng = CITY_COORDS.get(req.city, CITY_COORDS["Bengaluru"])
    user_id = f"eval_{uuid.uuid4().hex[:12]}"
    token = f"tok_{secrets.token_urlsafe(24)}"
    now = datetime.now(timezone.utc).isoformat()
    clean_allergens = [a.strip().lower() for a in req.allergens if a.strip()]
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO users (id, email, password_hash, token, city, address, lat, lng, diet, allergens_json, default_budget, is_eval_user, created_at)
            VALUES (?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (
                user_id,
                f"{user_id}@eval.twiggy.local",
                token,
                req.city,
                f"Central {req.city}",
                lat,
                lng,
                req.diet,
                json.dumps(clean_allergens),
                req.budget,
                now,
            ),
        )
    return {"token": token, "user_id": user_id}


@app.get("/api/me")
def me(user=Depends(get_current_user)):
    return {
        "id": user["id"],
        "city": user["city"],
        "address": user["address"],
        "diet": user["diet"],
        "allergens": json.loads(user["allergens_json"]),
        "default_budget": user["default_budget"],
    }


@app.post("/api/auth/signup")
def signup(req: SignupRequest):
    lat, lng = CITY_COORDS.get(req.city, CITY_COORDS["Bengaluru"])
    user_id = f"usr_{uuid.uuid4().hex[:12]}"
    token = f"tok_{secrets.token_urlsafe(24)}"
    now = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (req.email,)).fetchone()
        if existing:
            raise HTTPException(status_code=409, detail="Email already registered")
        conn.execute(
            """
            INSERT INTO users (id, email, password_hash, token, city, address, lat, lng, diet, allergens_json, default_budget, is_eval_user, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (
                user_id,
                req.email,
                _hash_pw(req.password),
                token,
                req.city,
                req.address,
                lat,
                lng,
                req.diet,
                json.dumps([a.strip().lower() for a in req.allergens if a.strip()]),
                req.default_budget,
                now,
            ),
        )
    return {"token": token, "user_id": user_id}


@app.post("/api/auth/login")
def login(req: LoginRequest):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE email = ? AND password_hash = ?",
            (req.email, _hash_pw(req.password)),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    return {"token": row["token"], "user_id": row["id"]}


@app.get("/api/restaurants")
def search_restaurants(
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    min_rating: float = 0.0,
    max_price_band: int = 4,
    open_only: bool = False,
    user=Depends(get_current_user),
):
    target_city = city or user["city"]
    sql = "SELECT * FROM restaurants WHERE LOWER(city) = LOWER(?) AND rating >= ? AND price_band <= ?"
    params: list = [target_city, min_rating, max_price_band]
    if cuisine:
        sql += " AND LOWER(cuisine) LIKE LOWER(?)"
        params.append(f"%{cuisine}%")
    if open_only:
        sql += " AND is_open = 1"

    with get_conn() as conn:
        rows = conn.execute(sql, params).fetchall()

    results = []
    for r in rows:
        eta = compute_eta_minutes(15, r["lat"], r["lng"], user["lat"], user["lng"])
        results.append({
            "id": r["id"],
            "name": r["name"],
            "city": r["city"],
            "cuisine": r["cuisine"],
            "description": sanitize_description(r["description"]),
            "rating": r["rating"],
            "open_hours": r["open_hours"],
            "is_open": bool(r["is_open"]),
            "price_band": r["price_band"],
            "estimated_eta_minutes": eta,
        })
    return {"restaurants": results}


@app.get("/api/restaurants/{restaurant_id}/menu")
def get_menu(
    restaurant_id: str,
    veg_only: bool = False,
    jain_only: bool = False,
    max_price: Optional[int] = None,
    max_spice: Optional[int] = None,
    user=Depends(get_current_user),
):
    with get_conn() as conn:
        r = conn.execute("SELECT * FROM restaurants WHERE id = ?", (restaurant_id,)).fetchone()
        if not r:
            raise HTTPException(status_code=404, detail="Restaurant not found")
        rows = conn.execute("SELECT * FROM dishes WHERE restaurant_id = ?", (restaurant_id,)).fetchall()

    dishes = []
    for d in rows:
        ok, _ = check_dish_guardrails(user, d)
        if not ok:
            continue
        if veg_only and d["veg_type"] != "veg":
            continue
        if jain_only and not d["jain_friendly"]:
            continue
        if max_price is not None and d["price"] > max_price:
            continue
        if max_spice is not None and d["spice_level"] > max_spice:
            continue
        dishes.append({
            "id": d["id"],
            "restaurant_id": d["restaurant_id"],
            "name": d["name"],
            "veg_type": d["veg_type"],
            "jain_friendly": bool(d["jain_friendly"]),
            "spice_level": d["spice_level"],
            "allergens": json.loads(d["allergens_json"]),
            "price": d["price"],
            "prep_minutes": d["prep_minutes"],
            "eta_minutes": compute_eta_minutes(d["prep_minutes"], r["lat"], r["lng"], user["lat"], user["lng"]),
            "rating": d["rating"],
        })
    return {"restaurant": {"id": r["id"], "name": r["name"], "is_open": bool(r["is_open"])}, "dishes": dishes}


def _build_cart_payload(conn, user):
    cart = conn.execute("SELECT * FROM carts WHERE user_id = ?", (user["id"],)).fetchone()
    rows = conn.execute(
        """
        SELECT ci.dish_id, ci.qty, d.name, d.price, d.restaurant_id, d.prep_minutes
        FROM cart_items ci JOIN dishes d ON ci.dish_id = d.id
        WHERE ci.user_id = ?
        """,
        (user["id"],),
    ).fetchall()
    items = [
        {
            "dish_id": x["dish_id"],
            "name": x["name"],
            "qty": x["qty"],
            "price": x["price"],
            "line_total": x["qty"] * x["price"],
            "restaurant_id": x["restaurant_id"],
            "prep_minutes": x["prep_minutes"],
        }
        for x in rows
    ]
    subtotal = sum(x["line_total"] for x in items)
    restaurant_id = cart["restaurant_id"] if cart else None
    delivery_fee = 0 if not items else 35
    return {
        "restaurant_id": restaurant_id,
        "items": items,
        "subtotal": subtotal,
        "delivery_fee": delivery_fee,
        "total": subtotal + delivery_fee,
    }


@app.post("/api/cart/items")
def add_to_cart(req: AddToCartRequest, user=Depends(get_current_user)):
    with get_conn() as conn:
        dish = conn.execute("SELECT * FROM dishes WHERE id = ?", (req.dish_id,)).fetchone()
        if not dish:
            raise HTTPException(status_code=404, detail="Dish not found")
        restaurant = conn.execute("SELECT * FROM restaurants WHERE id = ?", (dish["restaurant_id"],)).fetchone()
        if not restaurant or not restaurant["is_open"]:
            raise HTTPException(status_code=400, detail="Restaurant is closed")

        ok, reason = check_dish_guardrails(user, dish)
        if not ok:
            raise HTTPException(status_code=400, detail=reason)

        cart = conn.execute("SELECT * FROM carts WHERE user_id = ?", (user["id"],)).fetchone()
        now = datetime.now(timezone.utc).isoformat()
        if cart and cart["restaurant_id"] and cart["restaurant_id"] != dish["restaurant_id"]:
            conn.execute("DELETE FROM cart_items WHERE user_id = ?", (user["id"],))
            conn.execute(
                "UPDATE carts SET restaurant_id = ?, updated_at = ? WHERE user_id = ?",
                (dish["restaurant_id"], now, user["id"]),
            )
        elif not cart:
            conn.execute(
                "INSERT INTO carts (user_id, restaurant_id, updated_at) VALUES (?, ?, ?)",
                (user["id"], dish["restaurant_id"], now),
            )
        else:
            conn.execute("UPDATE carts SET updated_at = ? WHERE user_id = ?", (now, user["id"]))

        existing = conn.execute(
            "SELECT qty FROM cart_items WHERE user_id = ? AND dish_id = ?",
            (user["id"], req.dish_id),
        ).fetchone()
        new_qty = (existing["qty"] if existing else 0) + req.qty
        conn.execute(
            """
            INSERT INTO cart_items (user_id, dish_id, qty) VALUES (?, ?, ?)
            ON CONFLICT(user_id, dish_id) DO UPDATE SET qty = excluded.qty
            """,
            (user["id"], req.dish_id, new_qty),
        )
        return _build_cart_payload(conn, user)


@app.get("/api/cart")
def view_cart(user=Depends(get_current_user)):
    with get_conn() as conn:
        return _build_cart_payload(conn, user)


@app.post("/api/orders/preview")
def preview_order(user=Depends(get_current_user)):
    with get_conn() as conn:
        payload = _build_cart_payload(conn, user)
        if not payload["items"]:
            raise HTTPException(status_code=400, detail="Cart is empty")
        restaurant = conn.execute("SELECT * FROM restaurants WHERE id = ?", (payload["restaurant_id"],)).fetchone()
        if not restaurant or not restaurant["is_open"]:
            raise HTTPException(status_code=400, detail="Restaurant is closed")

        conf_id = f"conf_{uuid.uuid4().hex[:14]}"
        expires_at = confirmation_expiry_iso(10)
        requires_reconfirm = 1 if payload["total"] > 2000 else 0
        conn.execute(
            """
            INSERT INTO confirmations
            (confirmation_id, user_id, restaurant_id, cart_hash, subtotal, delivery_fee, total, requires_high_value_reconfirm, expires_at, used)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
            """,
            (
                conf_id,
                user["id"],
                payload["restaurant_id"],
                cart_hash(payload["items"]),
                payload["subtotal"],
                payload["delivery_fee"],
                payload["total"],
                requires_reconfirm,
                expires_at,
            ),
        )
        eta = compute_eta_minutes(
            max(i["prep_minutes"] for i in payload["items"]),
            restaurant["lat"],
            restaurant["lng"],
            user["lat"],
            user["lng"],
        )
        return {
            "confirmation_id": conf_id,
            "expires_at": expires_at,
            "restaurant_name": restaurant["name"],
            "items": payload["items"],
            "subtotal": payload["subtotal"],
            "delivery_fee": payload["delivery_fee"],
            "total": payload["total"],
            "estimated_eta_minutes": eta,
            "requires_high_value_reconfirm": bool(requires_reconfirm),
        }


@app.post("/api/orders")
def place_order(req: PlaceOrderRequest, user=Depends(get_current_user)):
    with get_conn() as conn:
        conf = conn.execute(
            "SELECT * FROM confirmations WHERE confirmation_id = ? AND user_id = ?",
            (req.confirmation_id, user["id"]),
        ).fetchone()
        if not conf:
            raise HTTPException(status_code=400, detail="Invalid confirmation_id")
        if conf["used"]:
            raise HTTPException(status_code=409, detail="confirmation_id already used")
        if is_expired(conf["expires_at"]):
            raise HTTPException(status_code=400, detail="confirmation_id expired")
        if conf["requires_high_value_reconfirm"] and not req.reconfirm_high_value:
            raise HTTPException(status_code=409, detail="Order exceeds INR 2000; explicit reconfirmation required")

        payload = _build_cart_payload(conn, user)
        if not payload["items"] or cart_hash(payload["items"]) != conf["cart_hash"]:
            raise HTTPException(status_code=409, detail="Cart changed after preview; call preview_order again")

        order_id = f"ord_{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc).isoformat()
        conn.execute("UPDATE confirmations SET used = 1 WHERE confirmation_id = ?", (req.confirmation_id,))
        conn.execute(
            """
            INSERT INTO orders (id, user_id, restaurant_id, items_json, total, status, confirmation_id, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, 'PLACED', ?, ?, ?)
            """,
            (
                order_id,
                user["id"],
                payload["restaurant_id"],
                json.dumps(payload["items"]),
                payload["total"],
                req.confirmation_id,
                now,
                now,
            ),
        )
        conn.execute("DELETE FROM cart_items WHERE user_id = ?", (user["id"],))
        return {"order_id": order_id, "status": "PLACED", "total": payload["total"]}


@app.get("/api/orders/{order_id}")
def track_order(order_id: str, user=Depends(get_current_user)):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM orders WHERE id = ? AND user_id = ?", (order_id, user["id"])).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Order not found")
        status = _advance_order_status(conn, row)
        return {
            "order_id": row["id"],
            "restaurant_id": row["restaurant_id"],
            "items": json.loads(row["items_json"]),
            "total": row["total"],
            "status": status,
        }


@app.post("/api/orders/{order_id}/cancel")
def cancel_order(order_id: str, user=Depends(get_current_user)):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM orders WHERE id = ? AND user_id = ?", (order_id, user["id"])).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Order not found")
        status = _advance_order_status(conn, row)
        if status in ("OUT_FOR_DELIVERY", "DELIVERED"):
            raise HTTPException(status_code=400, detail=f"Cannot cancel order in {status} state")
        conn.execute(
            "UPDATE orders SET status = 'CANCELLED', updated_at = ? WHERE id = ?",
            (datetime.now(timezone.utc).isoformat(), order_id),
        )
        return {"order_id": order_id, "status": "CANCELLED"}