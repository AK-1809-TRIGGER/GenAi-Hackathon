import streamlit as st
import json
import os
import sys
import subprocess
from collections import Counter

# ── Path setup ──
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(BASE)

st.set_page_config(
    page_title="Trust-Aware Memory System",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;700&family=Inter:wght@400;500;600;700&display=swap');

*, *::before, *::after { box-sizing: border-box; }
html, body, [class*="css"] { font-family: 'Inter', sans-serif; }

/* ── Background ── */
.stApp { background-color: #080808 !important; color: #E5E5E5; }
.main .block-container {
    padding: 1.5rem 2rem 2rem 2rem !important;
    max-width: 100% !important;
}

/* ── Sidebar ── */
[data-testid="stSidebar"] {
    background: #0A0A0A !important;
    border-right: 1px solid #1C1C1C !important;
    min-width: 220px !important;
    max-width: 220px !important;
}
[data-testid="stSidebar"] > div { padding: 1rem 1rem !important; }
[data-testid="stSidebar"] label { color: #555 !important; font-size: 12px !important; }
[data-testid="stSidebar"] .stSelectbox > div > div {
    background: #111 !important;
    border-color: #222 !important;
    color: #fff !important;
    font-size: 13px !important;
}

/* ── Metric card ── */
.metric-card {
    background: #0F0F0F;
    border: 1px solid #1C1C1C;
    border-radius: 10px;
    padding: 16px 12px;
    text-align: center;
    height: 100%;
}
.metric-num {
    font-size: 28px;
    font-weight: 700;
    font-family: 'JetBrains Mono', monospace;
    line-height: 1.1;
}
.metric-label {
    font-size: 10px;
    color: #444;
    margin-top: 6px;
    text-transform: uppercase;
    letter-spacing: 0.08em;
}

/* ── Memory card ── */
.memory-card {
    background: #0F0F0F;
    border: 1px solid #1C1C1C;
    border-radius: 10px;
    padding: 14px 16px;
    margin-bottom: 8px;
}
.memory-card:hover { border-color: #00C9A7; }
.mc-subject { font-size: 14px; font-weight: 600; color: #FFF; }
.mc-predicate { font-size: 11px; color: #444; margin: 2px 0 4px 0; }
.mc-object { font-size: 14px; color: #00C9A7; font-family: 'JetBrains Mono', monospace; word-break: break-word; }
.mc-meta { font-size: 11px; color: #333; margin-top: 8px; line-height: 1.8; word-break: break-word; }

/* ── Badges ── */
.badge {
    display: inline-block;
    padding: 2px 9px;
    border-radius: 20px;
    font-size: 11px;
    font-weight: 500;
    font-family: 'JetBrains Mono', monospace;
    white-space: nowrap;
}
.badge-active    { background:#061A12; color:#00C9A7; border:1px solid #00C9A7; }
.badge-low       { background:#1A1200; color:#FFB347; border:1px solid #FFB347; }
.badge-outdated  { background:#111;    color:#555;    border:1px solid #222; }
.badge-rejected  { background:#1A0606; color:#FF4D4D; border:1px solid #FF4D4D; }

.action-ACCEPTED   { background:#061A12; color:#00C9A7; border:1px solid #00C9A7; }
.action-UPDATED    { background:#061020; color:#60A5FA; border:1px solid #3B82F6; }
.action-REJECTED   { background:#1A0606; color:#FF4D4D; border:1px solid #FF4D4D; }
.action-DOWNGRADED { background:#1A1000; color:#FFB347; border:1px solid #FFB347; }
.action-FORGOTTEN  { background:#111;    color:#555;    border:1px solid #222; }
.action-MERGED     { background:#120820; color:#C084FC; border:1px solid #A855F7; }

/* ── Confidence bar ── */
.conf-wrap { margin-top: 8px; }
.conf-bar-bg { background: #1A1A1A; border-radius: 3px; height: 4px; }
.conf-bar-fill { height: 4px; border-radius: 3px; }
.conf-label { font-size: 11px; color: #444; text-align: right; margin-top: 3px; font-family: 'JetBrains Mono', monospace; }

/* ── Log rows ── */
.log-row {
    background: #0F0F0F;
    border: 1px solid #1A1A1A;
    border-radius: 8px;
    padding: 10px 14px;
    margin-bottom: 6px;
    font-size: 12px;
}
.log-id { color: #444; font-family: 'JetBrains Mono', monospace; font-size: 11px; }
.log-reason { color: #555; margin-top: 5px; line-height: 1.5; word-break: break-word; }

/* ── Explain box ── */
.explain-box {
    background: #060E0A;
    border: 1px solid #00C9A7;
    border-radius: 10px;
    padding: 20px 22px;
    font-family: 'JetBrains Mono', monospace;
}
.explain-label { font-size: 10px; color: #00C9A7; text-transform: uppercase; letter-spacing: 0.1em; margin-bottom: 3px; }
.explain-val   { font-size: 13px; color: #FFF; margin-bottom: 14px; word-break: break-word; }

/* ── Timeline ── */
.timeline-item { display:flex; gap:12px; margin-bottom:8px; align-items:flex-start; }
.timeline-dot  { width:8px; height:8px; border-radius:50%; margin-top:5px; flex-shrink:0; }
.timeline-content {
    background: #0F0F0F;
    border: 1px solid #1A1A1A;
    border-radius: 8px;
    padding: 8px 12px;
    flex: 1;
    font-size: 12px;
    min-width: 0;
}

/* ── Section headers ── */
.section-hdr {
    font-size: 10px;
    text-transform: uppercase;
    letter-spacing: 0.12em;
    color: #333;
    margin: 22px 0 10px 0;
    padding-bottom: 8px;
    border-bottom: 1px solid #141414;
}

/* ── Agent pills ── */
.agent-pill {
    background: #0F0820;
    border: 1px solid #A855F7;
    border-radius: 20px;
    padding: 3px 12px;
    font-size: 11px;
    color: #C084FC;
    display: inline-block;
    margin: 3px 2px;
    font-family: 'JetBrains Mono', monospace;
}

/* ── Pipeline step ── */
.pipe-step {
    background: #0F0F0F;
    border: 1px solid #1C1C1C;
    border-radius: 8px;
    padding: 14px 12px;
    text-align: center;
    height: 100%;
}
.pipe-step-num   { font-size: 10px; color: #333; font-family: monospace; margin-bottom: 4px; }
.pipe-step-title { color: #FFF; font-weight: 600; font-size: 13px; margin-bottom: 6px; }
.pipe-step-sub   { color: #444; font-size: 11px; line-height: 1.5; }

/* ── Claim card ── */
.claim-card {
    background: #0F0F0F;
    border: 1px solid #1A1A1A;
    border-radius: 8px;
    padding: 12px 14px;
    margin-bottom: 7px;
}
.claim-text { font-size: 13px; color: #CCC; margin-top: 5px; line-height: 1.5; }
.claim-meta { font-size: 11px; color: #333; margin-top: 6px; font-family: 'JetBrains Mono', monospace; }

/* ── Buttons ── */
.stButton > button {
    background: #061A12 !important;
    border: 1px solid #00C9A7 !important;
    color: #00C9A7 !important;
    border-radius: 8px !important;
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 12px !important;
    width: 100% !important;
}
.stButton > button:hover { background: #00C9A7 !important; color: #000 !important; }

/* ── Inputs ── */
.stSelectbox > div > div {
    background: #111 !important;
    border-color: #222 !important;
    color: #FFF !important;
    font-size: 13px !important;
}
h1, h2, h3 { color: #FFF !important; }
hr { border-color: #1C1C1C !important; }
p { color: #E5E5E5; }

/* ── Fix Streamlit header overlap ── */
header[data-testid="stHeader"] { background: #080808 !important; border-bottom: 1px solid #1C1C1C !important; }
</style>
""", unsafe_allow_html=True)


# ════════════════════════════════
# DATA LOADING
# ════════════════════════════════
@st.cache_data
def load_memory():
    path = os.path.join(BASE, "memory", "memory_store.json")
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return {}

@st.cache_data
def load_changelog():
    path = os.path.join(BASE, "memory", "change_log.json")
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return []

@st.cache_data
def load_claims():
    path = os.path.join(BASE, "data", "claims_1_1.jsonl")
    claims = []
    if os.path.exists(path):
        with open(path) as f:
            for line in f:
                if line.strip():
                    claims.append(json.loads(line))
    return claims

memory    = load_memory()
changelog = load_changelog()
claims    = load_claims()


# ════════════════════════════════
# HELPERS
# ════════════════════════════════
def conf_bar(conf):
    pct   = int(conf * 100)
    color = "#00C9A7" if conf >= 0.6 else "#FFB347" if conf >= 0.35 else "#FF4D4D"
    return f"""<div class='conf-wrap'>
      <div class='conf-bar-bg'><div class='conf-bar-fill' style='width:{pct}%;background:{color};'></div></div>
      <div class='conf-label'>{conf:.2f}</div></div>"""

def status_badge(status):
    cls = {"active":"badge-active","low_confidence":"badge-low",
           "outdated":"badge-outdated","rejected":"badge-rejected"}.get(status,"badge-outdated")
    return f"<span class='badge {cls}'>{status.replace('_',' ')}</span>"

def action_badge(action):
    return f"<span class='badge action-{action}'>{action}</span>"

def dot_color(action):
    return {"ACCEPTED":"#00C9A7","UPDATED":"#60A5FA","REJECTED":"#FF4D4D",
            "DOWNGRADED":"#FFB347","FORGOTTEN":"#555","MERGED":"#C084FC"}.get(action,"#444")


# ════════════════════════════════
# SIDEBAR
# ════════════════════════════════
with st.sidebar:
    st.markdown("""
    <div style='padding:4px 0 16px 0;'>
      <div style='font-size:17px;font-weight:700;color:#FFF;letter-spacing:-0.3px;'>🧠 Memory System</div>
      <div style='font-size:11px;color:#333;margin-top:3px;font-family:monospace;'>Trust-Aware Intelligence</div>
    </div>""", unsafe_allow_html=True)

    st.markdown("---")
    page = st.selectbox("Navigate", [
        "Dashboard", "Memory Store", "Change Log",
        "Explain Belief", "Pipeline Flow", "Raw Claims"
    ])

    st.markdown("---")
    st.markdown("<div style='font-size:10px;color:#333;letter-spacing:0.1em;text-transform:uppercase;margin-bottom:8px;'>Active Agents</div>", unsafe_allow_html=True)
    for agent in ["Extraction", "Verification", "Contradiction", "Curator"]:
        st.markdown(f"<div class='agent-pill'>⚡ {agent}</div>", unsafe_allow_html=True)

    st.markdown("---")
    if st.button("🔄 Re-run Pipeline"):
        st.cache_data.clear()
        try:
            result = subprocess.run(
                ["python", "memory_system.py"],
                cwd=BASE, capture_output=True, text=True
            )
            if result.returncode == 0:
                st.success("✅ Done!")
                st.rerun()
            else:
                st.error(f"Error:\n{result.stderr[:300]}")
        except Exception as e:
            st.error(f"Error: {e}")

    st.markdown("---")
    if memory:
        active_count = sum(1 for e in memory.values() if e["status"] == "active")
        st.markdown(f"""
        <div style='font-size:11px;color:#333;line-height:2;'>
          <div>📦 <span style='color:#555;'>{len(memory)} memory entries</span></div>
          <div>✅ <span style='color:#555;'>{active_count} active beliefs</span></div>
          <div>📋 <span style='color:#555;'>{len(changelog)} log events</span></div>
          <div>📄 <span style='color:#555;'>{len(claims)} claims processed</span></div>
        </div>""", unsafe_allow_html=True)


# ════════════════════════════════
# PAGE: DASHBOARD
# ════════════════════════════════
if page == "Dashboard":
    st.markdown("""
    <div style='margin-bottom:20px;'>
      <div style='font-size:24px;font-weight:700;color:#FFF;letter-spacing:-0.5px;'>Trust-Aware Memory System</div>
      <div style='font-size:12px;color:#333;font-family:monospace;margin-top:4px;'>GenAI Hackathon · Belief evolution dashboard</div>
    </div>""", unsafe_allow_html=True)

    if not memory:
        st.warning("⚠️ No data. Click **Re-run Pipeline** in the sidebar.")
        st.stop()

    total_claims = len(claims)
    active_cnt   = sum(1 for e in memory.values() if e["status"] == "active")
    rejected_cnt = sum(1 for e in changelog if e["action"] == "REJECTED")
    updated_cnt  = sum(1 for e in changelog if e["action"] == "UPDATED")
    avg_conf     = round(sum(e["confidence"] for e in memory.values()) / len(memory), 2)

    c1, c2, c3, c4, c5 = st.columns(5)
    for col, num, label, color in [
        (c1, total_claims, "Claims Processed", "#FFFFFF"),
        (c2, len(memory),  "Memory Entries",   "#00C9A7"),
        (c3, rejected_cnt, "Rejected",         "#FF4D4D"),
        (c4, updated_cnt,  "Updated",          "#60A5FA"),
        (c5, avg_conf,     "Avg Confidence",   "#FFB347"),
    ]:
        col.markdown(f"""
        <div class='metric-card'>
          <div class='metric-num' style='color:{color};'>{num}</div>
          <div class='metric-label'>{label}</div>
        </div>""", unsafe_allow_html=True)

    # Action breakdown
    st.markdown("<div class='section-hdr'>Decision Breakdown</div>", unsafe_allow_html=True)
    action_counts = Counter(e["action"] for e in changelog)
    action_cols   = st.columns(len(action_counts))
    for i, (action, count) in enumerate(sorted(action_counts.items())):
        action_cols[i].markdown(f"""
        <div class='metric-card'>
          <div class='metric-num' style='font-size:22px;color:#FFF;'>{count}</div>
          <div style='margin-top:8px;'>{action_badge(action)}</div>
        </div>""", unsafe_allow_html=True)

    # Active beliefs — 2 column grid
    st.markdown("<div class='section-hdr'>Active Beliefs</div>", unsafe_allow_html=True)
    active_entries = {k: v for k, v in memory.items() if v["status"] == "active"}
    col_a, col_b   = st.columns(2)
    for i, (key, entry) in enumerate(active_entries.items()):
        src  = " · ".join(entry.get("sources", []))
        corr = entry.get("corroboration_count", 1)
        html = f"""
        <div class='memory-card'>
          <div style='display:flex;justify-content:space-between;align-items:flex-start;gap:10px;'>
            <div style='flex:1;min-width:0;'>
              <div class='mc-subject'>{entry['subject']}</div>
              <div class='mc-predicate'>{entry['predicate']}</div>
              <div class='mc-object'>{entry['object']}</div>
              <div class='mc-meta'>📡 {src}<br>🔁 {corr}x corroborated</div>
            </div>
            <div style='text-align:right;min-width:90px;flex-shrink:0;'>
              {status_badge(entry['status'])}
              {conf_bar(entry['confidence'])}
            </div>
          </div>
        </div>"""
        (col_a if i % 2 == 0 else col_b).markdown(html, unsafe_allow_html=True)

    # Recent decisions
    st.markdown("<div class='section-hdr'>Recent Decisions</div>", unsafe_allow_html=True)
    for log in reversed(changelog[-10:]):
        delta       = log.get("confidence_delta", 0)
        delta_color = "#00C9A7" if delta > 0 else "#FF4D4D" if delta < 0 else "#444"
        delta_str   = (f"+{delta:.2f}" if delta > 0 else f"{delta:.2f}") if delta != 0 else ""
        st.markdown(f"""
        <div class='log-row'>
          <div style='display:flex;align-items:center;gap:8px;flex-wrap:wrap;'>
            <span class='log-id'>{log['claim_id']}</span>
            {action_badge(log['action'])}
            {f"<span style='font-family:monospace;font-size:11px;color:{delta_color};'>{delta_str}</span>" if delta_str else ""}
          </div>
          <div class='log-reason'>{log['reason'][:120]}{'…' if len(log['reason'])>120 else ''}</div>
        </div>""", unsafe_allow_html=True)


# ════════════════════════════════
# PAGE: MEMORY STORE
# ════════════════════════════════
elif page == "Memory Store":
    st.markdown("<div style='font-size:20px;font-weight:700;color:#FFF;margin-bottom:4px;'>📦 Memory Store</div>", unsafe_allow_html=True)
    st.markdown(f"<div style='font-size:12px;color:#444;margin-bottom:16px;'>{len(memory)} trusted entries</div>", unsafe_allow_html=True)

    if not memory:
        st.warning("No memory data. Run the pipeline first.")
        st.stop()

    filter_status = st.selectbox("Filter by status", ["all","active","low_confidence","outdated","rejected"])
    shown = 0
    for key, entry in memory.items():
        if filter_status != "all" and entry["status"] != filter_status:
            continue
        shown += 1
        src  = " · ".join(entry.get("sources", []))
        corr = entry.get("corroboration_count", 1)
        first = entry.get("first_seen","—")[:10]
        last  = entry.get("last_updated","—")[:10]
        rel   = entry.get("source_reliability", 0)
        st.markdown(f"""
        <div class='memory-card'>
          <div style='display:flex;justify-content:space-between;align-items:flex-start;gap:12px;'>
            <div style='flex:1;min-width:0;'>
              <div class='mc-subject'>{entry['subject']}</div>
              <div class='mc-predicate'>{entry['predicate']}</div>
              <div class='mc-object'>{entry['object']}</div>
              <div class='mc-meta'>
                📡 {src}<br>
                🔁 {corr} corroborations &nbsp;·&nbsp; 📅 {first} → {last} &nbsp;·&nbsp; 🎯 reliability {rel}
              </div>
            </div>
            <div style='text-align:right;min-width:110px;flex-shrink:0;'>
              {status_badge(entry['status'])}
              {conf_bar(entry['confidence'])}
            </div>
          </div>
        </div>""", unsafe_allow_html=True)

    if shown == 0:
        st.markdown("<div style='color:#444;font-size:13px;padding:20px;'>No entries match this filter.</div>", unsafe_allow_html=True)


# ════════════════════════════════
# PAGE: CHANGE LOG
# ════════════════════════════════
elif page == "Change Log":
    st.markdown("<div style='font-size:20px;font-weight:700;color:#FFF;margin-bottom:4px;'>📋 Change Log</div>", unsafe_allow_html=True)
    st.markdown(f"<div style='font-size:12px;color:#444;margin-bottom:16px;'>{len(changelog)} decision events</div>", unsafe_allow_html=True)

    if not changelog:
        st.warning("No changelog data. Run the pipeline first.")
        st.stop()

    filter_action = st.selectbox("Filter by action",
        ["ALL","ACCEPTED","UPDATED","REJECTED","DOWNGRADED","FORGOTTEN","MERGED"])

    shown = 0
    for log in reversed(changelog):
        if filter_action != "ALL" and log["action"] != filter_action:
            continue
        shown += 1
        old   = str(log.get("old_value") or "—")[:50]
        new   = str(log.get("new_value") or "—")[:50]
        delta = log.get("confidence_delta", 0)
        dc    = "#00C9A7" if delta > 0 else "#FF4D4D" if delta < 0 else "#444"
        ds    = f"+{delta:.2f}" if delta > 0 else f"{delta:.2f}" if delta < 0 else "±0"
        ts    = log.get("timestamp","")[:19].replace("T"," ")
        st.markdown(f"""
        <div class='log-row'>
          <div style='display:flex;align-items:center;gap:8px;flex-wrap:wrap;'>
            <span class='log-id'>{log['claim_id']}</span>
            {action_badge(log['action'])}
            <span style='font-family:monospace;font-size:11px;color:{dc};'>{ds}</span>
            <span style='font-size:11px;color:#2A2A2A;margin-left:auto;font-family:monospace;'>{ts}</span>
          </div>
          <div class='log-reason' style='margin-top:6px;'>{log['reason']}</div>
          <div style='display:flex;gap:16px;margin-top:6px;font-size:11px;color:#2A2A2A;font-family:monospace;'>
            <span>old: {old}</span><span>new: {new}</span>
          </div>
        </div>""", unsafe_allow_html=True)

    if shown == 0:
        st.markdown("<div style='color:#444;font-size:13px;padding:20px;'>No events match this filter.</div>", unsafe_allow_html=True)


# ════════════════════════════════
# PAGE: EXPLAIN BELIEF
# ════════════════════════════════
elif page == "Explain Belief":
    st.markdown("<div style='font-size:20px;font-weight:700;color:#FFF;margin-bottom:4px;'>🔍 Explain a Belief</div>", unsafe_allow_html=True)
    st.markdown("<div style='font-size:12px;color:#444;margin-bottom:16px;'>Why does the system believe this fact?</div>", unsafe_allow_html=True)

    if not memory:
        st.warning("No memory data. Run the pipeline first.")
        st.stop()

    subjects = sorted(set(e["subject"] for e in memory.values()))
    sel_subj = st.selectbox("Select entity", ["— select —"] + subjects)

    if sel_subj and sel_subj != "— select —":
        preds    = sorted(e["predicate"] for e in memory.values() if e["subject"] == sel_subj)
        sel_pred = st.selectbox("Select property", ["— select —"] + preds)

        if sel_pred and sel_pred != "— select —":
            key   = f"{sel_subj}|{sel_pred}"
            entry = memory.get(key)

            if entry:
                src  = " · ".join(entry.get("sources", []))
                corr = entry.get("corroboration_count", 1)
                st.markdown("<div class='section-hdr'>Current Belief</div>", unsafe_allow_html=True)
                st.markdown(f"""
                <div class='explain-box'>
                  <div class='explain-label'>Fact</div>
                  <div class='explain-val'>{entry['subject']} → {entry['predicate']} → {entry['object']}</div>
                  <div style='display:grid;grid-template-columns:1fr 1fr 1fr;gap:16px;'>
                    <div>
                      <div class='explain-label'>Confidence</div>
                      <div class='explain-val' style='color:#00C9A7;'>{entry['confidence']}</div>
                    </div>
                    <div>
                      <div class='explain-label'>Status</div>
                      <div class='explain-val'>{entry['status'].replace('_',' ')}</div>
                    </div>
                    <div>
                      <div class='explain-label'>Corroborations</div>
                      <div class='explain-val'>{corr}</div>
                    </div>
                  </div>
                  <div class='explain-label'>Sources</div>
                  <div class='explain-val'>{src}</div>
                  <div class='explain-label'>Timeline</div>
                  <div class='explain-val'>{entry.get('first_seen','?')[:10]} → {entry.get('last_updated','?')[:10]}</div>
                </div>""", unsafe_allow_html=True)

                st.markdown("<div class='section-hdr'>Belief Evolution Timeline</div>", unsafe_allow_html=True)
                history = [
                    e for e in changelog
                    if sel_subj.lower() in str(e.get("reason","")).lower()
                    or sel_subj.lower() in str(e.get("old_value","")).lower()
                    or sel_subj.lower() in str(e.get("new_value","")).lower()
                ]
                if history:
                    for log in history:
                        dc    = dot_color(log["action"])
                        delta = log.get("confidence_delta", 0)
                        ds    = (f"+{delta:.2f}" if delta > 0 else f"{delta:.2f}") if delta != 0 else ""
                        dcol  = "#00C9A7" if delta > 0 else "#FF4D4D" if delta < 0 else "#444"
                        st.markdown(f"""
                        <div class='timeline-item'>
                          <div class='timeline-dot' style='background:{dc};'></div>
                          <div class='timeline-content'>
                            <div style='display:flex;align-items:center;gap:8px;flex-wrap:wrap;'>
                              <span class='log-id'>{log['claim_id']}</span>
                              {action_badge(log['action'])}
                              {f"<span style='font-family:monospace;font-size:11px;color:{dcol};'>{ds}</span>" if ds else ""}
                            </div>
                            <div style='color:#555;font-size:12px;margin-top:4px;'>{log['reason']}</div>
                          </div>
                        </div>""", unsafe_allow_html=True)
                else:
                    st.markdown("<div style='color:#333;font-size:13px;'>No history found.</div>", unsafe_allow_html=True)


# ════════════════════════════════
# PAGE: PIPELINE FLOW
# ════════════════════════════════
elif page == "Pipeline Flow":
    st.markdown("<div style='font-size:20px;font-weight:700;color:#FFF;margin-bottom:4px;'>⚙️ Pipeline Architecture</div>", unsafe_allow_html=True)
    st.markdown("<div style='font-size:12px;color:#444;margin-bottom:20px;'>How each claim flows through the 4-agent system</div>", unsafe_allow_html=True)

    steps = [
        ("1", "Claim Extraction", "Normalize text · handle null timestamps · standardize money formats"),
        ("2", "Verification",     "conf = reliability × verifiable × label × timestamp multipliers"),
        ("3", "Contradiction",    "Fuzzy subject+predicate match · duplicate vs contradiction via object sim"),
        ("4", "Memory Curator",   "ACCEPT / CORROBORATE / UPDATE / DOWNGRADE / REJECT / FORGET"),
    ]
    cols = st.columns([5, 1, 5, 1, 5, 1, 5])
    idxs   = [0, 2, 4, 6]
    arrows = [1, 3, 5]
    for i, (num, title, desc) in enumerate(steps):
        cols[idxs[i]].markdown(f"""
        <div class='pipe-step'>
          <div class='pipe-step-num'>AGENT {num}</div>
          <div class='pipe-step-title'>{title}</div>
          <div class='pipe-step-sub'>{desc}</div>
        </div>""", unsafe_allow_html=True)
        if i < 3:
            cols[arrows[i]].markdown(
                "<div style='display:flex;align-items:center;justify-content:center;height:100%;color:#333;font-size:18px;'>→</div>",
                unsafe_allow_html=True)

    st.markdown("<div class='section-hdr'>Confidence Scoring Formula</div>", unsafe_allow_html=True)
    st.markdown("""
    <div style='background:#0F0F0F;border:1px solid #1C1C1C;border-radius:10px;padding:18px 22px;font-family:monospace;font-size:13px;line-height:2.2;'>
      <span style='color:#00C9A7;'>conf = source_reliability</span><br>
      <span style='color:#555;'>× 0.50 &nbsp;<span style='color:#333;'>if NOT VERIFIABLE</span></span><br>
      <span style='color:#555;'>× 0.60 &nbsp;<span style='color:#333;'>if label = REFUTES</span></span><br>
      <span style='color:#555;'>× 0.40 &nbsp;<span style='color:#333;'>if label = NOT ENOUGH INFO</span></span><br>
      <span style='color:#555;'>× 0.85 &nbsp;<span style='color:#333;'>if timestamp missing</span></span>
    </div>""", unsafe_allow_html=True)

    st.markdown("<div class='section-hdr'>Curator Decision Logic</div>", unsafe_allow_html=True)
    decisions = [
        ("conf < 0.10",                        "REJECTED",     "#FF4D4D", "Adversarial / extremely untrusted source"),
        ("low-trust REFUTES high-conf belief",  "REJECTED",     "#FF4D4D", "Cannot override established fact"),
        ("No existing + conf ≥ 0.6",            "ACCEPTED",     "#00C9A7", "New fact stored as active"),
        ("No existing + 0.35 ≤ conf < 0.6",     "ACCEPTED",     "#FFB347", "Stored as low_confidence"),
        ("Duplicate — same object",             "CORROBORATED", "#00C9A7", "Confidence boosted +20% of new conf"),
        ("|conf_new − conf_old| < 0.05",        "DOWNGRADED",   "#FFB347", "Equal conflict → reduce by 0.05"),
        ("conf_new > conf_old",                 "UPDATED",      "#60A5FA", "Higher-confidence source wins"),
        ("conf_new ≤ conf_old",                 "DOWNGRADED",   "#FFB347", "Existing nudged down by 10% of new conf"),
        ("len(memory) > 30",                    "FORGOTTEN",    "#555",    "Lowest confidence entry evicted"),
    ]
    for condition, action, color, desc in decisions:
        st.markdown(f"""
        <div class='log-row' style='display:flex;align-items:center;gap:12px;flex-wrap:wrap;'>
          <span style='font-family:monospace;font-size:11px;color:#444;min-width:220px;'>{condition}</span>
          <span class='badge action-{action}' style='border-color:{color};color:{color};background:transparent;'>{action}</span>
          <span style='font-size:12px;color:#333;'>{desc}</span>
        </div>""", unsafe_allow_html=True)


# ════════════════════════════════
# PAGE: RAW CLAIMS
# ════════════════════════════════
elif page == "Raw Claims":
    st.markdown("<div style='font-size:20px;font-weight:700;color:#FFF;margin-bottom:4px;'>📄 Raw Claims</div>", unsafe_allow_html=True)
    st.markdown(f"<div style='font-size:12px;color:#444;margin-bottom:16px;'>{len(claims)} input claims</div>", unsafe_allow_html=True)

    if not claims:
        st.warning("No claims data found.")
        st.stop()

    c1, c2 = st.columns(2)
    filter_label = c1.selectbox("Filter by label",      ["ALL","SUPPORTS","REFUTES","NOT ENOUGH INFO"])
    filter_ver   = c2.selectbox("Filter by verifiable", ["ALL","VERIFIABLE","NOT VERIFIABLE"])

    shown = 0
    for claim in claims:
        if filter_label != "ALL" and claim.get("label") != filter_label:
            continue
        if filter_ver != "ALL" and claim.get("verifiable") != filter_ver:
            continue
        shown += 1

        label = claim.get("label","")
        lc    = {"SUPPORTS":"#00C9A7","REFUTES":"#FF4D4D","NOT ENOUGH INFO":"#FFB347"}.get(label,"#555")
        rel   = claim.get("source_reliability", 0)
        ts    = (claim.get("timestamp") or "missing")[:10]
        claim_log  = next((e for e in changelog if e["claim_id"] == claim["id"]), None)
        action_html = action_badge(claim_log["action"]) if claim_log else ""

        st.markdown(f"""
        <div class='claim-card'>
          <div style='display:flex;align-items:center;gap:8px;flex-wrap:wrap;'>
            <span class='log-id'>{claim['id']}</span>
            <span style='font-size:11px;color:{lc};font-family:monospace;'>{label}</span>
            <span style='font-size:11px;color:#333;'>{claim.get('source_id','')} ({rel})</span>
            {action_html}
          </div>
          <div class='claim-text'>{claim.get('claim','')}</div>
          <div class='claim-meta'>verifiable: {claim.get('verifiable','')} &nbsp;·&nbsp; ts: {ts}</div>
        </div>""", unsafe_allow_html=True)

    if shown == 0:
        st.markdown("<div style='color:#444;font-size:13px;padding:20px;'>No claims match this filter.</div>", unsafe_allow_html=True)