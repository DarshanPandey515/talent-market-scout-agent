# Talent Market Scout Agent — Technical Write-up

## 1. Architecture

The application uses a LangGraph StateGraph to orchestrate the talent market research workflow. A typed state schema maintains the original request, normalized requirements, search plan, retrieved postings, batch analysis results, and final report.

The workflow consists of request assessment, clarification, search planning, job retrieval, coverage evaluation, parallel analysis, metric computation, and report generation.

Django REST Framework exposes the backend API, while React provides the user interface. Adzuna supplies real job postings. PostgreSQL stores application data and LangGraph checkpoints.

The LLM integration uses Groq as the primary provider, with OpenRouter and Google configured as fallback providers.

## 2. Human-in-the-Loop

The agent does not silently guess when essential request information is ambiguous.

LangGraph's `interrupt()` pauses execution and presents clarification questions to the user. The frontend collects the answers and resumes the same workflow using `Command(resume=...)` and the existing thread ID.

A PostgreSQL checkpointer preserves the graph state across interruptions, allowing the workflow to continue without repeating completed steps.

A second approval point allows the user to review or edit the proposed search plan before job retrieval.

## 3. Failure Modes and Recovery

The implementation handles uncertainty and failures at multiple stages:

- **Ambiguous requests:** Pause for clarification instead of proceeding with unsupported assumptions.
- **Insufficient search coverage:** Evaluate retrieved postings and broaden the search within bounded retry limits.
- **Provider failures:** Classify errors and retry supported transient failures with bounded attempts.
- **Context-limit failures:** Split oversized analysis batches into smaller batches and retry.
- **Failed batch analysis:** Use deterministic skill extraction as a fallback when LLM analysis cannot complete.
- **Insufficient evidence:** Avoid unsupported salary and market conclusions; distinguish missing evidence from negative findings.

For larger result sets, LangGraph's `Send` API dispatches independent posting batches for parallel analysis. The results are aggregated before final metric computation.

## 4. What's Next

The next improvement would be cross-run user memory using LangGraph Store.

Current PostgreSQL checkpointing provides execution-level persistence: it allows an interrupted workflow to resume. It does not automatically preserve user preferences across separate workflows.

A LangGraph Store integration could persist reusable preferences such as salary currency, preferred locations, seniority, and work mode across new requests.

Other improvements include integrating additional job data providers, expanding market coverage, and improving salary evidence normalization.
