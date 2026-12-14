import re

from .schemas import HiringRequest

TITLE_ALIASES = {
    "ml": "machine learning",
    "genai": "generative artificial intelligence",
    "ai": "artificial intelligence",
    "swe": "software engineer",
    "engineering": "engineer",
    "sr": "senior",
    "jr": "junior",
}


def words(text: str) -> str:
    text = re.sub(r"[^\w+#]+", " ", text.lower()).strip()
    return " ".join(TITLE_ALIASES.get(word, word) for word in text.split())


def title_variants(role: str) -> list[str]:
    variants = [role.strip()]
    expanded = words(role)
    if expanded != role.lower().strip():
        variants.append(expanded)
    return list(dict.fromkeys(variants))[:5]


def request_context(request: dict) -> dict:
    data = HiringRequest.model_validate(request).model_dump()
    if not data["raw_request"]:
        data["raw_request"] = {
            key: value for key, value in request.items() if key != "raw_request"
        }
    level, _ = seniority_level(data["role"])
    if not data["seniority"] and level in {
        "entry",
        "mid",
        "senior",
        "principal",
        "staff",
        "lead",
    }:
        data["seniority"] = level
    if not data["work_mode"] and re.search(
        r"(?:\(remote\)|[-–—]\s*remote)$", data["role"].strip(), re.IGNORECASE
    ):
        data["work_mode"] = "remote"
    return data


SENIORITY_PATTERNS = (
    ("executive", r"\b(?:chief|cto|ceo|vp|vice president)\b"),
    ("director", r"\bdirector\b"),
    ("manager", r"\bmanager\b"),
    ("principal", r"\bprincipal\b"),
    ("staff", r"\bstaff\b"),
    ("lead", r"\b(?:lead|head)\b"),
    ("senior", r"\b(?:senior|sr)\b"),
    ("mid", r"\b(?:mid[- ]level|intermediate)\b"),
    (
        "entry",
        r"\b(?:fresher|freshers|entry[- ]level|graduate|junior|jr|intern|internship)\b",
    ),
)


def seniority_level(text: str) -> tuple[str | None, str]:
    if text.strip().lower() in {level for level, _ in SENIORITY_PATTERNS}:
        return text.strip().lower(), text
    for level, pattern in SENIORITY_PATTERNS:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return level, match.group()
    return None, ""


def compatibility(posting, plan: dict) -> dict:
    requested = plan.get("seniority", "")
    desired, _ = seniority_level(requested)
    observed, quote = seniority_level(posting.title)
    field = "title"
    if observed is None and posting.seniority:
        observed, quote = seniority_level(posting.seniority)
        field = "seniority"
    seniority = {
        "status": "not_requested",
        "requested": requested,
        "observed": observed,
        "field": field if quote else None,
        "evidence": quote,
    }
    if requested:
        seniority["status"] = (
            "unknown"
            if desired is None or observed is None
            else "match"
            if desired == observed
            else "conflict"
        )

    requested_mode = plan.get("work_mode", "")
    mode = (
        posting.work_mode
        if posting.work_mode in {"remote", "hybrid", "onsite"}
        else None
    )
    mode_quote = posting.work_mode if mode else ""
    mode_field = "work_mode" if mode else None
    if mode is None:
        for source_field, text in (
            ("title", posting.title),
            ("description", posting.description),
        ):
            for value, pattern in (
                (
                    "not_remote",
                    r"\b(?:not|no) (?:a |fully )?remote(?: role| position| job)?\b",
                ),
                ("hybrid", r"\bhybrid\b"),
                ("onsite", r"\bon[- ]site\b"),
                (
                    "remote",
                    r"\b(?:fully remote|100% remote|remote (?:position|role|job))\b"
                    if source_field == "description"
                    else r"(?:\(\s*remote\s*\)|[-–—|]\s*remote\b|\bremote\s*$|^remote\s+(?!sensing\b|control\b|desktop\b))",
                ),
            ):
                match = re.search(pattern, text, re.IGNORECASE)
                if match:
                    mode, mode_quote, mode_field = value, match.group(), source_field
                    break
            if mode:
                break
    arrangement = {
        "status": "not_requested",
        "requested": requested_mode,
        "observed": mode,
        "field": mode_field,
        "evidence": mode_quote,
    }
    if requested_mode not in {"", "any", None}:
        arrangement["status"] = (
            "unknown"
            if mode is None or (mode == "not_remote" and requested_mode != "remote")
            else "match"
            if mode == requested_mode
            else "conflict"
        )

    scope = plan.get("remote_scope", "")
    eligibility = {
        "status": "not_requested",
        "requested": scope,
        "observed": None,
        "field": None,
        "evidence": "",
    }
    if requested_mode == "remote":
        eligibility["status"] = "unknown"
        for source_field, text in (
            ("eligibility", posting.eligibility or ""),
            ("description", posting.description),
        ):
            restricted = re.search(
                r"\b(?:candidates? (?:must|need to) (?:be based|reside) in|(?:available|open) (?:only )?to candidates? (?:based )?in)\s+(India|United States|USA|US|UK|United Kingdom|Canada|Australia|Germany)\b|\b(India|United States|USA|US|UK|United Kingdom|Canada|Australia|Germany)[- ]only\b",
                text,
                re.IGNORECASE,
            )
            worldwide = re.search(
                r"\b(?:work from anywhere(?: in the world)?|(?:remote|candidates? (?:accepted|welcome|eligible)|(?:open|available) to candidates?) (?:worldwide|globally|anywhere in the world))\b",
                text,
                re.IGNORECASE,
            )
            if restricted:
                region = (restricted.group(1) or restricted.group(2)).lower()
                countries = {
                    "india": "in",
                    "united states": "us",
                    "usa": "us",
                    "us": "us",
                    "uk": "gb",
                    "united kingdom": "gb",
                    "canada": "ca",
                    "australia": "au",
                    "germany": "de",
                }
                eligibility.update(
                    observed=countries[region],
                    field=source_field,
                    evidence=restricted.group(),
                )
                if scope == "global":
                    eligibility["status"] = "not_eligible"
                elif scope == "candidate_location" and plan.get("country_code"):
                    eligibility["status"] = (
                        "confirmed"
                        if countries[region] == plan["country_code"]
                        else "not_eligible"
                    )
                break
            if worldwide and not re.search(
                r"\b(?:not|no|except|excluding|restrictions|restricted)\b",
                text,
                re.IGNORECASE,
            ):
                eligibility.update(
                    observed="global", field=source_field, evidence=worldwide.group()
                )
                if scope in {"global", "candidate_location"}:
                    eligibility["status"] = "confirmed"
                break
    checks = {
        "seniority": seniority,
        "work_arrangement": arrangement,
        "candidate_eligibility": eligibility,
    }
    states = {check["status"] for check in checks.values()}
    status = (
        "conflict"
        if states & {"conflict", "not_eligible"}
        else "unknown"
        if "unknown" in states
        else "not_requested"
        if states == {"not_requested"}
        else "match"
    )
    return {"status": status, **checks}


