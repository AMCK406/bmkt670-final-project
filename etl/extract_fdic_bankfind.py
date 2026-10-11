# --------------------------------------
# File: extract_fdic_bankfind.py
# Author: Alex McKenzie
# Purpose: Pull FDIC BankFind institution records and year-end financials (2020-2024) and save them unchanged to data/raw/
# Created: October 10, 2026
# --------------------------------------

import pandas as pd

BASE = "https://api.fdic.gov/banks/"
LIMIT = 10000
INSTITUTION_FIELDS = "CERT,FED_RSSD,NAME,BKCLASS,REGAGNT,ESTYMD,STALP,STNAME,STNUM,STCNTY,COUNTY,CITY,ACTIVE,RSSDHCR,NAMEHCR"
FINANCIAL_FIELDS = "CERT,RSSDID,REPDTE,ASSET,LNLSNET,DEP,EQ,NETINC,ROA"
REPORT_DATES = ["20201231", "20211231", "20221231", "20231231", "20241231"]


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


institutions = download("institutions", INSTITUTION_FIELDS)
institutions.to_csv("data/raw/fdic_institutions_raw.csv", index=False)
print(f"Downloaded {len(institutions)} institution rows")

financials = pd.concat([download("financials", FINANCIAL_FIELDS, f"REPDTE:{date}") for date in REPORT_DATES],
                       ignore_index=True)
financials.to_csv("data/raw/fdic_financials_raw.csv", index=False)
print(f"Downloaded {len(financials)} financial rows")
print(financials["REPDTE"].value_counts().sort_index())