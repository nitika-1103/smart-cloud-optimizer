import json
from pathlib import Path
from typing import List

import altair as alt
import pandas as pd
import streamlit as st

JOBS_LOG = Path("data/jobs.log")
DECISIONS_LOG = Path("data/decisions.log")

st.set_page_config(page_title="Scheduler Dashboard", layout="wide")
st.title("Scheduler Dashboard (Research Prototype)")

@st.cache_data(show_spinner=False)
def load_log(path: Path) -> pd.DataFrame:
    rows: List[dict] = []
    if not path.exists():
        return pd.DataFrame()
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows)

# Load logs
jobs_df = load_log(JOBS_LOG)
leases_df = load_log(DECISIONS_LOG)

# Normalize types
if not jobs_df.empty and "submitted_at" in jobs_df:
    jobs_df["submitted_at_dt"] = pd.to_datetime(jobs_df["submitted_at"], unit="s", errors="coerce")
if not jobs_df.empty and "completed_at" in jobs_df:
    jobs_df["completed_at_dt"] = pd.to_datetime(jobs_df["completed_at"], unit="s", errors="coerce")
if not leases_df.empty and "leased_at" in leases_df:
    leases_df["leased_at_dt"] = pd.to_datetime(leases_df["leased_at"], unit="s", errors="coerce")
if not jobs_df.empty and "sla_hit" in jobs_df:
    jobs_df["sla_hit"] = jobs_df["sla_hit"].astype("boolean")

st.sidebar.header("Controls")
auto_refresh = st.sidebar.checkbox("Auto-refresh", value=False)
if auto_refresh:
    st.experimental_rerun()

col1, col2, col3 = st.columns(3)

# Summary stats
with col1:
    st.subheader("Throughput")
    completes = jobs_df[jobs_df.get("event") == "complete"] if not jobs_df.empty else pd.DataFrame()
    st.metric("Total completed", len(completes))

with col2:
    st.subheader("Latency (ms)")
    if not completes.empty and "total_ms" in completes:
        lat = completes["total_ms"].dropna().astype(float)
        if not lat.empty:
            st.metric("p50", f"{lat.quantile(0.5):.1f}")
            st.metric("p90", f"{lat.quantile(0.9):.1f}")
            st.metric("p99", f"{lat.quantile(0.99):.1f}")

with col3:
    st.subheader("SLA hit rate")
    if not completes.empty:
        sla_filled = completes.copy()
        sla_filled["sla_hit_filled"] = sla_filled["sla_hit"].fillna(False)
        hit_rate = sla_filled["sla_hit_filled"].mean()
        st.metric("Overall", f"{hit_rate:.2f}")
    else:
        st.metric("Overall", "N/A")

st.subheader("SLA hit rate over time")
if not completes.empty and "completed_at_dt" in completes:
    sla_series = completes.copy()
    sla_series["sla_hit_filled"] = sla_series["sla_hit"].fillna(False)
    sla_series = sla_series.set_index("completed_at_dt").resample("5S")["sla_hit_filled"].mean().dropna()
    if not sla_series.empty:
        chart = alt.Chart(sla_series.reset_index()).mark_line(color="#3b82f6").encode(
            x=alt.X("completed_at_dt:T", title="Time"),
            y=alt.Y("sla_hit_filled:Q", title="SLA hit rate (null counted as miss)"),
        ).properties(height=220)
        st.altair_chart(chart, use_container_width=True)
    else:
        st.info("No SLA data yet.")
else:
    st.info("No SLA data yet.")

st.subheader("Latency histogram (ms)")
if not completes.empty and "total_ms" in completes:
    lat = completes["total_ms"].dropna().astype(float)
    if not lat.empty:
        hist = pd.DataFrame({"latency": lat})
        chart = alt.Chart(hist).mark_bar(color="#22c55e").encode(
            x=alt.X("latency:Q", bin=alt.Bin(maxbins=20), title="Latency (ms)"),
            y=alt.Y("count()", title="Jobs"),
        ).properties(height=240)
        st.altair_chart(chart, use_container_width=True)
    else:
        st.info("No latency values to plot.")
else:
    st.info("No latency data yet.")

st.subheader("Decision timeline")
if not leases_df.empty:
    leases_df = leases_df.sort_values(by="leased_at_dt")
    timeline = leases_df.set_index("leased_at_dt")["job_id"].resample("2S").count()
    if timeline.empty:
        timeline = pd.Series([len(leases_df)], index=[leases_df["leased_at_dt"].iloc[-1]])
    chart = alt.Chart(timeline.reset_index()).mark_line(color="#f97316").encode(
        x=alt.X("leased_at_dt:T", title="Time"),
        y=alt.Y("job_id:Q", title="Leases per 2s"),
    ).properties(height=220)
    st.altair_chart(chart, use_container_width=True)
else:
    st.info("No decisions yet.")

st.subheader("Recent completions")
if not completes.empty:
    display_df = completes.tail(20).drop(columns=["reason", "submitted_at_dt"], errors="ignore")
    st.dataframe(display_df)
else:
    st.info("No completions yet.")
