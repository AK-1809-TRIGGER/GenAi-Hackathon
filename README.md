# Trust-Aware Memory Intelligence

**[Open live Streamlit demo](https://abhi-agent-memory.streamlit.app/)** · Replay the 49-claim fixture and inspect retained beliefs.

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-dashboard-FF4B4B?logo=streamlit&logoColor=white)
![Tests](https://img.shields.io/badge/tests-unittest-2C8EBB)
![Inference](https://img.shields.io/badge/inference-rule--based-27896D)

> An offline, explainable memory-policy experiment from a GenAI hackathon. The pipeline replays structured observations from a fixture, scores supplied evidence, and records why it retained, corrected, rejected, or evicted a value.

The challenge is not generating an answer; it is deciding which evidence a memory system should retain when claims arrive repeatedly or compete. The project makes its assumptions and decision history visible rather than hiding them in a model.

## Run it

Python 3.10+ is required. The four-stage engine and CLI have no third-party runtime dependencies. Use a local virtual environment if you also want the dashboard.

```bash
git clone https://github.com/AK-1809-TRIGGER/GenAi-Hackathon.git
cd GenAi-Hackathon

# Replay the included data and write the JSON artifacts
python memory_system.py

# Optional UI
python -m pip install -r requirements.txt
python -m streamlit run ui/app.py

# Regression tests; dashboard test runs if Streamlit is installed
python -m unittest discover -s tests -v
```

The dashboard opens without generated files: it replays the dataset in memory, has a prefix slider to inspect how decisions evolve, a capacity slider to exercise eviction, exact per-belief history, filterable decisions and JSON export. No API key or network call is needed at runtime.

## Free Streamlit Community Cloud

The read-only dashboard can be deployed directly from this public repository; no credentials, secrets, or paid API are needed by the app. In [Streamlit Community Cloud](https://share.streamlit.io/), choose a new app with these settings:

- Repository: `AK-1809-TRIGGER/GenAi-Hackathon`
- Branch: `main`
- Main file path: `ui/app.py`
- Python: 3.12 (recommended; also used by our container image)

The root `requirements.txt` installs the pinned Streamlit version. The dashboard reads only the included 49-claim fixture and processes the selected replay prefix in memory. It accepts no user uploads and makes no external model calls. Once deployed, check that the default metrics show 49 processed claims and 12 stored beliefs, then reduce the capacity and replay prefix with the sidebar controls. The fixture contains deliberately conflicting or unverified examples; displayed scores are heuristic and do not establish truth. Community Cloud hosting is a demo, not production inference.

## Container & cloud deployment

A non-root Docker image and health check, an AWS ECS/Fargate task-definition template, and an authenticated GCP Cloud Run runbook are available. See [the deployment guide](deploy/README.md) for local verification, cloud commands, costs, privacy boundaries, and teardown. The container/runbooks are deployment preparation; no production performance is claimed.

## Architecture

```mermaid
flowchart LR
    A[JSONL fixture] --> B[Validate + normalize]
    B --> C[Score evidence]
    C --> D[Match entity and value]
    D --> E[Curate bounded memory]
    E --> F[(Memory snapshot)]
    E --> G[Decision history]
    F --> H[Streamlit explorer]
    G --> H
```

| Stage | Implementation | Design |
|---|---|---|
| 1. Normalize | `agents/extraction_agent.py` | Standardize explicit monetary aliases and UTC timestamps while preserving the year; exclude annotation notes from runtime data. |
| 2. Score | `agents/verification_agent.py` | Use a supplied source reliability number and penalties for non-verifiable, refuted, uncertain or missing-time evidence. |
| 3. Match | `agents/contradiction_agent.py` | Match normalized subject/property, then exact normalized object; avoid string-similarity false positives on numbers. |
| 4. Curate | `agents/curator_agent.py` | Decide whether to accept, corroborate, update, downgrade, reject or evict. |
| Replay | `memory_system.py` | Validate IDs and fields, run the four modules against fresh memory, save outputs and summarize decisions. |
| Explore | `ui/app.py` | Adjust replay prefix and capacity, trace exact claim histories, and export filtered log. |

### Confidence and memory policy

The score is a heuristic, **not a probability that a statement is true**.

```text
score = supplied_source_reliability
        × (0.50 if non-verifiable, otherwise 1)
        × (0.60 if REFUTES, 0.40 if NOT ENOUGH INFO, otherwise 1)
        × (0.85 if timestamp missing, otherwise 1)
```

- A supported, non-null new value must score at least 0.35 to enter memory; it is *active* at confidence ≥0.60.
- A matching supported value from a new source ID raises confidence by up to 20% of its individual score, capped at 1.0. Repeated source IDs do not inflate corroboration counts.
- A stronger individually scored competing value may replace the old value, even when many observations have boosted the old aggregate confidence. A source can also revise its own value when its timestamp moves forward and score is no weaker.
- Updates reset supporting source IDs for the new value. They do not imply historical sources endorsed the correction.
- Similar-scoring weaker competitors reduce confidence by 0.05; lower-scoring competitors reduce it by 10% of their score. An exact score tie does not replace the value.
- Refutations can downgrade existing beliefs at score ≥0.30, but never supply positive support; uncertain labels cannot establish beliefs.
- Older or unknown-time observations cannot overwrite a known newer observation. Missing initial time is allowed and explicitly penalized.
- Capacity is 30 by default. Overflow evicts the lowest-confidence entry with a deterministic key tie-break and records a separate FORGOTTEN event.

## Reproducible example

Executed against the existing 49-claim fixture (not a holdout accuracy benchmark):

| Observation | Result |
|---|---:|
| Claims replayed | 49 |
| Decision events | 49 |
| Retained entries at capacity 30 | 12 |
| Accepted events | 19 |
| Updated events | 3 |
| Downgraded events | 4 |
| Rejected events | 23 |

The fixture did not reach capacity 30; the separate capacity regression test and dashboard slider exercise eviction.

Examples verified in the replay:
- Startup A: final stored value `$8M in 2022`, with supporting source IDs Bloomberg and TechCrunch. Earlier dollar amount and year are not conflated; superseded sources are removed from current provenance.
- GreenTech Corp: retains founding year 2010 rather than treating 2010 and 2012 as duplicate wording.
- Roman Atwood: later 15-million-subscriber observation replaces the earlier value.

These demonstrate specific behaviors on supplied examples. They do **not** establish measured accuracy, independent fact verification, or generalization.

## Output and tests

```bash
# Evaluate a smaller capacity or alternative data without editing the fixture:
python memory_system.py --claims data/claims_1_1.jsonl --max-entries 3 --output-dir memory/demo
```

`memory/memory_store.json` records the current stored values, heuristic confidence, individual support scores, status, distinct source IDs and observation dates. `memory/change_log.json` records events with claim IDs, event timestamps (null when missing), exact entity/property keys, reasons and actual confidence deltas. These extend the supplied descriptive schema in `data/schema_1_1.json`; the input data and schema remain unchanged. Each output is replaced atomically; every run is rebuilt from the input, never accumulated from older results.

Regression tests cover deterministic replay and repeated output, preserved year, source de-duplication, provenance reset, refutations, time ordering, capacity, annotation exclusion and validation. The optional Streamlit AppTest exercises the replay controls end to end.

## Scope and limitations

- The fixture supplies label, reliability, and structured subject/predicate/object; it is not live web data, and the system does not fact-check sources.
- The four “agents” are ordinary deterministic Python functions. No LLM, embedding model, trained ML classifier, LangChain, or autonomous-agent framework is implemented. An LLM-assisted relation extractor could be a future experiment, not a current capability.
- Exact matching trades recall for safety. Non-exclusive descriptions of one entity can be treated as competing values under the single-value policy; the system does not understand semantic entailment.
- Confidence is not calibrated; separate source IDs are not guaranteed independent. The order of events matters. No multi-writer persistence, database, production performance, or external accuracy study is claimed.
- The project originally came from a hackathon. This maintenance revision is AI-assisted; inspect and explain the actual code before presenting it in an interview.
