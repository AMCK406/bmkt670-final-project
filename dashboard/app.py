# --------------------------------------
# File: app.py
# Author: Alex McKenzie
# Purpose: Streamlit dashboard for CDFI outreach: LMI lending history, model accuracy, and which banks to approach, read live from Postgres
# Created: November 21, 2026
# --------------------------------------

import os
import warnings

import joblib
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

MORE = "Already lending more: co-invest"
LESS = "Lending less: offer loans to buy"
IN_LINE = "In line with its market"


@st.cache_data(ttl="10m")
def run_query(sql):
    conn = psycopg2.connect(**DB_CONFIG)
    df = pd.read_sql(sql, conn)
    conn.close()
    return df


@st.cache_resource
def load_model():
    return joblib.load("model/lmi_share_model.joblib")


def money(thousands):
    sign = "+" if thousands >= 0 else "−"
    amount = abs(thousands)
    if amount >= 1000:
        return f"{sign}${amount / 1000:.1f}M"
    return f"{sign}${amount:,.0f}K"


def show_calls(df, state):
    show = df[["county_name", "bank_name", "actual", "predicted", "gap_dollars", "call"]].copy()
    show["county_name"] = show["county_name"].str.replace(", " + state, "")
    show["actual"] = show["actual"] * 100
    show["predicted"] = show["predicted"] * 100
    show["gap_dollars"] = show["gap_dollars"].apply(money)
    show.columns = ["County", "Bank", "2024 share in LMI tracts (%)", "Expected share (%)", "LMI dollars vs. expected", "Suggested approach"]
    st.table(show.set_index("County").style.format(precision=1))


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

preds_all = run_query("""
    WITH county_lmi AS (
        SELECT county_id, COALESCE(SUM(lmi_loan_amt), 0) AS county_lmi_amt
        FROM fact_bank_county_lending_year
        GROUP BY county_id
    )
    SELECT p.fact_id, p.split, p.actual, p.predicted, p.error,
           b.bank_name, c.county_name, y.activity_year, t.tier_label, f.sb_loan_amt,
           cl.county_lmi_amt = 0 AS no_lmi_county,
           s.summary
    FROM predictions p
    JOIN fact_bank_county_lending_year f ON f.fact_id = p.fact_id
    JOIN dim_bank b ON b.bank_id = f.bank_id
    JOIN dim_county c ON c.county_id = f.county_id
    JOIN dim_year y ON y.year_id = f.year_id
    LEFT JOIN dim_exam_tier t ON t.exam_tier_id = f.exam_tier_id
    JOIN county_lmi cl ON cl.county_id = f.county_id
    LEFT JOIN ai_summaries s ON s.fact_id = p.fact_id
""")
preds_all["state"] = preds_all["county_name"].str.split(", ").str[-1]

features_2024 = run_query("""
    SELECT m.*, b.bank_name, c.county_name
    FROM ml_features_lmi_lending m
    JOIN dim_bank b ON b.bank_id = m.bank_id
    JOIN dim_county c ON c.county_id = m.county_id
    WHERE m.split = 'test'
""")

baseline_guess = preds_all.loc[preds_all["split"] == "train", "actual"].mean()
test_mae = preds_all.loc[preds_all["split"] == "test", "error"].abs().mean()
no_lmi_counties = set(history_all.loc[history_all["no_lmi_county"], "county_name"])

page = st.sidebar.radio("Page", ["1. What happened", "2. How good are the predictions", "3. What should we do"])
states = ["All states"] + sorted(history_all["state"].unique())
state = st.sidebar.selectbox("State", states, index=states.index("Montana"))
history = history_all
preds = preds_all
if state != "All states":
    history = history_all[history_all["state"] == state]
    preds = preds_all[preds_all["state"] == state]

