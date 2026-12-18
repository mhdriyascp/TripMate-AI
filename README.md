# TripMate AI

TripMate AI turns a travel request into a draft itinerary you can review and revise. A FastAPI web app accepts the request, a LangGraph supervisor chooses the specialists it needs, and PostgreSQL saves the draft at the point where the traveller reviews it.

Choose one of **16 editable trip ideas** or write your own. For example, the UK card starts with eight days in London, York and Edinburgh by train. You can add a budget or change the departure city before generating a draft. Other starting points include a Dubai city break, Jumeirah and Hatta, and a three-capital Europe trip through Vienna, Prague and Berlin.

## How a request moves through the app

```mermaid
flowchart LR
    UI["Browser planner"] -->|Request or review| API["FastAPI · app.py"]
    API --> G["LangGraph · backend.py"]
    G <-->|Thread checkpoints| DB[(PostgreSQL)]
    G --> L["Chat model · llm.py"]
    G --> M["MCP client · mcp_client.py"]
    M -->|Airport and airline lists| A["Aviationstack via uvx"]
    M -->|Hotel search| T["Tavily over HTTP"]
    M -->|Current weather and forecast| W["Local weather MCP server"]
    W --> O["OpenWeather API"]
    M -->|Extract destination| L
    G -->|Draft, result or guardrail reason| API
    API -->|JSON| UI
```

The browser sends the trip request to FastAPI. The graph carries the request, constraints and specialist results in a shared Python state object called `TravelState`. MCP (Model Context Protocol) gives the specialists a common way to call external tools. The itinerary agent reads the results collected for this request and drafts the plan.

### How the supervisor chooses agents

```mermaid
flowchart TD
    S["Supervisor checks the request"] -->|Blocked| B["Return guardrail reason and end"]
    S -->|Allowed| P["Extract trip constraints and select agents"]
    P --> N{"Next selected specialist?"}
    N -->|Flight| F["Look up airports and airlines"]
    N -->|Hotel| H["Search for accommodation"]
    N -->|Weather| W["Request weather and forecast"]
    N -->|Budget| C["Estimate costs and assess feasibility"]
    F --> N
    H --> N
    W --> N
    C --> N
    N -->|Selection exhausted| I["Itinerary agent writes draft"]
    I --> R["Human approval interrupts the graph"]
    R -->|Approve or submit revision feedback| Z["Resume same thread at final agent"]
```

The supervisor extracts details such as origin, destination, duration, budget and preferences. Selected specialists run once each in **flight → hotel → weather → budget** order. A rail itinerary can skip the flight specialist entirely. Every allowed request reaches the itinerary agent, including requests that need no specialists. If the guardrail call or its JSON parsing fails, processing continues. If specialist selection fails, the supervisor selects the full sequence.

| Specialist | What its result means |
| --- | --- |
| Flight | Aviationstack supplies airport and airline lists. The model uses them to suggest routes, typical durations and approximate fares. Ticket prices are estimates. |
| Hotel | Tavily searches for hotels matching the request. On a search error, the graph asks for general accommodation guidance labelled as non-live. |
| Weather | The model extracts a destination, then the local MCP server is asked for current conditions and the first five forecast entries. A tool error triggers seasonal-guidance fallback. See **Current implementation limits** below. |
| Budget | The model combines the trip constraints with available specialist results to estimate spending, flag risks and suggest savings. |

### Why the draft has a thread ID

LangGraph pauses at `interrupt()` and saves progress using `PostgresSaver`. The API returns the draft with `requires_approval: true`. The browser keeps the returned `thread_id` in local storage and sends it with the review. The backend resumes the saved run with `Command(resume=...)`, so a revision can use the existing research. The final agent is designed to polish an approved draft or incorporate feedback in one pass. The UI displays the supervisor’s selections and supports copying the displayed plan or exporting it to PDF.

## Run locally

1. Install Python 3.12 (the project pins 3.12.12), `uv`, and PostgreSQL or Docker Compose. From the project root, run `uv sync`. For a new checkout, copy `sample.env` to `.env`.
2. Add the settings below to `.env`. Both application callers currently select OpenRouter explicitly. Tool keys are used when their specialists run. The Aviationstack subprocess also needs `uvx` on the application’s PATH.

   ```dotenv
   OPENROUTER_API_KEY=your-openrouter-key
   TAVILY_API_KEY=your-tavily-key
   AVIATIONSTACK_API_KEY=your-aviationstack-key
   OPENWEATHER_API_KEY=your-openweather-key

   POSTGRES_DB=tripmate_db
   POSTGRES_USER=tripmate
   POSTGRES_PASSWORD=replace-with-local-password
   DATABASE_URL=postgresql://tripmate:replace-with-local-password@127.0.0.1:5432/tripmate_db
   PGADMIN_PASSWORD=replace-with-pgadmin-password
   ```

3. For the supplied Compose setup, create its external volume and start PostgreSQL. Compose also requires `PGADMIN_PASSWORD` during configuration. If using an existing database, set `DATABASE_URL` to that instance and skip these commands. The database user needs permission to create checkpoint tables.

   ```sh
   docker volume create crm_postgres_data
   docker compose up -d --wait postgres
   ```

