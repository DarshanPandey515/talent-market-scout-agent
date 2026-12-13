# Live sample runs

Regenerated on December 14, 2026 with live Adzuna data and the configured model providers. These examples execute the production LangGraph implementation with isolated in-memory checkpoints. API ownership, persistence, refresh, JSON and SSE behavior are tested separately; these are not persisted Neon API runs.

| Sample | Request | Retrieved | Role relevant | Retained analysis | Confirmed preferences | Conflicts | Unknown preferences |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `clear/` | Data Analyst, Bangalore, INR | 65 | 33 | 33 | 0 | 0 | 0 |
| `ambiguous/` | Engineer, Texas; clarified to Software Engineer, US | 100 | 30 | 30 | 0 | 0 | 0 |
| `ai-fresher/` | AI Engineer, Bangalore, Fresher, globally remote, USD | 62 | 4 | 1 | 0 | 3 | 1 |

The clear and ambiguous samples request no seniority or work-arrangement preference; their role-relevant postings are classified as preferences not requested. The ambiguous export retains the original Engineer/Texas request, clarification questions and answers, and the effective Software Engineer request. Both it and the clear example satisfy the required two sample paths. The additional fresher example demonstrates exclusion of known preference conflicts and retention of unknown evidence without claiming confirmed global eligibility.

Each folder contains validated JSON, Markdown rendered from that same object, and complete run notes. Original and effective request context, inferred country, matched variants and rules, source IDs and URLs, posting dates, short skill evidence excerpts, compatibility counts, pay disclosure, search history, and limitations are retained. Full descriptions and credentials are omitted.

All three runs encountered model degradation and used conservative extraction and grounded report fallbacks. Failed batches and low skill confidence are disclosed. Independent count insights are not downgraded by skill failures. These examples demonstrate bounded recovery, not high-confidence model analysis. None has a comparable salary sample; no salary conversion or recommendation is invented. The fresher run also exhausted its semantic relevance budget: only four postings had established role relevance, three conflicted with preferences, and one was retained with unknown compatibility. Unresolved titles are not classified as relevant by assumption. This is a low-coverage failure-recovery example, not a representative market estimate. Their required outlook labels are explicitly unassessed placeholders because comparative demand and candidate supply evidence are unavailable.

Automated tests use synthetic postings for extraction, title aliases, seniority conflicts, remote eligibility, salary normalization, ownership and stream recovery. Synthetic fixtures are never presented as live market evidence.

See [analysis policy](../docs/analysis-policy.md) for formulas, confidence thresholds and limitations. Existing downloaded historical briefs are not rewritten by these fixes.