if page == "1. What happened":
    st.title("What happened: LMI small-business lending, 2022-2024")
    st.write(f"State: **{state}** (change it in the sidebar)")
    st.markdown("**What this tool assesses:** how much of each bank's small-business lending reaches lower-income neighborhoods in each county inside its CRA assessment area (the counties where regulators examine its lending), compared with what similar banks do in similar counties, and which banks a coalition of community lenders (CDFIs) should approach, with what offer.")
    st.markdown("**LMI** (low- and moderate-income) census tracts are neighborhoods where the median family income is under 80% of the area's median. All figures are small-business loans that banks report under the Community Reinvestment Act (CRA). Only banks above a size threshold report, so the data covers mostly larger banks.")

    st.subheader("Top 10 banks by small-business lending in LMI tracts, 2022-2024")
    top = history.groupby(["bank_id", "bank_name", "cdfi_flag"])["lmi_loan_amt"].sum().sort_values(ascending=False).head(10).reset_index()
    county_counts = history.groupby("bank_id")["county_name"].nunique()
    top["counties"] = top["bank_id"].map(county_counts)
    top["label"] = top["bank_name"] + " (" + top["counties"].astype(str) + " counties)"
    top.loc[top["counties"] == 1, "label"] = top["bank_name"] + " (1 county)"
    top.loc[top["cdfi_flag"], "label"] = top["label"] + " (CDFI)"
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.barh(top["label"], top["lmi_loan_amt"] / 1000)
    ax.invert_yaxis()
    ax.set_xlabel("Small-business loan dollars in LMI tracts, 2022-2024 (millions of dollars)")
    fig.tight_layout()
    st.pyplot(fig)
    plt.close(fig)
    st.caption("Each bar adds up the bank's small-business loan dollars in LMI tracts, 2022-2024, across every county in the selected state that is inside its CRA assessment area; the number of those counties is in parentheses. (CDFI) marks a certified CDFI bank, or a bank whose parent company is certified.")

    st.subheader("Share of small-business lending that reaches LMI tracts: selected state vs. all states")
    lending_all = history_all[~history_all["no_lmi_county"]]
    trend = (lending_all.groupby("activity_year")["lmi_lending_share"].mean() * 100).to_frame("All states")
    if state != "All states":
        lending_state = history[~history["no_lmi_county"]]
        trend[state] = lending_state.groupby("activity_year")["lmi_lending_share"].mean() * 100
    fig, ax = plt.subplots(figsize=(9, 5))
    trend.plot(ax=ax, marker="o")
    ax.set_xticks(trend.index)
    ax.set_xlabel("Year")
    ax.set_ylabel("Average share in LMI tracts (%)")
    ax.legend(title="Where")
    fig.tight_layout()
    st.pyplot(fig)
    plt.close(fig)
    st.caption("Each point is the average, across every bank in every county, of the share of that bank's small-business loan dollars in the county that went to LMI tracts. Small-business lending only, not community development lending.")
    st.write(f"Not counted above: {history['no_lmi_county'].sum():,} bank-county rows in counties where no reporting bank made any LMI loan in 2022-2024. These counties likely have no LMI tracts.")

