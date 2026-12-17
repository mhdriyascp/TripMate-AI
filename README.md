# TripMate AI

TripMate AI is a multi-agent travel planning web application built with **FastAPI**, **LangGraph**, and **PostgreSQL**. It turns a natural-language travel request into a structured, budget-aware, day-by-day itinerary complete with live flight-status lookups, hotel research, and estimated costs.

Users can start from eight curated, editable trip ideas or write a custom prompt, then copy the generated plan or export it as a PDF.

---

## Features

- **Multi-Agent Planning Pipeline**: Sequential LangGraph workflow orchestrating flight lookup, hotel research, itinerary drafting, and final response formatting.
- **Live External Data**:
  - **Aviationstack** for real-time flight status and route lookups (`tools/flight_tool.py`), with IATA airport/city/country resolution via `airportsdata` and `pycountry`.
  - **Tavily** for up-to-date hotel and destination research (`tools/tavily_tool.py`).
  - **Groq** (`openai/gpt-oss-120b` via `langchain-groq`) for itinerary synthesis and structured travel recommendations.
- **Persistent Conversation State**: Thread-scoped workflow checkpointing backed by PostgreSQL (`langgraph-checkpoint-postgres` `PostgresSaver`) and browser `localStorage` thread tracking.
- **Interactive Web UI**: FastAPI + Jinja2 frontend (`templates/index.html`) featuring eight pre-configured trip templates, Markdown rendering (`marked`), one-click copy, and PDF export (`html2pdf.js`).

---

## Tech Stack

| Layer | Technology |
| --- | --- |
| **Web Framework** | FastAPI, Uvicorn, Jinja2 |
| **Agent Orchestration** | LangGraph, LangChain Core |
| **LLM Provider** | Groq (`openai/gpt-oss-120b`) |
| **Search & Flight APIs** | Tavily Search API, Aviationstack API |
| **Persistence** | PostgreSQL 16 (`pgvector/pgvector:pg16`), `psycopg`, `PostgresSaver` |
| **Frontend** | HTML5, CSS3, Vanilla JS, `marked.min.js`, `html2pdf.bundle.min.js` |
| **Tooling** | Python 3.12 (`3.12.12`), `uv`, `pytest`, `ruff`, Docker Compose |

---

## Architecture

### System Overview

```mermaid
flowchart TD
    Browser["TripMate Planner (Browser)"]
    API["FastAPI Server (app.py)"]
    Graph["LangGraph Workflow (backend.py)"]
    DB[("PostgreSQL (tripmate_db)")]

    Browser -->|"POST /api/travel (message, optional thread_id)"| API
    API -->|"Invoke run_travel_agent()"| Graph
    Graph -->|"Return plan & thread_id"| API
    API -->|"JSON response"| Browser

    Graph <-->|"Load & save checkpoints by thread_id"| DB
    Graph -->|"Flight lookup"| Flights["Aviationstack API"]
    Graph -->|"Hotel search"| Hotels["Tavily API"]
    Graph -->|"Draft & compose plan"| Model["Groq LLM"]
```

### LangGraph Workflow

```mermaid
flowchart LR
    A[User Request] --> B
    subgraph Workflow["LangGraph StateGraph"]
        B["flight_agent"] --> C["hotel_agent"]
        C --> D["itinerary_agent"]
        D --> E["final_agent"]
    end
    Workflow <-->|"Checkpoints (thread_id)"| DB[("PostgreSQL")]
```

1. **`flight_agent`**: Resolves origin/destination IATA codes from the prompt (falling back to `DEFAULT_ORIGIN_IATA`) and queries Aviationstack.
2. **`hotel_agent`**: Queries Tavily for hotel options matching the user's request.
3. **`itinerary_agent`**: Prompts Groq with the user query, flight data, and hotel results to draft a practical, budget-aware itinerary.
4. **`final_agent`**: Formats the final response into six sections: *Trip Summary*, *Flight Information*, *Hotel Suggestions*, *Day-by-Day Itinerary*, *Estimated Budget*, and *Final Recommendations*.

