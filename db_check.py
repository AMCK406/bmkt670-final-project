# --------------------------------------
# File: db_check.py
# Author: Alex McKenzie
# Purpose: Connect to the cra_lending PostgreSQL database and print its tables to confirm Python can reach Postgres
# Created: October 11, 2026
# --------------------------------------

import os
import warnings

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

QUERY = """
    SELECT table_name
    FROM information_schema.tables
    WHERE table_schema = 'public'
    ORDER BY table_name;
"""

warnings.filterwarnings("ignore", message="pandas only supports SQLAlchemy")

conn = psycopg2.connect(**DB_CONFIG)
tables = pd.read_sql(QUERY, conn)
conn.close()

print(f"Connected to {DB_CONFIG['dbname']}: {len(tables)} tables")
print(tables.to_string(index=False))