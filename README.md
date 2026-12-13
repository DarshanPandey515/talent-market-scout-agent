# Talent Market Scout

Talent Market Scout turns a hiring request into a short, evidence-linked market brief. It asks for missing details, lets a person approve the search, retrieves Adzuna job postings, and computes counts, recent activity, skills, and comparable salary statistics from the postings in that run.

```mermaid
flowchart LR
    A[Hiring request] --> B[Clarify and approve]
    B --> C[Find relevant jobs]
    C --> D[Analyze market evidence]
    D --> E[Market brief]
```

## What it does

- Pauses for clarification when the role or market is unclear, then resumes the same persisted graph thread.
- Pauses for search-plan review before any Adzuna request.
- Limits outbound Adzuna requests to six and broadens the date window at most twice.
- Computes job counts, recency, employer frequency, skill frequency, and comparable salary percentiles in Python.
- Returns a validated JSON brief and Markdown rendered from that brief. Insight evidence IDs link back to retrieved postings.
- Restores an interrupted run after a browser refresh using its run ID and server-side session.

## Requirements

- Python 3.12 and [uv](https://docs.astral.sh/uv/)
- Node.js 20 or newer
- A PostgreSQL database, preferably Neon with pooled and direct connection URLs
- Adzuna API credentials and at least one configured PydanticAI provider: Groq, OpenRouter, or Google Gemini

Copy `.env.example` to `.env` and fill in the credentials, including a random `DJANGO_SECRET_KEY`. Keep `.env` private. Obtain Adzuna credentials from the [Adzuna developer site](https://developer.adzuna.com/overview). The provider model variable must name a model available to the matching account. `DATABASE_URL` is the runtime URL; `DATABASE_URL_DIRECT` can supply a separate direct URL for migrations and graph storage setup. If only one database URL is provided, setup uses it for both. The app also accepts `NEON_DATABASE_URL`, `ADZUNA_APPLICATION_ID`, `ADZUNA_API_KEY`, and `GEMINI_API_KEY` as aliases. Groq defaults to `openai/gpt-oss-20b` when `GROQ_MODEL` is empty.

## Run locally

```bash
uv sync --all-packages --all-groups
uv run --package talent-scout-backend python backend/manage.py migrate
uv run --package talent-scout-backend python backend/manage.py setup_graph_storage
DJANGO_DEBUG=true uv run --package talent-scout-backend python backend/manage.py runserver
```

In another terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open `http://localhost:5173`. The Vite development server forwards `/api` requests to Django. The browser stores only the run ID; Django identifies the owner through its session cookie.

For separate frontend and backend hosts, set `VITE_API_BASE_URL` in the frontend build environment to the backend's HTTPS origin and set `FRONTEND_ORIGIN` on the backend to the frontend's HTTPS origin.

## Test and format

```bash
SCOUT_TEST_SQLITE=1 uv run pytest
SCOUT_TEST_SQLITE=1 uv run --package talent-scout-backend python backend/manage.py check
uv run ruff format langgraph backend
uv run ruff check langgraph backend
cd frontend && npm test && npm run format:check && npm run build
```

The automated tests use synthetic postings and do not call Adzuna or a model provider. Two live API runs completed on December 13, 2026 using Neon, Adzuna, and Groq. Their briefs are in `samples/clear/` and `samples/ambiguous/`. The first production deployment should run `manage.py check --deploy` with production settings and verify the hosting proxy's request timeout.

## API

- `POST /api/runs/` accepts `role`, `location`, and optional two-letter `country_code`.
- `GET /api/runs/{id}/` returns the current status, pending question or plan, and final result when completed.
- `POST /api/runs/{id}/resume/` accepts clarification fields or `{"action":"approve"}` / `{"action":"edit","plan":{...}}`.

Run IDs do not grant access on their own: the server checks the session owner on reads and resumes. A duplicate resume returns HTTP 409.

Both POST endpoints accept `Accept: text/event-stream` for live activity. The stream sends `run` (initial snapshot), `activity` (a persisted task update), then `result` (a pause or validated result) or `error` (a failed run). Activity includes a sequence, task ID, stage, status, message, timestamp, and available counts; raw graph state is not sent. JSON remains the default response format. GET includes the saved activity so a refreshed browser can recover the run. A disconnected client checks GET and never automatically repeats a POST.

Apply the included Django migration before starting the updated backend. Streaming execution still occupies one worker and uses the existing execution deadline. Closing an active execution stream records a failed run while retaining its graph checkpoint.

## Structure

- `langgraph/`: installable `talent_scout_agent` package with LangGraph state, Adzuna tool, model execution, analytics, and brief validation.
- `backend/`: Django/DRF run lifecycle, checkpoint setup, ORM records, and API.
- `frontend/`: beUI Chat App workspace with live activity, plan approval, evidence, and EasyUI PressButton actions. Agentation is loaded only by the development server.
- `docs/writeup.md`: architecture and known limitations.

## Limitations and attribution

Adzuna supplies description snippets, so skill counts can miss requirements in full job descriptions. Model skill extraction is validated against snippets; a failed batch falls back to explicit skill matching and is disclosed in run notes. Salary percentiles exclude predicted values and records without an explicit comparable pay period; the salary band can therefore be unavailable. The hiring outlook is a demand-side indicator based on postings, not a measure of candidate supply. Confidence labels are heuristics, not statistical guarantees.

The application is designed for assessment-scale synchronous runs. Multiple concurrent runs multiply model usage, and a worker occupied by a run cannot serve another request. Deployment is deferred; the full hosted request path and proxy timeout remain to be checked after a host is selected.

Job posting data is sourced from [Adzuna](https://developer.adzuna.com/). The included briefs are derived from live API responses; raw bulk responses are not committed.
