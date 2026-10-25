# --------------------------------------
# File: transform.py
# Author: Alex McKenzie
# Purpose: Clean the raw FFIEC, FDIC, Census and CDFI files, align them on common keys, build features, and save one CSV per table to data/clean/
# Created: October 25, 2026
# --------------------------------------

import os
import zipfile

import pandas as pd

FFIEC = "data/manual/ffiec/"
RAW = "data/raw/"
CLEAN = "data/clean/"

FILES = {
    "2022": ("CRA2022_Transmittal.zip", "cra2022_Discl_D22.zip"),
    "2023": ("CRA2023_Transmittal.zip", "cra2023_Discl_D22.zip"),
    "2024": ("24exp_trans.zip", "24exp_discl.zip"),
}

TRANS_SPECS = [(0, 10), (10, 11), (11, 15), (132, 142)]
TRANS_NAMES = ["respondent_id", "agency_code", "activity_year", "id_rssd"]

D11_SPECS = [(0, 5), (5, 15), (15, 16), (16, 20), (22, 24), (24, 27), (27, 32), (32, 36), (36, 37), (37, 38),
             (38, 39), (39, 42), (42, 45), (45, 55), (55, 65), (65, 75), (75, 85), (85, 95), (95, 105),
             (105, 115), (115, 125), (125, 135), (135, 145)]
D11_NAMES = ["table_id", "respondent_id", "agency_code", "activity_year", "state", "county", "msa_md",
             "aa_number", "partial_county", "split_county", "pop_class", "income_group", "report_level",
             "n_lt_100k", "amt_lt_100k", "n_100k_250k", "amt_100k_250k", "n_250k_1m", "amt_250k_1m",
             "n_rev_lt_1m", "amt_rev_lt_1m", "n_affiliate", "amt_affiliate"]

COUNT_COLS = ["n_lt_100k", "n_100k_250k", "n_250k_1m"]
AMOUNT_COLS = ["amt_lt_100k", "amt_100k_250k", "amt_250k_1m"]
LMI_CODES = ["101", "102", "001", "002", "003", "004", "005", "006", "007", "008"]
BANK_COUNTY_YEAR = ["activity_year", "respondent_id", "agency_code", "state", "county"]

SPLITS = {2022: "train", 2023: "validate", 2024: "test"}

DIM_YEAR = pd.DataFrame({
    "year_id": [1, 2, 3],
    "activity_year": [2022, 2023, 2024],
    "large_bank_threshold": [1384000, 1503000, 1564000],
    "intermediate_threshold": [346000, 376000, 391000],
    "tract_income_acs_vintage": ["2016-2020", "2016-2020", "2016-2020"],
})

DIM_EXAM_TIER = pd.DataFrame({
    "exam_tier_id": [1, 2, 3],
    "tier_label": ["small", "intermediate small", "large"],
    "performance_tests": ["lending", "lending, community development", "lending, investment, service"],
    "framework_version": ["1995 CRA regulation, as amended"] * 3,
})

os.makedirs(CLEAN, exist_ok=True)

# Read the FFIEC transmittal and D1-1 files for each year
trans_list = []
d11_list = []
for year, (trans_zip, discl_zip) in FILES.items():
    with zipfile.ZipFile(FFIEC + trans_zip) as z:
        trans_list.append(pd.read_fwf(z.open(f"CRA{year}_Transmittal.dat"), colspecs=TRANS_SPECS,
                                      names=TRANS_NAMES, dtype=str, keep_default_na=False, encoding="latin-1"))
    with zipfile.ZipFile(FFIEC + discl_zip) as z:
        d11_list.append(pd.read_fwf(z.open(f"cra{year}_Discl_D11.dat"), colspecs=D11_SPECS, names=D11_NAMES,
                                    dtype=str, keep_default_na=False, encoding="latin-1"))
trans = pd.concat(trans_list, ignore_index=True)
d11 = pd.concat(d11_list, ignore_index=True)
print(f"Read {len(trans)} transmittal rows and {len(d11)} D1-1 rows")

# Features that need every lender in the county, calculated before filtering
county_totals = d11[d11["report_level"] == "040"]
reporters = county_totals.groupby(["activity_year", "state", "county"]).size().reset_index(name="reporters")

county_rows = d11[d11["county"] != ""]
metro = county_rows.groupby(["state", "county"])["msa_md"].first().reset_index()
metro["county_fips"] = metro["state"] + metro["county"]
metro["is_metro"] = metro["msa_md"] != "NA"

