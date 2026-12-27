"""Normalize a structured claim without using dataset annotation notes."""

import re
from datetime import datetime, timezone

# Explicit aliases in the supplied stream. Preserve any trailing year or context.
MONEY_ALIASES = {
    "fifty": "50",
    "eight": "8",
    "five": "5",
}
MONEY_WORDS = re.compile(r"\b(fifty|eight|five) million(?: dollars)?\b", re.IGNORECASE)
MONEY_SYMBOL = re.compile(r"\$(\d+(?:\.\d+)?)\s*[mM]\b")

def normalize_text(value: str) -> str:
    return " ".join(value.split()).casefold()

def normalize_object(value: str | None) -> str | None:
    if value is None:
        return None
    value = MONEY_WORDS.sub(lambda m: "$" + MONEY_ALIASES[m[1].lower()] + "M", value)
    value = MONEY_SYMBOL.sub(lambda m: "$" + m[1] + "M", value)
    return " ".join(value.split())

def parse_timestamp(value: str | None) -> datetime | None:
    """Normalize offset-aware ISO timestamps. Missing timestamps stay unknown."""
    if value is None:
        return None
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("timestamp requires a timezone offset")
    return parsed.astimezone(timezone.utc)

def claim_extraction_agent(raw: dict) -> dict:
    # Notes are human evaluation annotations, deliberately not runtime features.
    claim = {k: v for k, v in raw.items() if k != "notes"}
    timestamp = parse_timestamp(claim.get("timestamp"))
    claim["timestamp"] = timestamp.isoformat() if timestamp is not None else None
    claim["_missing_timestamp"] = timestamp is None
    claim["subject"] = " ".join(claim["subject"].split())
    claim["predicate"] = " ".join(claim["predicate"].split())
    claim["object"] = normalize_object(claim.get("object"))
    return claim
