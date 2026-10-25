# --------------------------------------
# File: load.py
# Author: Alex McKenzie
# Purpose: Rebuild the cra_lending tables from sql/schema.sql and load each CSV in data/clean/ into the table with the same name
# Created: October 25, 2026
# --------------------------------------

import os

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

CLEAN = "data/clean/"

# Dimensions first, then the fact table, then the ML feature table
TABLES = [
    "dim_bank",
    "dim_county",
    "dim_year",
    "dim_exam_tier",
    "analysis_parameters",
    "fact_bank_county_lending_year",
    "ml_features_lmi_lending",
]

conn = psycopg2.connect(**DB_CONFIG)
cur = conn.cursor()

with open("sql/schema.sql") as f:
    cur.execute(f.read())
print("Dropped and recreated all tables from sql/schema.sql")

for table in TABLES:
    with open(CLEAN + table + ".csv") as f:
        columns = f.readline().strip()
        f.seek(0)
        cur.copy_expert(f"COPY {table} ({columns}) FROM STDIN WITH CSV HEADER", f)
    print(f"Loaded {table} ({cur.rowcount})")

conn.commit()
conn.close()