# Filter to the prediction unit: income rows inside a numbered assessment area
income = d11[(d11["income_group"] != "") & (~d11["aa_number"].isin(["NA", ""]))].copy()
print(f"Kept {len(income)} income rows inside a numbered assessment area, "
      f"dropped {len(d11) - len(income)} report-level totals, outside-area rows and combined partial-county rows")

income[COUNT_COLS + AMOUNT_COLS] = income[COUNT_COLS + AMOUNT_COLS].astype(int)
income["sb_loan_count"] = income[COUNT_COLS].sum(axis=1)
income["sb_loan_amt"] = income[AMOUNT_COLS].sum(axis=1)
is_lmi = income["income_group"].isin(LMI_CODES)
income["lmi_loan_count"] = income["sb_loan_count"].where(is_lmi, 0)
income["lmi_loan_amt"] = income["sb_loan_amt"].where(is_lmi, 0)

# Reshape: several income rows per bank-county-year become one row
fact = income.groupby(BANK_COUNTY_YEAR).agg(
    sb_loan_count=("sb_loan_count", "sum"),
    sb_loan_amt=("sb_loan_amt", "sum"),
    lmi_loan_count=("lmi_loan_count", "sum"),
    lmi_loan_amt=("lmi_loan_amt", "sum"),
    aa_number=("aa_number", lambda s: ",".join(sorted(s.unique()))),
    partial_county=("partial_county", "first"),
    split_county=("split_county", "first"),
    pop_class=("pop_class", "first"),
).reset_index()
print(f"Collapsed income rows to {len(fact)} bank-county-year rows")

fact = fact.merge(reporters, on=["activity_year", "state", "county"], how="left")
fact["other_reporters_in_county"] = fact["reporters"] - 1
fact["lmi_lending_share"] = fact["lmi_loan_amt"] / fact["sb_loan_amt"]
fact["partial_county"] = fact["partial_county"] == "Y"
fact["split_county"] = fact["split_county"] == "Y"
fact["county_fips"] = fact["state"] + fact["county"]
fact["activity_year"] = fact["activity_year"].astype(int)

# Align banks: FFIEC respondent ID -> RSSD (transmittal) -> FDIC certificate (BankFind)
trans["activity_year"] = trans["activity_year"].astype(int)
trans["rssd_id"] = trans["id_rssd"].astype(int)
fact = fact.merge(trans[["activity_year", "respondent_id", "agency_code", "rssd_id"]],
                  on=["activity_year", "respondent_id", "agency_code"], how="left")

inst = pd.read_csv(RAW + "fdic_institutions_raw.csv", dtype=str)
inst = inst[inst["FED_RSSD"].notna()].copy()
inst["rssd_id"] = inst["FED_RSSD"].astype(int)

fin = pd.read_csv(RAW + "fdic_financials_raw.csv", dtype=str)
fin["year_end"] = fin["REPDTE"].str[:4].astype(int)
for col in ["ASSET", "LNLSNET", "DEP", "EQ", "ROA"]:
    fin[col] = pd.to_numeric(fin[col])

# When one RSSD has several certificates, keep the one that filed a Call Report at the prior year-end, then the active one
candidates = fact[["activity_year", "rssd_id"]].drop_duplicates().merge(
    inst[["rssd_id", "CERT", "ACTIVE"]], on="rssd_id", how="left")
candidates["prior_year_end"] = candidates["activity_year"] - 1
filed = fin[["CERT", "year_end"]].rename(columns={"year_end": "prior_year_end"})
filed["filed_prior_year"] = True
candidates = candidates.merge(filed, on=["CERT", "prior_year_end"], how="left")
candidates["filed_prior_year"] = candidates["filed_prior_year"].fillna(False)
candidates = candidates.sort_values(["filed_prior_year", "ACTIVE"], ascending=False)
bridge = candidates.drop_duplicates(["activity_year", "rssd_id"])[["activity_year", "rssd_id", "CERT"]]
fact = fact.merge(bridge, on=["activity_year", "rssd_id"], how="left")
print(f"Matched {fact['CERT'].notna().sum()} of {len(fact)} rows to an FDIC certificate")

