import re

from ..schemas import Extraction


def skill_source_line(text: str, quote: str | None, skill: str, aliases: list[str]) -> str | None:
    if not quote or not quote.strip():
        return None
    chars = []
    offsets = []
    for word in re.finditer(r"\S+", text):
        if chars:
            chars.append(" ")
            offsets.append(word.start())
        for index in range(word.start(), word.end()):
            folded = text[index].casefold()
            chars.extend(folded)
            offsets.extend([index] * len(folded))
    normalized_text = "".join(chars)
    normalized_quote = " ".join(quote.casefold().split())
    for term in (skill, *aliases):
        normalized_term = " ".join(term.casefold().split())
        if not normalized_term:
            continue
        parts = re.split(r"[\s-]+", normalized_term)
        term_pattern = r"[\s-]*".join(re.escape(part) for part in parts)
        if len(parts[-1]) > 3 and parts[-1].isalpha() and not parts[-1].endswith("s"):
            term_pattern += "s?"
        pattern = re.compile(r"(?<![\w.+#])" + term_pattern + r"(?![\w+#])")
        term_offsets = [match.start() for match in pattern.finditer(normalized_quote)]
        for occurrence in re.finditer("(?=" + re.escape(normalized_quote) + ")", normalized_text):
            quote_start = occurrence.start()
            quote_end = quote_start + len(normalized_quote)
            if any(pattern.match(normalized_text, quote_start + offset) for offset in term_offsets):
                start = text.rfind("\n", 0, offsets[quote_start]) + 1
                end = text.find("\n", offsets[quote_end - 1] + 1)
                return text[start:end if end >= 0 else len(text)].strip()
    return None


def verify_skill_quote(text: str, quote: str | None, skill: str, aliases: list[str]) -> bool:
    return skill_source_line(text, quote, skill, aliases) is not None


def catalog_skill_evidence(text: str, skill: str, aliases: list[str],
                           ambiguous_aliases: list[str]) -> tuple[str | None, str | None]:
    ambiguous = {alias.casefold() for alias in ambiguous_aliases}
    for term in (skill, *aliases):
        if term.casefold() in ambiguous:
            continue
        line = skill_source_line(text, term, skill, aliases)
        if line:
            return line, "verified"
    for term in aliases:
        if term.casefold() in ambiguous:
            line = skill_source_line(text, term, skill, aliases)
            if line:
                return line, "unverified"
    return None, None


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
