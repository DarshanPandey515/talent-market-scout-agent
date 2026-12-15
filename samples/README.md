# Sample runs

Two representative executions of the agent, captured on 14 December 2026 against real Adzuna postings with the configured model provider. Each run used the same thread across its interrupts and resumes.

| Sample | Input | Retrieved | Role relevant | Retained analysis |
|---|---|---:|---:|---:|
| `clear/` | AI Engineer, Bangalore, Fresher, Remote | 83 | 50 | 22 |
| `ambiguous/` | Engineer, Texas | 100 | 29 | 29 |

## `clear/`

The request is specific enough to proceed without clarification.

- `request.json` — the submitted request.
- `brief.json` — the validated report produced by the agent.
- `brief.md` — the same report rendered as Markdown.

## `ambiguous/`

"Engineer" spans several disciplines and no search country was supplied, so the graph paused before retrieving anything.

- `request.json` — the submitted request.
- `clarification.json` — the interrupt state and the questions the agent asked, with the reason for each.
- `resume.json` — the answers that resumed the same thread via `Command(resume=...)`.
- `brief.json` — the validated report produced after resuming.
- `brief.md` — the same report rendered as Markdown.

## Notes

- `brief.json` and `brief.md` in each folder describe the same report; the Markdown is rendered from the JSON.
- Both runs hit provider timeouts, so some analysis batches used the deterministic skill-extraction fallback. This is recorded in each report's run notes, and skill confidence is lowered accordingly.
- No comparable employer-disclosed salary band was available in either run, so none is reported.
- The hiring outlook is explicitly marked unassessed: posting counts and recency do not establish comparative hiring difficulty.
