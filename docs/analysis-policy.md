# Evidence and analysis policy

## Hiring intent and search scope

The API retains the exact submitted object in `raw_request`. `hiring_request` holds the normalized, effective context. Existing seniority and work-mode fields are reused; currency and remote scope are optional. Clarification merges answers without replacing the original input. Explicit plan edits change effective context and preserve original input.

Missing remote scope remains unspecified and does not trigger a question. Remote scope distinguishes candidate location, employer advertisement location, and global eligibility. Adzuna advertisement location alone proves none of these eligibility conditions. Unknown seniority, arrangement, and eligibility stay unknown. Reports disclose incomplete remote coverage. Currency is a reporting preference, never a required keyword in job descriptions.

Every new or updated request receives structured semantic interpretation, without job-title gates. Required questions have stable IDs, fields and reasons; partial answers leave unanswered questions pending. The same checkpointed thread resumes, and only actual pending answers update effective context. Unmentioned optional fields remain unset. Unsupported provider markets require a supported replacement location rather than silent substitution. Failed interpretation waits for an explicit retry; two unresolved clarification rounds stop intake.

A structured model proposes equivalent titles and explicit criteria. Criteria are constrained to the supplied role intent; location and currency cannot silently become inclusion keywords. Normalized title aliases run first, comparing the complete role core after removing seniority and work-arrangement tokens. Adjacent roles require explicit semantic evaluation rather than substring acceptance. Fresher, graduate, junior and intern map to entry level; manager, director, lead and more senior titles conflict with an entry-level request. Unresolved title equivalence can use model evaluation with exact source quotes. Explicit preference conflicts and exclusions take precedence. Relevance decisions retain the matched approved title variant, matching rule, compared variants, source quote, and any semantic reason in the report's search context. Role relevance is evaluated separately from seniority, work arrangement and candidate eligibility. Known preference conflicts are excluded; unknown evidence remains unknown. Confirmed, conflicting, unknown and unrequested preference counts partition role-relevant postings. The retained analysis sample includes confirmed and unknown cases, plus cases without requested preferences. Inferred search countries are disclosed without changing the original input.

Searches retain titles, pages, age windows, returned counts, and provider matching counts. Matching counts from overlapping searches must not be summed. Retrieved unique advertisements are a sample, not the total number of jobs in a market. The target defaults to `MINIMUM_RELEVANT_POSTINGS` when configured (otherwise 50) and can be edited before approval. The target is a goal within the request and execution budgets, not a promise of complete coverage. Broadening runs at most twice and retains geography, preferences, and exclusions.

## Skills

Model extraction uses open vocabulary and requires exact supporting quotes. Aliases normalize to a canonical skill; each skill counts once per posting. Unsupported or negated requirements are rejected. AI and Artificial Intelligence share one canonical skill, counted once per posting even across duplicate extraction records. Exports retain short, exact non-negated evidence excerpts and the original posting dates. Batch payloads use complete supplied snippets, with bounded posting counts. Adzuna snippets can omit requirements in full descriptions.

An individual unsupported claim is rejected without discarding other verified skills. A failed batch uses conservative explicit matching against a documented vocabulary, including common ML/GenAI technologies. This fallback cannot discover arbitrary skills; affected batches and reduced skill confidence are disclosed. It does not invalidate independently computed advertisement counts.

Classification is separate from extraction. All evidenced canonical candidates retain their counts, excerpts, extraction confidence and classification confidence. Only technical skills, tools, methodologies and professional competencies qualify for recommendations. Domain context, role labels, generic and unknown terms remain available as evidence. Classification failure yields unknown candidates and can yield no recommendations. Eligible recommendations sort by posting count and canonical name; their confidence cannot exceed either evidence or classification confidence.

## Compensation

Prediction flags accept explicit boolean, numeric 0/1, and string 0/1 or true/false values. Missing or unrecognized values remain unknown. Employer-disclosed pay means at least one supplied salary bound with an explicitly non-predicted provenance flag. Disclosure share uses all relevant retrieved postings as the denominator and is independent of a usable salary band.

