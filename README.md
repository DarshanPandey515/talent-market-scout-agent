# Talent Market Scout Agent

An AI-powered talent market research agent that analyses real job postings to generate evidence-based market briefs for a given role and location.

The agent uses LangGraph to orchestrate request interpretation, human clarification, job discovery, parallel analysis, and structured report generation.

## Features

- **Natural language intake:** Accepts hiring requests with role, location, seniority, work mode, and currency preferences.
- **Human-in-the-loop:** Pauses for clarification when a request is ambiguous and resumes using the saved graph state.
- **Search planning:** Generates and validates a job search plan before fetching postings.
- **Real job data:** Retrieves job postings through the Adzuna API.
- **Search coverage evaluation:** Evaluates retrieved postings and broadens the search when coverage is insufficient.
- **Parallel analysis:** Uses LangGraph's Send API to analyse posting batches independently.
- **Failure recovery:** Retries supported transient model failures and uses deterministic skill extraction as a fallback.
- **Evidence-based insights:** Analyses skills, salary information, market demand, and hiring outlook without presenting unsupported conclusions.
- **Structured reports:** Generates validated JSON and readable Markdown briefs.

## Architecture

The project separates the LangGraph agent, Django backend, and React frontend.

```mermaid
flowchart TD
    U[User] --> F[React Frontend]
    F --> B[Django REST API]
    B --> G[LangGraph Agent]

    G --> P[Load Preferences]
    P --> A[Assess Request]
    A -->|Needs clarification| H[Human-in-the-loop]
    H --> A
    A -->|Clear request| S[Draft Search Plan]

    S --> AP[Approve Search Plan]
    AP --> J[Adzuna Job Search]
    J --> C[Evaluate Coverage]
    C -->|Insufficient| R[Broaden Search]
    R --> J
    C -->|Sufficient| D[Dispatch Batches]

    D --> X[Parallel Batch Analysis]
    X --> M[Compute Metrics]
    M --> W[Write Market Brief]
    W --> O[JSON and Markdown]

    G <--> DB[(PostgreSQL Checkpointer)]
```

## Project Structure

```text
.
├── backend/
│   ├── src/talent_scout_backend/
│   └── manage.py
├── frontend/
│   ├── src/
│   └── package.json
├── langgraph/
│   ├── src/talent_scout_agent/
│   │   ├── graph.py
│   │   ├── providers.py
│   │   ├── failures.py
│   │   └── ...
│   └── pyproject.toml
├── docs/
│   └── writeup.md
├── samples/
│   ├── clear/
│   │   ├── request.json
│   │   ├── brief.json
│   │   └── brief.md
│   └── ambiguous/
│       ├── request.json
│       ├── clarification.json
│       ├── resume.json
│       ├── brief.json
│       └── brief.md
├── .env.example
└── README.md
```

## Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, Django, Django REST Framework |
| Agent orchestration | LangGraph |
| LLM integration | LangChain |
| Primary LLM provider | Groq |
| Fallback LLM providers | OpenRouter, Google |
| Job data | Adzuna API |
| Database | PostgreSQL |
| Frontend | React, Vite |
| Deployment | Railway, Vercel |
| Database hosting | Neon |

## How It Works

1. The user submits a natural-language hiring request.
2. The agent loads available preferences and interprets the request.
3. Ambiguous requests trigger a human clarification interrupt.
4. The agent creates a search plan and requests approval.
5. The jobs tool retrieves real postings from Adzuna.
6. The graph evaluates search coverage and can broaden the search.
7. Retrieved postings are dispatched into parallel analysis batches.
8. The agent aggregates results and computes market metrics.
9. A validated market brief is generated in JSON and Markdown.

## Human-in-the-Loop

The graph uses LangGraph's `interrupt()` and `Command(resume=...)` mechanisms with PostgreSQL checkpointing.

This allows the workflow to pause for clarification or search-plan approval and resume using the same thread, without restarting the entire process.

## Failure Handling

- Transient provider failures receive bounded retries.
- Provider failures are classified before retrying.
- Context-limit failures can trigger recursive batch splitting.
- Failed LLM analysis can fall back to deterministic skill extraction.
- Search coverage is evaluated before final analysis.
- Insufficient evidence is represented explicitly instead of being converted into unsupported market claims.

## Sample Runs

The `samples/` directory contains two representative executions of the agent.

### 1. Clear Request

**Input:** AI Engineer jobs in Bangalore for freshers.

Demonstrates request interpretation, job retrieval, posting analysis, market metrics, and structured report generation.

Files:

- `request.json`
- `brief.json`
- `brief.md`

### 2. Ambiguous Request

**Input:** Engineer jobs in Texas.

Demonstrates ambiguity detection, human clarification, graph interruption, checkpoint-based resumption, and final report generation.

Files:

- `request.json`
- `clarification.json`
- `resume.json`
- `brief.json`
- `brief.md`

Both examples contain the final outputs generated by the application. The ambiguous example additionally documents the clarification interaction.

## Local Setup

### Prerequisites

- Python (use the version specified by the project configuration)
- Node.js and npm
- PostgreSQL
- API credentials for the configured LLM providers and Adzuna

### Environment Variables

Create a local environment file using the provided template:

```bash
cp .env.example .env
```

Configure the required database, LLM provider, and Adzuna credentials.

Never commit `.env` or real API credentials.

### Backend

Install the Python dependencies and run the Django migrations:

```bash
uv sync --all-packages --all-groups
uv run --package talent-scout-backend python backend/manage.py migrate
uv run --package talent-scout-backend python backend/manage.py setup_graph_storage
```

Start the backend:

```bash
DJANGO_DEBUG=true uv run --package talent-scout-backend python backend/manage.py runserver
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

The Vite development server forwards `/api` requests to the backend.

## Deployment

- Frontend: Vercel
- Backend: Railway
- PostgreSQL: Neon

The frontend communicates with the backend through the configured `/api` rewrite.

## Design Decisions

- Separate role relevance from preference compatibility to avoid incorrectly excluding relevant postings.
- Preserve the original request alongside its normalized interpretation.
- Use human clarification instead of silently guessing ambiguous requirements.
- Use deterministic Python calculations for metrics and LLMs for interpretation.
- Use parallel batch analysis to process larger result sets.
- Generate JSON and Markdown from the same validated report structure.
- Keep checkpointing separate from long-term cross-run memory.

## Limitations and Future Improvements

- Search coverage depends on Adzuna's available listings and API limits.
- Salary comparisons require sufficient currency, period, and range information.
- Cross-run user memory using LangGraph Store is not currently implemented.
- Additional job data providers and broader market coverage can improve research quality.

## Assessment Deliverables

- [1-Page Technical Write-up](docs/writeup.md)
- [Sample Runs](samples/)
- [Demo Walkthrough](ADD_VIDEO_URL)
- [Live Application](ADD_DEPLOYED_APP_URL)
