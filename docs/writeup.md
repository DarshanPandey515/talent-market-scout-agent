# Talent Market Scout: design and limitations

## Architecture

A typed LangGraph StateGraph separates request assessment, clarification, approved search planning, bounded retrieval and broadening, relevance evaluation, parallel batch analysis, metrics, structured interpretation, and Markdown rendering. Original submitted input is retained alongside normalized effective hiring context. Seniority, work arrangement, remote scope and currency propagate through checkpoints, plan editing, filtering and reporting. Adzuna is exposed as a guarded LangChain tool used by the model through Pydantic AI.

## Human input and recovery

`interrupt()` pauses for material ambiguity and again for search approval. `Command(resume=...)` continues the same checkpointed thread. Clear requests do not require optional preferences. Structured question IDs bind each answer to a pending field; partial answers, refresh and same-thread retries preserve exact history. If semantic interpretation is unavailable, the graph pauses for an explicit retry instead of assuming readiness. Remote scope may remain unspecified. Plan editing preserves the original request while changing effective scope. PostgreSQL checkpoints and the owner-bound API support refresh recovery. Opt-in POST SSE streams sanitized activity and persist terminal results before completion; disconnected clients do not automatically repeat requests.

## Evidence and output

Title aliases resolve deterministic equivalence first; unresolved role matches use quote-backed model evaluation. Explicit exclusions and known preference conflicts take precedence; unknown attributes remain unknown. Open-vocabulary skill extraction supplies textual evidence and canonical aliases. A separate classification stage distinguishes actionable capabilities from domain terms; failed classification produces no unsupported recommendations. Python counts unique postings, recency, employers, skills and salary statistics. Disclosed, predicted and unknown salary provenance remain separate. The model selects interpretation from verified facts, approved titles and supported skills; JSON and Markdown render the same complete report.

## Failure modes

Snippets omit requirements, remote advertisement location does not prove candidate eligibility, retrieval is a bounded sample, and salary periods are often missing. No salary band or conversion is fabricated. Typed model failures select bounded recovery: transient retry, one context-driven batch split, or disclosed fallback. Intake requires explicit retry. Stage time bounds reserve finalization time. Confidence is per insight, so skill failures do not downgrade independent counts. The required hiring-outlook label is an explicitly unassessed placeholder: date-filtered recency and employer breadth do not establish comparative hiring difficulty, and candidate supply and time-to-hire remain unmeasured. Empty samples explicitly mark insufficient evidence rather than claiming favourable conditions.

## Next steps

Prioritize better eligibility evidence and representative retrieval, evaluate relevance and extraction against a labelled corpus, and add sourced currency conversion only when needed. Additional talent-supply evidence would make the outlook more defensible. See `analysis-policy.md` for exact formulas and thresholds. Automated fixtures and live examples are distinguished in `samples/README.md`.