Comparable records require two nonnegative finite ordered bounds, explicit pay period, known currency, and non-predicted provenance. Records are grouped by currency and period, using the largest eligible group in the requested currency when specified. No conversion or silent period annualization occurs. If the requested currency has no eligible group, no recommendation is invented.

Each valid range contributes its midpoint. Median, 25th percentile, and 75th percentile are computed over these midpoints with linear interpolation. These are sample statistics of advertised ranges, not worker earnings or a guaranteed offer recommendation. One-sided, inconsistent, predicted, and unknown-provenance data cannot populate the comparable band.

## Confidence

Every insight identifies supporting posting IDs and explains its confidence. Supporting sample sizes below 10 are low, 10–29 medium, and at least 30 high. These are heuristic thresholds, not statistical confidence intervals or proof of representativeness. Skill insights using failed-batch fallback remain low. Verified count insight confidence is independent of skill failures and explicitly applies to the retrieved sample.

## Required hiring-outlook labels

The assessment requires exactly one of Favourable, Competitive, and Hard to fill. Current advertisements do not measure available candidates, time-to-hire, or comparative pay premiums. Accordingly, no Favourable conclusion is inferred from a small or empty sample.

A date-filtered sample cannot establish unusually high demand from its recency. Provider matching counts and employer breadth are reported descriptively; overlapping provider query counts are not additive. No comparative demand benchmark, candidate supply or time-to-hire evidence is currently available. Consequently, the required label is Competitive with `evidence_sufficient=false` and an explicit unassessed schema-placeholder explanation for every sample, including empty ones. It is not a hiring recommendation or a claim that conditions are competitive. The UI displays “Hiring difficulty unassessed.” New outlook reasons are validated to at most 160 characters and 25 words, with no newlines; detailed limitations remain in run notes. Historical stored reports remain readable.

A defensible comparative outlook requires a documented benchmark and appropriate supply evidence. Neither is fabricated. Lead-skill recommendations carry the confidence of their underlying skill evidence, including low confidence after extraction fallback.

## Structured interpretation and exports

Python owns arithmetic, evidence IDs, outlook rules, and report assembly. The model selects summary and recommendation facts by validated IDs, an approved title, and supported skills. It cannot introduce new numerical claims. Invalid selections retry through the provider layer and then use a disclosed deterministic fallback.

JSON and Markdown derive from the same validated report. Both contain context, metrics, employer and skill evidence, pay disclosure, full run notes, and source references. Original input and effective search scope are distinguishable. Markdown includes all evidence IDs rather than silently truncating them.

## Recovery and bounded execution

The existing execution deadline, API ownership checks, duplicate-resume protection, checkpoints, and SSE persistence rules remain in force. Model calls have per-stage bounds and reserve time for deterministic report finalization. Native structured output is used when the model profile supports it and no function tools are required; search retains function-tool calling. See the [Pydantic AI Groq documentation](https://pydantic.dev/docs/ai/models/groq/) for output-mode restrictions. Search-model failure may use the approved first page through the same guarded search tool and records this fallback. API failures and exhausted budgets never authorize a broader unapproved market or an automatic repeated user request. Sanitized error categories omit credentials and model prompts.


Typed failure categories distinguish provider rate limits, context limits, execution budget, model request/tool limits, graph recursion, timeouts, provider server errors, configuration/authentication, output validation and unknown failures. Classification uses types, HTTP statuses and structured provider codes, never message keywords alone. Internal aggregate failures retain their original causes. Logs contain operation, provider/model, exception type, batch, attempt, elapsed time and remaining budget without prompts or raw responses.

Transient 429/timeout/5xx failures allow one retry per provider/operation, within the existing deadline. Retry-After above two seconds or beyond the downstream reserve is not slept through. Context failures split an analysis batch once; unresolved children use disclosed extraction fallback. Retrieval/relevance reserve 20 seconds for downstream work; all model calls preserve two seconds for finalization. Authentication failures are not retried on the same provider. Broadening stops when less than 35 seconds remains.
