# TripMate AI

TripMate AI turns a travel request into a day-by-day itinerary with flight information, hotel suggestions, and an estimated budget. Start with one of eight editable trip ideas or write your own request, then copy the completed plan or download it as a PDF.

## Run locally

Use the repository’s pinned Python 3.12.12 environment with `uv`. You’ll need PostgreSQL and credentials for Groq, Tavily, and Aviationstack.

```sh
uv sync
cp sample.env .env
```

On a fresh checkout, add the following settings to `.env`. Replace the example values with your own. If your database password contains reserved URL characters, percent-encode them in connection URLs and keep the original password in `POSTGRES_PASSWORD`.

```dotenv
GROQ_API_KEY=your-groq-key
TAVILY_API_KEY=your-tavily-key
AVIATIONSTACK_API_KEY=your-aviationstack-key

POSTGRES_DB=tripmate_db
POSTGRES_USER=tripmate
POSTGRES_PASSWORD=replace-with-your-password
DATABASE_URL=postgresql://tripmate:replace-with-your-password@127.0.0.1:5432/tripmate_db
PGWEB_DATABASE_URL=postgresql://tripmate:replace-with-your-password@postgres:5432/tripmate_db?sslmode=disable
DEFAULT_ORIGIN_IATA=DEL
```

For the included Docker Compose setup, start PostgreSQL before starting the app. Compose uses the external volume `crm_postgres_data`. On a fresh installation, the first command creates it. When reusing a populated volume, set the connection details to an existing database and user with permission to create the checkpoint tables.

```sh
docker volume create crm_postgres_data
docker compose up -d --wait postgres
uv run app.py
```

Open the [planner](http://127.0.0.1:8000/) or [interactive API docs](http://127.0.0.1:8000/docs). If you already run PostgreSQL elsewhere, set `DATABASE_URL` for that instance and start the app directly. To inspect the Compose database, run `docker compose up -d pgweb` and open [pgweb](http://127.0.0.1:8081/). The two database URLs above use different hosts because the app runs on your machine and pgweb runs inside Compose.

## Application architecture

```mermaid
flowchart TD
    Browser["TripMate planner in the browser"]
    API["FastAPI · app.py"]
    Graph["LangGraph travel workflow · backend.py"]
    DB[("PostgreSQL checkpoints")]

    Browser -->|"POST /api/travel with message and optional thread ID"| API
    API -->|"Invoke workflow"| Graph
    Graph -->|"Return research and final itinerary"| API
    API -->|"JSON response with plan and thread ID"| Browser

    Graph <-->|"Load and save state by thread ID"| DB
    Graph -->|"Flight lookup"| Flights["Aviationstack"]
    Graph -->|"Hotel search"| Hotels["Tavily"]
    Graph -->|"Draft itinerary and compose final answer"| Model["Groq"]
```

FastAPI serves the planner at `/`. After a successful request, the browser displays the itinerary and saves the returned thread ID in local storage for the next request. The corresponding workflow state lives in PostgreSQL.

## How a trip is planned

```mermaid
flowchart LR
    A[Travel request] --> B[Flight lookup]
    B --> C[Hotel search]
    C --> D[Draft itinerary]
    D --> E[Final travel plan]
```

[The LangGraph workflow](backend.py) runs these stages in order. Aviationstack supplies flight-status information, Tavily searches for hotels, and Groq generates the itinerary and final response. Flight prices may be unavailable. PostgreSQL stores checkpoints under the request’s thread ID.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/` | Open the planner |
| GET | `/health` | Check that the application is serving requests |
| POST | `/api/travel` | Generate a plan from a message and optional thread ID |

```sh
curl -sS http://127.0.0.1:8000/api/travel \
  -H 'Content-Type: application/json' \
  -d '{"message":"Plan four days in Kerala from Bengaluru with a budget in INR."}'
```

A successful response includes `thread_id`, `answer`, `flight_results`, `hotel_results`, `itinerary`, and `llm_calls`. Pass the returned `thread_id` on a subsequent request to reuse that checkpoint thread. The current API returns the final plan directly. The frontend’s review controls require an approval endpoint that is still pending.

## Development

- [app.py](app.py) serves the FastAPI routes and [planner template](templates/index.html). Browser interactions and styling live in [static](static/).
- [tools](tools/) contains flight lookup and hotel research. [template.py](template.py) generates a separate starter project.
- Run `uv run pytest tests/test_tavily_tool.py -v` to exercise the live search integration. It uses your Tavily key and makes a network request. The older [starter test](tests/test_main.py) imports an `app.main` function that the current web app does not expose, so it blocks full-suite collection.