def evaluate_posting(posting, plan: dict) -> dict:
    preferences = compatibility(posting, plan)
    title_words = set(words(posting.title).split())
    core_title = posting.title
    for _, pattern in SENIORITY_PATTERNS:
        core_title = re.sub(pattern, " ", core_title, flags=re.IGNORECASE)
    core_title = re.sub(
        r"\b(?:remote|hybrid|on[- ]site|i|ii|iii|iv)\b",
        " ",
        core_title,
        flags=re.IGNORECASE,
    )
    core_words = set(words(core_title).split())
    matched = next(
        (
            candidate
            for candidate in sorted(
                plan["title_variants"], key=lambda value: -len(words(value).split())
            )
            if set(words(candidate).split()) == core_words
            or words(candidate) == words(posting.title)
        ),
        None,
    )
    excluded = next(
        (
            term
            for term in plan.get("exclusions", [])
            if set(words(term).split()) <= title_words
        ),
        None,
    )
    inclusion_missing = any(
        words(term) not in words(posting.title + " " + posting.description)
        for term in plan.get("inclusions", [])
    )
    role_relevant = bool(matched) and not excluded and not inclusion_missing
    rule = "approved_title_variant" if matched else "unresolved_title"
    reason = (
        f"Title matches approved variant '{matched}' after alias normalization"
        if matched
        else "Title does not match an approved equivalent role"
    )
    if excluded:
        rule, reason = "excluded_role", f"Title matches excluded role: {excluded}"
    elif inclusion_missing:
        rule, reason = "missing_inclusion", "Required inclusion is not evidenced"
    if preferences["status"] == "conflict":
        reason += "; explicit preference conflict"
    elif preferences["status"] == "unknown":
        reason += "; preference compatibility is unknown, not confirmed"
    return {
        "posting_id": posting.id,
        "posting_title": posting.title,
        "role_relevant": role_relevant,
        "relevant": role_relevant and preferences["status"] != "conflict",
        "preference_compatibility": preferences,
        "matched_title": matched,
        "matching_rule": rule,
        "reason": reason,
        "evidence": {"field": "title", "quote": posting.title},
        "compared_titles": plan["title_variants"],
    }


def relevance(posting, plan: dict) -> tuple[bool, str]:
    decision = evaluate_posting(posting, plan)
    return decision["relevant"], decision["reason"]


def constrain_interpretation(interpretation: dict, request: dict) -> dict:
    original_role = request.get("raw_request", {}).get("role", request["role"])
    role_text = words(original_role + " " + request["role"])
    preferences = {
        words(str(request.get(key, "")))
        for key in (
            "location",
            "country_code",
            "currency",
            "seniority",
            "work_mode",
            "remote_scope",
        )
    }
    preferences.add(words(request["role"]))
    interpretation["inclusions"] = [
        term
        for term in interpretation.get("inclusions", [])
        if words(term) in role_text and words(term) not in preferences
    ]
    negative = re.search(
        r"\b(?:not|except|excluding|exclude|without)\b(.+)",
        original_role,
        re.IGNORECASE,
    ) or re.search(
        r"\b(?:not|except|excluding|exclude|without)\b(.+)",
        request["role"],
        re.IGNORECASE,
    )
    excluded_words = set(words(negative.group(1)).split()) if negative else set()
    generic = {"role", "roles", "engineer", "engineers", "developer", "developers"}
    interpretation["exclusions"] = [
        term
        for term in interpretation.get("exclusions", [])
        if excluded_words
        and (set(words(term).split()) - generic)
        and (set(words(term).split()) - generic) <= excluded_words
    ]
    return interpretation