# Align timestamps: bank financials as of Dec 31 of the year before the activity year
prior = fin[["CERT", "year_end", "ASSET", "LNLSNET", "DEP", "EQ", "ROA"]].copy()
prior["activity_year"] = prior["year_end"] + 1
prior = prior.rename(columns={"ASSET": "total_assets", "LNLSNET": "net_loans_leases", "DEP": "total_deposits",
                              "EQ": "total_equity", "ROA": "roa"})
fact = fact.merge(prior.drop(columns="year_end"), on=["CERT", "activity_year"], how="left")
fact["financials_as_of"] = pd.to_datetime((fact["activity_year"] - 1).astype(str) + "-12-31")
fact.loc[fact["total_assets"].isna(), "financials_as_of"] = pd.NaT

# Exam tier from assets at Dec 31 of the two prior years
assets = fin[["CERT", "year_end", "ASSET"]]
two_back = assets.rename(columns={"ASSET": "assets_two_back"}).assign(activity_year=assets["year_end"] + 2)
fact = fact.merge(two_back.drop(columns="year_end"), on=["CERT", "activity_year"], how="left")
fact = fact.merge(DIM_YEAR[["activity_year", "large_bank_threshold", "intermediate_threshold"]],
                  on="activity_year", how="left")
lower_assets = fact[["total_assets", "assets_two_back"]].min(axis=1)
fact["exam_tier_id"] = 1
fact.loc[lower_assets >= fact["intermediate_threshold"], "exam_tier_id"] = 2
fact.loc[lower_assets >= fact["large_bank_threshold"], "exam_tier_id"] = 3
fact.loc[fact["total_assets"].isna() | fact["assets_two_back"].isna(), "exam_tier_id"] = pd.NA

# Branch and deposit presence from the Summary of Deposits (June 30 survey of the activity year)
sod = pd.read_csv(RAW + "fdic_sod_raw.csv", dtype=str)
sod["activity_year"] = sod["YEAR"].astype(int)
sod["county_fips"] = sod["STCNTYBR"].str.zfill(5)
sod["DEPSUMBR"] = pd.to_numeric(sod["DEPSUMBR"])
bank_sod = sod.groupby(["CERT", "activity_year"]).agg(
    total_branches=("UNINUMBR", "count"), bank_sod_deposits=("DEPSUMBR", "sum")).reset_index()
county_sod = sod.groupby(["CERT", "activity_year", "county_fips"]).agg(
    branches_in_county=("UNINUMBR", "count"), deposits_in_county=("DEPSUMBR", "sum")).reset_index()
fact = fact.merge(bank_sod, on=["CERT", "activity_year"], how="left")
fact = fact.merge(county_sod, on=["CERT", "activity_year", "county_fips"], how="left")

has_sod = fact["total_branches"].notna()
fact.loc[has_sod, "branches_in_county"] = fact.loc[has_sod, "branches_in_county"].fillna(0)
fact.loc[has_sod, "deposits_in_county"] = fact.loc[has_sod, "deposits_in_county"].fillna(0)
ct_mismatch = (fact["state"] == "09") & (fact["activity_year"] >= 2023)
fact.loc[ct_mismatch, ["branches_in_county", "deposits_in_county"]] = pd.NA
print(f"Set branch fields to NULL on {ct_mismatch.sum()} Connecticut rows (SOD uses planning regions from 2023)")
fact["county_deposit_share"] = fact["deposits_in_county"] / fact["bank_sod_deposits"]

# dim_county from the ACS
acs = pd.read_csv(RAW + "census_acs_2016_2020_raw.csv", dtype=str)
dim_county = pd.DataFrame({
    "county_fips": acs["state"] + acs["county"],
    "county_name": acs["NAME"],
    "median_hh_income": pd.to_numeric(acs["B19013_001E"]),
    "poverty_rate": pd.to_numeric(acs["B17001_002E"]) / pd.to_numeric(acs["B17001_001E"]),
    "population": pd.to_numeric(acs["B01003_001E"]),
    "housing_units": pd.to_numeric(acs["B25001_001E"]),
})
dim_county.loc[dim_county["median_hh_income"] < 0, "median_hh_income"] = pd.NA
dim_county = dim_county.merge(metro[["county_fips", "is_metro"]], on="county_fips", how="left")

# CDFI count per county: each ZIP goes to the county holding the largest share of its land area
cdfi = pd.read_excel(RAW + "cdfi_certified_list_raw.xlsx", sheet_name="List of Certified CDFIs", header=8,
                     dtype=str)
