import { useState } from "react";
import { StreamingResponse } from "@/components/agents/streaming-response";
import {
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from "@/components/motion/tabs";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/motion/card";
import { StatefulButton } from "@/components/motion/button/stateful";
import { GlassDownloadIcon } from "@/components/icons/glass/download";
import { GlassVerifiedIcon } from "@/components/icons/glass/verified";
import type { Run } from "@/lib/scout-types";
export function MarketBrief({ run }: { run: Run }) {
  const [view, setView] = useState<"brief" | "markdown" | "json">("brief");
  const [downloaded, setDownloaded] = useState(false);
  const brief = run.result_json!;
  const salary = brief.recommendations.salary_band;
  const evidence = new Map(run.evidence.map((item) => [item.id, item]));
  const output =
    view === "json" ? JSON.stringify(brief, null, 2) : run.result_markdown;
  const download = () => {
    const url = URL.createObjectURL(
      new Blob([output], {
        type: view === "json" ? "application/json" : "text/markdown",
      }),
    );
    const link = document.createElement("a");
    link.href = url;
    link.download = view === "json" ? "market-brief.json" : "market-brief.md";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    setDownloaded(true);
  };
  return (
    <StreamingResponse
      status="complete"
      showActions={false}
      announce={false}
      contentClassName="brief-content"
      className="market-brief"
    >
      <div className="brief-heading">
        <h2>{brief.recommendations.suggested_title}</h2>
        <GlassVerifiedIcon size={24} />
      </div>
      <Tabs
        value={view}
        onValueChange={(value) => {
          setView(value);
          setDownloaded(false);
        }}
        variant="underline"
        className="min-w-0"
      >
        <div className="output-controls" aria-label="Brief output controls">
          <TabsList aria-label="Brief format" wrapperClassName="w-auto">
            <TabsTrigger value="brief">Brief</TabsTrigger>
            <TabsTrigger value="markdown">Markdown</TabsTrigger>
            <TabsTrigger value="json">JSON</TabsTrigger>
          </TabsList>
          <StatefulButton
            variant="outline"
            className="focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
            onClick={download}
            state={downloaded ? "success" : "idle"}
            successText="Downloaded"
            icon={<GlassDownloadIcon size={20} />}
          >
            Download
          </StatefulButton>
        </div>
        <TabsContent value="markdown">
          <pre className="output-source">{run.result_markdown}</pre>
        </TabsContent>
        <TabsContent value="json">
          <pre className="output-source">{JSON.stringify(brief, null, 2)}</pre>
        </TabsContent>
        <TabsContent value="brief">
          <div className="grid gap-4">
            <p>{brief.summary}</p>
            {!!brief.run_notes.failed_batches.length && (
              <p className="notice">
                Some analysis batches used deterministic fallback. Review
                confidence and supporting evidence before sharing.
              </p>
            )}
            {!!brief.run_notes.provider_errors.length && (
              <details className="run-notes">
                <summary>Analysis notes</summary>
                <ul>
                  {brief.run_notes.provider_errors.map((note, index) => (
                    <li key={index}>{note}</li>
                  ))}
                </ul>
              </details>
            )}
            <div className="brief-metrics">
              <div>
                <span>Hiring outlook</span>
                <strong>{brief.hiring_outlook.label}</strong>
              </div>
              <div>
                <span>Salary sample</span>
                <strong>{salary.sample_size} postings</strong>
              </div>
              <div>
                <span>Lead skills</span>
                <strong>
                  {brief.recommendations.lead_skills.join(", ") ||
                    "Limited evidence"}
                </strong>
              </div>
            </div>
            <p>{brief.hiring_outlook.reason}</p>
            <h3>What the evidence shows</h3>
            {brief.insights.map((insight, index) => (
              <div className="brief-insight" key={index}>
                <p>{insight.statement}</p>
                <div className="insight-meta">
                  {insight.confidence} confidence · {insight.evidence_count}{" "}
                  postings
                </div>
                <div className="evidence-links">
                  {insight.evidence_posting_ids.slice(0, 8).map((id) => {
                    const item = evidence.get(id);
                    return item?.url?.startsWith("https://") ? (
                      <a
                        key={id}
                        href={item.url}
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        {item.company || item.title} ↗
                      </a>
                    ) : (
                      <span key={id}>Posting {id}</span>
                    );
                  })}
                </div>
              </div>
            ))}
            <Card size="compact">
              <CardHeader>
                <CardTitle as="h3">Compensation</CardTitle>
              </CardHeader>
              <CardContent>
                <p>
                  {salary.low != null && salary.high != null
                    ? `${salary.currency} ${salary.low.toLocaleString()}–${salary.high.toLocaleString()} ${salary.period}`
                    : "Insufficient comparable salary data."}
                </p>
                <p className="muted">
                  Predicted or ambiguous records are excluded from this range.
                </p>
              </CardContent>
            </Card>
            <details className="source-postings">
              <summary>Inspect {run.evidence.length} source postings</summary>
              <div className="source-list">
                {run.evidence.map((item) => (
                  <Card size="compact" key={item.id}>
                    <CardHeader>
                      <CardTitle as="h3">{item.title}</CardTitle>
                    </CardHeader>
                    <CardContent>
                      <p>
                        {item.company || "Employer unavailable"} ·{" "}
                        {item.location || "Location unavailable"}
                      </p>
                      <p className="muted">
                        Posted{" "}
                        {item.created
                          ? new Date(item.created).toLocaleDateString()
                          : "date unavailable"}
                      </p>
                      <p>
                        Salary:{" "}
                        {item.salary_min != null || item.salary_max != null
                          ? `${item.salary_currency || "Currency unspecified"} ${item.salary_min?.toLocaleString() ?? "Unspecified"}–${item.salary_max?.toLocaleString() ?? "Unspecified"} ${item.salary_period || "period unspecified"}`
                          : "Not supplied"}
                      </p>
                      {item.url?.startsWith("https://") && (
                        <a
                          href={item.url}
                          target="_blank"
                          rel="noopener noreferrer"
                        >
                          View source posting ↗
                        </a>
                      )}
                    </CardContent>
                  </Card>
                ))}
              </div>
            </details>
            <p className="attribution">
              Job posting source: Adzuna. Descriptions may be snippets. The
              outlook reflects demand only.
            </p>
          </div>
        </TabsContent>
      </Tabs>
    </StreamingResponse>
  );
}
