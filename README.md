# 🧠 Trust-Aware Memory Intelligence System

> GenAI Hackathon Submission

A multi-agent pipeline that ingests noisy, conflicting claims and builds a trusted, explainable memory that evolves over time.

---

## Problem

Modern AI systems can answer questions — but can they decide **what to remember**?

Given a stream of 49 real-world claims from sources with varying reliability (TechCrunch, RandomBlog, SEC Filing, FakeBlog), the system must:

- Accept trustworthy facts
- Update beliefs when better evidence arrives
- Reject adversarial / low-trust inputs
- Forget stale or overflowed entries
- Explain *why* it believes any fact at any point in time

---

## Solution — 4 Agent Pipeline

```
claims_1_1.jsonl (49 claims)
        ↓
Agent 1: Claim Extraction    → normalize wording, handle null timestamps
        ↓
Agent 2: Verification        → confidence score from source reliability + label
        ↓
Agent 3: Contradiction       → fuzzy match against memory, duplicate vs conflict
        ↓
Agent 4: Memory Curator      → ACCEPT / UPDATE / DOWNGRADE / REJECT / FORGET
        ↓
memory_store.json + change_log.json
```

---

## Edge Cases Handled

| Edge Case | How handled |
|-----------|-------------|
| Duplicate wording ("$5M" vs "five million dollars") | Normalized + corroborated |
| Adversarial low-trust source ($50M claim) | REJECTED (conf < threshold) |
| Equal confidence conflict (Reuters vs Bloomberg) | No oscillation, confidence nudged down |
| Missing timestamp (C031) | Flagged, confidence penalized ×0.85 |
| Memory overflow (>30 entries) | Lowest confidence entry FORGOTTEN |
| Stale data resurfacing | DOWNGRADED, not overwriting newer truth |

---

## Project Structure

```
trust-memory-system/
├── agents/
│   ├── extraction_agent.py      # Agent 1
│   ├── verification_agent.py    # Agent 2
│   ├── contradiction_agent.py   # Agent 3
│   └── curator_agent.py         # Agent 4
├── data/
│   ├── claims_1_1.jsonl         # Input dataset (given)
│   └── schema_1_1.json          # Schema (given)
├── memory/
│   ├── memory_store.json        # Output — trusted facts
│   └── change_log.json          # Output — decision history
├── ui/
│   └── app.py                   # Streamlit dashboard
├── memory_system.py             # Main pipeline runner
├── requirements.txt
└── README.md
```

---

## Setup & Run

```bash
# Install dependencies
pip install -r requirements.txt

# Run pipeline (processes all 49 claims)
python memory_system.py

# Launch dashboard
streamlit run ui/app.py
```

---

## Output

**memory_store.json** — 12 trusted entries, each with:
- `confidence` score (0.0–1.0)
- `status` (active / low_confidence / outdated / rejected)
- `sources` list with provenance
- `corroboration_count`
- `first_seen` + `last_updated` timestamps

**change_log.json** — 49 decision events, each explaining:
- What action was taken (ACCEPTED / UPDATED / DOWNGRADED / REJECTED / FORGOTTEN)
- Why the decision was made
- Confidence delta

---

## Explainability

The system can answer at any time:

> *"Why do I believe Startup A raised $8M in 2022?"*

```
Subject   : Startup A
Predicate : raised funding of
Object    : $8M in 2022
Confidence: 1.0
Status    : active
Sources   : TechCrunch · Forbes · Reuters · Bloomberg
History   :
  C001 ACCEPTED  — Initial report from TechCrunch ($5M)
  C004 UPDATED   — Forbes corrected amount to $8M (higher confidence)
  C006 REJECTED  — RandomBlog $50M claim rejected (conf 0.12)
  C007 ACCEPTED  — Bloomberg corroborated $8M (confidence boost)
```

---

## Tech Stack

- **Language**: Python 3
- **Agents**: Custom rule-based + confidence scoring (no heavy framework needed)
- **Storage**: JSON (memory_store.json, change_log.json)
- **UI**: Streamlit — dark theme dashboard
- **Optional LLM**: Anthropic Claude API for semantic contradiction detection
- **No database required** for core pipeline

---

## Key Design Decisions

**Why not LangChain/LangGraph?**
The agent logic is deterministic and rule-based by design — adding a framework would add complexity without improving correctness or explainability.

**Why JSON storage?**
Lightweight, human-readable, zero setup. The schema matches the provided `schema_1_1.json` exactly.

**Why fuzzy matching?**
"$5M" and "five million dollars" are the same fact — hard string equality would miss this. SequenceMatcher gives robust deduplication.