zcta = pd.read_csv(RAW + "census_zcta_county_2020_raw.csv", dtype=str)
zcta = zcta[zcta["GEOID_ZCTA5_20"].notna()].copy()
zcta["AREALAND_PART"] = pd.to_numeric(zcta["AREALAND_PART"])
zip_county = zcta.sort_values("AREALAND_PART", ascending=False).drop_duplicates("GEOID_ZCTA5_20")
zip_county = zip_county.rename(columns={"GEOID_ZCTA5_20": "zip5", "GEOID_COUNTY_20": "county_fips"})
cdfi["zip5"] = cdfi["Zipcode"].str[:5]
cdfi = cdfi.merge(zip_county[["zip5", "county_fips"]], on="zip5", how="left")
print(f"Placed {cdfi['county_fips'].notna().sum()} of {len(cdfi)} CDFIs in a county by ZIP")
cdfi_counts = cdfi.groupby("county_fips").size().reset_index(name="cdfi_count")
dim_county = dim_county.merge(cdfi_counts, on="county_fips", how="left")
dim_county["cdfi_count"] = dim_county["cdfi_count"].fillna(0).astype(int)
dim_county.insert(0, "county_id", range(1, len(dim_county) + 1))

# Drop rows whose county has no ACS record (Connecticut planning regions in 2024 and the island territories)
before = len(fact)
fact = fact[fact["county_fips"].isin(dim_county["county_fips"])]
print(f"Kept {len(fact)} rows with an ACS county, dropped {before - len(fact)} rows with no ACS county")

# dim_bank for the banks in the fact table
cdfi_banks = cdfi.loc[cdfi["Financial Institution Type"] == "Bank or Thrift", "RSSD ID"]
cdfi_holding = cdfi.loc[cdfi["Financial Institution Type"] == "Bank Holding Company", "RSSD ID"]
dim_bank = inst[inst["CERT"].isin(fact["CERT"])].copy()
dim_bank = pd.DataFrame({
    "fdic_cert": dim_bank["CERT"],
    "rssd_id": dim_bank["rssd_id"],
    "bank_name": dim_bank["NAME"],
    "charter_class": dim_bank["BKCLASS"],
    "primary_regulator": dim_bank["REGAGNT"],
    "date_established": pd.to_datetime(dim_bank["ESTYMD"], format="%m/%d/%Y"),
    "hq_state": dim_bank["STALP"],
    "hq_county_fips": dim_bank["STCNTY"],
    "is_certified_cdfi": dim_bank["FED_RSSD"].isin(cdfi_banks),
    "holding_co_certified_cdfi": dim_bank["RSSDHCR"].isin(cdfi_holding),
})
dim_bank.insert(0, "bank_id", range(1, len(dim_bank) + 1))

# Inclusion rule: excluded only when below both the count floor and the dollar floor
params = pd.read_csv("data/manual/analysis_parameters.csv")
count_floor = params.loc[params["parameter_name"] == "inclusion_count_floor", "value"].iloc[0]
dollar_floor = params.loc[params["parameter_name"] == "inclusion_dollar_floor", "value"].iloc[0]
params.insert(0, "parameter_id", range(1, len(params) + 1))
fact["meets_inclusion"] = ~((fact["sb_loan_count"] < count_floor) & (fact["sb_loan_amt"] < dollar_floor))

# Swap natural keys for the dimension IDs
fact = fact.merge(dim_bank[["bank_id", "fdic_cert"]], left_on="CERT", right_on="fdic_cert", how="left")
fact = fact.merge(dim_county[["county_id", "county_fips"]], on="county_fips", how="left")
fact = fact.merge(DIM_YEAR[["year_id", "activity_year"]], on="activity_year", how="left")
before = len(fact)
fact = fact[fact["bank_id"].notna()].copy()
print(f"Kept {len(fact)} rows with an FDIC bank, dropped {before - len(fact)} rows with no FDIC match")
fact = fact.sort_values(["activity_year", "bank_id", "county_id"])
fact.insert(0, "fact_id", range(1, len(fact) + 1))

FACT_COLS = ["fact_id", "bank_id", "county_id", "year_id", "exam_tier_id", "sb_loan_count", "sb_loan_amt",
             "lmi_loan_count", "lmi_loan_amt", "lmi_lending_share", "total_assets", "net_loans_leases",
             "total_deposits", "total_equity", "roa", "financials_as_of", "total_branches", "branches_in_county",
             "deposits_in_county", "county_deposit_share", "other_reporters_in_county", "aa_number",
             "partial_county", "split_county", "pop_class", "meets_inclusion"]
