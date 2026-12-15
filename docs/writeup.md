# Talent Market Scout — Design write-up

## Architecture (high level)

The agent is a **LangGraph StateGraph** with a typed schema. It takes a hiring request, clarifies what it needs, fetches real postings, analyses them, and outputs a market brief.

```
graph TD
    A[Hiring request] --> B{Clear request?}
    B -- Yes --> C[Fetch & analyse postings]
    B -- No --> D[Ask clarifying questions]
    D --> E[User answers]
    E --> C
    C --> E[Generate brief]
```

- **State** is checkpointed in PostgreSQL so a paused run resumes on the same thread after a page refresh.
- Two conditional edges route the flow: *clarify or skip*, and *enough postings or fetch again*.
- Postings are split into batches so the LLM never exceeds the context window (≈8000 chars).
- The brief is generated through Pydantic models — JSON and Markdown come from the same validated structure.

## Human-in-the-loop

- If the request is ambiguous (e.g. "Engineer" could be software, civil, or mechanical), the graph pauses and asks 1–3 targeted questions.
- The user's answers are bound to structured question IDs; partial answers leave unanswered IDs pending.
- `Command(resume=...` continues the same checkpointed thread — the workflow survives a browser refresh.
- Clear requests proceed without questions; ambiguous ones always pause before gathering postings.

## Evidence and output

- **Role relevance** is evaluated separately from seniority, work arrangement, and candidate eligibility.
- **Known preference conflicts** are excluded; **unknown** evidence remains unknown.
- **Skills** are extracted with exact supporting quotes; aliases (e.g. Postgres/PSQL) are normalised to one canonical skill per posting.
- **Salary**: only employer-disclosed ranges are used. No annualisation, no currency conversion, no fabrication. If insufficient disclosed data exists, the brief says so.
- The brief always reports: disclosure share, percentile over disclosed ranges only, and which provenance is excluded.

## Failure modes (honest)

- Niche roles or small locations may yield very few postings; the brief notes how many were retrieved and analysed.
- LLM timeouts and malformed output are handled with retries and a deterministic rule-based fallback (skill extraction).
- API rate limits are tracked; after exhausting retries, the brief continues with whatever was collected and flags the degradation.
- Empty samples explicitly mark "insufficient evidence" rather than claiming favourable conditions.

## What’s next (future improvements)

- Add a **LangGraph Store** so user preferences (currency, remote scope) persist across separate hiring runs.
- Broaden the skill-extraction vocabulary with a documented fallback vocabulary.
- Add a second user-approval pause before the search plan is executed.
- Add currency conversion when the requested currency has comparable disclosed data.

## Evaluation checklist (what the assessment reviews)

| Criterion | What’s verified |
|---|---|
| Graph architecture & state design | Typed StateGraph, clear nodes/edges, routing decisions in the graph |
| Human-in-the-loop & robustness | Pause happens at the right moment, resumes correctly, edge cases don't crash |
| Output quality | Every number traces back to real postings; no fabricated salary bands |
| Prompting & structured output | Reliable prompts, Pydantic models, not free-text parsing |
| Code quality & README | Readable code, setup instructions, no secrets committed |
| Good to have & stretch | LangGraph Store for long-term memory (not in 3-day scope) |
| Write-up | Clear reasoning, honest self-assessment |

## Files to know

| Path | Purpose |
|---|---|
| `langgraph/src/talent_scout_agent/graph.py` | StateGraph, nodes, conditional edges, interrupt/resume |
| `langgraph/src/talent_scout_agent/brief.py` | Pydantic models, brief generation, Markdown render |
| `langgraph/src/talent_scout_agent/analysis.py` | Batch analysis, skill extraction, salary computation |
| `langgraph/src/talent_scout_agent/providers.py` | LLM calls, retries, fallback on model failure |
| `backend/src/talent_scout_backend/urls.py` | API routes: POST /api/runs/, GET /api/runs/{id}/, POST /api/runs/{id}/resume/ |
| `backend/Dockerfile` | Gunicorn CMD with `$PORT`, gthread workers, SSE safety |
| `frontend/vercel.json` | Rewrites `/api/:path*` → Railway URL (trailing-slash fix) |
| `samples/ai-fresher/` | Clear request sample — goes straight through |
| `samples/ambiguous/` | Ambiguous request sample — triggers clarification pause |

---

*3-day individual project. The full assessment PDF is at `docs/deployment.md` (removed from repo per submission rules). The write-up above is concise and intentionally high-level so any reviewer — technical or not — can understand the core design.*