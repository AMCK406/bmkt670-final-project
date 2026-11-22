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


@st.cache_data(ttl="10m")
def run_query(sql):
    conn = psycopg2.connect(**DB_CONFIG)
    df = pd.read_sql(sql, conn)
    conn.close()
    return df


@st.cache_resource
def load_model():
    return joblib.load("model/lmi_share_model.joblib")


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
state = st.sidebar.selectbox("State", states)
history = history_all
preds = preds_all
if state != "All states":
    history = history_all[history_all["state"] == state]
    preds = preds_all[preds_all["state"] == state]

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
    st.caption("Each bar is one bank's small-business loan dollars in low- and moderate-income (LMI) census tracts across its assessment-area counties in the selected state, 2022-2024 combined, with (CDFI) marking a certified CDFI bank or a bank whose holding company is certified.")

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
    st.caption("Each point is the average, across bank-county rows, of a bank's LMI-tract share of its small-business lending dollars in a county (small-business lending only, part of the CRA lending test, not community development lending).")
    st.write(f"Left out of this chart: {history['no_lmi_county'].sum():,} bank-county rows in the selected state, in counties where no reporting bank made any LMI loan in 2022-2024 (likely no LMI tracts).")

elif page == "2. How good are the predictions":
    st.title("How good are the predictions: can we trust the model, and where does it miss?")
    st.write(f"State: **{state}**")
    scored = preds[preds["split"] != "train"]

    st.subheader("Predicted vs. actual LMI lending share, 2023 and 2024")
    fig, ax = plt.subplots(figsize=(9, 6))
    for split, label in [("validate", "2023 (validate)"), ("test", "2024 (test)")]:
        part = scored[scored["split"] == split]
        ax.scatter(part["actual"], part["predicted"], s=6, alpha=0.2, label=label)
    ax.plot([0, 1], [0, 1], color="black", linewidth=1, label="Perfect prediction")
    ax.set_xlabel("Actual LMI lending share (0 to 1)")
    ax.set_ylabel("Predicted LMI lending share (0 to 1)")
    ax.legend()
    fig.tight_layout()
    st.pyplot(fig)
    plt.close(fig)
    st.caption("Each dot is one bank-county-year the model did not learn from, and the farther a dot sits from the diagonal line, the bigger the model's miss.")

    st.subheader("Model vs. baseline: average miss (MAE)")
    rows = []
    for split, label in [("validate", "2023 (validate)"), ("test", "2024 (test)")]:
        part = scored[scored["split"] == split]
        rows.append([label, len(part), part["error"].abs().mean(), (part["actual"] - baseline_guess).abs().mean()])
    mae_table = pd.DataFrame(rows, columns=["Year", "Bank-county rows", "Model MAE", "Baseline MAE"])
    st.table(mae_table.set_index("Year").style.format(precision=3))
    st.caption(f"MAE is the average gap between predicted and actual LMI share, ignoring direction; the baseline guesses the 2022 average share ({baseline_guess:.3f}) for every row, and lower is better.")

    st.subheader("Biggest misses, 2023 and 2024")
    misses = scored.copy()
    misses["abs_error"] = misses["error"].abs()
    misses["times_mae"] = misses["abs_error"] / test_mae
    misses["unusual"] = misses["times_mae"] > 2
    top_misses = misses.sort_values("abs_error", ascending=False).head(15)
    show = top_misses[["bank_name", "county_name", "activity_year", "actual", "predicted", "error", "times_mae", "unusual", "no_lmi_county"]]
    show.columns = ["Bank", "County", "Year", "Actual share", "Predicted share", "Actual minus predicted", "Times the model's MAE", "Unusual (over 2x MAE)", "No LMI lending in county"]
    st.table(show.set_index("Bank").style.format(precision=3))
    st.caption(f"Times the model's MAE divides each miss by the model's 2024 test MAE for all states ({test_mae:.3f}); {misses['unusual'].sum():,} of {len(misses):,} rows shown on this page are unusual misses.")
    all_scored = preds_all[preds_all["split"] != "train"].copy()
    all_scored["abs_error"] = all_scored["error"].abs()
    worst = all_scored.sort_values("abs_error", ascending=False).iloc[0]
    st.write(f"**Most unusual miss (all states):** {worst['bank_name']} sent {worst['actual']:.2f} of its {worst['activity_year']} small-business loan dollars in {worst['county_name']} to LMI tracts against a predicted {worst['predicted']:.3f}, a miss {worst['abs_error'] / test_mae:.1f} times the model's MAE. The model sees only county-wide traits such as poverty and income, so it cannot know whether a bank's branches and borrowers cluster in or away from a county's LMI tracts, which can push a bank's share far from what the county average suggests.")

