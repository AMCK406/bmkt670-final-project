# Where Each Field Comes From

Database: `cra_lending` (PostgreSQL). One row in the ML feature table = one bank × county × reporting year, restricted to counties inside the bank's CRA assessment area. Reporting years 2022 to 2024. Dollar amounts are in thousands unless noted.

| Table | Field | Comes from | How | Used for |
|---|---|---|---|---|
| dim_bank | bank_id | Created by Postgres | Auto-numbered (SERIAL) | Key: primary key; links each fact row to its bank |
| dim_bank | fdic_cert | FDIC BankFind (institutions) | `CERT` | Key: links to FDIC financials and Summary of Deposits |
| dim_bank | rssd_id | FDIC BankFind (institutions) | `FED_RSSD` | Key: bridge to FFIEC (transmittal `ID_RSSD`) and the CDFI list (`RSSD ID`) |
| dim_bank | bank_name | FDIC BankFind (institutions) | `NAME` | Dashboard: readable bank name for the county call list |
| dim_bank | charter_class | FDIC BankFind (institutions) | `BKCLASS` (e.g., N, SM, NM, SB) | Feature |
| dim_bank | primary_regulator | FDIC BankFind (institutions) | `REGAGNT` (OCC, FED, FDIC) | Feature; dashboard |
| dim_bank | date_established | FDIC BankFind (institutions) | `ESTYMD`, converted from MM/DD/YYYY text to a date | Input to a feature (bank age) |
| dim_bank | hq_state | FDIC BankFind (institutions) | `STALP` | Dashboard |
| dim_bank | hq_county_fips | FDIC BankFind (institutions) | `STCNTY` (5-digit county FIPS) | Input to a feature (is this the bank's headquarters county); dashboard |
| dim_bank | is_certified_cdfi | Calculated in Python | TRUE when the bank's `rssd_id` appears on the CDFI Fund list as "Bank or Thrift" | Feature; dashboard (natural co-investment ally) |
| dim_bank | holding_co_certified_cdfi | Calculated in Python | TRUE when BankFind `RSSDHCR` (holding company RSSD) appears on the CDFI Fund list as "Bank Holding Company" | Feature; dashboard |
| dim_county | county_id | Created by Postgres | Auto-numbered (SERIAL) | Key: primary key; links each fact row to its county |
| dim_county | county_fips | Census ACS | `state` + `county` (2 + 3 digits) | Key: matches FFIEC State + County and Summary of Deposits `STCNTYBR` |
| dim_county | county_name | Census ACS | `NAME` (e.g., "Autauga County, Alabama") | Dashboard: readable county and state for the call list |
| dim_county | is_metro | Calculated in Python | From FFIEC D1-1 `MSA/MD`: FALSE when "NA" (outside any metro area), TRUE otherwise | Feature (metro vs. rural) |
| dim_county | median_hh_income | Census ACS 2016-2020 5-year | `B19013_001E` (2020 dollars) | Feature |
| dim_county | poverty_rate | Calculated in Python | `B17001_002E` (below poverty) ÷ `B17001_001E` (poverty universe) | Feature |
| dim_county | population | Census ACS 2016-2020 5-year | `B01003_001E` | Feature; input to per-capita features |
| dim_county | housing_units | Census ACS 2016-2020 5-year | `B25001_001E` | Feature |
| dim_county | cdfi_count | Calculated in Python | Certified CDFIs whose headquarters ZIP (first 5 digits of `Zipcode`) maps to the county; each ZIP is assigned to the county holding the largest share of its land area (`AREALAND_PART`) in the Census 2020 ZCTA-to-county file | Feature (partner density); dashboard |
| dim_year | year_id | Created by Postgres | Auto-numbered (SERIAL) | Key: primary key; links each fact row to its year |
| dim_year | activity_year | FFIEC CRA flat files | `Activity Year` | Splits data by time for modeling; dashboard |
| dim_year | large_bank_threshold | Federal banking agencies (entered by hand) | Annual CRA asset-size threshold: 1,384,000 (2022), 1,503,000 (2023), 1,564,000 (2024) | Input to exam tier; defines the CRA reporting population |
| dim_year | intermediate_threshold | Federal banking agencies (entered by hand) | Lower bound for intermediate small banks: 346,000 (2022), 376,000 (2023), 391,000 (2024) | Input to exam tier |
| dim_year | tract_income_acs_vintage | FFIEC census data (entered by hand) | "2016-2020": the ACS release FFIEC used to classify tract income for 2022 to 2024 | Documentation; dashboard note |
| dim_exam_tier | exam_tier_id | Created by Postgres | Auto-numbered (SERIAL) | Key: primary key; links each fact row to its tier |
| dim_exam_tier | tier_label | CRA regulation (entered by hand) | "small", "intermediate small", "large" | Dashboard filter: target banks by examination obligation |
| dim_exam_tier | performance_tests | CRA regulation (entered by hand) | "lending"; "lending, community development"; "lending, investment, service" | Dashboard |
| dim_exam_tier | framework_version | CRA regulation (entered by hand) | "1995 CRA regulation, as amended" | Documentation |
| fact_bank_county_lending_year | fact_id | Created by Postgres | Auto-numbered (SERIAL) | Key: primary key |
| fact_bank_county_lending_year | bank_id | Joined | D1-1 `Respondent ID` + `Agency Code` matched to the same year's transmittal file, giving `ID_RSSD`, matched to `dim_bank.rssd_id` | Key: links to dim_bank |
| fact_bank_county_lending_year | county_id | Joined | D1-1 `State` + `County` matched to `dim_county.county_fips` | Key: links to dim_county |
| fact_bank_county_lending_year | year_id | Joined | D1-1 `Activity Year` matched to `dim_year.activity_year` | Key: links to dim_year |
| fact_bank_county_lending_year | exam_tier_id | Calculated in Python | FDIC `ASSET` at Dec 31 of the two prior years vs. dim_year thresholds: large if at or above the large threshold both years; intermediate small if at or above the intermediate threshold both years and below the large threshold in either; otherwise small | Key: links to dim_exam_tier; feature; dashboard filter |
| fact_bank_county_lending_year | sb_loan_count | FFIEC D1-1 | Sum of the three loan-size count fields over income rows with a numbered assessment area (codes 101 to 106 in small counties, 001 to 015 in large counties) | Inclusion count floor; input to features |
| fact_bank_county_lending_year | sb_loan_amt | FFIEC D1-1 | Same rows, sum of the three loan-size dollar fields | Denominator of the target; inclusion dollar floor |
| fact_bank_county_lending_year | lmi_loan_count | FFIEC D1-1 | Same rows limited to low and moderate income: codes 101 + 102 (small counties) or 001 to 008 (large counties), counts | Dashboard; check on the target |
| fact_bank_county_lending_year | lmi_loan_amt | FFIEC D1-1 | Same LMI rows, dollars | Numerator of the target |
| fact_bank_county_lending_year | lmi_lending_share | Calculated in Python | `lmi_loan_amt` ÷ `sb_loan_amt` | Training the model: the target it learns from and is tested against |
| fact_bank_county_lending_year | total_assets | FDIC BankFind (financials) | `ASSET`, Dec 31 of the activity year | Feature |
| fact_bank_county_lending_year | net_loans_leases | FDIC BankFind (financials) | `LNLSNET`, Dec 31 of the activity year | Feature |
| fact_bank_county_lending_year | total_deposits | FDIC BankFind (financials) | `DEP`, Dec 31 of the activity year | Feature |
| fact_bank_county_lending_year | total_equity | FDIC BankFind (financials) | `EQ`, Dec 31 of the activity year | Feature |
| fact_bank_county_lending_year | roa | FDIC BankFind (financials) | `ROA` (percent), Dec 31 of the activity year | Feature |
| fact_bank_county_lending_year | total_branches | Calculated in Python | Count of the bank's Summary of Deposits rows (`CERT`) for that `YEAR` | Feature |
| fact_bank_county_lending_year | branches_in_county | Calculated in Python | Count of the bank's Summary of Deposits rows where `STCNTYBR` equals the county | Feature (local presence) |
| fact_bank_county_lending_year | deposits_in_county | Calculated in Python | Sum of the bank's `DEPSUMBR` where `STCNTYBR` equals the county | Feature |
| fact_bank_county_lending_year | county_deposit_share | Calculated in Python | `deposits_in_county` ÷ the bank's `DEPSUM` (total deposits) | Feature |
| fact_bank_county_lending_year | other_reporters_in_county | Calculated in Python | Count of other CRA reporters with a D1-1 county total (Report Level 040) in the county that year | Feature (competition) |
| fact_bank_county_lending_year | aa_number | FFIEC D1-1 | `Assessment Area Number`; when a county spans more than one of the bank's areas, the numbers joined with commas | Dashboard; traces the row to the bank's assessment area |
| fact_bank_county_lending_year | partial_county | FFIEC D1-1 | `Partial County Indicator` (Y/N to TRUE/FALSE) | Row qualifier: county only partly inside the assessment area |
| fact_bank_county_lending_year | split_county | FFIEC D1-1 | `Split County Indicator` (Y/N to TRUE/FALSE) | Row qualifier |
| fact_bank_county_lending_year | pop_class | FFIEC D1-1 | `Population Classification` (S under 500,000; L over 500,000) | Row qualifier: decides which income codes build the target; feature |
| fact_bank_county_lending_year | meets_inclusion | Calculated in Python | FALSE only when `sb_loan_count` is under 20 AND `sb_loan_amt` is under the dollar floor in analysis_parameters | Filters rows for modeling; excluded rows stay visible |
| analysis_parameters | parameter_id | Created by Postgres | Auto-numbered (SERIAL) | Key: primary key |
| analysis_parameters | parameter_name | Created (analytic choice) | e.g., "inclusion_count_floor", "inclusion_dollar_floor" | Documentation of the inclusion rule |
| analysis_parameters | value | Created (analytic choice) | Count floor 20; dollar floor set next week from the D1-1 origination-dollar distribution | Input to `meets_inclusion` |
| analysis_parameters | units | Created (analytic choice) | "loans" or "$ thousands" | Documentation |
| analysis_parameters | applies_to | Created (analytic choice) | Year or year range | Documentation |
| analysis_parameters | derivation | Created (analytic choice) | How the value was chosen (e.g., a percentile of the dollar distribution) | Documentation; reproducibility |
| analysis_parameters | date_set | Created (analytic choice) | Date the value was chosen | Documentation |

## Source fields used but not stored

- **FFIEC transmittal `Respondent ID`, `Agency Code`, `ID_RSSD`** (each year's file): bridge D1-1 rows to `dim_bank`. Keyed by year, because banks merge.
- **FFIEC D1-1 `Respondent ID` + `Agency Code`**: identify the bank on each row before the bridge.
- **FFIEC D1-1 `Income Group`**: selects LMI rows. Small counties (S) carry only the rollups 101 to 106; large counties (L) carry only the 10-point income brackets 001 to 015.
- **FFIEC D1-1 `Assessment Area Number` = "NA" or blank**: filters out lending outside the assessment area ("NA") and the combined inside-plus-outside rows that FFIEC adds for counties only partly inside an area (blank).
- **FFIEC D1-1 `Report Level`**: used only to validate the totals. Report Level 050 (inside the area in a county) appears only where a bank lent both inside and outside its area in the same county, so the target is built from the income rows instead.
- **FFIEC D1-1 `MSA/MD`**: builds `is_metro`.
- **FFIEC D1-1 `Table ID`, `Loan Type`, `Action Taken Type`**: confirm the rows are small business originations.
- **FDIC BankFind `REPDTE`**: selects the Dec 31 report for each year. The 2020 and 2021 year-ends are used only for exam tier.
- **FDIC BankFind `RSSDHCR`**: builds `holding_co_certified_cdfi`.
- **FDIC Summary of Deposits `CERT`, `YEAR`, `STCNTYBR`, `DEPSUMBR`, `DEPSUM`**: build the four branch and deposit fields.
- **Census ACS `state`, `county`, `B17001_001E`, `B17001_002E`**: build `county_fips` and `poverty_rate`.
- **Census ZCTA-to-county `GEOID_ZCTA5_20`, `GEOID_COUNTY_20`, `AREALAND_PART`**: assign each CDFI ZIP to one county.
- **CDFI Fund list `Zipcode`, `Financial Institution Type`, `RSSD ID`**: build `cdfi_count` and the two CDFI flags.

## Notes

- **The target is built from income rows, not Report Level 50.** The Week 5 proposal planned to read the inside-area total from Report Level 50. Checking the 2024 file showed that row exists only for counties where a bank lent both inside and outside its area (144 bank-counties). For counties entirely inside an area (14,012 in small counties alone), the inside-area income rows equal the county total exactly, so they are the consistent source for both the numerator and the denominator.
- **Report Level is 3 characters (positions 43 to 45).** The 2024 disclosure file specification lists garbled positions for this field. The width was confirmed against the data.
- **Known limitations:** the CDFI list is a September 17, 2026 snapshot, applied to all three years; ZIPs that exist only for PO boxes have no land area and will not match a county; ACS values are 2016-2020 estimates in 2020 dollars for all years.