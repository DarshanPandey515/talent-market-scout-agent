import { useEffect, useState } from "react";
import { ApprovalCard } from "./components/agents/approval-card";

type Plan = {
  title_variants: string[];
  location: string;
  country_code: string;
  max_days_old: number;
  results_per_page: number;
  rationale: string;
};
type Run = {
  id: string;
  status: "CREATED" | "RUNNING" | "WAITING_FOR_INPUT" | "COMPLETED" | "FAILED";
  request: { role: string; location: string; country_code: string };
  pending_interrupt:
    | { kind: "clarification"; questions: string[] }
    | { kind: "plan_approval"; plan: Plan }
    | null;
  result_json: {
    summary: string;
    insights: {
      statement: string;
      confidence: string;
      evidence_count: number;
      evidence_posting_ids: string[];
    }[];
    recommendations: {
      suggested_title: string;
      lead_skills: string[];
      salary_band: {
        low: number | null;
        high: number | null;
        currency: string | null;
        period: string | null;
        sample_size: number;
      };
    };
    hiring_outlook: { label: string; reason: string };
  } | null;
  result_markdown: string;
  evidence: { id: string; title: string; company: string; url: string }[];
  error_message: string;
};

async function send(path: string, body?: object): Promise<Run> {
  const response = await fetch(
    `${import.meta.env.VITE_API_BASE_URL || ""}${path}`,
    {
      method: body ? "POST" : "GET",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: body ? JSON.stringify(body) : undefined,
    },
  );
  const result = await response.json();
  if (!response.ok)
    throw new Error(result.error || `Request failed (${response.status})`);
  return result;
}

function download(name: string, content: string, type: string) {
  const url = URL.createObjectURL(new Blob([content], { type }));
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  URL.revokeObjectURL(url);
}