else:
    st.title("What should we do: which banks to approach in a county, and as an ally or a prospect?")
    st.write(f"State: **{state}**")

    if state == "All states":
        st.info("Pick a state in the sidebar to see its county call list and the 2025 planner.")
    else:
        st.subheader("County call list, 2024")
        latest = preds[preds["split"] == "test"].copy()
        skipped = latest["no_lmi_county"].sum()
        latest = latest[~latest["no_lmi_county"]]
        counties = sorted(latest["county_name"].unique())
        picked = st.multiselect("Counties (a bank shows up if it lends in any county you pick)", counties, default=counties)
        latest = latest[latest["county_name"].isin(picked)]
        latest["gap_dollars"] = latest["error"] * latest["sb_loan_amt"]
        latest["call"] = "Low priority"
        latest.loc[latest["error"] > test_mae, "call"] = "Ally"
        latest.loc[latest["error"] < -test_mae, "call"] = "Prospect"
        latest["call_rank"] = (latest["call"] == "Low priority").astype(int)
        latest["abs_gap"] = latest["gap_dollars"].abs()
        calls = latest.sort_values(["call_rank", "abs_gap"], ascending=[True, False])
        show = calls[["county_name", "bank_name", "tier_label", "actual", "predicted", "gap_dollars", "call"]].copy()
        show["actual"] = (show["actual"] * 100).round(1)
        show["predicted"] = (show["predicted"] * 100).round(1)
        show["gap_dollars"] = show["gap_dollars"].round(0).astype(int)
        show.columns = ["County", "Bank", "Exam tier", "2024 LMI share (%)", "Predicted share (%)", "LMI dollars vs. prediction ($ thousands)", "Call"]
        st.table(show.set_index("County").style.format(precision=1))
        st.caption(f"Ally: actual LMI share more than the model's typical miss ({test_mae * 100:.1f} points) above prediction; Prospect: more than that below; Low priority: within it. AI call notes for allies and prospects appear in full below. Left out: {skipped:,} rows in counties with no LMI lending by any reporting bank.")

        st.markdown("**AI call notes for allies and prospects:**")
        noted = calls[(calls["call"] != "Low priority") & calls["summary"].notna()]
        if len(noted) == 0:
            st.caption("No AI call notes for the counties picked; notes cover only the coalition footprint state set in analysis_parameters.")
        for _, r in noted.iterrows():
            note = r["summary"].replace("$", "\\$")
            st.markdown(f"- **{r['call']}, {r['county_name']}:** {note}")

        st.subheader("Across the counties you picked")
        rollup = calls.groupby(["bank_name", "call"]).size().unstack(fill_value=0)
        rollup["LMI dollars vs. prediction ($ thousands)"] = calls.groupby("bank_name")["gap_dollars"].sum().round(0).astype(int)
        rollup = rollup.sort_values("LMI dollars vs. prediction ($ thousands)")
        rollup.index.name = "Bank"
        st.table(rollup)
        st.caption("Each bank's count of counties under each call, and its LMI small-business dollars above (positive) or below (negative) prediction summed across the counties you picked, so a CDFI lending across county lines sees each bank's whole footprint.")

        mt_all = history_all[history_all["state"] == "Montana"]
        mt_trend = mt_all[~mt_all["no_lmi_county"]].groupby("activity_year")["lmi_lending_share"].mean()
        nat_trend = history_all[~history_all["no_lmi_county"]].groupby("activity_year")["lmi_lending_share"].mean()
        glacier_total = mt_all.loc[mt_all["bank_name"] == "Glacier Bank", "lmi_loan_amt"].sum()
        mt_test = preds_all[(preds_all["state"] == "Montana") & (preds_all["split"] == "test")]
        mt_mae = mt_test["error"].abs().mean()
        opp = mt_test[(mt_test["bank_name"] == "Opportunity Bank of Montana") & (mt_test["county_name"] == "Lewis and Clark County, Montana")].iloc[0]
        glacier_lincoln = mt_test[(mt_test["bank_name"] == "Glacier Bank") & (mt_test["county_name"] == "Lincoln County, Montana")].iloc[0]
        opp_gap = abs(opp["error"] * opp["sb_loan_amt"]) / 1000
        lincoln_gap = glacier_lincoln["error"] * glacier_lincoln["sb_loan_amt"] / 1000

        st.subheader("Recommendations (Montana, the coalition footprint)")
        st.markdown(f"""
1. **Move on Montana now.** The average bank-county LMI lending share in Montana went from {mt_trend.iloc[0]:.3f} in 2022 to {mt_trend.iloc[-1]:.3f} in 2024, while the national average went from {nat_trend.iloc[0]:.3f} to {nat_trend.iloc[-1]:.3f} (Page 1). The gap with the nation is widening, so the lending-test pressure behind a loan purchase or participation pitch is growing.
2. **Lead with the largest dollar gaps.** Start with prospects such as Opportunity Bank of Montana in Lewis and Clark County, \\${opp_gap:.1f} million below its predicted LMI lending (call list), and approach allies such as Glacier Bank, Montana's largest LMI small-business lender at about \\${glacier_total / 1000:.0f} million over 2022-2024 (Page 1), which runs \\${lincoln_gap:.1f} million above prediction in Lincoln County (call list).
3. **Don't act on gaps inside the model's typical miss.** The model's average miss is {test_mae * 100:.1f} percentage points nationally and {mt_mae * 100:.1f} in Montana's 2024 rows (Page 2); a bank within that band is low priority, however its raw share looks.
""")
        st.markdown("**Limit:** the model sees only county-wide traits and each bank's own lending totals. It cannot see where in a county a bank's branches and borrowers sit, or any community development lending or investment, and counties with no LMI lending stand in for counties with no LMI tracts. Confirm a bank's actual LMI tracts before the meeting.")

        st.subheader("Plan 2025: predicted LMI share for a bank in a county")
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
        planned_call = "Low priority"
        if gap > test_mae:
            planned_call = "Ally"
        elif gap < -test_mae:
            planned_call = "Prospect"
        st.metric("Predicted 2025 LMI share", f"{predicted_2025 * 100:.1f}%")
        st.write(f"Range: {low * 100:.1f}% to {high * 100:.1f}% (prediction plus or minus the model's typical miss of {test_mae * 100:.1f} points).")
        st.write(f"2024 actual: {actual_2024 * 100:.1f}%. If 2025 matches 2024, the call would be **{planned_call}**.")
        if county in no_lmi_counties:
            st.warning("No reporting bank made an LMI loan in this county in 2022-2024; it likely has no LMI tracts, so this prediction should not drive outreach.")
        st.caption("Every input except branches is carried forward from the bank's 2024 row (bank financials as of Dec 31, 2023; branches and deposits as of June 2024), so treat this as a planning estimate.")