elif page == "2. How good are the predictions":
    st.title("How good are the predictions: can we trust the model, and where does it miss?")
    st.write(f"State: **{state}** (change it in the sidebar)")
    st.markdown("**Expected share:** the model's estimate of the share of a bank's small-business loan dollars that goes to LMI tracts, for banks of this size and type in counties like this one. The model learned from 2022 and is checked here on 2023 and 2024, years it never saw.")
    scored = preds[preds["split"] != "train"]

    all_test = preds_all[preds_all["split"] == "test"]
    col1, col2 = st.columns(2)
    col1.metric("Model's typical miss, 2024, all states", f"{test_mae * 100:.1f} points")
    col2.metric("Simple guess's typical miss, 2024, all states", f"{(all_test['actual'] - baseline_guess).abs().mean() * 100:.1f} points")
    st.caption(f"Typical miss is the average distance between the expected and actual share, in percentage points. The simple guess gives every bank the 2022 average share ({baseline_guess * 100:.1f}%). Lower is better.")

    st.subheader("Expected vs. actual share, 2023 and 2024")
    dot_size = 6
    dot_alpha = 0.2
    if len(scored) < 1000:
        dot_size = 20
        dot_alpha = 0.6
    fig, ax = plt.subplots(figsize=(9, 6))
    for split, label in [("validate", "2023"), ("test", "2024")]:
        part = scored[scored["split"] == split]
        ax.scatter(part["actual"] * 100, part["predicted"] * 100, s=dot_size, alpha=dot_alpha, label=label)
    ax.plot([0, 100], [0, 100], color="black", linewidth=1, label="Perfect prediction")
    ax.set_xlabel("Actual share in LMI tracts (%)")
    ax.set_ylabel("Expected share (%)")
    ax.legend()
    fig.tight_layout()
    st.pyplot(fig)
    plt.close(fig)
    st.caption("Each dot is one bank in one county in one year. Dots on the line were predicted exactly; the farther a dot sits from the line, the bigger the miss.")

    st.subheader("Model vs. simple guess, selected state")
    rows = []
    for split, label in [("validate", "2023"), ("test", "2024")]:
        part = scored[scored["split"] == split]
        rows.append([label, len(part), part["error"].abs().mean() * 100, (part["actual"] - baseline_guess).abs().mean() * 100])
    miss_table = pd.DataFrame(rows, columns=["Year", "Bank-county rows", "Model's typical miss (points)", "Simple guess's typical miss (points)"])
    st.table(miss_table.set_index("Year").style.format(precision=1))

    st.subheader("Biggest misses, 2023 and 2024")
    misses = scored.copy()
    misses["abs_error"] = misses["error"].abs()
    top_misses = misses.sort_values("abs_error", ascending=False).head(10)
    show = top_misses[["bank_name", "county_name", "activity_year", "actual", "predicted", "error"]].copy()
    show["actual"] = show["actual"] * 100
    show["predicted"] = show["predicted"] * 100
    show["error"] = show["error"] * 100
    show.columns = ["Bank", "County", "Year", "Actual share (%)", "Expected share (%)", "Actual minus expected (points)"]
    st.table(show.set_index("Bank").style.format(precision=1))
    st.caption("Why the model misses: it sees county-wide traits such as poverty and income, plus each bank's finances and its branches and deposits in the county. It can't see whether those branches and the bank's borrowers sit in or away from the county's LMI tracts.")
    all_scored = preds_all[preds_all["split"] != "train"].copy()
    all_scored["abs_error"] = all_scored["error"].abs()
    worst = all_scored.sort_values("abs_error", ascending=False).iloc[0]
    st.write(f"**Largest miss, all states:** {worst['bank_name']} put {worst['actual'] * 100:.1f}% of its {worst['activity_year']} small-business loan dollars in {worst['county_name']} into LMI tracts. The model expected {worst['predicted'] * 100:.1f}%, a miss {worst['abs_error'] / test_mae:.1f} times the typical miss.")

