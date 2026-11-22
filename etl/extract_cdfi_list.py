# --------------------------------------
# File: extract_cdfi_list.py
# Author: Alex McKenzie
# Purpose: Check the hand-saved CDFI Fund certified CDFI list (as of September 17, 2026) in data/manual/cdfi/; the download link used before now returns 404, so the snapshot is committed like the FFIEC files
# Created: October 11, 2026
# --------------------------------------

import pandas as pd

MANUAL_FILE = "data/manual/cdfi/cdfi_certified_list.xlsx"

cdfi = pd.read_excel(MANUAL_FILE, sheet_name="List of Certified CDFIs", header=8, dtype=str)
print(f"Loaded {len(cdfi)} rows from {MANUAL_FILE}")
print("Columns:", list(cdfi.columns))

expected = {"Organization Name", "Financial Institution Type", "RSSD ID", "City", "State", "Zipcode"}
missing = expected - set(cdfi.columns)
if missing:
    raise ValueError(f"Missing columns: {missing}")