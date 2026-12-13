import {
  AgentActivity,
  type AgentActivityItem,
} from "@/components/agents/agent-activity";
import { TodoList, type TodoItem } from "@/components/agents/todo-list";
import type { Run } from "@/lib/scout-types";
const stages = [
  ["understand", "Understand request"],
  ["plan", "Review search plan"],
  ["search", "Retrieve postings"],
  ["analyse", "Analyse postings"],
  ["brief", "Prepare brief"],
];
export function RunActivity({ run, busy }: { run: Run; busy: boolean }) {
  const events = run.activity || [];
  const latest = new Map<string, (typeof events)[number]>();
  for (const event of events) latest.set(event.task_id, event);
  const active = events.at(-1);
  const done = run.status === "COMPLETED";
  const failed = run.status === "FAILED";
  const tasks: TodoItem[] = stages.map(([id, title], index) => {
    const group = [...latest.values()].filter((event) => event.stage === id);
    const laterStarted = stages
      .slice(index + 1)
      .some(([stage]) => events.some((event) => event.stage === stage));
    const complete = done || laterStarted;
    const status = complete
      ? "completed"
      : failed && group.length
        ? "cancelled"
        : group.some((event) => event.status === "running")
          ? "in-progress"
          : "pending";
    return {
      id,
      title,
      status,
      detail:
        group.some((event) => event.status === "waiting") && !laterStarted
          ? "Your input needed"
          : undefined,
    };
  });
  const items: AgentActivityItem[] = [...latest.values()].map((event) => ({
    id: event.task_id,
    type: "trace",
    kind: event.stage === "search" ? "read" : "run",
    label: event.message,
    detail:
      event.status === "waiting"
        ? "Paused"
        : event.status === "running"
          ? "In progress"
          : event.status === "failed"
            ? "Failed"
            : event.status === "warning"
              ? "Fallback used"
              : "Complete",
  }));
  return (
    <div className="run-activity">
      <TodoList items={tasks} title="Search plan" defaultOpen={!done} />
      {!!items.length && (
        <AgentActivity
          items={items}
          status={busy ? "working" : "complete"}
          activeLabel={active?.message || "Working on your request"}
          summary={
            failed
              ? "Run interrupted"
              : done
                ? "Activity completed"
                : "Activity so far"
          }
          defaultOpen={busy}
          maxHeight={224}
        />
      )}
    </div>
  );
}
