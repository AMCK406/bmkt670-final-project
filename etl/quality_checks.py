# --------------------------------------
# File: quality_checks.py
# Author: Alex McKenzie
# Purpose: Run data quality checks on the loaded cra_lending tables and print PASS or FAIL with a number for each
# Created: October 25, 2026
# --------------------------------------

import os
import zipfile

import pandas as pd
import psycopg2
from dotenv import load_dotenv

load_dotenv(".env")

DB_CONFIG = {
    "host": os.getenv("PGHOST", "localhost"),
    "port": os.getenv("PGPORT", "5432"),
    "dbname": os.getenv("PGDATABASE", "cra_lending"),
    "user": os.getenv("PGUSER", "postgres"),
    "password": os.getenv("PGPASSWORD"),
}

# Each check returns one number; PASS when the number is at or below the limit
CHECKS = [
    ("Duplicate bank-county-year rows in the fact table", """
        SELECT COUNT(*) - COUNT(DISTINCT (bank_id, county_id, year_id))
        FROM fact_bank_county_lending_year;
    """, 0),
    ("Duplicate fact_ids in the ML feature table", """
        SELECT COUNT(*) - COUNT(DISTINCT fact_id)
        FROM ml_features_lmi_lending;
    """, 0),
    ("Rows with an impossible target (share outside 0 to 1, or LMI dollars above total dollars)", """
        SELECT COUNT(*)
        FROM fact_bank_county_lending_year
        WHERE lmi_lending_share < 0 OR lmi_lending_share > 1 OR lmi_loan_amt > sb_loan_amt OR sb_loan_amt < 0;
    """, 0),
    ("Rows whose financials are not as of Dec 31 of the prior year", """
        SELECT COUNT(*)
        FROM fact_bank_county_lending_year f
        JOIN dim_year y ON f.year_id = y.year_id
        WHERE f.financials_as_of IS NULL OR f.financials_as_of <> MAKE_DATE(y.activity_year - 1, 12, 31);
    """, 0),
    ("ML rows with the wrong split label for their year", """
        SELECT COUNT(*)
        FROM ml_features_lmi_lending
        WHERE (activity_year = 2022 AND split <> 'train')
           OR (activity_year = 2023 AND split <> 'validate')
           OR (activity_year = 2024 AND split <> 'test');
    """, 0),
    ("ML rows that fail the inclusion rule", """
        SELECT COUNT(*)
        FROM ml_features_lmi_lending m
        JOIN fact_bank_county_lending_year f ON m.fact_id = f.fact_id
        WHERE NOT f.meets_inclusion;
    """, 0),
    ("Orphaned fact rows (bank, county or year missing from its dimension)", """
        SELECT COUNT(*)
        FROM fact_bank_county_lending_year f
        LEFT JOIN dim_bank b ON f.bank_id = b.bank_id
        LEFT JOIN dim_county c ON f.county_id = c.county_id
        LEFT JOIN dim_year y ON f.year_id = y.year_id
        WHERE b.bank_id IS NULL OR c.county_id IS NULL OR y.year_id IS NULL;
    """, 0),
    ("% missing, target (lmi_lending_share), limit 5%", """
        SELECT ROUND(100.0 * (COUNT(*) - COUNT(lmi_lending_share)) / COUNT(*), 2)
        FROM fact_bank_county_lending_year;
    """, 5),
    ("% missing, prior-year total assets, limit 5%", """
        SELECT ROUND(100.0 * (COUNT(*) - COUNT(total_assets)) / COUNT(*), 2)
        FROM fact_bank_county_lending_year;
    """, 5),
    ("% missing, county deposit share, limit 5%", """
        SELECT ROUND(100.0 * (COUNT(*) - COUNT(county_deposit_share)) / COUNT(*), 2)
        FROM fact_bank_county_lending_year;
    """, 5),
]

conn = psycopg2.connect(**DB_CONFIG)
cur = conn.cursor()

for label, query, limit in CHECKS:
    cur.execute(query)
    number = cur.fetchone()[0]

    if number <= limit:
        status = "PASS"
    else:
        status = "FAIL"

    print(f"[{status}] {label}: {number}")

# Row counts reconcile: bank-county-years in the raw D1-1 files vs rows loaded into the fact table
FFIEC = "data/manual/ffiec/"
FILES = {"2022": "cra2022_Discl_D22.zip", "2023": "cra2023_Discl_D22.zip", "2024": "24exp_discl.zip"}
D11_SPECS = [(5, 15), (15, 16), (22, 24), (24, 27), (32, 36), (39, 42)]
D11_NAMES = ["respondent_id", "agency_code", "state", "county", "aa_number", "income_group"]

raw_keys = 0
for year, discl_zip in FILES.items():
    with zipfile.ZipFile(FFIEC + discl_zip) as z:
        d11 = pd.read_fwf(z.open(f"cra{year}_Discl_D11.dat"), colspecs=D11_SPECS, names=D11_NAMES, dtype=str,
                          keep_default_na=False, encoding="latin-1")
    income = d11[(d11["income_group"] != "") & (~d11["aa_number"].isin(["NA", ""]))]
    raw_keys += len(income[["respondent_id", "agency_code", "state", "county"]].drop_duplicates())

cur.execute("SELECT COUNT(*) FROM fact_bank_county_lending_year;")
loaded = cur.fetchone()[0]

if raw_keys == loaded:
    status = "PASS"
else:
    status = "FAIL"

print(f"[{status}] Bank-county-years raw vs loaded: {raw_keys} vs {loaded}")

conn.close()