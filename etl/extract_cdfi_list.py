# --------------------------------------
# File: extract_cdfi_list.py
# Author: Alex McKenzie
# Purpose: Download the CDFI Fund certified CDFI list (as of September 17, 2026) and save it unchanged to data/raw/
# Created: October 11, 2026
# --------------------------------------

import pandas as pd
import requests

URL = "https://www.cdfifund.gov/media/8018746/download?inline"
RAW_FILE = "data/raw/cdfi_certified_list_raw.xlsx"

r = requests.get(URL, timeout=120)
r.raise_for_status()
with open(RAW_FILE, "wb") as f:
    f.write(r.content)

cdfi = pd.read_excel(RAW_FILE, sheet_name="List of Certified CDFIs", header=8, dtype=str)
print(f"Downloaded {len(cdfi)} rows")
print("Columns:", list(cdfi.columns))

expected = {"Organization Name", "Financial Institution Type", "RSSD ID", "City", "State", "Zipcode"}
missing = expected - set(cdfi.columns)
if missing:
    raise ValueError(f"Missing columns: {missing}")