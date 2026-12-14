# Live sample runs

Regenerated on December 14, 2026 using real Adzuna postings and the configured model provider. Each graph run uses an isolated in-memory checkpointer and the same thread throughout its interrupts and resumes. API persistence, ownership, refresh and SSE are tested separately; these are not persisted Neon API runs.

| Sample | Original request | Retrieved | Role relevant | Retained analysis | Known preference conflicts | Unknown compatibility |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `clear/` | AI Engineer, Bangalore, Fresher, Remote | 83 | 50 | 22 | 28 | 22 |
| `ambiguous/` | Engineer, Texas | 100 | 29 | 29 | 0 | 0 |
| `ai-fresher/` (supplementary) | AI Engineer, Bangalore, Fresher, globally remote, USD | 83 | 50 | 22 | 28 | 22 |

## Required demonstrations

The clear run proceeded without clarification. Remote scope and currency remain unspecified. Its final skill classification was rerun against the same saved live evidence after correcting domain-versus-capability classification; retrieval and approval were not repeated. This step is recorded in execution notes. Artificial intelligence remains domain context; the recommended capabilities are LLM, Python and RAG, with low confidence reflecting incomplete extraction.

The ambiguous run asked which engineering discipline was intended and which country to search. Only those actual question IDs were answered: Software Engineer and `us`. It resumed with `Command(resume=...)` on the original thread. No seniority, work arrangement, currency or remote scope was added. Exact questions, submitted answers, original/effective requests, approval and resume events are exported.

The supplementary fresher sample requests global remote eligibility and USD. None of its retained postings establishes all requested preferences; unknown compatibility is not a confirmed match. It is optional evidence, not a replacement for either required demonstration.

## Quality and limitations

All three reports are validated, and their Markdown is rendered from the same structured data. Source IDs, excerpts, counts, clarification mappings and outlook constraints were checked before replacing exports. Every report keeps the unassessed outlook convention; none claims evidence of hiring difficulty or candidate scarcity. There is no comparable salary sample, so no salary conversion or band is invented.

All runs encountered provider timeouts and/or rejected unsupported extraction claims. The clear run marks four analysis batches incomplete; the ambiguous and supplementary runs each mark five. Classification timed out for the latter two, which therefore recommend no skills rather than ranking unknown terms by frequency. Their evidence and extracted terms remain available. These are disclosed partial-analysis demonstrations, not successful high-confidence LLM analysis.

Live acceptance checks also rejected earlier attempts that skipped a necessary role question, asked clarification for a clear request, or recommended domain context as a capability. The role and classification prompts were strengthened; the accepted files describe their actual execution paths. Semantic interpretation remains model-dependent: passing these samples does not guarantee every future model decision is correct. Deterministic tests cover diverse professions, partial answers, explicit retry, evidence validation and conservative failures.

## Reproduce

With the repository's local credentials configured:

```bash
uv run python scripts/verify_samples.py clear ambiguous ai-fresher
```

The verifier answers only actual pending role/country questions for the ambiguous case, approves the plan, and rejects incomplete or inconsistent exports. It permits one explicit interpretation retry. It never supplies optional preferences to that sample. Provider calls and Adzuna retrieval are real; incomplete attempts leave previous exports untouched. Temporary diagnostic snapshots stay outside the repository. Run notes disclose any manual reclassification of retained evidence.

See [analysis policy](../docs/analysis-policy.md) for formulas, confidence, fallback and coverage rules. Historical downloaded reports are not rewritten.
