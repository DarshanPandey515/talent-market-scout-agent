import { useEffect, useRef, useState } from "react";
import { ChatApp } from "@/components/agents/chat-app";
import { AnimatedSidebarInset } from "@/components/motion/animated-sidebar";
import {
  Message,
  MessageContent,
  MessageGroup,
  MessageHeader,
} from "@/components/agents/message";
import {
  MessageBubble,
  MessageBubbleContent,
} from "@/components/agents/message-bubble";
import { MessageScroller } from "@/components/agents/message-scroller";
import { PromptInput } from "@/components/agents/prompt-input";
import { ApprovalCard } from "@/components/agents/approval-card";
import { ToolApproval } from "@/components/agents/tool-approval";
import { ThinkingShimmer } from "@/components/agents/loading-states/thinking-shimmer";
import { Input } from "@/components/motion/input";
import { PressButton } from "@/components/ui/press-button";
import { GlassAddIcon } from "@/components/icons/glass/add";
import { GlassLocationIcon } from "@/components/icons/glass/location";
import { GlassAlertsIcon } from "@/components/icons/glass/alerts";
import { MarketBrief } from "@/components/scout/market-brief";
import { RunActivity } from "@/components/scout/run-activity";
import {
  HiringPreferences,
  RemoteMarket,
} from "@/components/scout/hiring-preferences";
import { PlanEditor } from "@/components/scout/plan-editor";
import { getRun, sendRun } from "@/lib/scout-api";
import type { Activity, Run } from "@/lib/scout-types";

