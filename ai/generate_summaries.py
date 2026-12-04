# --------------------------------------
# File: generate_summaries.py
# Author: Alex McKenzie
# Purpose: Write a plain-language call note for each 2024 test prediction in the state set in analysis_parameters, using the Claude API, and save the notes to the ai_summaries table
# Created: November 21, 2026
# --------------------------------------

import os
import warnings
from datetime import datetime

import anthropic
import pandas as pd
import psycopg2
from dotenv import load_dotenv

warnings.filterwarnings("ignore", message="pandas only supports SQLAlchemy")

load_dotenv(".env")

DB_CONFIG = {
    "host": os.getenv("PGHOST", "localhost"),
    "port": os.getenv("PGPORT", "5432"),
    "dbname": os.getenv("PGDATABASE", "cra_lending"),
    "user": os.getenv("PGUSER", "postgres"),
    "password": os.getenv("PGPASSWORD"),
}

MODEL = "claude-haiku-5-5"

PROMPT = """You are writing a call note for a business-development officer at a coalition of community development financial institutions (CDFIs) who is deciding which banks to approach in a county and what to offer them. Write under 50 words. Start with the bank name, then copy the recommendation's label exactly as written (the words before the first period). Then give the dollar figure that supports it, comparing dollars with dollars and shares with shares. Then state the county poverty rate and this bank's branch count in the county as context, not as causes. For a low-priority row, one sentence is enough. Use only the facts below, copy numbers exactly, and do no math. Do not add information, praise, or the words significant, notably, potentially, or only.

Bank: {bank}, {tier} exam tier. County: {county}. Year: 2024. This bank's small-business lending in this county: {sb_amt} total, {lmi_amt} in low- and moderate-income (LMI) census tracts, an LMI share of {actual}. Predicted LMI share for a bank like this in a county like this: {predicted}, which is {predicted_amt} of LMI lending. Gap: {gap_dollars} {above_or_below} the prediction, {times} times the model's typical miss. County poverty rate: {poverty}. This bank's branches in the county: {branches}. Recommendation: {call}."""


def dollars(thousands):
    if thousands >= 1000:
        return f"${thousands / 1000:.1f} million"
    if thousands < 0.5:
        return "$0"
    return f"${thousands:,.0f} thousand"


conn = psycopg2.connect(**DB_CONFIG)
params = pd.read_sql("SELECT parameter_name, value FROM analysis_parameters", conn)
state_fips = f"{int(params.loc[params['parameter_name'] == 'ai_summary_state_fips', 'value'].iloc[0]):02d}"
test_mae = pd.read_sql("SELECT AVG(ABS(error)) AS mae FROM predictions WHERE split = 'test'", conn)["mae"].iloc[0]
rows = pd.read_sql("""
    WITH county_lmi AS (
        SELECT county_id, COALESCE(SUM(lmi_loan_amt), 0) AS county_lmi_amt
        FROM fact_bank_county_lending_year
        GROUP BY county_id
    )
    SELECT p.fact_id, p.actual, p.predicted, p.error,
           b.bank_name, c.county_name, c.poverty_rate, t.tier_label,
           f.sb_loan_amt, f.lmi_loan_amt, f.branches_in_county,
           cl.county_lmi_amt = 0 AS no_lmi_county
    FROM predictions p
    JOIN fact_bank_county_lending_year f ON f.fact_id = p.fact_id
    JOIN dim_bank b ON b.bank_id = f.bank_id
    JOIN dim_county c ON c.county_id = f.county_id
    LEFT JOIN dim_exam_tier t ON t.exam_tier_id = f.exam_tier_id
    JOIN county_lmi cl ON cl.county_id = f.county_id
    WHERE p.split = 'test' AND c.county_fips LIKE %s
    ORDER BY p.fact_id
""", conn, params=[state_fips + "%"])
conn.close()

print(f"2024 test rows in state {state_fips}: {len(rows)}")
before = len(rows)
rows = rows[~rows["no_lmi_county"]]
print(f"Kept {len(rows)}, skipped {before - len(rows)} in counties with no LMI lending by any reporting bank")
print(f"Typical miss (2024 test MAE, all states): {test_mae:.3f}")

client = anthropic.Anthropic()
results = []
input_tokens = 0
output_tokens = 0
for _, row in rows.iterrows():
    if row["error"] > test_mae:
        call = "Already lending more: co-invest. The bank already puts more of its small-business lending into lower-income neighborhoods than predicted; approach it as a partner to put money alongside the coalition"
    elif row["error"] < -test_mae:
        call = "Lending less: offer loans to buy. The bank lends less in lower-income neighborhoods than predicted; offer it seasoned loans the coalition has already made, or a share of new ones"
    else:
        call = "In line with its market: the gap is within the model's typical miss, so give it the standard pitch, not a tailored one"
    prompt = PROMPT.format(
        bank=row["bank_name"],
        tier=row["tier_label"],
        county=row["county_name"],
        sb_amt=dollars(row["sb_loan_amt"]),
        lmi_amt=dollars(row["lmi_loan_amt"]),
        actual=f"{row['actual'] * 100:.1f}%",
        predicted=f"{row['predicted'] * 100:.1f}%",
        predicted_amt=dollars(row["predicted"] * row["sb_loan_amt"]),
        gap_dollars=dollars(abs(row["error"]) * row["sb_loan_amt"]),
        above_or_below="above" if row["error"] > 0 else "below",
        times=f"{abs(row['error']) / test_mae:.1f}",
        poverty=f"{row['poverty_rate'] * 100:.1f}%",
        branches=int(row["branches_in_county"]),
        call=call,
    )
    response = client.messages.create(
        model=MODEL,
        max_tokens=300,
        thinking={"type": "disabled"},
        messages=[{"role": "user", "content": prompt}],
    )
    summary = " ".join(block.text for block in response.content if block.type == "text").strip()
    input_tokens += response.usage.input_tokens
    output_tokens += response.usage.output_tokens
    results.append((int(row["fact_id"]), summary, datetime.now()))
    print(f"\n[{row['fact_id']}] {row['bank_name']}, {row['county_name']}: {summary}")

conn = psycopg2.connect(**DB_CONFIG)
cur = conn.cursor()
cur.execute("TRUNCATE ai_summaries")
cur.executemany("INSERT INTO ai_summaries (fact_id, summary, created_at) VALUES (%s, %s, %s)", results)
conn.commit()
conn.close()
print(f"\nSaved {len(results)} summaries to the ai_summaries table")
print(f"Tokens used: {input_tokens:,} input, {output_tokens:,} output")