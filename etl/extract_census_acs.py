# --------------------------------------
# File: extract_census_acs.py
# Author: Alex McKenzie
# Purpose: Pull county-level ACS 2016-2020 5-year estimates and the 2020 ZCTA-to-county relationship file from the Census Bureau and save them unchanged to data/raw/
# Created: October 10, 2026
# --------------------------------------

import os

import pandas as pd
import requests
from dotenv import load_dotenv

load_dotenv(".env")

URL = "https://api.census.gov/data/2020/acs/acs5"
VARIABLES = "NAME,B19013_001E,B17001_001E,B17001_002E,B01003_001E,B25001_001E"
ZCTA_URL = "https://www2.census.gov/geo/docs/maps-data/data/rel2020/zcta520/tab20_zcta520_county20_natl.txt"

params = {"get": VARIABLES, "for": "county:*", "key": os.getenv("CENSUS_API_KEY")}
r = requests.get(URL, params=params, timeout=120)
r.raise_for_status()
rows = r.json()

acs = pd.DataFrame(rows[1:], columns=rows[0])
acs.to_csv("data/raw/census_acs_2016_2020_raw.csv", index=False)
print(f"Downloaded {len(acs)} county rows")
print("Columns:", list(acs.columns))

zcta = pd.read_csv(ZCTA_URL, sep="|", dtype=str, encoding="utf-8-sig")
zcta.to_csv("data/raw/census_zcta_county_2020_raw.csv", index=False)
print(f"Downloaded {len(zcta)} ZCTA-county rows")
print("Columns:", list(zcta.columns))