"""Match exact normalized entity/property pairs, then compare normalized values."""

from .extraction_agent import normalize_text, normalize_object

def contradiction_detection_agent(claim: dict, memory: dict) -> dict:
    # Approximate text similarity is unsafe for numeric facts: e.g. 2010 vs 2012.
    # Prefer false negatives over combining different entities or factual values.
    result = dict(existing_key=None, existing_entry=None,
                  is_duplicate=False, is_contradiction=False)
    entity = (normalize_text(claim["subject"]), normalize_text(claim["predicate"]))
    for key, entry in memory.items():
        if (normalize_text(entry["subject"]), normalize_text(entry["predicate"])) != entity:
            continue
        old = normalize_object(entry["object"])
        new = normalize_object(claim.get("object"))
        duplicate = old is not None and new is not None and normalize_text(old) == normalize_text(new)
        result.update(existing_key=key, existing_entry=entry,
                      is_duplicate=duplicate, is_contradiction=not duplicate)
        break
    return result