export function App() {
  const [run, setRun] = useState<Run | null>(null);
  const [role, setRole] = useState("");
  const [location, setLocation] = useState("");
  const [country, setCountry] = useState("");
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [editing, setEditing] = useState(false);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [view, setView] = useState<"brief" | "markdown" | "json">("brief");

  useEffect(() => {
    const id = localStorage.getItem("scout-run-id");
    if (id)
      send(`/api/runs/${id}/`)
        .then(setRun)
        .catch(() => localStorage.removeItem("scout-run-id"));
  }, []);

  async function act(path: string, body: object) {
    setBusy(true);
    setError("");
    try {
      const next = await send(path, body);
      setRun(next);
      localStorage.setItem("scout-run-id", next.id);
      setEditing(false);
      setAnswers({});
    } catch (failure) {
      setError(
        failure instanceof Error ? failure.message : "Something went wrong",
      );
    } finally {
      setBusy(false);
    }
  }

  const pending = run?.pending_interrupt;
  const planApproval = pending?.kind === "plan_approval" ? pending.plan : null;
  const salary = run?.result_json?.recommendations.salary_band;
  const evidenceById = Object.fromEntries(
    (run?.evidence || []).map((item) => [item.id, item]),
  );

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand-mark">J</div>
        <div>
          <strong>Talent Market Scout</strong>
          <span>Evidence for better hiring decisions</span>
        </div>
        {run && (
          <button
            className="text-button"
            onClick={() => {
              setRun(null);
              localStorage.removeItem("scout-run-id");
            }}
          >
            New search
          </button>
        )}
      </header>
      <main>
        <div className="intro">
          <p className="kicker">TALENT INTELLIGENCE</p>
          <h1>Understand the market before you hire.</h1>
          <p>
            Search live Adzuna postings, review the search plan, and get a brief
            grounded in source evidence.
          </p>
        </div>
        {!run && (
          <section className="card request-card">
            <h2>Start a market scan</h2>
            <p>
              Tell us the role and location. We will clarify missing details
              before searching.
            </p>
            <form
              onSubmit={(event) => {
                event.preventDefault();
                act("/api/runs/", { role, location, country_code: country });
              }}
            >
              <label>
                Role
                <input
                  value={role}
                  onChange={(event) => setRole(event.target.value)}
                  placeholder="Data Analyst"
                />
              </label>
              <label>
                Location
                <input
                  value={location}
                  onChange={(event) => setLocation(event.target.value)}
                  placeholder="Bangalore"
                />
              </label>
              <label>
                Country code <span>(if the location is ambiguous)</span>
                <input
                  value={country}
                  onChange={(event) =>
                    setCountry(event.target.value.toLowerCase())
                  }
                  placeholder="in"
                  maxLength={2}
                />
              </label>
              <button className="primary" disabled={busy}>
                {busy ? "Starting…" : "Scout the market"}
              </button>
            </form>
          </section>
        )}
        {run && (
          <section className="run-header card">
            <div>
              <span className="status-pill">
                {run.status === "WAITING_FOR_INPUT"
                  ? "Your input needed"
                  : run.status.toLowerCase().replaceAll("_", " ")}
              </span>
              <h2>
                {run.request.role || "Hiring request"}
                {run.request.location ? ` in ${run.request.location}` : ""}
              </h2>
            </div>
            <small>Run {run.id.slice(0, 8)}</small>
          </section>
        )}
        {busy && (
          <p className="working" role="status">
            The agent is working on this step…
          </p>
        )}
        {pending?.kind === "clarification" && (
          <section className="card">
            <h2>Clarify the request</h2>
            <p>Answer these questions to continue the same run.</p>
            <form
              onSubmit={(event) => {
                event.preventDefault();
                act(`/api/runs/${run!.id}/resume/`, answers);
              }}
            >
              {pending.questions.map((question) => {
                const key = question.toLowerCase().includes("role")
                  ? "role"
                  : question.toLowerCase().includes("country")
                    ? "country_code"
                    : "location";
                return (
                  <label key={question}>
                    {question}
                    <input
                      value={answers[key] || ""}
                      onChange={(event) =>
                        setAnswers({ ...answers, [key]: event.target.value })
                      }
                      required
                    />
                  </label>
                );
              })}
              <button className="primary" disabled={busy}>
                Continue
              </button>
            </form>
          </section>
        )}
        {planApproval && (
          <section className="approval-wrap">
            <ApprovalCard
              title="Review the search plan"
              description="Approve these terms before Adzuna is queried."
              onApprove={() =>
                act(`/api/runs/${run!.id}/resume/`, { action: "approve" })
              }
              onRequestChanges={() => {
                setPlan(planApproval);
                setEditing(true);
              }}
              approveLabel="Approve and search"
              status={busy ? "submitting" : "pending"}
            >
              <div className="plan-grid">
                <span>Job titles</span>
                <strong>{planApproval.title_variants.join(", ")}</strong>
                <span>Location</span>
                <strong>
                  {planApproval.location} ·{" "}
                  {planApproval.country_code.toUpperCase()}
                </strong>
                <span>Posting age</span>
                <strong>Last {planApproval.max_days_old} days</strong>
              </div>
            </ApprovalCard>
            {editing && plan && (
              <form
                className="card plan-editor"
                onSubmit={(event) => {
                  event.preventDefault();
                  act(`/api/runs/${run!.id}/resume/`, { action: "edit", plan });
                }}
              >
                <h3>Edit the plan</h3>
                <label>
                  Job titles, comma separated
                  <input
                    value={plan.title_variants.join(", ")}
                    onChange={(event) =>
                      setPlan({
                        ...plan,
                        title_variants: event.target.value
                          .split(",")
                          .map((value) => value.trim())
                          .filter(Boolean),
                      })
                    }
                  />
                </label>
                <label>
                  Location
                  <input
                    value={plan.location}
                    onChange={(event) =>
                      setPlan({ ...plan, location: event.target.value })
                    }
                  />
                </label>
                <label>
                  Country code
                  <input
                    value={plan.country_code}
                    onChange={(event) =>
                      setPlan({
                        ...plan,
                        country_code: event.target.value.toLowerCase(),
                      })
                    }
                    maxLength={2}
                  />
                </label>
                <label>
                  Maximum age in days
                  <input
                    type="number"
                    min={1}
                    max={90}
                    value={plan.max_days_old}
                    onChange={(event) =>
                      setPlan({
                        ...plan,
                        max_days_old: Number(event.target.value),
                      })
                    }
                  />
                </label>
                <button className="primary" disabled={busy}>
                  Save and search
                </button>
              </form>
            )}
          </section>
        )}
        {run?.status === "COMPLETED" && run.result_json && (
          <section className="report">
            <div className="report-heading">
              <div>
                <p className="kicker">MARKET BRIEF</p>
                <h2>{run.result_json.recommendations.suggested_title}</h2>
              </div>
              <div className="actions">
                <button onClick={() => setView("brief")}>Brief</button>
                <button onClick={() => setView("markdown")}>Markdown</button>
                <button onClick={() => setView("json")}>JSON</button>
                <button
                  onClick={() =>
                    navigator.clipboard.writeText(
                      view === "json"
                        ? JSON.stringify(run.result_json, null, 2)
                        : run.result_markdown,
                    )
                  }
                >
                  Copy
                </button>
                <button
                  onClick={() =>
                    download(
                      view === "json" ? "market-brief.json" : "market-brief.md",
                      view === "json"
                        ? JSON.stringify(run.result_json, null, 2)
                        : run.result_markdown,
                      view === "json" ? "application/json" : "text/markdown",
                    )
                  }
                >
                  Download
                </button>
              </div>
            </div>
            {view === "json" ? (
              <pre className="card json-view">
                {JSON.stringify(run.result_json, null, 2)}
              </pre>
            ) : view === "markdown" ? (
              <pre className="card json-view">{run.result_markdown}</pre>
            ) : (
              <>
                <div className="card">
                  <p className="lead">{run.result_json.summary}</p>
                  <div className="metric-row">
                    <div>
                      <small>Hiring outlook</small>
                      <strong>{run.result_json.hiring_outlook.label}</strong>
                    </div>
                    <div>
                      <small>Salary evidence</small>
                      <strong>{salary?.sample_size || 0} postings</strong>
                    </div>
                    <div>
                      <small>Lead skills</small>
                      <strong>
                        {run.result_json.recommendations.lead_skills
                          .slice(0, 3)
                          .join(", ") || "Limited data"}
                      </strong>
                    </div>
                  </div>
                  <p>{run.result_json.hiring_outlook.reason}</p>
                </div>
                <div className="card">
                  <h3>Evidence-backed insights</h3>
                  {run.result_json.insights.map((insight, index) => (
                    <div className="insight" key={index}>
                      <p>{insight.statement}</p>
                      <small>
                        {insight.confidence} confidence ·{" "}
                        {insight.evidence_count} postings · Source postings:{" "}
                        {insight.evidence_posting_ids
                          .slice(0, 8)
                          .map((id, position) => {
                            const source = evidenceById[id];
                            return (
                              <span key={id}>
                                {position > 0 && ", "}
                                {source?.url?.startsWith("https://") ? (
                                  <a
                                    href={source.url}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    title={`${source.title} at ${source.company}`}
                                  >
                                    {id}
                                  </a>
                                ) : (
                                  id
                                )}
                              </span>
                            );
                          })}
                      </small>
                    </div>
                  ))}
                </div>
                <div className="card">
                  <h3>Compensation</h3>
                  <p>
                    {salary?.low != null && salary.high != null
                      ? `${salary.currency} ${salary.low.toLocaleString()}–${salary.high.toLocaleString()} ${salary.period}`
                      : "Insufficient comparable salary data."}
                  </p>
                  <small>
                    Predicted or ambiguous salary records are excluded from this
                    range.
                  </small>
                </div>
                <p className="attribution">
                  Job posting source: Adzuna. Descriptions may be snippets; the
                  outlook reflects demand only.
                </p>
              </>
            )}
          </section>
        )}
        {run?.status === "FAILED" && (
          <section className="card error-card">
            <h2>Run could not complete</h2>
            <p>{run.error_message || "An error interrupted the run."}</p>
          </section>
        )}
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
      </main>
    </div>
  );
}
