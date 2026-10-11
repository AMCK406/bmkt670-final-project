# --------------------------------------
# File: check_ffiec_files.py
# Author: Alex McKenzie
# Purpose: Check the hand-downloaded FFIEC CRA transmittal and disclosure Table D1-1 files for 2022-2024
# Created: October 10, 2026
# --------------------------------------

import zipfile

import pandas as pd

FOLDER = "data/manual/ffiec/"
FILES = {
    "2022": ("CRA2022_Transmittal.zip", "cra2022_Discl_D22.zip"),
    "2023": ("CRA2023_Transmittal.zip", "cra2023_Discl_D22.zip"),
    "2024": ("24exp_trans.zip", "24exp_discl.zip"),
}

TRANS_SPECS = [(0, 10), (10, 11), (11, 15), (15, 45), (132, 142), (142, 152)]
TRANS_NAMES = ["respondent_id", "agency_code", "activity_year", "respondent_name", "id_rssd", "assets"]

D11_SPECS = [(0, 5), (5, 15), (15, 16), (16, 20), (22, 24), (24, 27), (27, 32), (32, 36), (36, 37), (37, 38),
             (38, 39), (39, 42), (42, 45), (45, 55), (55, 65), (65, 75), (75, 85), (85, 95), (95, 105),
             (105, 115), (115, 125), (125, 135), (135, 145)]
D11_NAMES = ["table_id", "respondent_id", "agency_code", "activity_year", "state", "county", "msa_md",
             "aa_number", "partial_county", "split_county", "pop_class", "income_group", "report_level",
             "n_lt_100k", "amt_lt_100k", "n_100k_250k", "amt_100k_250k", "n_250k_1m", "amt_250k_1m",
             "n_rev_lt_1m", "amt_rev_lt_1m", "n_affiliate", "amt_affiliate"]

for year, (trans_zip, discl_zip) in FILES.items():
    with zipfile.ZipFile(FOLDER + trans_zip) as z:
        trans = pd.read_fwf(z.open(f"CRA{year}_Transmittal.dat"), colspecs=TRANS_SPECS, names=TRANS_NAMES,
                            dtype=str, keep_default_na=False, encoding="latin-1")
    print(f"{year} transmittal: loaded {len(trans)} rows")
    print("Columns:", list(trans.columns))

    expected = {"respondent_id", "agency_code", "activity_year", "id_rssd"}
    blank = {col for col in expected if (trans[col] == "").any()}
    if blank:
        raise ValueError(f"{year} transmittal has blank values in: {blank}")
    if set(trans["activity_year"]) != {year}:
        raise ValueError(f"{year} transmittal has records from other years")

    with zipfile.ZipFile(FOLDER + discl_zip) as z:
        d11 = pd.read_fwf(z.open(f"cra{year}_Discl_D11.dat"), colspecs=D11_SPECS, names=D11_NAMES,
                          dtype=str, keep_default_na=False, encoding="latin-1")
    print(f"{year} D1-1: loaded {len(d11)} rows")
    print("Columns:", list(d11.columns))

    expected = {"respondent_id", "agency_code", "state", "county", "aa_number", "income_group",
                "report_level", "amt_lt_100k", "amt_100k_250k", "amt_250k_1m"}
    empty = {col for col in expected if (d11[col] == "").all()}
    if empty:
        raise ValueError(f"{year} D1-1 columns are entirely blank: {empty}")
    if set(d11["table_id"]) != {"D1-1"} or set(d11["activity_year"]) != {year}:
        raise ValueError(f"{year} D1-1 has unexpected table IDs or years")