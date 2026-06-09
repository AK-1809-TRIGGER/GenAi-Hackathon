"""
Agent 2: Verification Agent
Assigns a confidence score to each claim based on source reliability,
verifiability, label, and timestamp presence.
"""


def verification_agent(claim: dict) -> float:
    """
    Input : normalized claim dict
    Output: confidence score float 0.0–1.0

    Formula:
      confidence = source_reliability
                   × verifiable_multiplier
                   × label_multiplier
                   × timestamp_multiplier
    """
    reliability   = float(claim.get("source_reliability", 0.5))
    verifiable    = claim.get("verifiable", "NOT VERIFIABLE")
    label         = claim.get("label", "NOT ENOUGH INFO")
    missing_ts    = claim.get("_missing_timestamp", False)

    confidence = reliability

    # Verifiability multiplier
    if verifiable == "NOT VERIFIABLE":
        confidence *= 0.5

    # Label multiplier
    if label == "REFUTES":
        confidence *= 0.6        # refuting claim reduces its own confidence
    elif label == "NOT ENOUGH INFO":
        confidence *= 0.4

    # Timestamp penalty
    if missing_ts:
        confidence *= 0.85

    return round(min(max(confidence, 0.0), 1.0), 3)
