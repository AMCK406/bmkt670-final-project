# --------------------------------------
# File: extract_fdic_sod.py
# Author: Alex McKenzie
# Purpose: Pull FDIC Summary of Deposits branch records (2022-2024) and save them unchanged to data/raw/
# Created: October 10, 2026
# --------------------------------------

import pandas as pd

BASE = "https://api.fdic.gov/banks/"
LIMIT = 10000
SOD_FIELDS = "CERT,RSSDID,YEAR,BRNUM,UNINUMBR,STALPBR,STNUMBR,CNTYNUMB,STCNTYBR,CNTYNAMB,DEPSUMBR,DEPSUM"
YEARS = ["2022", "2023", "2024"]


def download(endpoint, fields, filters=""):
    pages = []
    offset = 0
    while True:
        url = f"{BASE}{endpoint}?filters={filters}&fields={fields}&limit={LIMIT}&offset={offset}&format=csv"
        page = pd.read_csv(url, dtype=str)
        pages.append(page)
        if len(page) < LIMIT:
            break
        offset += LIMIT
    return pd.concat(pages, ignore_index=True)


sod = pd.concat([download("sod", SOD_FIELDS, f"YEAR:{year}") for year in YEARS], ignore_index=True)
sod.to_csv("data/raw/fdic_sod_raw.csv", index=False)
print(f"Downloaded {len(sod)} branch rows")
print(sod["YEAR"].value_counts().sort_index())