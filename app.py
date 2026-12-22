import os
import plotly.graph_objects as go
import streamlit as st

from src.analyzer import analyze_signals
from src.sentiment import FinBERTScorer, analyze_quarter

st.set_page_config(page_title="Earnings Call Analyzer — Eternal", layout="wide")

QUARTERS = [
    ("Q1 FY27", "data/ETERNAL_Q1FY27.pdf"),
    ("Q2 FY27", "data/ETERNAL_Q2FY27.pdf"),
]


@st.cache_resource
def load_scorer():
    return FinBERTScorer()


@st.cache_data(show_spinner="Analyzing earnings call transcripts with FinBERT...")
def run_pipeline(quarters):
    scorer = load_scorer()
    results = []
    for label, path in quarters:
        if os.path.exists(path):
            sent = analyze_quarter(path, scorer)
            sig = analyze_signals(path)
            results.append({"label": label, "path": path, "sentiment": sent, "signals": sig})
    return results


st.title("Earnings Call Analyzer — Eternal Limited (ETERNAL)")
st.caption("QoQ Tone Score (FinBERT), Dodged Questions, Guidance Tracker, and Risk Mentions with page/line citations.")

results = run_pipeline(QUARTERS)

if len(results) < 2:
    st.error("Make sure both data/ETERNAL_Q1FY27.pdf and data/ETERNAL_Q2FY27.pdf exist.")
    st.stop()

prev, curr = results[-2], results[-1]

# --- KPI Row ---
c1, c2, c3, c4 = st.columns(4)
tone_prev = prev["sentiment"]["overall"]["tone_score"]
tone_curr = curr["sentiment"]["overall"]["tone_score"]
c1.metric(
    f"{curr['label']} Tone Score",
    f"{tone_curr:+.4f}",
    f"{tone_curr - tone_prev:+.4f} vs {prev['label']}",
)

dodge_prev = len(prev["signals"]["dodged_questions"])
dodge_curr = len(curr["signals"]["dodged_questions"])
c2.metric(
    "Dodged Questions",
    dodge_curr,
    f"{dodge_curr - dodge_prev:+d} vs {prev['label']}",
    delta_color="inverse",
)

guid_prev = len(prev["signals"]["guidance"])
guid_curr = len(curr["signals"]["guidance"])
c3.metric(
    "Guidance Mentions",
    guid_curr,
    f"{guid_curr - guid_prev:+d} vs {prev['label']}",
)

risk_prev = sum(len(v) for v in prev["signals"]["risks"].values())
risk_curr = sum(len(v) for v in curr["signals"]["risks"].values())
c4.metric(
    "Risk Mentions",
    risk_curr,
    f"{risk_curr - risk_prev:+d} vs {prev['label']}",
    delta_color="inverse",
)

# --- Dual-Axis Chart (Tone Score vs. Dodged Questions) ---
st.subheader("Management Tone & Dodged Questions by Quarter")
labels = [r["label"] for r in results]
tone_scores = [r["sentiment"]["overall"]["tone_score"] for r in results]
dodge_counts = [len(r["signals"]["dodged_questions"]) for r in results]

fig = go.Figure()
fig.add_trace(
    go.Bar(
        x=labels,
        y=dodge_counts,
        name="Questions Dodged",
        yaxis="y2",
        marker_color="rgba(235, 134, 145, 0.55)",
        width=0.35,
    )
)
fig.add_trace(
    go.Scatter(
        x=labels,
        y=tone_scores,
        name="Tone Score",
        mode="lines+markers+text",
        text=[f"{s:+.3f}" for s in tone_scores],
        textposition="top center",
        line=dict(color="#4C51BF", width=3),
        marker=dict(size=9),
    )
)
fig.update_layout(
    yaxis=dict(title="Tone Score (Pos - Neg Share)", range=[-0.2, 0.4]),
    yaxis2=dict(
        title="Questions Dodged",
        overlaying="y",
        side="right",
        range=[0, max(dodge_counts) + 2],
        dtick=1,
    ),
    legend=dict(orientation="h", yanchor="bottom", y=1.08, xanchor="left", x=0),
    height=380,
    margin=dict(l=40, r=40, t=55, b=40),
)
st.plotly_chart(fig, use_container_width=True)

# --- Quarter Selector for Citation Verification ---
selected_label = st.selectbox("Inspect transcript citations for:", labels, index=len(labels) - 1)
sel = next(r for r in results if r["label"] == selected_label)

tab_dodge, tab_guid, tab_risk, tab_sent = st.tabs(
    ["Dodged Questions", "Guidance Mentions", "Risk Mentions", "Sentiment Extremes"]
)

with tab_dodge:
    dodges = sel["signals"]["dodged_questions"]
    if not dodges:
        st.info("No dodged questions detected.")
    for d in dodges:
        with st.expander(f"[{d['analyst']}] Q: p.{d['q_page']}, l.{d['q_line']} → Cue: '{d['cue']}' (p.{d['a_page']}, l.{d['a_line']})"):
            st.markdown(f"**Question ({d['analyst']}, p.{d['q_page']}, l.{d['q_line']}):** {d['question']}...")
            st.markdown(f"**Answer ({d['responder']}, p.{d['a_page']}, l.{d['a_line']}):** {d['answer']}...")

with tab_guid:
    for g in sel["signals"]["guidance"]:
        st.markdown(f"- **`[p.{g['page']}, l.{g['line']}]`** **{g['speaker']}:** {g['quote']}...")

with tab_risk:
    risk_cat = st.radio("Category", list(sel["signals"]["risks"].keys()), horizontal=True)
    items = sel["signals"]["risks"][risk_cat]
    if not items:
        st.info(f"No '{risk_cat}' mentions found in {selected_label}.")
    for item in items:
        st.markdown(f"- **`[p.{item['page']}, l.{item['line']}]`** **{item['speaker']}:** {item['quote']}...")

with tab_sent:
    col_pos, col_neg = st.columns(2)
    with col_pos:
        st.markdown("**Top Positive Q&A Lines**")
        for line in sel["sentiment"]["top_positive"]:
            st.success(f"`[p.{line['page']}, l.{line['line']}]` ({line['polarity']:+.2f}) — {line['text']}")
    with col_neg:
        st.markdown("**Top Negative Q&A Lines**")
        for line in sel["sentiment"]["top_negative"]:
            st.error(f"`[p.{line['page']}, l.{line['line']}]` ({line['polarity']:+.2f}) — {line['text']}")