fact_table = fact[FACT_COLS].copy()
for col in ["bank_id", "county_id", "year_id", "exam_tier_id", "total_branches", "branches_in_county"]:
    fact_table[col] = fact_table[col].astype("Int64")

# ML feature table: modeling rows only, with derived and encoded features
ml = fact[fact["meets_inclusion"] & fact["lmi_lending_share"].notna()].copy()
print(f"ML table: kept {len(ml)} rows that meet the inclusion rule, dropped {len(fact) - len(ml)}")
before = len(ml)
ml = ml[ml["county_deposit_share"].notna()].copy()
print(f"ML table: kept {len(ml)} rows with branch data, dropped {before - len(ml)} rows with no branch data")
ml = ml.merge(dim_bank[["bank_id", "charter_class", "primary_regulator", "date_established", "hq_county_fips"]],
              on="bank_id", how="left")
ml = ml.merge(dim_county[["county_id", "is_metro", "median_hh_income", "poverty_rate", "population",
                          "housing_units"]], on="county_id", how="left")

ml["bank_age_years"] = ml["activity_year"] - ml["date_established"].dt.year
ml["is_hq_county"] = (ml["county_fips"] == ml["hq_county_fips"]).astype(int)
ml["loan_to_deposit_ratio"] = ml["net_loans_leases"] / ml["total_deposits"]
ml["equity_to_assets"] = ml["total_equity"] / ml["total_assets"]

ml["tier_intermediate"] = (ml["exam_tier_id"] == 2).astype(int)
ml["tier_large"] = (ml["exam_tier_id"] == 3).astype(int)
ml["pop_class_large"] = (ml["pop_class"] == "L").astype(int)
ml["charter_n"] = (ml["charter_class"] == "N").astype(int)
ml["charter_sm"] = (ml["charter_class"] == "SM").astype(int)
ml["charter_savings"] = ml["charter_class"].isin(["SB", "SI", "SL"]).astype(int)
ml["regulator_occ"] = (ml["primary_regulator"] == "OCC").astype(int)
ml["regulator_fed"] = (ml["primary_regulator"] == "FED").astype(int)
ml["is_metro"] = ml["is_metro"].astype(int)
ml["partial_county"] = ml["partial_county"].astype(int)
ml["split"] = ml["activity_year"].map(SPLITS)

ML_COLS = ["fact_id", "bank_id", "county_id", "year_id", "activity_year", "split", "lmi_lending_share",
           "total_assets", "net_loans_leases", "total_deposits", "total_equity", "roa", "total_branches",
           "branches_in_county", "deposits_in_county", "county_deposit_share", "partial_county", "is_metro",
           "median_hh_income", "poverty_rate", "population", "housing_units", "bank_age_years", "is_hq_county",
           "loan_to_deposit_ratio", "equity_to_assets", "tier_intermediate", "tier_large", "pop_class_large",
           "charter_n", "charter_sm", "charter_savings", "regulator_occ", "regulator_fed"]
ml_table = ml[ML_COLS].copy()
for col in ["bank_id", "county_id", "year_id", "total_branches", "branches_in_county"]:
    ml_table[col] = ml_table[col].astype("Int64")

dim_bank.to_csv(CLEAN + "dim_bank.csv", index=False)
dim_county.to_csv(CLEAN + "dim_county.csv", index=False)
DIM_YEAR.to_csv(CLEAN + "dim_year.csv", index=False)
DIM_EXAM_TIER.to_csv(CLEAN + "dim_exam_tier.csv", index=False)
params.to_csv(CLEAN + "analysis_parameters.csv", index=False)
fact_table.to_csv(CLEAN + "fact_bank_county_lending_year.csv", index=False)
ml_table.to_csv(CLEAN + "ml_features_lmi_lending.csv", index=False)

print(f"Saved dim_bank ({len(dim_bank)}), dim_county ({len(dim_county)}), dim_year ({len(DIM_YEAR)}), "
      f"dim_exam_tier ({len(DIM_EXAM_TIER)}), analysis_parameters ({len(params)}), "
      f"fact_bank_county_lending_year ({len(fact_table)}), ml_features_lmi_lending ({len(ml_table)})")
print(ml_table["split"].value_counts().sort_index())