---

## Prerequisites

- **Python**: `3.12.12` (pinned in `.python-version`, requires `>=3.12`)
- **Package Manager**: [`uv`](https://docs.astral.sh/uv/)
- **Database**: PostgreSQL 16+ (or Docker & Docker Compose)
- **API Keys**:
  - [Groq](https://console.groq.com/) (`GROQ_API_KEY`)
  - [Tavily](https://tavily.com/) (`TAVILY_API_KEY`)
  - [Aviationstack](https://aviationstack.com/) (`AVIATIONSTACK_API_KEY`)

---

## Quick Start

### 1. Clone and install dependencies

```sh
git clone <your-repo-url>
cd tripmate-ai
uv sync
```

### 2. Configure environment variables

Create a `.env` file in the project root (you can start from `sample.env`):

```sh
cp sample.env .env
```

Add the required API keys and PostgreSQL settings to `.env`:

```dotenv
# External API Keys
GROQ_API_KEY=your-groq-key
TAVILY_API_KEY=your-tavily-key
AVIATIONSTACK_API_KEY=your-aviationstack-key

# Flight Search Default
DEFAULT_ORIGIN_IATA=DEL

# PostgreSQL Configuration
POSTGRES_DB=tripmate_db
POSTGRES_USER=tripmate
POSTGRES_PASSWORD=replace-with-your-password
DATABASE_URL=postgresql://tripmate:replace-with-your-password@127.0.0.1:5432/tripmate_db

# Optional: Docker Compose pgweb / pgAdmin
PGWEB_DATABASE_URL=postgresql://tripmate:replace-with-your-password@postgres:5432/tripmate_db?sslmode=disable
PGADMIN_EMAIL=admin@local.dev
PGADMIN_PASSWORD=replace-with-pgadmin-password
```

> **Note:** If your `POSTGRES_PASSWORD` contains reserved URL characters (such as `@`, `:`, `/`, `#`, `%`), percent-encode them inside `DATABASE_URL` and `PGWEB_DATABASE_URL` while keeping the raw password in `POSTGRES_PASSWORD`.
>
> `backend.py` automatically appends `sslmode=disable` to `DATABASE_URL` if `sslmode=` is not already specified. For managed cloud PostgreSQL instances requiring TLS, include `?sslmode=require` explicitly in `DATABASE_URL`.

### 3. Start PostgreSQL

If you are using the included `docker-compose.yml`, create the external volume on first setup and start the `postgres` service:

```sh
docker volume create crm_postgres_data
docker compose up -d --wait postgres
```

*(Optional)* Start `pgweb` (`http://127.0.0.1:8081/`) or `pgadmin` (`http://127.0.0.1:5050/`) to inspect the database:

```sh
docker compose up -d pgweb
```

If you already run PostgreSQL locally or remotely, point `DATABASE_URL` to your instance (ensuring the user has permission to create LangGraph checkpoint tables) and skip the Docker step.

### 4. Run the application

```sh
uv run app.py
```

The server starts on `http://127.0.0.1:8000` with hot reload enabled:

- **Web Planner**: [http://127.0.0.1:8000/](http://127.0.0.1:8000/)
- **Interactive API Docs (Swagger UI)**: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

---

## Environment Variables Reference

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `GROQ_API_KEY` | Yes | — | API key for Groq LLM inference |
| `TAVILY_API_KEY` | Yes | — | API key for Tavily web/hotel search |
| `AVIATIONSTACK_API_KEY` | Yes | — | API key for Aviationstack flight lookup |
| `DATABASE_URL` | Yes | — | PostgreSQL connection string for LangGraph checkpoints |
| `DEFAULT_ORIGIN_IATA` | No | `IN` | Fallback origin IATA/country code when omitted in prompt (e.g., `DEL`) |
| `POSTGRES_DB` | Compose | `tripmate_db` | Database name for Docker Compose PostgreSQL |
| `POSTGRES_USER` | Compose | `dev_user` | Database user for Docker Compose PostgreSQL |
| `POSTGRES_PASSWORD` | Compose | — | Database password for Docker Compose PostgreSQL |
| `POSTGRES_PORT` | No | `5432` | Host port mapped to PostgreSQL container |
| `PGWEB_DATABASE_URL` | Optional | — | Connection URL used by the `pgweb` container (`@postgres:5432/...`) |
| `PGWEB_PORT` | No | `8081` | Host port for `pgweb` |
| `PGADMIN_EMAIL` | Optional | `admin@local.dev` | Default login email for `pgadmin` |
| `PGADMIN_PASSWORD` | Optional | — | Required if starting the `pgadmin` service |
| `PGADMIN_PORT` | No | `5050` | Host port for `pgadmin` |

---

## API Reference

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/` | Serves the TripMate AI web planner |
| `GET` | `/health` | Lightweight liveness check (`{"status": "ok", ...}`) |
| `POST` | `/api/travel` | Runs the LangGraph travel workflow and returns the plan |
| `GET` | `/favicon.ico` | Returns `{}` to avoid 404 browser console logs |

### `POST /api/travel`

**Request Body:**

```json
{
  "message": "Plan four days in Kerala from Bengaluru with a budget in INR.",
  "thread_id": "optional-existing-thread-id"
}
```

**Example Request:**

```sh
curl -sS http://127.0.0.1:8000/api/travel \
  -H 'Content-Type: application/json' \
  -d '{"message":"Plan four days in Kerala from Bengaluru with a budget in INR."}'
```

**Success Response (`200 OK`):**

```json
{
  "success": true,
  "thread_id": "user_...",
  "answer": "...",
  "flight_results": "...",
  "hotel_results": "...",
  "itinerary": "...",
  "llm_calls": 4
}
```

**Error Responses:**
- `400 Bad Request`: Empty `message` string.
- `500 Internal Server Error`: Unhandled workflow or external API failure (`{"success": false, "error": "..."}`).

---

## Project Structure

```text
tripmate-ai/
├── app.py                   # FastAPI application, routes, and Uvicorn entry point
├── backend.py               # LangGraph StateGraph, agent nodes, and PostgresSaver setup
├── docker-compose.yml       # PostgreSQL 16 (pgvector), pgAdmin 4, and pgweb services
├── pyproject.toml           # Project metadata, dependencies, and dev tools
├── uv.lock                  # Locked dependency versions
├── sample.env               # Sample environment configuration
├── templates/
│   └── index.html           # Main Jinja2 planner UI
├── static/
│   ├── script.js            # Frontend API calls, Markdown rendering, and PDF export
│   ├── styles.css           # Application styling
│   └── kyoto.jpg            # Hero section image
├── tools/
│   ├── flight_tool.py       # Aviationstack flight lookup and IATA resolution
│   └── tavily_tool.py       # Tavily search wrapper
├── tests/
│   ├── test_tavily_tool.py  # Live Tavily search integration test
│   └── test_main.py         # Legacy starter test (references removed app.main)
├── notebooks/               # Experimental notebooks
└── LICENSE                  # GNU General Public License v3.0
```

---

## Testing & Code Quality

Run the Tavily integration test (requires a valid `TAVILY_API_KEY` and network access):

```sh
uv run pytest tests/test_tavily_tool.py -v
```

> **Note:** `tests/test_main.py` is a legacy starter test that imports `app.main`, which is not exposed by the current FastAPI application in `app.py`. Running `pytest` without specifying a file will fail collection on `tests/test_main.py`.

Run linting with Ruff:

```sh
uv run ruff check .
```

---

## Known Limitations

- **Flight Pricing**: Aviationstack provides flight schedule/status data rather than live ticket fares; the final plan notes when ticket prices are unavailable.
- **Draft Approval Controls**: `templates/index.html` includes UI elements for reviewing/revising a draft itinerary, which require a backend approval endpoint that is not yet implemented in `app.py`.

---

## License

This project is licensed under the **GNU General Public License v3.0** — see the [LICENSE](LICENSE) file for details.
