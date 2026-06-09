"""
Agent 1: Claim Extraction Agent
Normalizes raw claims — wording, timestamps, subject/predicate/object parsing.
"""

NORMALIZE_MAP = {
    "five million dollars": "$5M",
    "five million": "$5M",
    "eight million dollars": "$8M",
    "eight million": "$8M",
    "fifty million dollars": "$50M",
    "fifty million": "$50M",
}


def claim_extraction_agent(raw: dict) -> dict:
    """
    Input : raw claim dict from JSONL
    Output: normalized claim dict with _missing_timestamp flag
    """
    claim = dict(raw)

    # Handle missing timestamp
    if not claim.get("timestamp"):
        claim["timestamp"] = "UNKNOWN"
        claim["_missing_timestamp"] = True
    else:
        claim["_missing_timestamp"] = False

    # Normalize object string (e.g. "five million dollars" → "$5M")
    obj = (claim.get("object") or "").lower()
    for phrase, norm in NORMALIZE_MAP.items():
        if phrase in obj:
            year_part = obj.split("in")[-1].strip() if "in" in obj else ""
            claim["object"] = f"{norm} in {year_part}" if year_part else norm
            break

    return claim
