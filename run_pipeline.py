# --------------------------------------
# File: run_pipeline.py
# Author: Alex McKenzie
# Purpose: Rebuild the cra_lending database from scratch: extract, transform, load, run the data quality checks, train the model and save its predictions, then write the AI summaries
# Created: October 25, 2026
# --------------------------------------

import subprocess
import sys

# Scripts to run, in order
steps = [
    "etl/check_ffiec_files.py",      # extract: check the hand-downloaded FFIEC files
    "etl/extract_fdic_bankfind.py",  # extract: FDIC institutions and financials
    "etl/extract_fdic_sod.py",       # extract: FDIC Summary of Deposits
    "etl/extract_census_acs.py",     # extract: Census ACS and ZCTA-to-county file
    "etl/extract_cdfi_list.py",      # extract: CDFI Fund certified list
    "etl/transform.py",              # clean, match keys, reshape, build features
    "etl/load.py",                   # rebuild tables, then load into Postgres
    "etl/quality_checks.py",         # print PASS/FAIL for each check
    "model/train_model.py",          # baseline, model comparison, test score, predictions table
    "ai/generate_summaries.py",      # AI call notes for the 2024 test rows in the state set in analysis_parameters
]

for step in steps:
    print(f"\n=== Running {step} ===")
    result = subprocess.run([sys.executable, step], check=False)

    if result.returncode != 0:
        print(f"\nStopped: {step} failed. Fix it and run again.")
        sys.exit(1)

print("\nPipeline finished.")