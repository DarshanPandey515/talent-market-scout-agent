# Talent Market Scout

A hiring request → evidence-backed market brief. Users enter a role, location, and optional preferences; the agent asks clarifying questions if needed; retrieves real job postings from Adzuna; and produces a short structured report.

## Quick start

1. **Set environment** — copy `.env.example` to `.env` and fill in `DJANGO_SECRET_KEY`, `DATABASE_URL` (or `NEON_DATABASE_URL`), `ADZUNA_APPLICATION_ID`, `ADZUNA_API_KEY`, and the LLM provider key (`GROQ_API_KEY`, `OPENROUTER_API_KEY`, or `GOOGLE_API_KEY`).
2. **Install and migrate** — `uv sync --all-packages --all-groups` then `uv run --package talent-scout-backend python backend/manage.py migrate`.
3. **Run the backend** — `DJANGO_DEBUG=true uv run --package talent-scout-backend python backend/manage.py runserver`.
4. **Run the frontend** — `cd frontend && npm ci && npm run dev`. The Vite dev server forwards `/api` → Django.
5. **Open the app** — visit `http://localhost:5173`. Enter a role and location; the agent will pause if anything is ambiguous, then produce a market brief.

## Deployment

The app is deployed as:
- **Frontend**: Vercel (serves the React app, rewrites `/api/*` to the Railway URL)
- **Backend**: Railway (Django + LangGraph + Neon Postgres)
- **Health**: `GET /healthz/` → `{"status":"ok"}` (set Railway Healthcheck Path to `/healthz/`)

See `docs/deployment.md` for the full Railway/Vercel setup notes.

## How it works (high level)

```mermaid
flowchart TD
    A[Hiring request] --> B{Clear request?}
    B -- Yes --> C[Fetch postings from Adzuna]
    B -- No --> D[Ask clarifying questions]
    D --> E[User answers]
    E --> C
    C --> F[Analyse postings (skills, salary, employers)]
    F --> G[Generate brief (JSON + Markdown)]
```

- The agent uses a **LangGraph StateGraph** with a typed state schema.
- If the role or location is ambiguous, it pauses (`interrupt()`) and asks 1–3 targeted questions.
- Answers are checkpointed in PostgreSQL; the same thread resumes after a page refresh.
- Postings are split into batches so the LLM never exceeds the context window.
- The brief distinguishes: confirmed preference matches, conflicts, unknowns, and unrequested fields.
- Salary: only employer-disclosed ranges are used; no annualisation, no currency conversion, no fabrication.

## Output

A market brief with:
- **Summary** — 2–3 sentences on the role and location
- **Insights** — findings with confidence tags (high / medium / low) and evidence counts
- **Recommendations** — suggested job title, salary band (if disclosed), and lead skills
- **Hiring outlook** — Favourable / Competitive / Hard to fill, with a one-line reason
- **Run notes** — questions asked, answers given, postings analysed, assumptions

## Limits & assumptions

- The retrieved sample is **bounded**, not the total number of open jobs
- Unknown seniority, arrangement, and candidate eligibility remain unknown (not confirmed matches)
- Currency conversion is not performed; reported salaries are in the currency disclosed by the employer
- Adzuna advertisement location does not prove candidate eligibility
- Salary percentiles use disclosed range midpoints only; predicted and unknown-provenance data are excluded

## Submit samples

Two sample runs are in `samples/`:
- `ai-fresher/` — clear request (goes straight through)
- `ambiguous/` — ambiguous request (triggers the clarification pause)

Each folder contains the final brief (JSON + Markdown) and the questions the agent asked.

---

*Built as a 3-day individual project. Python 3.12, LangGraph, LangChain, Django, React, Adzuna API, Neon Postgres.*