export function App() {
  const [run, setRun] = useState<Run | null>(null);
  const [role, setRole] = useState("");
  const [location, setLocation] = useState("");
  const [seniority, setSeniority] = useState("");
  const [workMode, setWorkMode] = useState("");
  const [currency, setCurrency] = useState("");
  const [remoteScope, setRemoteScope] = useState("");
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [restoring, setRestoring] = useState(true);
  const [error, setError] = useState("");
  const inFlight = useRef(false);
  const runId = useRef<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    const id = localStorage.getItem("scout-run-id");
    runId.current = id;
    if (!id) {
      setRestoring(false);
      return;
    }
    getRun(id)
      .then((saved) => {
        if (!cancelled) setRun(saved);
      })
      .catch(() => {
        if (!cancelled) {
          setError(
            "The previous search could not be restored. You can start a new search.",
          );
        }
      })
      .finally(() => {
        if (!cancelled) setRestoring(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!run || run.status !== "RUNNING" || busy) return;
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout>;
    const poll = async () => {
      try {
        const saved = await getRun(run.id);
        if (!cancelled) {
          setRun(saved);
          if (saved.status === "RUNNING") timer = setTimeout(poll, 1500);
        }
      } catch {
        if (!cancelled)
          setError(
            "Connection lost. Refresh to check the saved search; no request has been repeated.",
          );
      }
    };
    timer = setTimeout(poll, 1500);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [run?.id, run?.status, busy]);

  async function act(path: string, body: object) {
    if (inFlight.current) return;
    inFlight.current = true;
    if (path === "/api/runs/") {
      runId.current = null;
      localStorage.removeItem("scout-run-id");
    }
    setBusy(true);
    setError("");
    let terminal = false;
    try {
      for await (const event of sendRun(path, body)) {
        if (["run", "result", "error"].includes(event.event)) {
          const saved = event.data as Run;
          runId.current = saved.id;
          localStorage.setItem("scout-run-id", saved.id);
          setRun(saved);
          if (event.event !== "run") {
            terminal = true;
            setEditing(false);
            setAnswers({});
          }
        } else if (event.event === "activity") {
          const activity = event.data as Activity;
          setRun((current) =>
            current
              ? {
                  ...current,
                  activity: [
                    ...(current.activity || []).filter(
                      (item) => item.sequence !== activity.sequence,
                    ),
                    activity,
                  ],
                }
              : current,
          );
        }
      }
      if (!terminal)
        throw new Error(
          "The activity connection ended before the server confirmed the result.",
        );
    } catch (failure) {
      setError(
        failure instanceof Error
          ? failure.message
          : "The request could not complete.",
      );
      if (runId.current) {
        try {
          setRun(await getRun(runId.current));
        } catch {
          setError(
            "Connection lost. Refresh to check the saved search; no request has been repeated.",
          );
        }
      }
    } finally {
      inFlight.current = false;
      setBusy(false);
    }
  }

  const pending =
    run?.status === "WAITING_FOR_INPUT" ? run.pending_interrupt : null;
  const approval = pending?.kind === "plan_approval" ? pending.plan : null;
  const working = busy || run?.status === "RUNNING";
  const startNew = () => {
    setRun(null);
    setEditing(false);
    setAnswers({});
    setError("");
    runId.current = null;
    localStorage.removeItem("scout-run-id");
  };

  return (
    <ChatApp open={false} openMobile={false} className="scout-app">
      <AnimatedSidebarInset className="scout-pane">
        <header className="scout-header">
          <h1>Talent Market Scout</h1>
          {run && (
            <PressButton variant="ghost" onClick={startNew} disabled={working}>
              <GlassAddIcon size={20} /> New search
            </PressButton>
          )}
        </header>
        <MessageScroller
          label="Scout conversation"
          busy={working}
          navigation="rail"
          className="scout-conversation"
          viewportClassName="conversation-viewport"
          contentClassName="conversation-content"
        >
          <MessageGroup spacing="default">
            {!run && (
              <Message from="assistant" id="welcome">
                <MessageContent>
                  <MessageHeader>Market Scout</MessageHeader>
                  <MessageBubble variant="ghost">
                    <MessageBubbleContent>
                      <h2>What role are you hiring for?</h2>
                      <p>
                        Enter a role and location. Review the search plan, then
                        explore a market brief grounded in live Adzuna postings.
                      </p>
                    </MessageBubbleContent>
                  </MessageBubble>
                </MessageContent>
              </Message>
            )}
            {restoring && (
              <Message from="assistant" id="restoring">
                <MessageContent>
                  <ThinkingShimmer>Restoring your search</ThinkingShimmer>
                </MessageContent>
              </Message>
            )}
            {run && (
              <>
                <Message from="user" id="request">
                  <MessageContent>
                    <MessageHeader>You</MessageHeader>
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
                <Message from="assistant" id="activity">
                  <MessageContent>
                    <MessageHeader>Market Scout</MessageHeader>
                    <RunActivity run={run} busy={working} />
                  </MessageContent>
                </Message>
              </>
            )}
            {busy && !run && (
              <Message from="assistant" id="starting">
                <MessageContent>
                  <ThinkingShimmer>Understanding your request</ThinkingShimmer>
                </MessageContent>
              </Message>
            )}
            {pending?.kind === "clarification" && (
              <Message from="assistant" id="clarification">
                <MessageContent>
                  <ApprovalCard
                    title="A little more detail"
                    description="Help me make this search specific."
                    status={busy ? "submitting" : "pending"}
                    approveLabel="Continue"
                    onApprove={() => {
                      const supplied = Object.fromEntries(
                        (pending.question_items ?? [])
                          .filter((q) => answers[q.id]?.trim())
                          .map((q) => [q.id, answers[q.id]]),
                      );
                      if (!Object.keys(supplied).length) {
                        setError("Please answer at least one question.");
                        return;
                      }
                      act(`/api/runs/${run!.id}/resume/`, {
                        answers: supplied,
                      });
                    }}
                  >
                    <div className="clarification-fields">
                      {(pending.question_items ?? []).map((question) =>
                        question.field === "remote_scope" ? (
                          <RemoteMarket
                            key={question.id}
                            value={answers[question.id] || ""}
                            onChange={(value) =>
                              setAnswers((current) => ({
                                ...current,
                                [question.id]: value,
                              }))
                            }
                            disabled={busy}
                          />
                        ) : (
                          <Input
                            key={question.id}
                            label={
                              question.field === "country_code"
                                ? `${question.text} Use a two-letter country code.`
                                : question.text
                            }
                            value={answers[question.id] || ""}
                            onChange={(value) =>
                              setAnswers((current) => ({
                                ...current,
                                [question.id]:
                                  question.field === "country_code"
                                    ? value.toLowerCase()
                                    : value,
                              }))
                            }
                            disabled={busy}
                          />
                        ),
                      )}
                      {!pending.question_items?.length && (
                        <p>
                          This saved clarification uses an older format. Start a
                          new request to continue safely.
                        </p>
                      )}
                    </div>
                  </ApprovalCard>
                </MessageContent>
              </Message>
            )}
            {pending?.kind === "interpretation_retry" && (
              <Message from="assistant" id="interpretation-retry">
                <MessageContent>
                  <ApprovalCard
                    title="Interpretation unavailable"
                    description={pending.message}
                    status={busy ? "submitting" : "pending"}
                    approveLabel="Retry interpretation"
                    onApprove={() =>
                      act(`/api/runs/${run!.id}/resume/`, { action: "retry" })
                    }
                  />
                </MessageContent>
              </Message>
            )}
            {pending?.kind === "intake_incomplete" && (
              <Message from="assistant" id="intake-incomplete">
                <MessageContent>{pending.message}</MessageContent>
              </Message>
            )}
            {approval && (
              <Message from="assistant" id="approval">
                <MessageContent>
                  {editing ? (
                    <PlanEditor
                      plan={approval}
                      busy={busy}
                      onSave={(plan) =>
                        act(`/api/runs/${run!.id}/resume/`, {
                          action: "edit",
                          plan,
                        })
                      }
                      onCancel={() => setEditing(false)}
                    />
                  ) : (
                    <ToolApproval
                      tool="Adzuna job search"
                      title="Review the search plan"
                      description="Approve these terms before searching live postings."
                      status={busy ? "approving" : "pending"}
                      defaultOpen
                      parameters={[
                        {
                          id: "titles",
                          label: "Job titles",
                          value: approval.title_variants.join(", "),
                        },
                        {
                          id: "location",
                          label: "Location",
                          value: approval.location,
                        },
                        {
                          id: "country",
                          label: "Country",
                          value: approval.country_code.toUpperCase(),
                        },
                        ...[
                          ["Seniority", approval.seniority],
                          ["Work arrangement", approval.work_mode],
                          [
                            "Remote market",
                            approval.remote_scope?.replaceAll("_", " "),
                          ],
                          ["Reporting currency", approval.currency],
                          ["Include", approval.inclusions?.join(", ")],
                          ["Exclude", approval.exclusions?.join(", ")],
                        ]
                          .filter(([, value]) => value)
                          .map(([label, value]) => ({
                            id: label!,
                            label: label!,
                            value: value!,
                          })),
                        {
                          id: "age",
                          label: "Posting age",
                          value: `Last ${approval.max_days_old} days`,
                        },
                        {
                          id: "target",
                          label: "Target relevant postings",
                          value: approval.target_postings ?? 50,
                        },
                        {
                          id: "broadening",
                          label: "If evidence is sparse",
                          value:
                            "Up to two searches with older postings (up to 90 days); retain your criteria",
                        },
                        {
                          id: "limit",
                          label: "Results per page",
                          value: approval.results_per_page,
                        },
                      ]}
                      labels={{
                        allowOnce: "Approve and search",
                        deny: "Edit plan",
                      }}
                      onApprove={() =>
                        act(`/api/runs/${run!.id}/resume/`, {
                          action: "approve",
                        })
                      }
                      onDeny={() => setEditing(true)}
                    />
                  )}
                </MessageContent>
              </Message>
            )}
            {run?.status === "COMPLETED" && run.result_json && (
              <Message from="assistant" id="brief">
                <MessageContent>
                  <MarketBrief run={run} />
                </MessageContent>
              </Message>
            )}
            {run?.status === "FAILED" && (
              <Message from="assistant" id="failed">
                <MessageContent>
                  <div className="notice error" role="alert">
                    <GlassAlertsIcon size={24} />
                    <div>
                      <strong>The search could not complete</strong>
                      <p>{run.error_message}</p>
                    </div>
                  </div>
                </MessageContent>
              </Message>
            )}
            {error && (
              <Message from="assistant" id="error">
                <MessageContent>
                  <div className="notice error" role="alert">
                    <GlassAlertsIcon size={20} />
                    <span>{error}</span>
                  </div>
                </MessageContent>
              </Message>
            )}
          </MessageGroup>
        </MessageScroller>
        <footer className="composer-footer">
          {!run ? (
            <PromptInput
              value={role}
              disabled={busy || restoring}
              onSubmit={() =>
                act("/api/runs/", {
                  role: role.trim(),
                  location: location.trim(),
                  country_code: "",
                  seniority,
                  work_mode: workMode.toLowerCase().trim(),
                  currency,
                  remote_scope: remoteScope.toLowerCase().trim(),
                })
              }
              className="request-composer"
              content={
                <div className="grid gap-3">
                  <div className="composer-fields">
                    <Input
                      label="Role"
                      value={role}
                      onChange={setRole}
                      required
                      maxLength={100}
                      disabled={busy || restoring}
                    />
                    <Input
                      label="Location"
                      value={location}
                      onChange={setLocation}
                      leftIcon={<GlassLocationIcon size={20} />}
                      required
                      maxLength={120}
                      disabled={busy || restoring}
                    />
                  </div>
                  <HiringPreferences
                    seniority={seniority}
                    workMode={workMode}
                    currency={currency}
                    remoteScope={remoteScope}
                    setSeniority={setSeniority}
                    setWorkMode={setWorkMode}
                    setCurrency={setCurrency}
                    setRemoteScope={setRemoteScope}
                    disabled={busy || restoring}
                  />
                </div>
              }
              submitControl={
                <PressButton
                  type="submit"
                  disabled={!role.trim() || !location.trim() || restoring}
                  state={busy ? "loading" : error ? "error" : "idle"}
                  errorText="Try search again"
                  loadingText="Preparing search…"
                >
                  Scout the market
                </PressButton>
              }
            />
          ) : (
            <div className="composer-status" role="status">
              <span>
                {working
                  ? "The scout is working on your request."
                  : pending
                    ? "Review the request above to continue."
                    : run.status === "COMPLETED"
                      ? "Your market brief is ready."
                      : "Start a new search to try again."}
              </span>
              {!working && !pending && (
                <PressButton variant="outline" onClick={startNew}>
                  <GlassAddIcon size={20} /> New search
                </PressButton>
              )}
            </div>
          )}
        </footer>
      </AnimatedSidebarInset>
    </ChatApp>
  );
}
