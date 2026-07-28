# Ask Your Data — Text-to-SQL Assistant

A conversational interface that lets non-technical stakeholders (product managers,
marketing teams, etc.) ask plain-English questions about an e-commerce database and get
back real, data-backed answers — no SQL required.

```
Natural language question --> Groq/Llama (NL -> SQL) --> SQLite execution --> Groq/Llama (result -> NL) --> Answer
```

## Features

- **Query Translation** — A Llama model running on Groq converts English questions into syntactically correct SQLite `SELECT` queries, using a live description of your schema (tables, columns, foreign keys).
- **Execution Layer** — Queries run against a real SQLite database and return live results.
- **Natural Language Response** — Raw rows are synthesized back into a short, human-readable answer.
- **Multi-table JOINs** — The sample schema (customers, orders, order_items, products, categories) requires joins for most real questions, and the prompt explicitly instructs the model to use them.
- **Safety guardrails** — A validation layer (`app/sql_guard.py`) only allows a single read-only `SELECT`/`WITH` statement; the DB connection itself is also opened in SQLite read-only mode. Destructive keywords (`INSERT`, `DROP`, `PRAGMA`, etc.) are rejected outright.
- **Error handling** — If the generated SQL is unsafe or fails to execute, the app feeds the error back to the model for one self-correction attempt before giving up gracefully.
- **Performance target** — Every response reports `elapsed_ms`; Groq's LPU inference is extremely low-latency, which helps keep typical answers near the ~4 second target (default model: `llama-3.3-70b-versatile`).

## Project layout

```
app/
  main.py          FastAPI app: serves the UI and the /api/query endpoint
  config.py        Settings loaded from environment variables / .env
  database.py      Read-only SQLite access + schema introspection
  sql_guard.py      Validates that generated SQL is a single safe SELECT
  llm_service.py    Groq (Llama) prompts for NL->SQL and result->NL
  schemas.py        Pydantic request/response models
data/
  seed_db.py       Generates the sample e-commerce SQLite database
  ecommerce.db     Generated database (created by seed_db.py, gitignored)
static/
  index.html, style.css, app.js    Chat UI
```

### Sample database schema

- `categories(category_id, category_name)`
- `products(product_id, product_name, category_id, unit_price, unit_cost)`
- `customers(customer_id, first_name, last_name, email, city, state, country, signup_date)`
- `orders(order_id, customer_id, order_date, status)`
- `order_items(order_item_id, order_id, product_id, quantity, unit_price)`

Data spans Jan 2024 – Dec 2025 with a realistic holiday-season sales spike (Nov/Dec), so
questions like *"what was the best month for sales?"* have a genuine, interesting answer.

## Setup

1. **Install dependencies**

   ```bash
   pip install -r requirements.txt
   ```

2. **Configure your API key**

   ```bash
   copy .env.example .env
   ```

   Then edit `.env` and set `GROQ_API_KEY` to your key from
   [console.groq.com/keys](https://console.groq.com/keys) (free tier available).

3. **Generate the sample database**

   ```bash
   python data/seed_db.py
   ```

4. **Run the app**

   ```bash
   uvicorn app.main:app --reload
   ```

   Open http://127.0.0.1:8000 in your browser to use the chat UI.

## Deploy on Render (CI/CD)

This repo includes a [Render Blueprint](https://render.com/docs/infrastructure-as-code) (`render.yaml`) for a web service named **`ai-tools-project`**.

### One-time setup

1. Push this repository to GitHub: [coderameen/Text-To-SQL](https://github.com/coderameen/Text-To-SQL.git)
2. In [Render Dashboard](https://dashboard.render.com/) → **New** → **Blueprint**
3. Connect the GitHub repo and apply the blueprint
4. When prompted, set **`GROQ_API_KEY`** (marked `sync: false` in `render.yaml`)
5. After the first deploy, your app will be live at `https://ai-tools-project.onrender.com` (exact URL shown in Render)

### CI/CD flow

| Step | What happens |
|------|----------------|
| **Push / PR to `main`** | GitHub Actions (`.github/workflows/ci.yml`) installs deps, seeds the DB, and smoke-tests the app |
| **Merge to `main`** | Render auto-deploys the web service (`autoDeploy: true` in `render.yaml`) |
| **Optional deploy hook** | Add a GitHub secret `RENDER_DEPLOY_HOOK_URL` from Render → Service → Settings → Deploy Hook for an explicit post-CI deploy trigger |

### Render commands (from `render.yaml`)

- **Build:** `pip install -r requirements.txt && python data/seed_db.py`
- **Start:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Health check:** `GET /api/health`

The app also calls `ensure_database()` on startup so the SQLite file exists even if the build artifact is reset.

## Example questions to try

- "What was the best month in terms of sales?"
- "Who are our top 5 customers by total revenue?"
- "Which product category generates the most revenue?"
- "How many orders were cancelled or refunded this year?"
- "What's the average order value by country?"

## Notes on production hardening

This is a working demo/reference implementation. Before shipping to production, consider:

- Adding authentication/rate limiting to the API.
- Adding a per-request hard timeout / circuit breaker around the LLM calls.
- Logging generated SQL for auditing, and adding a human-review step for sensitive queries.
- Swapping `llama-3.3-70b-versatile` for `openai/gpt-oss-120b` if you need higher accuracy on complex joins at the cost of latency, or `llama-3.1-8b-instant` if you need even faster/cheaper responses.
