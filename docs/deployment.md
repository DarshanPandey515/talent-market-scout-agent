# Deployment plan: Vercel frontend + Railway backend + Neon Postgres

**Status:** pre-flight code changes are implemented. Remaining work is deployment
configuration and the optional health endpoint. This revision incorporates the review
corrections: free-tier sleep, gthread workers, queue-based SSE heartbeats, explicit
CSRF/cookie checks, pool arithmetic, migration sequencing, and public-API throttling.

## Decision

| Component | Host | What runs |
|---|---|---|
| Frontend | Vercel | Vite/React static build, `/api/*` reverse-proxied to Railway |
| Backend | Railway | Existing `backend/Dockerfile`: Django/DRF + LangGraph + SSE |
| Database | Neon | Django data, sessions, Adzuna cache, LangGraph checkpoints/store |

The backend belongs on a container: one run holds a request for up to
`RUN_EXECUTION_BUDGET_SECONDS` (default 90s) while streaming SSE, keeps a PostgreSQL
connection pool (`runs/runtime.py`), and checkpoints every step in Postgres.

The browser never talks to the Railway origin directly. Vercel rewrites `/api/*` to
Railway, so API calls are same-origin and the Django session cookie set by the backend
lands on the frontend host. This avoids cross-site cookie loss and CORS. It does **not**
make the Railway URL private.

## Architecture

```
Browser
  │  https://<frontend>.vercel.app
  ▼
Vercel (static frontend + rewrite /api/*)
  │  https://<backend>.up.railway.app/api/*
  ▼
Railway container: gunicorn (1 worker, 4 threads) → Django → LangGraph
  │
  ▼
Neon Postgres (pooled URL at runtime, direct URL for schema)
```

## Free-tier availability (Railway + Neon)

Railway Free is not an always-on host. It provides $5 monthly usage credit, up to
1 vCPU / 512 MB RAM per service, and services sleep after roughly 5–10 minutes without
outbound activity. Neon Free suspends compute after about 5 minutes idle.

Consequences:

- The first request after inactivity can pay **two** cold starts: Railway wake plus Neon
  connect. Test this explicitly; it is the most likely demo surprise.
- An open database pool may keep Railway awake. Railway documents that open connections
  can prevent sleep. With `min_size=1` the pool may hold a connection after the first run;
  verify actual behaviour rather than assuming the service sleeps.
- 512 MB RAM is the hard ceiling. The backend imports Pydantic AI and LangGraph, so keep
  **one worker process**; threads share its memory.

Keep the free tiers for the assignment. Do not add Redis, Celery, or a second service.

## 1. Pre-flight changes

1. **Proxy HTTPS detection** — implemented in `settings.py`:
   `SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")`.

2. **CSRF and cookies** — mostly already correct. `CSRF_TRUSTED_ORIGINS` is already
   derived from `FRONTEND_ORIGIN` (`settings.py:50`), and production already sets
   `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, and `SESSION_COOKIE_SAMESITE="None"`.
   Required actions:
   - Set `FRONTEND_ORIGIN` to the exact `https://<frontend>.vercel.app` origin, no
     trailing slash.
   - Keep `SESSION_COOKIE_DOMAIN` **unset** so the cookie is host-only on the frontend
     origin after the rewrite.
   - Confirm `CSRF_TRUSTED_ORIGINS == [FRONTEND_ORIGIN]` in the deployed settings.
   - Verify actual `Set-Cookie` forwarding through the Vercel rewrite in DevTools.

3. **Private API responses** — implemented in `runs/views.py`: run JSON responses
   (`get_run`, `create_run`, `resume_run`) return `Cache-Control: no-store`; the SSE
   response returns `no-store, no-cache, no-transform`.

4. **Queue-based SSE heartbeat** — implemented in `runs/views.py`: graph events are
   produced in a background thread and pushed to a `queue.Queue`; the response generator
   waits with `queue.get(timeout=HEARTBEAT_SECONDS)` and yields `: keepalive\n\n` on
   `queue.Empty`. `HEARTBEAT_SECONDS` is 15. Cover by the slow-graph streaming test.

5. **Bounded DB pool** — implemented in `runs/runtime.py`:
   `max_size=int(os.getenv("DB_POOL_MAX_SIZE", "5"))`. Set `DB_POOL_MAX_SIZE=2` explicitly
   in Railway. Each worker process owns its own pool; threads share it. With one worker
   the maximum application pool is **2** connections.

6. **Throttling** — implemented in `runs/throttles.py` and applied to run creation and
   resume: session-keyed limits of `10/hour` for creation and `60/hour` for resumes, with
   rates in `REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]`. The Railway domain is publicly
   callable regardless of the Vercel rewrite. The default LocMem cache is per process;
   with one worker it is consistent, but it resets on deploy. Acceptable for the
   assignment; a cookie-resetting caller can evade the session key, so keep provider
   spend alerts enabled instead of adding Redis.

