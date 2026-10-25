# Missing Data Plan

Every column with missing values after `etl/transform.py` runs, what the code does about it, and why. Percentages are of the rows in that table (fact table: 53,059 rows; dim_county: 3,221 rows). Tables not listed have no missing values: dim_bank, dim_year, dim_exam_tier, analysis_parameters, and ml_features_lmi_lending.

## Columns with missing values

| Table | Column | % missing | Decision | Why |
|---|---|---|---|---|
| fact_bank_county_lending_year | lmi_lending_share | 0.02% (11 rows) | Leave as NULL; the rows stay in the fact table and are excluded from the ML table | These rows report 1 to 8 loans but $0 thousand in dollars (amounts round to zero in the FFIEC file), so the share has no denominator. All 11 also fail the inclusion rule. |
| fact_bank_county_lending_year | total_branches | 0.42% (223 rows) | Leave as NULL | Seven banks (First Midwest, Great Western, Investors, People's United in 2022; MUFG Union in 2023; CapStar and Summit Community in 2024) reported CRA lending for a year but had merged away before that year's June 30 Summary of Deposits survey, so no branch record exists under their certificate. |
| fact_bank_county_lending_year | branches_in_county, deposits_in_county, county_deposit_share | 0.62% (328 rows) | Leave as NULL in the fact table; drop the 135 rows that would otherwise enter the ML table | The 223 rows above, plus 105 Connecticut rows in 2023: the Summary of Deposits switched Connecticut to its new planning regions in 2023, while FFIEC kept the old counties until 2024, so branches cannot be matched to the county. Filling with a median would invent a branch footprint the bank may not have. |
| dim_county | median_hh_income | 0.03% (1 county) | Leave as NULL | Census suppressed the estimate for Jeff Davis County, TX (reported as -666666666); transform converts the sentinel to NULL. No ML row falls in this county. |
| dim_county | is_metro | 0.03% (1 county) | Leave as NULL | Kalawao County, HI has no CRA lending rows, so there is no FFIEC MSA code to read. No ML row falls in this county. |

## Zeros that are real zeros, not missing values

| Table | Column | Rule |
|---|---|---|
| fact_bank_county_lending_year | branches_in_county, deposits_in_county | 0 when the bank filed a Summary of Deposits that year but has no branch in the county |
| fact_bank_county_lending_year | lmi_loan_count, lmi_loan_amt | 0 when none of the bank's loans in the county went to LMI tracts |
| dim_county | cdfi_count | 0 when no certified CDFI's headquarters ZIP maps to the county (89 of 1,281 CDFIs have a PO-box or single-building ZIP with no ZCTA match and are not counted) |

## Rows dropped, with counts

| Step | Rows dropped | Why |
|---|---|---|
| Fact table | 166 | County not in the ACS 2016-2020 county list: 119 Connecticut rows in 2024 (planning regions) and 47 rows in Guam, the Northern Mariana Islands and the U.S. Virgin Islands (not covered by the ACS) |
| ML table | 18,422 | Fail the inclusion rule: fewer than 20 loans and less than $1,814 thousand (see analysis_parameters) |
| ML table | 135 | No branch data (see above) |

No step uses `dropna()` on a whole DataFrame. Each drop is a named filter in `transform.py` that prints its kept and dropped counts.