else:
    st.title("What should we do: which banks to approach in a county, and with what offer?")
    st.write(f"State: **{state}** (change it in the sidebar)")

    if state == "All states":
        st.info("Pick a state in the sidebar to see its county call list and the 2025 planner.")
    else:
        mt_all = history_all[history_all["state"] == "Montana"]
        mt_trend = mt_all[~mt_all["no_lmi_county"]].groupby("activity_year")["lmi_lending_share"].mean() * 100
        nat_trend = history_all[~history_all["no_lmi_county"]].groupby("activity_year")["lmi_lending_share"].mean() * 100
        glacier_total = mt_all.loc[mt_all["bank_name"] == "Glacier Bank", "lmi_loan_amt"].sum()
        mt_test = preds_all[(preds_all["state"] == "Montana") & (preds_all["split"] == "test")]
        mt_mae = mt_test["error"].abs().mean()
        opp = mt_test[(mt_test["bank_name"] == "Opportunity Bank of Montana") & (mt_test["county_name"] == "Lewis and Clark County, Montana")].iloc[0]
        glacier_lincoln = mt_test[(mt_test["bank_name"] == "Glacier Bank") & (mt_test["county_name"] == "Lincoln County, Montana")].iloc[0]
        opp_gap = abs(opp["error"] * opp["sb_loan_amt"]) / 1000
        lincoln_gap = glacier_lincoln["error"] * glacier_lincoln["sb_loan_amt"] / 1000

        st.markdown(f"""
Each bank in each county gets one of three suggested approaches. The dashboard compares the bank's actual 2024 share of small-business lending in LMI tracts with its **expected share** (Page 2), using the model's typical miss, {test_mae * 100:.1f} points, as the cutoff.

- **{MORE}:** already puts more of its small-business lending into lower-income neighborhoods than similar banks in similar counties. Approach it as a partner to put money alongside the coalition.
- **{LESS}:** lends less in lower-income neighborhoods than similar banks in similar counties, often for lack of branches or contacts there. It could buy seasoned loans the coalition has already made (loans with a record of on-time payments, so less risk for the buyer) or join new ones, which may add to its CRA lending record.
- **{IN_LINE}:** lends about as much as banks like it do in counties like this. Give it the coalition's standard pitch, not a tailored one.

**Example:** Opportunity Bank of Montana was expected to put {opp['predicted'] * 100:.1f}% of its 2024 small-business lending in Lewis and Clark County into LMI tracts and actually put {opp['actual'] * 100:.1f}%, so it falls under **{LESS}**.
""")

        st.subheader("Recommendations (Montana, the coalition footprint)")
        st.markdown(f"""
1. **Move on Montana now.** Montana's average share of bank small-business lending in LMI tracts went from {mt_trend.iloc[0]:.1f}% in 2022 to {mt_trend.iloc[-1]:.1f}% in 2024, while the national average went from {nat_trend.iloc[0]:.1f}% to {nat_trend.iloc[-1]:.1f}% (Page 1). Montana is falling further behind the nation, so an offer that helps banks add LMI lending is getting more relevant.
2. **Lead with the largest dollar gaps.** Start with Opportunity Bank of Montana in Lewis and Clark County, \\${opp_gap:.1f} million below its expected LMI lending ({LESS}). Approach Glacier Bank, Montana's largest LMI small-business lender at about \\${glacier_total / 1000:.0f} million over 2022-2024 (Page 1), which runs \\${lincoln_gap:.1f} million above expected in Lincoln County ({MORE}).
3. **Don't act on small gaps.** The model's typical miss is {test_mae * 100:.1f} points nationally and {mt_mae * 100:.1f} points in Montana's 2024 rows (Page 2). A bank within that range is in line with its market, however its raw share looks.
""")
        st.markdown("**Limit:** the model sees county-wide traits and each bank's own lending totals. It can't see where in a county a bank's branches and borrowers sit, or any community development lending or investment, and counties with no LMI lending stand in for counties with no LMI tracts. A bank's CRA rating depends on far more than one county, so confirm a bank's LMI tracts before the meeting.")

        st.subheader("County call list, 2024")
        latest = preds[preds["split"] == "test"].copy()
        skipped = latest["no_lmi_county"].sum()
        latest = latest[~latest["no_lmi_county"]]
        counties = sorted(latest["county_name"].unique())
        picked = st.multiselect("Filter by county (leave empty to show every county)", counties)
        if len(picked) > 0:
            latest = latest[latest["county_name"].isin(picked)]
        latest["gap_dollars"] = latest["error"] * latest["sb_loan_amt"]
        latest["abs_gap"] = latest["gap_dollars"].abs()
        latest["call"] = IN_LINE
        latest.loc[latest["error"] > test_mae, "call"] = MORE
        latest.loc[latest["error"] < -test_mae, "call"] = LESS
        latest = latest.sort_values("abs_gap", ascending=False)
        targeted = latest[latest["call"] != IN_LINE]
        in_line = latest[latest["call"] == IN_LINE]
        show_calls(targeted, state)
        st.caption(f"Banks whose share is more than the model's typical miss ({test_mae * 100:.1f} points) from expected, largest dollar gap first. Not shown: {skipped:,} rows in counties with no LMI lending by any reporting bank.")
        with st.expander(f"Show banks in line with their market ({len(in_line)})"):
            show_calls(in_line, state)
            st.caption("The suggested approach depends on the gap in share, not in dollars. A large lender can sit millions of dollars from its expected lending and still be in line with its market, because the same share gap covers more dollars at a bigger bank.")

        st.subheader("AI call notes")
        st.caption("Written by Claude from each bank's figures, for banks with a suggested approach. Notes cover only the coalition footprint state set in analysis_parameters (Montana).")
        noted = targeted[targeted["summary"].notna()]
        if len(noted) == 0:
            st.caption("No AI call notes for the counties shown.")
        for label in [LESS, MORE]:
            group = noted[noted["call"] == label]
            if len(group) > 0:
                st.markdown(f"**{label}**")
                for _, r in group.iterrows():
                    note = r["summary"].replace("$", "\\$")
                    st.markdown(f"- **{r['county_name'].replace(', ' + state, '')}:** {note}")

        st.subheader("Each bank across the counties shown")
        rollup = latest.groupby(["bank_name", "call"]).size().unstack(fill_value=0)
        rollup = rollup.reindex(columns=[MORE, LESS, IN_LINE], fill_value=0)
        rollup["total_gap"] = latest.groupby("bank_name")["gap_dollars"].sum()
        rollup = rollup.sort_values("total_gap")
        rollup["LMI dollars vs. expected, all counties shown"] = rollup["total_gap"].apply(money)
        rollup = rollup.drop(columns="total_gap")
        rollup = rollup.rename(columns={MORE: "Counties: lending more", LESS: "Counties: lending less", IN_LINE: "Counties: in line"})
        rollup.index.name = "Bank"
        st.table(rollup)
        st.caption("For each bank: how many counties fall under each approach, and its LMI small-business dollars above (+) or below (−) expected, added across the counties shown. Useful for a CDFI that lends across county lines.")

        st.subheader("Plan 2025: expected LMI share for a bank in a county")
        st.write("Pick a bank and a county. The saved model estimates the bank's 2025 share of small-business lending in LMI tracts.")
        model = load_model()
        options = features_2024[features_2024["county_name"].str.endswith(", " + state)]
        bank = st.selectbox("Bank", sorted(options["bank_name"].unique()))
        bank_rows = options[options["bank_name"] == bank]
        county = st.selectbox("County", sorted(bank_rows["county_name"].unique()))
        row = bank_rows[bank_rows["county_name"] == county].iloc[[0]].copy()
        branches = st.number_input("This bank's branches in the county in 2025", min_value=0, value=int(row["branches_in_county"].iloc[0]), step=1)
        row["branches_in_county"] = branches
        row["bank_age_years"] = row["bank_age_years"] + 1
        predicted_2025 = model.predict(row[model.feature_names_in_])[0]
        low = max(predicted_2025 - test_mae, 0)
        high = min(predicted_2025 + test_mae, 1)
        actual_2024 = row["lmi_lending_share"].iloc[0]
        gap = actual_2024 - predicted_2025
        planned_call = IN_LINE
        if gap > test_mae:
            planned_call = MORE
        elif gap < -test_mae:
            planned_call = LESS
        st.metric("Expected 2025 share in LMI tracts", f"{predicted_2025 * 100:.1f}%")
        st.write(f"Range: {low * 100:.1f}% to {high * 100:.1f}% (expected share plus or minus the model's typical miss of {test_mae * 100:.1f} points).")
        st.write(f"2024 actual: {actual_2024 * 100:.1f}%. If 2025 matches 2024, the suggested approach would be **{planned_call}**.")
        if county in no_lmi_counties:
            st.warning("No reporting bank made an LMI loan in this county in 2022-2024; it likely has no LMI tracts, so this estimate should not drive outreach.")
        st.caption("Every input except branches is carried forward from the bank's 2024 row (bank financials as of Dec 31, 2023; branches and deposits as of June 2024), so treat this as a planning estimate.")