7. **Optional health endpoint** — there is no GET route returning 200. Leave the Railway
   healthcheck disabled, or add `/healthz` later. Do not point it at `/api/runs/`, which
   is POST-only and returns 405.

`backend/Dockerfile` needs no changes: it copies `pyproject.toml`, `uv.lock`,
`.python-version`, `langgraph/`, and `backend/` from the repo root, so Railway's build
context must be the repo root.

## 2. Gunicorn concurrency

SSE occupies a worker for the life of the stream. With two synchronous workers, two
active runs leave no worker for a refresh or resume, so the recovery test can fail.
Use one process with threads:

```bash
sh -c 'exec gunicorn talent_scout_backend.wsgi:application \
  --bind 0.0.0.0:${PORT:-8000} \
  --workers 1 \
  --worker-class gthread \
  --threads 4 \
  --timeout 120 \
  --graceful-timeout 120'
```

- `--timeout 120` stays above `RUN_EXECUTION_BUDGET_SECONDS=90`.
- `gthread` lets refreshes and resumes run while an SSE stream holds a thread.
- One worker keeps RSS inside 512 MB; threads add little memory.
- Test two simultaneous runs plus refresh/resume. If the process is OOM-killed, reduce
  threads before adding workers.
- Threads share the single DB pool, so `DB_POOL_MAX_SIZE=2` is a per-process total.

## 3. Neon (once)

1. Create a Neon project and database.
2. Copy both connection strings, including `?sslmode=require`:
   - **Pooled** (host contains `-pooler`) → `DATABASE_URL` (Railway runtime).
   - **Direct** (no `-pooler`) → `DATABASE_URL_DIRECT` (schema work).
3. Create the LangGraph checkpoint/store tables **once**, using the direct URL. Run from
   the repo root:

```bash
uv sync --all-packages --all-groups
export DATABASE_URL_DIRECT='postgresql://.../neondb?sslmode=require'
uv run --package talent-scout-backend python backend/manage.py setup_graph_storage
```

Production Django migrations are **not** run locally. They run only through Railway's
pre-deploy command (next section), so the production migration path has one owner.
Re-run `setup_graph_storage` only after a LangGraph upgrade.

## 4. Railway backend

1. New Project → Deploy from GitHub repo.
2. Settings:
   - **Root Directory:** repository root (required by the Dockerfile `COPY` paths).
   - **Dockerfile Path:** `backend/Dockerfile`.
   - **Build:** Docker.
3. **Start Command:** the one-worker gthread command in section 2.
4. **Pre-Deploy Command:** `python backend/manage.py migrate`.
   Railway runs it in a separate container after build and before deploy, with the
   service environment. `settings.py` selects `DATABASE_URL_DIRECT` when `migrate` is in
   `sys.argv`, so the direct URL is used automatically.
5. Environment variables:

| Variable | Value |
|---|---|
| `DJANGO_SECRET_KEY` | long random string |
| `DJANGO_DEBUG` | `false` |
| `DJANGO_ALLOWED_HOSTS` | `.up.railway.app,<frontend>.vercel.app,localhost` |
| `FRONTEND_ORIGIN` | `https://<frontend>.vercel.app` (also sets CSRF trusted origin) |
| `DATABASE_URL` | Neon pooled URL |
| `DATABASE_URL_DIRECT` | Neon direct URL |
| `LANGGRAPH_STRICT_MSGPACK` | `true` |
| `GROQ_API_KEY` / `OPENROUTER_API_KEY` / `GOOGLE_API_KEY` | configured provider key(s) |
| `GROQ_MODEL` / `OPENROUTER_MODEL` / `GEMINI_MODEL` | model available to that account |
| `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` | Adzuna credentials |
| `ADZUNA_COUNTRY_DEFAULT` | e.g. `in` |
| `MAX_ADZUNA_REQUESTS_PER_RUN` | `6` |
| `MAX_BROADEN_ATTEMPTS` | `2` |
| `MINIMUM_RELEVANT_POSTINGS` | `50` |
| `RUN_EXECUTION_BUDGET_SECONDS` | `90` |
| `LLM_TIMEOUT_SECONDS` | `30` |
| `MAX_LLM_CONCURRENCY` | `3` |
| `DB_POOL_MAX_SIZE` | `2` (required by the bounded pool) |

Connection budget with one worker: **1 × 2 = 2** application pool connections. If a
second Railway instance is ever added, the ceiling doubles; size it against the Neon plan.

## 5. Vercel frontend

1. New Project → same repo.
2. Settings:
   - **Root Directory:** `frontend/`
   - **Framework:** Vite
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
   - **`VITE_API_BASE_URL`:** leave unset. `frontend/src/lib/scout-api.ts` then uses a
     relative base, so requests go to `/api/*` on the frontend origin.
