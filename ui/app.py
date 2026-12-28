"""Streamlit explorer of the deterministic decision pipeline."""
from pathlib import Path
import json
import sys

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from memory_system import load_claims, replay_claims, summarize, belief_history

st.set_page_config(page_title="Trust-aware memory", page_icon="🧠", layout="wide")
st.title("Trust-aware memory")
st.caption("A deterministic structured-claim replay • Source-score heuristics • Read-only demonstration")
st.info("Scores are not calibrated probabilities or verified truths. This included benchmark "
        "contains deliberately conflicting and unverified examples, not current factual assertions. "
        "Labels, reliability scores and claim triples are supplied by the fixture; no LLM is called.")
st.caption("Public demo: uses only the included fixture. No uploads, credentials, external inference, "
           "or application-side persistence. Replay and export are in-memory.")

try:
    claims = load_claims()
except (ValueError, OSError):
    st.error("The included demonstration fixture could not be loaded. Please try again later.")
    st.stop()

with st.sidebar:
    st.header("Explore")
    capacity = st.slider("Maximum stored beliefs", 1, 30, 30)
    processed_count = st.slider("Replay first N claims", 0, len(claims), len(claims)) if claims else 0
    st.caption("The controls replay a fresh prefix of the same dataset in memory. "
               "They do not write files or accumulate state.")

prefix = claims[:processed_count]
memory, history = replay_claims(prefix, max_entries=capacity)
summary = summarize(prefix, memory, history)

columns = st.columns(4)
columns[0].metric("Claims processed", summary["claims_processed"])
columns[1].metric("Stored beliefs", summary["memory_entries"])
columns[2].metric("Decision events", summary["decision_events"])
columns[3].metric("Rejected decisions", summary["actions"].get("REJECTED", 0))

overview, explorer, changes, architecture, raw = st.tabs([
    "Overview", "Explore a belief", "Decision log", "Architecture", "Input claims"
])

with overview:
    st.subheader("Decision breakdown")
    if history:
        st.bar_chart(summary["actions"])
    else:
        st.caption("There are no decisions in this prefix.")
    st.subheader("Current values")
    if memory:
        st.dataframe([
            {
                "Subject": e["subject"], "Property": e["predicate"], "Value": e["object"],
                "Confidence": e["confidence"], "Status": e["status"],
                "Distinct source IDs": e["corroboration_count"],
                "Supporters": ", ".join(e["sources"])
            } for e in memory.values()
        ], hide_index=True, width='stretch')
    else:
        st.caption("No beliefs stored yet.")

with explorer:
    st.subheader("Evidence and evolution")
    if memory:
        key = st.selectbox("Stored belief", list(memory), format_func=lambda k: k.replace("|", " • "))
        entry = memory[key]
        st.write(entry["subject"], "→", entry["predicate"], "→", entry["object"])
        st.progress(entry["confidence"], text=f"Heuristic confidence {entry['confidence']:.3f}")
        st.write("Current value sources:", entry["sources"])
        st.write("Strongest individual score:", entry["support_score"])
        st.write("Current status:", entry["status"], "Last observation:", entry["last_updated"])
        events = belief_history(entry["subject"], entry["predicate"], history)
        st.dataframe(events, hide_index=True, width='stretch')
    else:
        st.caption("Replay additional claims to inspect a stored belief.")

with changes:
    st.subheader("Decision log")
    selected_action = st.selectbox("Action", ["ALL"] + sorted(summary["actions"]))
    filtered = [e for e in history if selected_action == "ALL" or e["action"] == selected_action]
    st.dataframe(filtered, hide_index=True, width='stretch')
    st.download_button("Download displayed decision log (JSON)",
                       json.dumps(filtered, ensure_ascii=False, indent=2),
                       file_name="decision_log.json", mime="application/json")

with architecture:
    st.subheader("Four-stage replay")
    st.code("Structured claim → Normalize → Score → Match value → Curate + log", language=None)
    st.markdown("""
1. Normalize explicit currency aliases; preserve years and unknown timestamps.
2. Score source reliability using verifiability, evidence label and timestamp penalties.
3. Match normalized entity/property exactly; compare normalized value without approximate numeric similarity.
4. Accept supported evidence; record corroboration from distinct source IDs; update, downgrade, reject or evict.

**Limitations:** A single value per entity/property can conflate non-exclusive
facts. Labels and source scores are assumed inputs, not generated predictions.
Different IDs are not necessarily independently verified publications. Updates
are arrival-order dependent and confidence is not calibrated. No external
verification, learned embeddings, LLM inference or autonomous-agent orchestration.
""")

with raw:
    st.subheader("Input claims")
    label_filter = st.selectbox("Evidence label", ["ALL", "SUPPORTS", "REFUTES", "NOT ENOUGH INFO"])
    # The notes field is an evaluator annotation; it is excluded from replay.
    st.dataframe([c for c in prefix if label_filter == "ALL" or c["label"] == label_filter],
                 hide_index=True, width='stretch')
