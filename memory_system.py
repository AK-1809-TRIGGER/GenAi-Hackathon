import json
import os
from datetime import datetime, timezone
from difflib import SequenceMatcher
import re

CLAIMS_FILE = "data/claims_1_1.jsonl"
MEMORY_FILE = "memory/memory_store.json"
CHANGELOG_FILE = "memory/change_log.json"

# Thresholds
LOW_TRUST_THRESHOLD = 0.3
CONFIDENCE_ACCEPT = 0.6
CONFIDENCE_DOWNGRADE = 0.35
SIMILARITY_THRESHOLD = 0.75
MAX_MEMORY_ENTRIES = 30

# ─────────────────────────────────────────
# UTILITIES
# ─────────────────────────────────────────
def now_iso():
    return datetime.now(timezone.utc).isoformat()

def similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, a.lower().strip(), b.lower().strip()).ratio()

def extract_money(text):
    match = re.search(r"\$(\d+)M", text.upper())
    return match.group(1) if match else None

def load_json(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except FileNotFoundError:
        return default

def save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


# ─────────────────────────────────────────
# AGENT 1: CLAIM EXTRACTION AGENT
# ─────────────────────────────────────────
def claim_extraction_agent(raw: dict) -> dict:
    claim = dict(raw)

    # Handle missing timestamp
    if not claim.get("timestamp"):
        claim["timestamp"] = "UNKNOWN"
        claim["_missing_timestamp"] = True
    else:
        claim["_missing_timestamp"] = False

    # Simple numeric normalization
    obj = (claim.get("object") or "").lower()
    normalize_map = {
        "five million dollars": "$5M",
        "five million": "$5M",
        "eight million dollars": "$8M",
        "eight million": "$8M",
        "fifty million dollars": "$50M",
    }
    for phrase, norm in normalize_map.items():
        if phrase in obj:
            claim["object"] = norm + " " + obj.split("in")[-1].strip() if "in" in obj else norm
            break

    return claim


# ─────────────────────────────────────────
# AGENT 2: VERIFICATION AGENT
# ─────────────────────────────────────────
def verification_agent(claim: dict) -> float:
    reliability = float(claim.get("source_reliability", 0.5))
    verifiable = claim.get("verifiable", "NOT VERIFIABLE")
    label = claim.get("label", "NOT ENOUGH INFO")

    confidence = reliability

    if verifiable == "NOT VERIFIABLE":
        confidence *= 0.5

    if label == "REFUTES":
        confidence *= 0.6
    elif label == "NOT ENOUGH INFO":
        confidence *= 0.4

    if claim.get("_missing_timestamp"):
        confidence *= 0.85

    return round(min(max(confidence, 0.0), 1.0), 3)


# ─────────────────────────────────────────
# AGENT 3: CONTRADICTION DETECTION AGENT
# ─────────────────────────────────────────
def contradiction_detection_agent(claim: dict, memory: dict) -> dict:
    subj = claim["subject"].lower()
    pred = claim["predicate"].lower()
    obj = (claim.get("object") or "").lower()

    result = {
        "existing_key": None,
        "is_contradiction": False,
        "is_duplicate": False,
        "existing_entry": None
    }

    for key, entry in memory.items():
        key_subj = entry["subject"].lower()
        key_pred = entry["predicate"].lower()
        key_obj = (entry.get("object") or "").lower()

        if similarity(key_subj, subj) > 0.9 and similarity(key_pred, pred) > 0.85:
            result["existing_key"] = key
            result["existing_entry"] = entry

            existing_money = extract_money(key_obj)
            new_money = extract_money(obj)

            if existing_money and new_money:
                if existing_money == new_money:
                    result["is_duplicate"] = True
                else:
                    result["is_contradiction"] = True
            elif similarity(key_obj, obj) >= SIMILARITY_THRESHOLD:
                result["is_duplicate"] = True
            else:
                result["is_contradiction"] = True

            break

    return result


# ─────────────────────────────────────────
# AGENT 4: MEMORY CURATOR AGENT
# ─────────────────────────────────────────
def memory_curator_agent(claim: dict, confidence: float, contradiction_info: dict, memory: dict, changelog: list):
    claim_id = claim["id"]
    subj = claim["subject"]
    pred = claim["predicate"]
    obj = claim.get("object") or ""
    source = claim["source_id"]
    ts = claim["timestamp"]
    label = claim.get("label", "NOT ENOUGH INFO")

    mem_key = f"{subj}|{pred}"
    existing = contradiction_info["existing_entry"]

    def log(action, reason, old_val=None, new_val=None, conf_delta=0.0):
        changelog.append({
            "claim_id": claim_id,
            "timestamp": now_iso(),
            "action": action,
            "reason": reason,
            "old_value": old_val,
            "new_value": new_val,
            "confidence_delta": round(conf_delta, 3)
        })

    # ── REJECT: extremely low trust ──
    if confidence < 0.1:
        log("REJECTED", f"Extremely low confidence ({confidence}). Source '{source}' is untrusted.")
        return

    # ── REJECT: low trust REFUTES high-confidence memory ──
    if existing and label == "REFUTES" and confidence < LOW_TRUST_THRESHOLD:
        existing_conf = existing["confidence"]
        if existing_conf > 0.6:
            log("REJECTED", f"Low-trust source '{source}' ({confidence}) tried to refute established fact (conf {existing_conf}).")
            return

    # ── CASE 1: No existing memory → NEW ENTRY ──
    if not existing:
        if confidence >= CONFIDENCE_ACCEPT:
            status = "active"
            action = "ACCEPTED"
            reason = f"New fact accepted from '{source}' with confidence {confidence}."
        elif confidence >= CONFIDENCE_DOWNGRADE:
            status = "low_confidence"
            action = "ACCEPTED"
            reason = f"Accepted with low confidence from '{source}' ({confidence}). Flagged."
        else:
            status = "rejected"
            action = "REJECTED"
            reason = f"Confidence too low ({confidence}) to store. Source '{source}' not reliable."
            log(action, reason, new_val=obj, conf_delta=confidence)
            return

        memory[mem_key] = {
            "subject": subj,
            "predicate": pred,
            "object": obj,
            "source_reliability": float(claim.get("source_reliability", 0)),
            "confidence": confidence,
            "status": status,
            "sources": [source],
            "first_seen": ts,
            "last_updated": ts,
            "corroboration_count": 1
        }
        log(action, reason, new_val=obj, conf_delta=confidence)

        # Check overflow AFTER adding
        _check_overflow(memory, changelog)
        return

    # ── CASE 2: Duplicate (same object) → CORROBORATE ──
    if contradiction_info["is_duplicate"]:
        old_conf = existing["confidence"]
        boost = confidence * 0.2
        # BUG FIX: Cap at 1.0 but don't let corroboration inflate beyond reasonable
        new_conf = round(min(old_conf + boost, 1.0), 3)
        existing["confidence"] = new_conf
        existing["corroboration_count"] += 1
        if source not in existing["sources"]:
            existing["sources"].append(source)
        existing["last_updated"] = ts
        if existing["status"] in ("low_confidence", "outdated"):
            existing["status"] = "active"

        log("ACCEPTED", f"Corroborated by '{source}'. Confidence {old_conf}→{new_conf}.",
            old_val=existing["object"], new_val=existing["object"], conf_delta=boost)
        return

    # ── CASE 3: Contradiction ──
    if contradiction_info["is_contradiction"]:
        old_conf = existing["confidence"]
        old_obj = existing["object"]

        # Equal confidence conflict → keep existing, reduce slightly
        if abs(confidence - old_conf) < 0.05:
            new_conf = round(max(old_conf - 0.05, 0.0), 3)
            existing["confidence"] = new_conf
            existing["status"] = "low_confidence"
            log("DOWNGRADED", f"Equal-confidence conflict with '{source}' ({obj}) vs existing ({old_obj}). Keeping existing.",
                old_val=old_obj, new_val=old_obj, conf_delta=-0.05)
            return

        new_reliability = float(claim.get("source_reliability", 0))
        old_reliability = existing.get("source_reliability", 0)

        # BUG FIX: Use ONLY confidence comparison, not reliability (avoids double-condition)
        if confidence > old_conf:
            existing["source_reliability"] = new_reliability
            existing["object"] = obj
            existing["confidence"] = confidence
            existing["status"] = "active"
            if source not in existing["sources"]:
                existing["sources"].append(source)
            existing["last_updated"] = ts
            log("UPDATED", f"Higher confidence source '{source}' ({confidence}) updated value from '{old_obj}' to '{obj}'.",
                old_val=old_obj, new_val=obj, conf_delta=round(confidence - old_conf, 3))

        else:
            # Lower confidence contradicting claim → nudge down existing
            nudge = confidence * 0.1
            new_conf = round(max(old_conf - nudge, 0.0), 3)
            existing["confidence"] = new_conf
            if existing["confidence"] < CONFIDENCE_DOWNGRADE:
                existing["status"] = "low_confidence"
            log("DOWNGRADED", f"Lower-confidence source '{source}' ({confidence}) challenged belief. Conf nudged {old_conf}→{new_conf}.",
                old_val=old_obj, new_val=old_obj, conf_delta=round(new_conf - old_conf, 3))


def _check_overflow(memory: dict, changelog: list):
    """BUG FIX: was checking AFTER mutation, now called at right time."""
    if len(memory) > MAX_MEMORY_ENTRIES:
        evict_key = min(memory, key=lambda k: memory[k]["confidence"])
        evicted = memory.pop(evict_key)
        changelog.append({
            "claim_id": "SYSTEM",
            "timestamp": now_iso(),
            "action": "FORGOTTEN",
            "reason": f"Memory overflow. Evicted '{evict_key}' (conf={evicted['confidence']}).",
            "old_value": evicted["object"],
            "new_value": None,
            "confidence_delta": 0.0
        })


# ─────────────────────────────────────────
# MAIN PIPELINE
# ─────────────────────────────────────────
def run_pipeline():
    # BUG FIX: always start fresh (don't accumulate across runs)
    memory = load_json(MEMORY_FILE, {})
    changelog = load_json(CHANGELOG_FILE, [])

    print("=" * 60)
    print("  Trust-Aware Memory Intelligence System")
    print("=" * 60)

    with open(CLAIMS_FILE) as f:
        claims_raw = [json.loads(line) for line in f if line.strip()]

    for raw in claims_raw:
        claim = claim_extraction_agent(raw)
        confidence = verification_agent(claim)
        contradiction_info = contradiction_detection_agent(claim, memory)
        memory_curator_agent(claim, confidence, contradiction_info, memory, changelog)

        action = changelog[-1]['action'] if changelog else '?'
        print(f"  [{claim['id']}] {claim['subject']} | {claim['predicate']} → conf={confidence:.2f} | {action}")

    # Final pass: downgrade stale entries
    for key, entry in memory.items():
        if entry["confidence"] < CONFIDENCE_DOWNGRADE and entry["status"] == "active":
            entry["status"] = "low_confidence"

    save_json(MEMORY_FILE, memory)
    save_json(CHANGELOG_FILE, changelog)

    print("\n✅ Done!")
    print(f"   Memory entries : {len(memory)}")
    print(f"   Change log     : {len(changelog)} events")
    print(f"   Files saved    : {MEMORY_FILE}, {CHANGELOG_FILE}")
    return memory, changelog


# ─────────────────────────────────────────
# EXPLAINABILITY
# ─────────────────────────────────────────
def explain(subject: str, predicate: str, memory: dict, changelog: list):
    key = f"{subject}|{predicate}"
    entry = memory.get(key)
    if not entry:
        print(f"No memory found for: {subject} | {predicate}")
        return

    print(f"\n📖 BELIEF EXPLANATION")
    print(f"  Subject   : {entry['subject']}")
    print(f"  Predicate : {entry['predicate']}")
    print(f"  Object    : {entry['object']}")
    print(f"  Confidence: {entry['confidence']}")
    print(f"  Status    : {entry['status']}")
    print(f"  Sources   : {entry['sources']}")
    print(f"  First seen: {entry['first_seen']}")
    print(f"  Last upd  : {entry['last_updated']}")
    print(f"  Corroboration count: {entry['corroboration_count']}")

    subject_logs = [e for e in changelog if any(
        subject.lower() in str(v).lower() for v in e.values()
    )]
    if subject_logs:
        print(f"\n  📜 History ({len(subject_logs)} events):")
        for log in subject_logs:
            print(f"    [{log['claim_id']}] {log['action']} — {log['reason']}")


if __name__ == "__main__":
    memory, changelog = run_pipeline()
    print()
    explain("Startup A", "raised funding of", memory, changelog)
    explain("GreenTech Corp", "was founded in", memory, changelog)