3. Add `frontend/vercel.json`:

```json
{
  "$schema": "https://openapi.vercel.sh/vercel.json",
  "rewrites": [
    {
      "source": "/api/:path*",
      "destination": "https://<backend>.up.railway.app/api/:path*"
    }
  ]
}
```

Replace the destination with the real Railway domain and redeploy if it changes. The
rewrite is a reverse proxy only; it does not authenticate callers.

## 6. Deploy order

1. Create the Neon project and copy both URLs.
2. Run `setup_graph_storage` once with the direct URL.
3. Deploy Railway. Its pre-deploy command runs Django migrations before the new container
   goes live. Verify the backend directly with curl.
4. Deploy Vercel with the Railway rewrite.
5. Set the final Vercel URL in Railway's `FRONTEND_ORIGIN`; redeploy the backend if it
   changed.
6. Run the verification checklist.

## 7. Verification checklist

Use the deployed frontend URL. This app has no registration/login: ownership is the
Django session key created on the first API call.

1. **Cold start after inactivity.** Leave both free services idle for 10+ minutes, then
   open the frontend and create a run. Measure time and confirm the run still completes.
   Note whether the open pool prevented Railway sleep.
2. **Create and stream.** Confirm `run`, `activity`, then pause/result arrive
   incrementally over one `text/event-stream` request, not as one buffered body.
3. **Approval and report.** Review the plan, approve it, and confirm search, analysis, and
   a rendered brief with evidence links.
4. **Concurrency.** Start two SSE runs, then refresh and resume while both are active.
   With 1 worker × 4 threads all three should progress.
5. **Heartbeat.** Force a slow model call and confirm `: keepalive` frames arrive during
   the idle period and the proxy does not drop the stream.
6. **Refresh recovery.** Refresh during RUNNING or WAITING_FOR_INPUT; the same run ID is
   restored from `GET /api/runs/{id}/` and the graph resumes from its checkpoint.
7. **Clarification resume.** Submit an ambiguous role, answer the clarification, and
   confirm the same thread continues. A duplicate resume returns 409.
8. **CSRF and cookies.** In DevTools, confirm the session cookie is stored on the Vercel
   host, is `Secure`, and is sent on `/api/*`. Unsafe POSTs succeed through the rewrite.
9. **Throttling.** Call run creation directly on the Railway URL; after the configured
   threshold it must return 429 rather than spending more model/Adzuna budget.
10. **Direct backend check** (bypassing the rewrite):

```bash
curl -i -X POST https://<backend>.up.railway.app/api/runs/ \
  -H 'Content-Type: application/json' \
  -H 'Accept: text/event-stream' \
  -d '{"role":"Data Engineer","location":"Bengaluru"}'
```

11. **Database check.** In Neon, confirm `scoutrun`, `scoutrunposting`,
    `adzunasearchcache`, and the LangGraph checkpoint/store tables have rows.

## 8. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Railway and Neon both cold-starting | Test after 10+ min idle; allow extra time on the first demo request. |
| 512 MB RAM limit with LangGraph imports | One worker; monitor RSS; reduce threads if OOM. |
| SSE worker starvation | 1 worker × 4 gthread threads; concurrency test in step 4. |
| Idle stream dropped during a slow LLM call | Queue-based 15s heartbeat (implemented); verify with a slow call. |
| Neon pooler + psycopg3 prepared statements | If `prepared statement already exists` appears, use the direct URL at runtime or set `prepare_threshold=None` on the Django/pool connections. |
| Pool keeps Railway awake or exhausts Neon connections | Explicit `DB_POOL_MAX_SIZE=2`; verify sleep behaviour; one instance. |
| Public Railway URL bypasses the rewrite | DRF throttling keyed by session/IP; monitor provider usage. |
| Railway domain regenerated | Update `frontend/vercel.json` and redeploy. |
| Preview deployments hit production backend/DB | Disable backend previews or use a Neon branch per preview. |
| Migrations run on every deploy | Pre-deploy runs `migrate` only; `setup_graph_storage` stays manual and one-time. |

## 9. Rollback

- **Frontend:** Vercel → Deployments → promote the previous deployment.
- **Backend:** Railway → Deployments → redeploy the previous image.
- **Database:** use a Neon branch or point-in-time restore. Avoid destructive migrations;
  if one lands, roll back the app before rolling back the schema.
- Production migrations have one owner (Railway pre-deploy), so there is no second
  migration path to reconcile during rollback.

## 10. Fallback

If Railway is unavailable, the same container can run on Fly.io, Render, or any Docker
host. Only the rewrite destination and `FRONTEND_ORIGIN` change. The all-Vercel path
(two Vercel projects, Python runtime, `maxDuration: 300`) remains possible but adds
serverless cold starts, per-instance pools, and uv workspace packaging risk; it is not the
recommended path for this assignment.
