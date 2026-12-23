# Twiggy Genie Architecture

## System Diagram

```mermaid
flowchart LR
    Client["Browser Console (/) & Swagger (/docs)"] --> API["FastAPI Backend (Port 8000)"]
    Agent["AI Agent / MCP Client"] --> MCP["FastMCP Server (Port 8001)"]
    MCP --> API
    API --> GR["Guardrails Engine (guardrails.py)"]
    GR --> DB["SQLite DB (data/twiggy.db)"]
    Evals["evals/run_evals.py"] --> API