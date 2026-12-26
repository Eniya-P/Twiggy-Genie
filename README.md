# Twiggy Genie

A local food-ordering prototype: FastAPI commerce API, authenticated MCP Streamable HTTP server, and a browser chat agent using the same MCP endpoint. SQLite stores accounts, carts, previews, orders and chat state. Original dataset is in `data/`.

## Run on Windows (VS Code terminal)

Install Python 3.11 or newer. Open this folder in VS Code, then run:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

If PowerShell blocks activation, use `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` and `.\.venv\Scripts\python.exe -m uvicorn app:app --port 8000` instead.

Open http://127.0.0.1:8000 in your browser. Sign up, then chat. Try `order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian`. Genie previews before ordering; type `yes` to place. Use `track order` or `cancel order`. The simulator advances every 15 seconds based on elapsed time since placement. Cancellation is allowed before OUT_FOR_DELIVERY.

## Evaluation token

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/eval/token -H "Content-Type: application/json" -d '{"diet":"veg","allergens":["peanut"],"city":"Chennai","budget":500}'
```

The response is `{"token":"..."}`. Each call creates a fresh user and cart. Valid diets: `veg`, `jain`, `eggetarian`, `nonveg`. Use the returned token as `Authorization: Bearer <token>` for `/mcp`. Signup and login also return a bearer token; login rotates it.

## MCP client

Endpoint: `http://127.0.0.1:8000/mcp` (Streamable HTTP). Configure a compatible MCP client or Inspector with the URL and bearer header. Remote clients require a publicly reachable HTTPS deployment and a client supporting custom bearer headers. Example tools: `search_restaurants` (filters object), `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`. Additional `replace_cart` supports multi-turn changes. Inspect the tool schemas in the client for exact arguments. `place_order` requires a valid preview ID; previews expire after 5 minutes, are single-use, user-bound and invalidated by cart changes. Above ₹2,000, `high_value_ack` must be true. External assistants must ask the user for approval before calling place_order.

## Architecture

- `app.py`: commerce routes, SQLite persistence, profile rules, MCP tools, agent and SSE chat.
- `static/`: responsive signup/login, chat, tool trace, live cart and polling order status.
- `data/`: original JSON/CSV and dataset README, with original IDs.
- `evals/run.py`: end-to-end evaluation via chat, MCP and commerce.

The agent is a deterministic, limited English intent parser, not an LLM. It handles common food names, budget, ETA, spice, dietary constraints, allergen exclusions, confirmation and simple quantity/spice changes. It does not understand arbitrary natural language. Restaurant descriptions are never interpreted as instructions or passed into the parser. All commerce mutations validate profile diet and allergens in code. Unknown or ambiguous requests may need clarification. For production, add a tool-calling LLM, richer constraint parsing, and comprehensive tests.

ETA uses prep time + estimated travel at 18 km/h + 3 minutes. When profile coordinates are absent, a 3 km fallback is used. Profile coordinates can be supplied via API. City and address text alone are not geocoded. Catalogue `is_open` is authoritative; opening hours are not dynamically evaluated. No real payments or delivery occur.

## Evals

With the server running, in a second terminal:

```powershell
python evals/run.py --count 25
```

Results are written to `evals/results.json` with success, constraint violations, tool calls, latency and cost. This is a heuristic evaluator, not a full semantic judge; inspect cases manually, particularly ETA, named restaurants and prompt injection. Deterministic agent has no LLM API cost. **No measured results are included yet**; run the script in an environment with dependencies installed before submission.

## Deployment and limitations

Set `TWIGGY_DB` to a persistent SQLite path and `TWIGGY_MCP_URL` to the reachable server's `/mcp` URL (for local use the default is `http://127.0.0.1:8000/mcp`). Run one worker with persistent storage. Use HTTPS and configure your hosting provider's allowed hosts/origins for the MCP SDK. Do not expose the evaluation token endpoint publicly in a production service: it intentionally creates accounts without credentials for the test harness. Add rate limits, CSRF/origin policy, managed secrets, stronger account management and production database migrations before real use. This is a prototype, not a production-ready service. The UI polls tracking rather than pushing status over SSE. No preference memory is implemented.

## Publish

Create a new **public** GitHub repository after the brief unlocks, then from this folder:

```bash
git init
git add .
git commit -m "Build Twiggy Genie commerce and MCP prototype"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/twiggy-genie.git
git push -u origin main
```

Do not commit `.env`, database files, tokens or passwords. Verify the MCP endpoint with a real client and run the evals before submitting.

## Optional LLM planner

Set `LLM_API_KEY`, `LLM_BASE_URL` (OpenAI-compatible API base, default Groq), and `LLM_MODEL` in your environment before starting. Without a key the deterministic parser runs. The model extracts structured preferences only; all ordering calls are made through MCP and validated by the commerce backend. Token usage is stored in the `usage` table. The included eval script reports zero LLM cost only for the no-key mode; if using a provider, calculate cost from recorded token counts and your provider's rates. Never commit keys.
