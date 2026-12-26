import re

from ..schemas import Extraction


def verify_skill_quote(text: str, quote: str | None, skill: str, aliases: list[str]) -> bool:
    if not quote or not quote.strip():
        return False
    normalized_text = " ".join(text.casefold().split())
    normalized_quote = " ".join(quote.casefold().split())
    if normalized_quote not in normalized_text:
        return False
    for term in (skill, *aliases):
        normalized_term = " ".join(term.casefold().split())
        if normalized_term and re.search(
            r"(?<![\w.+#])" + re.escape(normalized_term) + r"(?![\w+#])",
            normalized_quote,
        ):
            return True
    return False


def source_line(text: str, value: str | None, email: bool = False) -> str | None:
    if not value or not value.strip():
        return None
    pattern = r"\s+".join(re.escape(part) for part in value.split())
    if email:
        pattern = r"(?<![\w.+-])" + pattern + r"(?![\w.+-])"
    match = re.search(pattern, text, flags=re.IGNORECASE)
    if not match:
        return None
    start = text.rfind("\n", 0, match.start()) + 1
    end = text.find("\n", match.end())
    return text[start:end if end >= 0 else len(text)].strip()


def verify_extraction(text: str, extraction: Extraction) -> dict:
    def verified(value: str | None, email: bool = False) -> dict:
        line = source_line(text, value, email=email)
        return {"state": "verified" if line else "unverified", "source_line": line}

    verification = {
        field: verified(getattr(extraction, field), email=field == "email")
        for field in ("name", "email", "phone")
    }
    verification["skills"] = [
        {"value": skill, **verified(skill)} for skill in extraction.skills
    ]
    verification["experience"] = verified(extraction.experience_evidence)
    if extraction.total_experience_years is not None:
        evidence = extraction.experience_evidence or ""
        numbers = re.findall(r"(?<![\w.])(\d+(?:\.\d+)?)\s*(?:years?|yrs?)\b", evidence, re.IGNORECASE)
        ambiguous = re.search(
            r"\b(?:about|approximately|around|over|more than|at least)\b|[+~–—]|\b\d+\s*(?:-|to)\s*\d+",
            evidence, re.IGNORECASE,
        )
        if not verification["experience"]["source_line"] or not re.search(r"\bexperience\b", evidence, re.IGNORECASE) or ambiguous or not any(float(number) == extraction.total_experience_years for number in numbers):
            verification["experience"] = {"state": "unverified", "source_line": None}
    return verification