4. Run `uv run app.py`. PostgreSQL must be reachable at startup because the backend opens the connection and sets up the checkpointer during import. Open the [planner](http://127.0.0.1:8000/) or [interactive API docs](http://127.0.0.1:8000/docs).

For a managed database, include the required `sslmode` in the connection URL. The backend appends `sslmode=disable` when it is omitted. Percent-encode reserved characters in URL passwords. Compose also offers pgAdmin on port 5050 and pgweb on port 8081. Set `PGWEB_DATABASE_URL` with host `postgres` to use pgweb inside Compose.

## Chat and embedding models

The module-level `llm` in both `backend.py` and `mcp_client.py` currently uses this selection. It requires `OPENROUTER_API_KEY`.

```python
llm = get_llm("openrouter", "nvidia/nemotron-3.5-super-vl:free")
```

To use environment-based selection, change **both** assignments to `llm = get_llm()` and restart the app. The factory reads `LLM_PROVIDER` (default `ollama`), then selects the model from `LLM_MODEL`, the provider-specific setting, or the first entry in that provider’s `MODELS` list, in that order. Explicit arguments take priority.

| Provider | Provider-specific model setting | Connection |
| --- | --- | --- |
| Ollama | `OLLAMA_MODEL` | `OLLAMA_BASE_URL`, default `http://localhost:11434`. Start Ollama and run `ollama pull qwen3:1.7b` for the default chat model. |
| OpenRouter | `OPENROUTER_MODEL` | `OPENROUTER_API_KEY` |
| Groq | `GROQ_MODEL` | `GROQ_API_KEY` |
| Gemini | `GEMINI_MODEL` | `GOOGLE_API_KEY` |

`get_embeddings()` uses the separate Ollama `EMBEDDING_MODELS` catalogue. Set `OLLAMA_EMBED_MODEL` to choose an installed embedding model (default `nomic-embed-text:latest`). The planner currently uses PostgreSQL for workflow checkpoints. Embedding generation is available separately to Python callers through `embed_query()` and `embed_documents()`.

## API walkthrough

| Method and path | Purpose |
| --- | --- |
| `GET /` | Open the planner. |
| `GET /health` | Read the app’s liveness response and declared workflow features. |
| `POST /api/travel` | Start a request with `message` and an optional `thread_id`. |
| `POST /api/travel/approve` | Resume a draft using its `thread_id`, an `approved` boolean and optional `feedback`. |

Start a draft with a prompt that specifies the route and an actionable constraint.

```sh
curl -sS http://127.0.0.1:8000/api/travel \
  -H 'Content-Type: application/json' \
  -d '{"message":"Plan eight days in London, York and Edinburgh by train from Delhi. Estimate costs in INR."}'
```

Check `guardrail_allowed` and `requires_approval` in the response. A blocked request returns its explanation in `answer`. A paused run includes the draft in `itinerary`, the routing decision in `selected_agents` and `supervisor_reasoning`, and available research in `flight_results`, `hotel_results`, `weather_results` and `budget_results`.

To request a revision, substitute the returned thread ID below. The final agent uses the feedback to produce the revised answer. To accept the draft, the API also accepts `"approved": true` with empty feedback; see the current approval issue below.

```sh
curl -sS http://127.0.0.1:8000/api/travel/approve \
  -H 'Content-Type: application/json' \
  -d '{"thread_id":"REPLACE_WITH_RETURNED_THREAD_ID","approved":false,"feedback":"Keep two nights in York and include hotels near the station."}'
```

An empty trip message or a revision without feedback returns HTTP 400. Invalid request shapes return 422. Unhandled workflow errors return 500.

## Where to read the code

| File | What to look for |
| --- | --- |
| [app.py](app.py) | FastAPI request models, planner page, draft and review endpoints. |
| [backend.py](backend.py) | `TravelState`, supervisor, specialist prompts, conditional edges, checkpoint setup and resume logic. |
| [llm.py](llm.py) | Chat catalogues, cached client factory and separate embedding configuration. |
| [mcp_client.py](mcp_client.py) | Per-server tool discovery, destination extraction and calls to Aviationstack, Tavily and weather tools. |
| [custom_weather_mcp_server.py](custom_weather_mcp_server.py) | Local MCP tools that query OpenWeather in metric units. |
| [templates/index.html](templates/index.html) and [static/script.js](static/script.js) | Trip cards, prompt selection, review controls, thread tracking, Markdown rendering and PDF export. |
| [docker-compose.yml](docker-compose.yml) | PostgreSQL 16 with pgvector, external data volume and optional database administration tools. |

## Current implementation limits

- **Accepting a draft.** In `final_agent`, `final_prompt` is assigned only in the revision branch. An approval with `approved: true` reaches an unassigned variable and can return HTTP 500. A revision with feedback follows the branch that builds the prompt.
- **Live weather.** The MCP client requests `get_current_weather`, while the local server registers `get_current_wether`. Exact-name lookup fails before the forecast call, so the weather agent uses its fallback.
- **Automated checks.** The existing tests import `app.main` and `tools.tavily_tool`, both absent from the current application. Full pytest collection is therefore blocked. For a local lint check, run `uv run ruff check .`.

## License

TripMate AI is distributed under the [GNU General Public License v3.0](LICENSE).
