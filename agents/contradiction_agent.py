"""
Agent 3: Contradiction Detection Agent
Checks if an incoming claim conflicts with or duplicates an existing memory entry.
Uses fuzzy string matching on subject + predicate.
"""

from difflib import SequenceMatcher

SUBJECT_THRESHOLD    = 0.90   # minimum similarity for subject match
PREDICATE_THRESHOLD  = 0.85   # minimum similarity for predicate match
OBJECT_THRESHOLD     = 0.75   # >= this → duplicate, < this → contradiction


def _similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, a.lower().strip(), b.lower().strip()).ratio()


def contradiction_detection_agent(claim: dict, memory: dict) -> dict:
    """
    Input : normalized claim dict + current memory store
    Output: {
        existing_key    : str | None,
        existing_entry  : dict | None,
        is_duplicate    : bool,   # same subject+pred, same object
        is_contradiction: bool,   # same subject+pred, different object
    }
    """
    subj = claim["subject"]
    pred = claim["predicate"]
    obj  = (claim.get("object") or "")

    result = {
        "existing_key"   : None,
        "existing_entry" : None,
        "is_duplicate"   : False,
        "is_contradiction": False,
    }

    for key, entry in memory.items():
        subj_sim = _similarity(entry["subject"],   subj)
        pred_sim = _similarity(entry["predicate"], pred)

        if subj_sim >= SUBJECT_THRESHOLD and pred_sim >= PREDICATE_THRESHOLD:
            obj_sim = _similarity(entry["object"] or "", obj)
            result["existing_key"]    = key
            result["existing_entry"]  = entry

            if obj_sim >= OBJECT_THRESHOLD:
                result["is_duplicate"] = True
            else:
                result["is_contradiction"] = True
            break

    return result
