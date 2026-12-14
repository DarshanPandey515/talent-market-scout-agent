export type Plan = {
  title_variants: string[];
  location: string;
  country_code: string;
  max_days_old: number;
  results_per_page: number;
  rationale: string;
  seniority?: string;
  work_mode?: string;
  currency?: string;
  remote_scope?: string;
  target_postings?: number;
  inclusions?: string[];
  exclusions?: string[];
};
export type Run = {
  id: string;
  status: "CREATED" | "RUNNING" | "WAITING_FOR_INPUT" | "COMPLETED" | "FAILED";
  request: {
    role: string;
    location: string;
    country_code: string;
    seniority?: string;
    work_mode?: string;
    currency?: string;
    remote_scope?: string;
    raw_request?: Record<string, unknown>;
  };
  pending_interrupt:
    | {
        kind: "clarification";
        questions: string[];
        question_items?: {
          id: string;
          field: string;
          text: string;
          reason: string;
          status: string;
        }[];
      }
    | {
        kind: "plan_approval";
        plan: Plan;
      }
    | { kind: "interpretation_retry"; category: string; message: string }
    | { kind: "intake_incomplete"; message: string }
    | null;
  result_json: {
    summary: string;
    request_context?: Record<string, unknown>;
    search_context?: Record<string, unknown>;
    recommendation_reason?: string;
    metrics?: {
      role_relevant_count?: number;
      confirmed_preference_match_count?: number;
      preference_conflict_count?: number;
      unknown_preference_count?: number;
      preferences_not_requested_count?: number;
      relevant_count: number;
      retrieved_count: number;
      salary_disclosed_count: number;
      pay_disclosure_share: number;
      salary_unknown_count: number;
      top_employers: [string, number][];
    };
    insights: {
      statement: string;
      confidence: string;
      confidence_reason?: string;
      evidence_count: number;
      evidence_posting_ids: string[];
    }[];
    recommendations: {
      suggested_title: string;
      lead_skills: string[];
      lead_skills_confidence?: string;
      salary_band: {
        low: number | null;
        high: number | null;
        currency: string | null;
        period: string | null;
        sample_size: number;
      };
    };
    hiring_outlook: {
      label: string;
      reason: string;
      evidence_sufficient?: boolean;
    };
    run_notes: {
      postings_retrieved: number;
      postings_analysed: number;
      failed_batches: string[];
      provider_errors: string[];
      questions_and_answers?: string[];
      assumptions?: string[];
      search_changes?: string[];
    };
  } | null;
  result_markdown: string;
  evidence: {
    id: string;
    title: string;
    company: string;
    location: string;
    created: string | null;
    salary_min: number | null;
    salary_max: number | null;
    salary_currency: string | null;
    salary_period: string | null;
    url: string;
  }[];
  error_message: string;
  activity: Activity[];
};
export type Activity = {
  sequence: number;
  task_id: string;
  stage: string;
  node: string;
  status: "running" | "completed" | "waiting" | "failed" | "warning";
  message: string;
  timestamp: string;
  counts: Record<string, number>;
};
