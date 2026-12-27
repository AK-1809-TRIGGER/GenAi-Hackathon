"""Replay structured claims through four deterministic stages."""

import argparse
import json
import math
from collections import Counter
from pathlib import Path
from tempfile import NamedTemporaryFile

from agents.contradiction_agent import contradiction_detection_agent
from agents.curator_agent import MAX_MEMORY_ENTRIES, memory_curator_agent
from agents.extraction_agent import claim_extraction_agent, normalize_text, parse_timestamp
from agents.verification_agent import verification_agent

BASE = Path(__file__).resolve().parent
CLAIMS_FILE = BASE / "data" / "claims_1_1.jsonl"
MEMORY_DIR = BASE / "memory"

def validate_claim(raw):
    required = ("id", "source_id", "subject", "predicate", "claim")
    for key in required:
        if not isinstance(raw.get(key), str) or not raw[key].strip():
            raise ValueError(f"{key} must be a non-empty string")
    if "|" in raw["subject"] or "|" in raw["predicate"]:
        raise ValueError("subject and predicate cannot contain the key separator '|'")
    score = raw.get("source_reliability")
    if (isinstance(score, bool) or not isinstance(score, (float, int))
            or not math.isfinite(score) or not 0 <= score <= 1):
        raise ValueError("source_reliability must be a finite number in [0, 1]")
    if raw.get("verifiable") not in {"VERIFIABLE", "NOT VERIFIABLE"}:
        raise ValueError("unknown verifiable value")
    if raw.get("label") not in {"SUPPORTS", "REFUTES", "NOT ENOUGH INFO"}:
        raise ValueError("unknown label")
    if raw.get("object") is not None and not isinstance(raw["object"], str):
        raise ValueError("object must be a string or null")
    timestamp = raw.get("timestamp")
    if timestamp is not None and not isinstance(timestamp, str):
        raise ValueError("timestamp must be a string or null")
    parse_timestamp(timestamp)

def load_claims(path=CLAIMS_FILE):
    """Read and validate the complete input before replay; fail with line context."""
    claims, seen = [], set()
    with Path(path).open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                claim = json.loads(line)
                if not isinstance(claim, dict):
                    raise ValueError("claim must be a JSON object")
                validate_claim(claim)
                if claim["id"] in seen:
                    raise ValueError(f"duplicate claim ID: {claim['id']}")
                seen.add(claim["id"])
            except (ValueError, TypeError) as exc:
                raise ValueError(f"{path}:{line_number}: {exc}") from exc
            claims.append(claim)
    return claims

def replay_claims(raw_claims, *, max_entries=MAX_MEMORY_ENTRIES):
    """Pure replay; nothing is loaded from an earlier run or written to disk."""
    if not isinstance(max_entries, int) or isinstance(max_entries, bool) or max_entries < 1:
        raise ValueError("max_entries must be a positive integer")
    memory, changelog, seen = {}, [], set()
    for raw in raw_claims:
        validate_claim(raw)
        if raw["id"] in seen:
            raise ValueError(f"duplicate claim ID: {raw['id']}")
        seen.add(raw["id"])
        claim = claim_extraction_agent(raw)
        confidence = verification_agent(claim)
        relation = contradiction_detection_agent(claim, memory)
        memory_curator_agent(claim, confidence, relation, memory, changelog,
                             max_entries=max_entries)
    return memory, changelog

def save_json(path, value):
    """Replace each JSON output atomically; replay output is disposable."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                            prefix=path.name + ".", delete=False) as handle:
        temp = Path(handle.name)
        json.dump(value, handle, indent=2, ensure_ascii=False, allow_nan=False)
        handle.write("\n")
    temp.replace(path)

def summarize(raw_claims, memory, changelog):
    return {
        "claims_processed": len(raw_claims),
        "memory_entries": len(memory),
        "decision_events": len(changelog),
        "actions": dict(sorted(Counter(e["action"] for e in changelog).items())),
        "status_counts": dict(sorted(Counter(e["status"] for e in memory.values()).items())),
    }

def run_pipeline(claims_file=CLAIMS_FILE, output_dir=MEMORY_DIR, *,
                 max_entries=MAX_MEMORY_ENTRIES):
    raw = load_claims(claims_file)
    memory, history = replay_claims(raw, max_entries=max_entries)
    out = Path(output_dir)
    save_json(out / "memory_store.json", memory)
    save_json(out / "change_log.json", history)
    print(json.dumps(summarize(raw, memory, history), indent=2))
    print(f"Outputs: {out.resolve()}")
    return memory, history

def belief_history(subject, predicate, history):
    target = (normalize_text(subject), normalize_text(predicate))
    return [event for event in history
            if (normalize_text(event["subject"]), normalize_text(event["predicate"])) == target]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--claims", type=Path, default=CLAIMS_FILE)
    parser.add_argument("--output-dir", type=Path, default=MEMORY_DIR)
    parser.add_argument("--max-entries", type=int, default=MAX_MEMORY_ENTRIES)
    args = parser.parse_args()
    run_pipeline(args.claims, args.output_dir, max_entries=args.max_entries)

if __name__ == "__main__":
    main()
