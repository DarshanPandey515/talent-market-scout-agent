import re

from .schemas import HiringRequest

TITLE_ALIASES = {
    "ml": "machine learning",
    "genai": "generative ai",
    "ai": "artificial intelligence",
    "swe": "software engineer",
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
    for level in ("junior", "senior", "lead", "principal", "staff", "mid"):
        if not data["seniority"] and level in words(data["role"]).split():
            data["seniority"] = level
    if not data["work_mode"] and re.search(r"\bremote\b", data["role"], re.IGNORECASE):
        data["work_mode"] = "remote"
    return data


def relevance(posting, plan: dict) -> tuple[bool, str]:
    title = set(words(posting.title).split())
    searchable = words(posting.title + " " + posting.description)
    for excluded in plan.get("exclusions", []):
        if words(excluded) in words(posting.title):
            return False, f"Title matches excluded role: {excluded}"
    matched = any(
        set(words(candidate).split()) <= title for candidate in plan["title_variants"]
    )
    if not matched:
        return False, "Title does not match an approved equivalent role"
    if any(words(term) not in searchable for term in plan.get("inclusions", [])):
        return False, "Required inclusion is not evidenced"
    level = plan.get("seniority", "").lower()
    observed = posting.seniority or next(
        (x for x in ("junior", "senior", "lead", "principal", "staff") if x in title),
        None,
    )
    if level and observed and level != observed:
        return False, f"Explicit seniority conflicts: {observed}"
    observed_mode = posting.work_mode
    if not observed_mode:
        for mode, pattern in (
            ("hybrid", r"\bhybrid\b"),
            ("onsite", r"\bon[- ]site\b"),
            ("remote", r"\b(?:fully remote|100% remote|remote position)\b"),
        ):
            if re.search(pattern, posting.description, re.IGNORECASE):
                observed_mode = mode
                break
    mode = plan.get("work_mode")
    if mode not in (None, "", "any") and observed_mode and mode != observed_mode:
        return False, f"Explicit work arrangement conflicts: {observed_mode}"
    return (
        True,
        "Approved title match; undisclosed preferences and eligibility remain unknown",
    )
