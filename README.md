# Twiggy Genie

Food delivery AI commerce backend, MCP tool server, and guardrail evaluation suite built with Python 3.12, FastAPI, SQLite, and MCP.

## Project Layout

- `backend/app/main.py` — FastAPI commerce API (auth, `/api/me`, restaurants, menus, cart, preview, orders, tracking, cancellation)
- `backend/app/db.py` — SQLite connection and schema initialization (`data/twiggy.db`)
- `backend/app/guardrails.py` — Diet/allergen filtering, prompt-injection sanitization, ETA math, and ₹2,000 high-value confirmation rules
- `mcp_server/server.py` — MCP tool server exposing commerce operations over HTTP
- `evals/run_evals.py` — Dataset guardrail evaluation harness (`data/extracted/intents.json`)
- `scripts/test_mcp_client.py` — MCP/API smoke test
- `scripts/test_order_flow.py` — End-to-end cart, preview, place, track, and cancel verification

## Setup & Run (Windows PowerShell)

1. Activate the virtual environment:
   ```powershell
   .\.venv\Scripts\Activate.ps1