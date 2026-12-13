# Live sample runs

Regenerated on December 13, 2026 with live Adzuna data and the configured model providers. These examples execute the same LangGraph implementation with an isolated in-memory checkpointer; API ownership, refresh, JSON and SSE behavior are tested separately. They do not represent persisted Neon API runs.

| Sample | Request | Retrieved | Relevant | Employer-disclosed pay | Comparable salary records |
| --- | --- | ---: | ---: | ---: | ---: |
| `clear/` | Data Analyst, Bangalore, report in INR | 50 | 50 | 5 (10%) | 0 |
| `ambiguous/` | Engineer, Texas; clarified to Software Engineer | 50 | 48 | 7 (14.6%) | 0 |

Each folder contains the final validated JSON, Markdown rendered from that same object, and complete run notes. Original and effective request context, relevance decisions, source IDs and URLs, employer counts, skill evidence counts, disclosure coverage, search history, and limitations are retained. Posting descriptions and credentials are not included.

The latest live runs encountered model request-budget failures and used conservative skill extraction and grounded report fallbacks. All degraded batches are disclosed; count insights remain independent from skill failures. These samples demonstrate bounded recovery, not high-confidence model analysis. Missing explicit pay periods prevent comparable salary recommendations even when pay is disclosed.

Additional live verification during implementation completed Software Engineer (49 relevant / 50 retrieved), senior ML Engineer (38 / 50), and GenAI (50 / 50) searches. Those runs also recorded degraded model batches. Their metrics describe the retrieved samples, not total market size or candidate availability.

Automated tests use synthetic postings, including open-vocabulary quote validation, rejected claims, zero results, more than 200 postings, title aliases, remote scope, salary normalization, API ownership and stream recovery. Synthetic fixtures are never presented as live market evidence.

See [analysis policy](../docs/analysis-policy.md) for formulas, confidence thresholds, the required-label outlook convention, and limitations. Existing downloaded historical briefs are not rewritten by these fixes.
