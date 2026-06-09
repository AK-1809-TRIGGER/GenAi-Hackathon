"""
Agent 4: Memory Curator Agent
Core decision engine — decides what to do with each claim.
Actions: ACCEPT / UPDATE / DOWNGRADE / REJECT / FORGET / MERGE
"""

from datetime import datetime, timezone

CONFIDENCE_ACCEPT     = 0.6    # minimum confidence to store as active
CONFIDENCE_DOWNGRADE  = 0.35   # below this → low_confidence status
LOW_TRUST_THRESHOLD   = 0.3    # source_reliability below this → suspect
MAX_MEMORY_ENTRIES    = 30     # memory overflow limit


def _now():
    return datetime.now(timezone.utc).isoformat()


def _log(changelog, claim_id, action, reason, old_val=None, new_val=None, conf_delta=0.0):
    changelog.append({
        "claim_id"        : claim_id,
        "timestamp"       : _now(),
        "action"          : action,
        "reason"          : reason,
        "old_value"       : old_val,
        "new_value"       : new_val,
        "confidence_delta": round(conf_delta, 3),
    })


def memory_curator_agent(
    claim             : dict,
    confidence        : float,
    contradiction_info: dict,
    memory            : dict,
    changelog         : list,
):
    """
    Modifies memory and changelog in place.
    """
    claim_id = claim["id"]
    subj     = claim["subject"]
    pred     = claim["predicate"]
    obj      = claim.get("object")
    source   = claim["source_id"]
    ts       = claim["timestamp"]
    label    = claim.get("label", "NOT ENOUGH INFO")

    mem_key  = f"{subj}|{pred}"
    existing = contradiction_info["existing_entry"]

    # ── REJECT: extremely low confidence ──
    if confidence < 0.1:
        _log(changelog, claim_id, "REJECTED",
             f"Extremely low confidence ({confidence}). Source '{source}' is untrusted.")
        return

    # ── REJECT: low-trust source trying to refute a high-confidence fact ──
    if existing and label == "REFUTES" and confidence < LOW_TRUST_THRESHOLD:
        if existing["confidence"] > 0.6:
            _log(changelog, claim_id, "REJECTED",
                 f"Low-trust source '{source}' (conf {confidence}) tried to refute "
                 f"well-established fact (conf {existing['confidence']}).")
            return

    # ── CASE 1: No existing memory entry → new fact ──
    if not existing:
        if confidence >= CONFIDENCE_ACCEPT:
            status = "active"
        elif confidence >= CONFIDENCE_DOWNGRADE:
            status = "low_confidence"
        else:
            _log(changelog, claim_id, "REJECTED",
                 f"Confidence too low ({confidence}) to store. Source '{source}' not reliable enough.",
                 new_val=obj, conf_delta=confidence)
            return

        memory[mem_key] = {
            "subject"            : subj,
            "predicate"          : pred,
            "object"             : obj,
            "confidence"         : confidence,
            "status"             : status,
            "sources"            : [source],
            "first_seen"         : ts,
            "last_updated"       : ts,
            "corroboration_count": 1,
        }
        _log(changelog, claim_id, "ACCEPTED",
             f"New fact accepted from '{source}' with confidence {confidence}.",
             new_val=obj, conf_delta=confidence)

    # ── CASE 2: Duplicate (same object) → corroborate ──
    elif contradiction_info["is_duplicate"]:
        old_conf = existing["confidence"]
        boost    = round(confidence * 0.2, 3)
        new_conf = round(min(old_conf + boost, 1.0), 3)

        existing["confidence"]          = new_conf
        existing["corroboration_count"] += 1
        existing["last_updated"]         = ts
        if source not in existing["sources"]:
            existing["sources"].append(source)
        if existing["status"] in ("low_confidence", "outdated"):
            existing["status"] = "active"

        _log(changelog, claim_id, "ACCEPTED",
             f"Corroborated by '{source}'. Confidence boosted {old_conf}→{new_conf}.",
             old_val=existing["object"], new_val=existing["object"], conf_delta=boost)

    # ── CASE 3: Contradiction ──
    elif contradiction_info["is_contradiction"]:
        old_conf = existing["confidence"]
        old_obj  = existing["object"]

        # Equal-confidence conflict → don't oscillate
        if abs(confidence - old_conf) < 0.05:
            penalty = 0.05
            existing["confidence"] = round(max(old_conf - penalty, 0.0), 3)
            existing["status"]     = "low_confidence"
            _log(changelog, claim_id, "DOWNGRADED",
                 f"Equal-confidence conflict: '{source}' says '{obj}', "
                 f"existing says '{old_obj}'. Keeping existing, reducing confidence.",
                 old_val=old_obj, new_val=old_obj, conf_delta=-penalty)

        # New claim wins → UPDATE
        elif confidence > old_conf:
            existing["object"]       = obj
            existing["confidence"]   = confidence
            existing["status"]       = "active"
            existing["last_updated"] = ts
            if source not in existing["sources"]:
                existing["sources"].append(source)
            _log(changelog, claim_id, "UPDATED",
                 f"Higher-confidence source '{source}' ({confidence}) updated value "
                 f"from '{old_obj}' to '{obj}'.",
                 old_val=old_obj, new_val=obj,
                 conf_delta=round(confidence - old_conf, 3))

        # Existing wins → DOWNGRADE slightly
        else:
            penalty    = round(confidence * 0.1, 3)
            new_conf   = round(max(old_conf - penalty, 0.0), 3)
            existing["confidence"] = new_conf
            if new_conf < CONFIDENCE_DOWNGRADE:
                existing["status"] = "low_confidence"
            _log(changelog, claim_id, "DOWNGRADED",
                 f"Lower-confidence contradicting source '{source}' ({confidence}) "
                 f"challenged existing belief. Confidence nudged down.",
                 old_val=old_obj, new_val=old_obj,
                 conf_delta=round(new_conf - old_conf, 3))

    # ── MEMORY OVERFLOW: forget weakest entry ──
    if len(memory) > MAX_MEMORY_ENTRIES:
        evict_key    = min(memory, key=lambda k: memory[k]["confidence"])
        evicted      = memory.pop(evict_key)
        _log(changelog, claim_id, "FORGOTTEN",
             f"Memory overflow ({len(memory)+1} entries). "
             f"Evicted '{evict_key}' (conf={evicted['confidence']}).",
             old_val=evicted["object"])
