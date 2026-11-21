# --------------------------------------
# File: app.py
# Author: Alex McKenzie
# Purpose: Streamlit dashboard for CDFI outreach: LMI lending history, model accuracy, and which banks to approach, read live from Postgres
# Created: November 21, 2026
# --------------------------------------

import os
import warnings

import matplotlib.pyplot as plt
import pandas as pd
import psycopg2
import streamlit as st
from dotenv import load_dotenv

st.set_page_config(page_title="CRA LMI Lending Dashboard", layout="wide")

warnings.filterwarnings("ignore", message="pandas only supports SQLAlchemy")

load_dotenv(".env")

DB_CONFIG = {
    "host": os.getenv("PGHOST", "localhost"),
    "port": os.getenv("PGPORT", "5432"),
    "dbname": os.getenv("PGDATABASE", "cra_lending"),
    "user": os.getenv("PGUSER", "postgres"),
    "password": os.getenv("PGPASSWORD"),
}


@st.cache_data(ttl="10m")
def run_query(sql):
    conn = psycopg2.connect(**DB_CONFIG)
    df = pd.read_sql(sql, conn)
    conn.close()
    return df


history_all = run_query("""
    WITH county_lmi AS (
        SELECT county_id, COALESCE(SUM(lmi_loan_amt), 0) AS county_lmi_amt
        FROM fact_bank_county_lending_year
        GROUP BY county_id
    )
    SELECT f.fact_id, f.bank_id, b.bank_name,
           COALESCE(b.is_certified_cdfi, FALSE) OR COALESCE(b.holding_co_certified_cdfi, FALSE) AS cdfi_flag,
           c.county_name, y.activity_year, t.tier_label,
           f.sb_loan_amt, f.lmi_loan_amt, f.lmi_lending_share,
           cl.county_lmi_amt = 0 AS no_lmi_county
    FROM fact_bank_county_lending_year f
    JOIN dim_bank b ON b.bank_id = f.bank_id
    JOIN dim_county c ON c.county_id = f.county_id
    JOIN dim_year y ON y.year_id = f.year_id
    LEFT JOIN dim_exam_tier t ON t.exam_tier_id = f.exam_tier_id
    JOIN county_lmi cl ON cl.county_id = f.county_id
    WHERE f.meets_inclusion
""")
history_all["state"] = history_all["county_name"].str.split(", ").str[-1]

page = st.sidebar.radio("Page", ["1. What happened", "2. How good are the predictions", "3. What should we do"])
states = ["All states"] + sorted(history_all["state"].unique())
state = st.sidebar.selectbox("State", states)
history = history_all
if state != "All states":
    history = history_all[history_all["state"] == state]

if page == "1. What happened":
    st.title("What happened: LMI small-business lending, 2022-2024")
    st.write(f"State: **{state}**")

    st.subheader("Top 10 banks by LMI-tract small-business loan dollars, 2022-2024 combined")
    top = history.groupby(["bank_id", "bank_name", "cdfi_flag"])["lmi_loan_amt"].sum().sort_values(ascending=False).head(10).reset_index()
    top["label"] = top["bank_name"]
    top.loc[top["cdfi_flag"], "label"] = top["bank_name"] + " (CDFI)"
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.barh(top["label"], top["lmi_loan_amt"] / 1000)
    ax.invert_yaxis()
    ax.set_xlabel("Small-business loan dollars in LMI tracts, 2022-2024 combined (millions of dollars)")
    fig.tight_layout()
    st.pyplot(fig)
    plt.close(fig)
    st.caption("Each bar is one bank's small-business loan dollars in low- and moderate-income (LMI) census tracts, summed over its assessment-area counties in the selected state and over 2022-2024. (CDFI) marks a certified CDFI bank or a bank whose holding company is certified.")

    st.subheader("Average bank-county LMI lending share: selected state vs. all states")
    lending_all = history_all[~history_all["no_lmi_county"]]
    trend = lending_all.groupby("activity_year")["lmi_lending_share"].mean().to_frame("All states")
    if state != "All states":
        lending_state = history[~history["no_lmi_county"]]
        trend[state] = lending_state.groupby("activity_year")["lmi_lending_share"].mean()
    fig, ax = plt.subplots(figsize=(9, 5))
    trend.plot(ax=ax, marker="o")
    ax.set_xticks(trend.index)
    ax.set_xlabel("Year")
    ax.set_ylabel("Average bank-county LMI lending share (0 to 1)")
    ax.legend(title="Where")
    fig.tight_layout()
    st.pyplot(fig)
    plt.close(fig)
    st.caption("Each point is the average, across bank-county rows, of one bank's LMI-tract small-business dollars divided by all its small-business dollars in that county. A falling line means the state's banks are sending a smaller share of their small-business lending to LMI tracts. This is small-business lending only, part of the CRA lending test, not community development lending.")
    st.write(f"Left out of this chart: {history['no_lmi_county'].sum():,} bank-county rows in the selected state, in counties where no reporting bank made any LMI loan in 2022-2024 (likely no LMI tracts).")

elif page == "2. How good are the predictions":
    st.title("How good are the predictions")
    st.info("Built in the next step.")

else:
    st.title("What should we do")
    st.info("Built in a later step.")