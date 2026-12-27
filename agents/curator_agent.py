"""Deterministic bounded-memory policy; scores are heuristics, not probabilities."""

from .extraction_agent import parse_timestamp

CONFIDENCE_ACCEPT = 0.60
CONFIDENCE_DOWNGRADE = 0.35
LOW_TRUST_THRESHOLD = 0.30
MAX_MEMORY_ENTRIES = 30
TIE_MARGIN = 0.05

def _status(confidence):
    return "active" if confidence >= CONFIDENCE_ACCEPT else "low_confidence"

def _is_older(new, old):
    new_time, old_time = parse_timestamp(new), parse_timestamp(old)
    return old_time is not None and (new_time is None or new_time < old_time)

def memory_curator_agent(claim, confidence, contradiction_info, memory, changelog,
                         *, max_entries=MAX_MEMORY_ENTRIES):
    source = claim["source_id"]
    timestamp = claim["timestamp"]
    obj = claim.get("object")
    subject, predicate = claim["subject"], claim["predicate"]
    key = contradiction_info["existing_key"] or f"{subject}|{predicate}"
    entry = contradiction_info["existing_entry"]

    def log(action, reason, old=None, new=None, delta=0, memory_key=key):
        related = memory.get(memory_key, {})
        changelog.append({
            "claim_id": claim["id"],
            "timestamp": timestamp,  # event time, not wall clock; null is unknown
            "action": action,
            "reason": reason,
            "old_value": old,
            "new_value": new,
            "confidence_delta": round(delta, 3),
            "memory_key": memory_key,
            "subject": related.get("subject", subject),
            "predicate": related.get("predicate", predicate),
            "source_id": source,
            "claim_score": confidence,
        })

    def downgrade(reason, amount):
        previous = entry["confidence"]
        entry["confidence"] = round(max(0, previous - amount), 3)
        entry["status"] = _status(entry["confidence"])
        log("DOWNGRADED", reason, entry["object"], entry["object"],
            entry["confidence"] - previous)

    def install(previous=None):
        # Track provenance for the currently stored value, not superseded ones.
        memory[key] = {
            "subject": entry["subject"] if entry else subject,
            "predicate": entry["predicate"] if entry else predicate,
            "object": obj,
            "source_reliability": claim["source_reliability"],
            "support_score": confidence,  # strongest individual supporting score
            "confidence": confidence,
            "status": _status(confidence),
            "sources": [source],
            "first_seen": (entry["first_seen"] if entry else timestamp),
            "last_updated": timestamp,
            "corroboration_count": 1,
        }
        log("UPDATED" if entry else "ACCEPTED",
            "Replaced competing value with stronger/fresher evidence." if entry
            else "New supported value stored.", previous, obj,
            confidence - (entry["confidence"] if entry else 0))

    if confidence < 0.10 or obj is None:
        log("REJECTED", "Insufficient confidence or missing asserted value.")
        return

    if entry and _is_older(timestamp, entry["last_updated"]):
        log("REJECTED", "Missing/older event time cannot change a newer belief.",
            entry["object"], entry["object"])
        return

    label = claim["label"]
    if label == "NOT ENOUGH INFO":
        log("REJECTED", "Uncertain evidence cannot establish or corroborate a value.")
        return

    if label == "REFUTES":
        if entry and confidence >= LOW_TRUST_THRESHOLD:
            downgrade("Refutation challenges the belief; it cannot support another value.",
                      confidence * 0.10)
        else:
            log("REJECTED", "Refutation lacks sufficient evidence or a matching belief.")
        return

    if entry is None:
        if confidence < CONFIDENCE_DOWNGRADE:
            log("REJECTED", "Score below storage threshold.")
            return
        install()
        if len(memory) > max_entries:
            evict_key = min(memory, key=lambda k: (memory[k]["confidence"], k))
            victim = memory[evict_key]
            log("FORGOTTEN", f"Capacity {max_entries} exceeded; lowest-confidence value evicted.",
                victim["object"], None, -victim["confidence"], memory_key=evict_key)
            memory.pop(evict_key)
        return

    old_conf = entry["confidence"]

    if contradiction_info["is_duplicate"]:
        if source not in entry["sources"] and confidence >= CONFIDENCE_DOWNGRADE:
            entry["sources"].append(source)
            entry["corroboration_count"] = len(entry["sources"])
            entry["confidence"] = round(min(1.0, max(old_conf, confidence)
                                            + confidence * 0.20), 3)
            reason = "Different source ID supports the same normalized value."
        elif source in entry["sources"]:
            # Repeated observations do not count as distinct-source corroboration.
            entry["confidence"] = max(old_conf, confidence)
            reason = "Repeated source ID: no additional corroboration credit."
        else:
            log("REJECTED", "Matching wording from a source below storage threshold.")
            return
        entry["support_score"] = max(entry["support_score"], confidence)
        entry["source_reliability"] = max(entry["source_reliability"],
                                          claim["source_reliability"])
        entry["status"] = _status(entry["confidence"])
        entry["last_updated"] = timestamp
        log("ACCEPTED", reason, entry["object"], entry["object"],
            entry["confidence"] - old_conf)
        return

    # Aggregate confidence from duplicates must not prevent legitimate corrections.
    # A source may revise its own observation when its event is strictly newer.
    strength = entry["support_score"]
    new_time, old_time = parse_timestamp(timestamp), parse_timestamp(entry["last_updated"])
    revises_own = (source in entry["sources"] and confidence >= strength
                   and new_time is not None and old_time is not None and new_time > old_time)
    if confidence >= CONFIDENCE_DOWNGRADE and (confidence > strength or revises_own):
        install(entry["object"])
    elif abs(confidence - strength) < TIE_MARGIN:
        downgrade("Similarly scored competing value; existing value retained.", 0.05)
    else:
        downgrade("Weaker competing evidence; existing value retained.", confidence * 0.10)
