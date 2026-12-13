import { useEffect, useState } from "react";
import { ChatApp } from "./components/agents/chat-app";
import { AnimatedSidebarInset } from "./components/motion/animated-sidebar";
import {
  Message,
  MessageAvatar,
  MessageContent,
  MessageGroup,
  MessageHeader,
} from "./components/agents/message";
import {
  MessageBubble,
  MessageBubbleContent,
} from "./components/agents/message-bubble";
import { MessageScroller } from "./components/agents/message-scroller";
import { PromptInput } from "./components/agents/prompt-input";
import { AgentProgress } from "./components/agents/loading-states/agent-progress";
import { ThinkingShimmer } from "./components/agents/loading-states/thinking-shimmer";
import {
  AgentActivity,
  type AgentActivityItem,
} from "./components/agents/agent-activity";
import { ApprovalCard } from "./components/agents/approval-card";
import { Badge } from "./components/ui/badge";
import { OutlineAddIcon } from "./components/icons/outline/add";
import { OutlineAlertsIcon } from "./components/icons/outline/alerts";
import { OutlineCompassIcon } from "./components/icons/outline/compass";
import { OutlineDownloadIcon } from "./components/icons/outline/download";
import { OutlineLocationIcon } from "./components/icons/outline/location";
import { OutlineVerifiedIcon } from "./components/icons/outline/verified";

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
    run_notes: {
      postings_retrieved: number;
      postings_analysed: number;
      failed_batches: string[];
      provider_errors: string[];
    };
  } | null;
  result_markdown: string;
  evidence: {
    id: string;
    title: string;
    company: string;
    location: string;
    created: string | null;
    salary_min: number | null;
    salary_max: number | null;
    salary_currency: string | null;
    salary_period: string | null;
    url: string;
  }[];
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
  const activity: AgentActivityItem[] = run
    ? [
        {
          id: "request",
          type: "step",
          label: "Request understood",
          status: "complete",
        },
        ...(run.status === "COMPLETED"
          ? [
              {
                id: "plan",
                type: "step" as const,
                label: "Search plan approved",
                status: "complete" as const,
              },
              {
                id: "search",
                type: "step" as const,
                label: `${run.result_json?.run_notes.postings_retrieved ?? 0} postings retrieved`,
                status: "complete" as const,
              },
              {
                id: "analysis",
                type: "step" as const,
                label: `${run.result_json?.run_notes.postings_analysed ?? 0} relevant postings analysed`,
                status: "complete" as const,
              },
              {
                id: "brief",
                type: "step" as const,
                label: "Market brief prepared",
                status: "complete" as const,
              },
            ]
          : []),
      ]
    : [];

  return (
    <ChatApp open={false} className="app-shell">
      <AnimatedSidebarInset className="scout-pane">
        <header className="topbar">
          <div className="brand-mark">
            <OutlineCompassIcon size={24} />
          </div>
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
              <OutlineAddIcon size={18} /> New search
            </button>
          )}
        </header>
        <div className="workspace-content">
          <MessageScroller
            label="Scout conversation"
            busy={busy}
            className="conversation"
            viewportClassName="conversation-viewport"
          >
            <MessageGroup spacing="default">
              <Message from="assistant" id="welcome">
                <MessageAvatar>S</MessageAvatar>
                <MessageContent>
                  <MessageHeader>Market Scout</MessageHeader>
                  <MessageBubble variant="soft">
                    <MessageBubbleContent>
                      Tell me the role and location. We will review the search
                      plan together, then I will prepare a brief from live
                      Adzuna postings.
                    </MessageBubbleContent>
                  </MessageBubble>
                </MessageContent>
              </Message>
              {run && (
                <Message from="user" id="request" animateIn>
                  <MessageAvatar>You</MessageAvatar>
                  <MessageContent>
                    <MessageBubble variant="solid">
                      <MessageBubbleContent>
                        {run.request.role || "Hiring request"}
                        {run.request.location
                          ? ` in ${run.request.location}`
                          : ""}
                      </MessageBubbleContent>
                    </MessageBubble>
                  </MessageContent>
                </Message>
              )}
              {busy && (
                <Message from="assistant" id="working" animateIn>
                  <MessageAvatar>S</MessageAvatar>
                  <MessageContent>
                    <MessageBubble variant="soft">
                      <MessageBubbleContent>
                        <div role="status" className="agent-working">
                          <AgentProgress label="Working on this request" />
                          <ThinkingShimmer>
                            Checking the current step…
                          </ThinkingShimmer>
                        </div>
                      </MessageBubbleContent>
                    </MessageBubble>
                  </MessageContent>
                </Message>
              )}
              {pending?.kind === "clarification" && (
                <Message from="assistant" id="clarification" animateIn>
                  <MessageAvatar>S</MessageAvatar>
                  <MessageContent>
                    <MessageBubble variant="soft">
                      <MessageBubbleContent>
                        <h2>Clarify the request</h2>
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
                                    setAnswers({
                                      ...answers,
                                      [key]: event.target.value,
                                    })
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
                      </MessageBubbleContent>
                    </MessageBubble>
                  </MessageContent>
                </Message>
              )}
              {planApproval && (
                <Message from="assistant" id="plan" animateIn>
                  <MessageAvatar>S</MessageAvatar>
                  <MessageContent>
                    <MessageBubble variant="soft">
                      <MessageBubbleContent>
                        <div className="approval-wrap">
                          <ApprovalCard
                            title="Review the search plan"
                            description="Approve these terms before Adzuna is queried."
                            onApprove={() =>
                              act(`/api/runs/${run!.id}/resume/`, {
                                action: "approve",
                              })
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
                              <strong>
                                {planApproval.title_variants.join(", ")}
                              </strong>
                              <span>Location</span>
                              <strong>
                                {planApproval.location} ·{" "}
                                {planApproval.country_code.toUpperCase()}
                              </strong>
                              <span>Posting age</span>
                              <strong>
                                Last {planApproval.max_days_old} days
                              </strong>
                            </div>
                          </ApprovalCard>
                          {editing && plan && (
                            <form
                              className="plan-editor"
                              onSubmit={(event) => {
                                event.preventDefault();
                                act(`/api/runs/${run!.id}/resume/`, {
                                  action: "edit",
                                  plan,
                                });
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
                                    setPlan({
                                      ...plan,
                                      location: event.target.value,
                                    })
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
                                      country_code:
                                        event.target.value.toLowerCase(),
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
                        </div>
                      </MessageBubbleContent>
                    </MessageBubble>
                  </MessageContent>
                </Message>
              )}
              {run?.status === "COMPLETED" && (
                <Message from="assistant" id="complete" animateIn>
                  <MessageAvatar>S</MessageAvatar>
                  <MessageContent>
                    <MessageBubble variant="soft">
                      <MessageBubbleContent>
                        The market brief is ready. Review the evidence and
                        download either format below.
                        {!!run.result_json?.run_notes.failed_batches.length && (
                          <p className="partial-notice" role="status">
                            <OutlineAlertsIcon size={18} /> Some analysis
                            batches failed. The brief uses the postings that
                            were processed successfully; confidence may be
                            lower.
                          </p>
                        )}
                      </MessageBubbleContent>
                    </MessageBubble>
                  </MessageContent>
                </Message>
              )}
              {run?.status === "FAILED" && (
                <Message from="assistant" id="failed" animateIn>
                  <MessageAvatar>S</MessageAvatar>
                  <MessageContent>
                    <MessageBubble variant="soft">
                      <MessageBubbleContent>
                        <div className="error-message">
                          <OutlineAlertsIcon size={18} />
                          <span>
                            {run.error_message ||
                              "An error interrupted the run."}
                          </span>
                        </div>
                      </MessageBubbleContent>
                    </MessageBubble>
                  </MessageContent>
                </Message>
              )}
            </MessageGroup>
          </MessageScroller>
          {!run && (
            <section className="composer" aria-label="New hiring request">
              <div className="request-fields">
                <label>
                  <span className="label-with-icon">
                    <OutlineLocationIcon size={18} /> Location
                  </span>
                  <input
                    value={location}
                    onChange={(event) => setLocation(event.target.value)}
                    disabled={busy}
                  />
                </label>
                <label>
                  Country code <span>(if needed)</span>
                  <input
                    value={country}
                    onChange={(event) =>
                      setCountry(event.target.value.toLowerCase())
                    }
                    maxLength={2}
                    disabled={busy}
                  />
                </label>
              </div>
              <label className="role-label">Role</label>
              <PromptInput
                value={role}
                onValueChange={setRole}
                onSubmit={(value) =>
                  act("/api/runs/", {
                    role: value,
                    location,
                    country_code: country,
                  })
                }
                disabled={busy}
                minRows={1}
                maxRows={2}
                labels={{
                  placeholder: "",
                  label: "Role",
                  send: "Scout the market",
                }}
              />
            </section>
          )}
          {run && (
            <div className="run-meta">
              <Badge
                tone={
                  run.status === "COMPLETED"
                    ? "success"
                    : run.status === "FAILED"
                      ? "danger"
                      : "warning"
                }
                dot
                pulse={busy}
              >
                {run.status === "WAITING_FOR_INPUT"
                  ? "Your input needed"
                  : run.status.toLowerCase().replaceAll("_", " ")}
              </Badge>
              <span>Run {run.id.slice(0, 8)}</span>
            </div>
          )}
          {run?.status === "COMPLETED" && (
            <AgentActivity
              items={activity}
              status="complete"
              defaultOpen
              summary="How this brief was prepared"
              className="activity"
            />
          )}
          {run?.status === "COMPLETED" && run.result_json && (
            <section className="report">
              <div className="report-heading">
                <div>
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
                        view === "json"
                          ? "market-brief.json"
                          : "market-brief.md",
                        view === "json"
                          ? JSON.stringify(run.result_json, null, 2)
                          : run.result_markdown,
                        view === "json" ? "application/json" : "text/markdown",
                      )
                    }
                  >
                    <OutlineDownloadIcon size={16} /> Download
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
                      Predicted or ambiguous salary records are excluded from
                      this range.
                    </small>
                  </div>
                  <div className="card">
                    <h3>Source postings</h3>
                    <p>
                      Inspect the postings behind this brief. Salary appears
                      only when supplied by the source.
                    </p>
                    <div className="evidence-list">
                      {run.evidence.map((item) => (
                        <details key={item.id} className="evidence-item">
                          <summary>
                            <OutlineVerifiedIcon size={18} />
                            <span>
                              {item.title || "Untitled posting"}
                              <small>
                                {item.company || "Employer unknown"} ·{" "}
                                {item.location || "Location unknown"}
                              </small>
                            </span>
                          </summary>
                          <div className="evidence-details">
                            <span>
                              Posted:{" "}
                              {item.created
                                ? new Date(item.created).toLocaleDateString()
                                : "Date unavailable"}
                            </span>
                            <span>
                              Salary:{" "}
                              {item.salary_min != null &&
                              item.salary_max != null
                                ? `${item.salary_currency || ""} ${item.salary_min.toLocaleString()}–${item.salary_max.toLocaleString()} ${item.salary_period || ""}`
                                : "Not supplied"}
                            </span>
                            {item.url?.startsWith("https://") && (
                              <a
                                href={item.url}
                                target="_blank"
                                rel="noopener noreferrer"
                              >
                                View source posting ↗
                              </a>
                            )}
                          </div>
                        </details>
                      ))}
                    </div>
                  </div>
                  <p className="attribution">
                    Job posting source: Adzuna. Descriptions may be snippets;
                    the outlook reflects demand only.
                  </p>
                </>
              )}
            </section>
          )}
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
        </div>
      </AnimatedSidebarInset>
    </ChatApp>
  );
}
