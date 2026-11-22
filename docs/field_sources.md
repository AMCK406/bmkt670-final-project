# Where Each Field Comes From

Database: `cra_lending` (PostgreSQL). One row in the ML feature table = one bank × county × reporting year, restricted to counties inside the bank's CRA assessment area. Reporting years 2022 to 2024, split by time: 2022 train, 2023 validate, 2024 test. Dollar amounts are in thousands unless noted.

## Dimension, fact and parameter tables

| Table | Field | Comes from | How | Used for |
|---|---|---|---|---|
| dim_bank | bank_id | Created in Python | `transform.py` numbers rows 1 to n | Key: primary key; links each fact row to its bank |
| dim_bank | fdic_cert | FDIC BankFind (institutions) | `CERT` | Key: links to FDIC financials and Summary of Deposits |
| dim_bank | rssd_id | FDIC BankFind (institutions) | `FED_RSSD` | Key: bridge to FFIEC (transmittal `ID_RSSD`) and the CDFI list (`RSSD ID`) |
| dim_bank | bank_name | FDIC BankFind (institutions) | `NAME` | Dashboard: readable bank name for the county call list |
| dim_bank | charter_class | FDIC BankFind (institutions) | `BKCLASS` (N, SM, NM, SB, SI, SL) | Input to encoded features (charter_n, charter_sm, charter_savings) |
| dim_bank | primary_regulator | FDIC BankFind (institutions) | `REGAGNT` (OCC, FED, FDIC) | Input to encoded features (regulator_occ, regulator_fed); dashboard |
| dim_bank | date_established | FDIC BankFind (institutions) | `ESTYMD`, converted from MM/DD/YYYY text to a date | Input to a derived feature (bank_age_years) |
| dim_bank | hq_state | FDIC BankFind (institutions) | `STALP` | Dashboard |
| dim_bank | hq_county_fips | FDIC BankFind (institutions) | `STCNTY` (5-digit county FIPS) | Input to a derived feature (is_hq_county); dashboard |
| dim_bank | is_certified_cdfi | Calculated in Python | TRUE when the bank's `rssd_id` appears on the CDFI Fund list as "Bank or Thrift" | Dashboard only (natural co-investment ally); not an ML feature because the list is a 2026 snapshot |
| dim_bank | holding_co_certified_cdfi | Calculated in Python | TRUE when BankFind `RSSDHCR` (holding company RSSD) appears on the CDFI Fund list as "Bank Holding Company" | Dashboard only; not an ML feature (2026 snapshot) |
| dim_county | county_id | Created in Python | `transform.py` numbers rows 1 to n | Key: primary key; links each fact row to its county |
| dim_county | county_fips | Census ACS | `state` + `county` (2 + 3 digits) | Key: matches FFIEC State + County and Summary of Deposits `STCNTYBR` (zero-padded to 5 digits) |
| dim_county | county_name | Census ACS | `NAME` (e.g., "Autauga County, Alabama") | Dashboard: readable county and state for the call list |
| dim_county | is_metro | Calculated in Python | From FFIEC D1-1 `MSA/MD` across all lenders: FALSE when "NA" (outside any metro area), TRUE otherwise | Feature (metro vs. rural) |
| dim_county | median_hh_income | Census ACS 2016-2020 5-year | `B19013_001E` (2020 dollars); the Census sentinel -666666666 becomes NULL | Feature |
| dim_county | poverty_rate | Calculated in Python | `B17001_002E` (below poverty) ÷ `B17001_001E` (poverty universe) | Feature |
| dim_county | population | Census ACS 2016-2020 5-year | `B01003_001E` | Feature |
| dim_county | housing_units | Census ACS 2016-2020 5-year | `B25001_001E` | Feature |
| dim_county | cdfi_count | Calculated in Python | Certified CDFIs whose headquarters ZIP (first 5 digits of `Zipcode`) maps to the county; each ZIP is assigned to the county holding the largest share of its land area (`AREALAND_PART`) in the Census 2020 ZCTA-to-county file; 0 when none | Dashboard only (partner density); not an ML feature (2026 snapshot) |
| dim_year | year_id | Created in Python | Entered in `transform.py` (1, 2, 3) | Key: primary key; links each fact row to its year |
| dim_year | activity_year | FFIEC CRA flat files | `Activity Year` | Splits data by time for modeling; dashboard |
| dim_year | large_bank_threshold | Federal banking agencies (entered by hand) | Annual CRA asset-size threshold: 1,384,000 (2022), 1,503,000 (2023), 1,564,000 (2024) | Input to exam tier; defines the CRA reporting population |
| dim_year | intermediate_threshold | Federal banking agencies (entered by hand) | Lower bound for intermediate small banks: 346,000 (2022), 376,000 (2023), 391,000 (2024) | Input to exam tier |
| dim_year | tract_income_acs_vintage | FFIEC census data (entered by hand) | "2016-2020": the ACS release FFIEC used to classify tract income for 2022 to 2024 | Documentation; dashboard note |
| dim_exam_tier | exam_tier_id | Created in Python | Entered in `transform.py` (1 small, 2 intermediate small, 3 large) | Key: primary key; links each fact row to its tier |
| dim_exam_tier | tier_label | CRA regulation (entered by hand) | "small", "intermediate small", "large" | Dashboard: exam tier column in the county call list |
| dim_exam_tier | performance_tests | CRA regulation (entered by hand) | "lending"; "lending, community development"; "lending, investment, service" | Dashboard |
| dim_exam_tier | framework_version | CRA regulation (entered by hand) | "1995 CRA regulation, as amended" | Documentation |
| fact_bank_county_lending_year | fact_id | Created in Python | `transform.py` numbers rows 1 to n, sorted by year, bank and county | Key: primary key; links each ML row to its fact row |
| fact_bank_county_lending_year | bank_id | Joined | D1-1 `Respondent ID` + `Agency Code` matched to the same year's transmittal file, giving `ID_RSSD`, matched to BankFind `FED_RSSD`; when one RSSD has several certificates, the one that filed a Call Report at the prior year-end is kept, active certificates first | Key: links to dim_bank |
| fact_bank_county_lending_year | county_id | Joined | D1-1 `State` + `County` matched to `dim_county.county_fips` | Key: links to dim_county |
| fact_bank_county_lending_year | year_id | Joined | D1-1 `Activity Year` matched to `dim_year.activity_year` | Key: links to dim_year |
| fact_bank_county_lending_year | exam_tier_id | Calculated in Python | FDIC `ASSET` at Dec 31 of the two prior years vs. dim_year thresholds: large if at or above the large threshold both years; intermediate small if at or above the intermediate threshold both years and not large; otherwise small | Key: links to dim_exam_tier; input to encoded features; dashboard |
| fact_bank_county_lending_year | sb_loan_count | FFIEC D1-1 | Sum of the three loan-size count fields over income rows with a numbered assessment area (codes 101 to 106 in small counties, 001 to 015 in large counties) | Inclusion count floor |
| fact_bank_county_lending_year | sb_loan_amt | FFIEC D1-1 | Same rows, sum of the three loan-size dollar fields | Denominator of the target; inclusion dollar floor; dashboard (dollar gap vs. prediction) |
| fact_bank_county_lending_year | lmi_loan_count | FFIEC D1-1 | Same rows limited to low and moderate income: codes 101 + 102 (small counties) or 001 to 008 (large counties), counts | Dashboard; check on the target |
| fact_bank_county_lending_year | lmi_loan_amt | FFIEC D1-1 | Same LMI rows, dollars | Numerator of the target; dashboard (top LMI lenders; no-LMI-lending county flag) |
| fact_bank_county_lending_year | lmi_lending_share | Calculated in Python | `lmi_loan_amt` ÷ `sb_loan_amt` | Training the model: the target it learns from and is tested against |
| fact_bank_county_lending_year | total_assets | FDIC BankFind (financials) | `ASSET`, Dec 31 of the year before the activity year | Feature |
| fact_bank_county_lending_year | net_loans_leases | FDIC BankFind (financials) | `LNLSNET`, Dec 31 of the prior year | Feature; input to a derived feature (loan_to_deposit_ratio) |
| fact_bank_county_lending_year | total_deposits | FDIC BankFind (financials) | `DEP`, Dec 31 of the prior year | Feature; input to a derived feature (loan_to_deposit_ratio) |
| fact_bank_county_lending_year | total_equity | FDIC BankFind (financials) | `EQ`, Dec 31 of the prior year | Feature; input to a derived feature (equity_to_assets) |
| fact_bank_county_lending_year | roa | FDIC BankFind (financials) | `ROA` (percent), Dec 31 of the prior year | Feature |
| fact_bank_county_lending_year | financials_as_of | FDIC BankFind (financials) | `REPDTE` of the financial record used, converted from YYYYMMDD to a date | Timing quality check: must equal Dec 31 of the prior year |
| fact_bank_county_lending_year | total_branches | Calculated in Python | Count of the bank's Summary of Deposits rows (`CERT`) for that `YEAR` (June 30 survey) | Feature |
| fact_bank_county_lending_year | branches_in_county | Calculated in Python | Count of the bank's Summary of Deposits rows where `STCNTYBR` (zero-padded to 5 digits) equals the county; 0 when the bank has no branch there | Feature (local presence); dashboard planner input |
| fact_bank_county_lending_year | deposits_in_county | Calculated in Python | Sum of the bank's `DEPSUMBR` where `STCNTYBR` equals the county; 0 when the bank has no branch there | Feature |
| fact_bank_county_lending_year | county_deposit_share | Calculated in Python | `deposits_in_county` ÷ the sum of all the bank's `DEPSUMBR` that year (`DEPSUM` is filled only on the main-office row) | Feature |
| fact_bank_county_lending_year | other_reporters_in_county | Calculated in Python | Count of other CRA reporters with a D1-1 county total (Report Level 040) in the county that year | Dashboard only (competition); not an ML feature because it is known only after the year ends |
| fact_bank_county_lending_year | aa_number | FFIEC D1-1 | `Assessment Area Number`; when a county spans more than one of the bank's areas, the numbers joined with commas | Dashboard; traces the row to the bank's assessment area |
| fact_bank_county_lending_year | partial_county | FFIEC D1-1 | `Partial County Indicator` (Y/N to TRUE/FALSE) | Row qualifier: county only partly inside the assessment area; feature |
| fact_bank_county_lending_year | split_county | FFIEC D1-1 | `Split County Indicator` (Y/N to TRUE/FALSE) | Row qualifier (always FALSE in 2022 to 2024) |
| fact_bank_county_lending_year | pop_class | FFIEC D1-1 | `Population Classification` (S under 500,000; L over 500,000) | Row qualifier: decides which income codes build the target; input to an encoded feature |
| fact_bank_county_lending_year | meets_inclusion | Calculated in Python | FALSE only when `sb_loan_count` is under the count floor AND `sb_loan_amt` is under the dollar floor, both read from analysis_parameters | Filters rows for modeling and the dashboard; excluded rows stay visible |
| analysis_parameters | parameter_id | Created in Python | `transform.py` numbers rows 1 to n | Key: primary key |
| analysis_parameters | parameter_name | Created (analytic choice) | "inclusion_count_floor", "inclusion_dollar_floor", "ai_summary_state_fips"; read from `data/manual/analysis_parameters.csv` | Documentation of the inclusion rule and the AI summary state |
| analysis_parameters | value | Created (analytic choice) | Count floor 20; dollar floor 1,814 ($ thousands); AI summary state 30 (Montana's state FIPS code) | Input to `meets_inclusion`; input to `ai/generate_summaries.py` |
| analysis_parameters | units | Created (analytic choice) | "loans", "$ thousands" or "state FIPS code" | Documentation |
| analysis_parameters | applies_to | Created (analytic choice) | "2022-2024" (floors); "2024" (AI summary state) | Documentation |
| analysis_parameters | derivation | Created (analytic choice) | Count floor: Week 5 proposal (the LMI share is unstable below 20 loans). Dollar floor: 20 loans × the median dollars per loan ($90.7 thousand) among 2022-2024 bank-county-years with 20 or more loans. AI summary state: the coalition footprint, Montana; summaries cover only its 2024 test rows, keeping each run small and checkable | Documentation; reproducibility |
| analysis_parameters | date_set | Created (analytic choice) | 2026-09-25 (count floor); 2026-10-25 (dollar floor); 2026-11-21 (AI summary state) | Documentation |

## ML feature table: ml_features_lmi_lending

One row per fact row that meets the inclusion rule and has branch data (34,502 rows: 11,946 train, 11,278 validate, 11,278 test).

| Table | Field | Comes from | How | Used for |
|---|---|---|---|---|
| ml_features_lmi_lending | fact_id | Joined | fact_bank_county_lending_year `fact_id` | Key: primary key; links predictions back to the fact row |
| ml_features_lmi_lending | bank_id, county_id, year_id | Joined | fact_bank_county_lending_year | Keys: link predictions to the dashboard dimensions |
| ml_features_lmi_lending | activity_year | Joined | dim_year `activity_year` | Basis for the split |
| ml_features_lmi_lending | split | Calculated in Python | "train" for 2022, "validate" for 2023, "test" for 2024 | Time split for training, validation and testing |
| ml_features_lmi_lending | lmi_lending_share | Joined | fact_bank_county_lending_year | Target |
| ml_features_lmi_lending | total_assets, net_loans_leases, total_deposits, total_equity, roa | Joined | fact_bank_county_lending_year (Dec 31 of the prior year) | Features |
| ml_features_lmi_lending | total_branches, branches_in_county, deposits_in_county, county_deposit_share | Joined | fact_bank_county_lending_year (June 30 survey of the activity year) | Features |
| ml_features_lmi_lending | median_hh_income, poverty_rate, population, housing_units | Joined | dim_county | Features (market context) |
| ml_features_lmi_lending | bank_age_years | Calculated in Python | `activity_year` minus the year of `date_established` | Derived feature: older banks may have deeper local relationships |
| ml_features_lmi_lending | is_hq_county | Calculated in Python | 1 when the county equals the bank's `hq_county_fips`, else 0 | Derived feature: home-county lending may differ from lending in branch counties |
| ml_features_lmi_lending | loan_to_deposit_ratio | Calculated in Python | `net_loans_leases` ÷ `total_deposits` (prior year-end) | Derived feature: appetite for lending relative to funding |
| ml_features_lmi_lending | equity_to_assets | Calculated in Python | `total_equity` ÷ `total_assets` (prior year-end) | Derived feature: capital cushion for riskier lending |
| ml_features_lmi_lending | partial_county | Calculated in Python | fact `partial_county` as 1/0 | Encoded feature |
| ml_features_lmi_lending | is_metro | Calculated in Python | dim_county `is_metro` as 1/0 | Encoded feature |
| ml_features_lmi_lending | tier_intermediate, tier_large | Calculated in Python | 1/0 from `exam_tier_id` (reference: small) | Encoded features |
| ml_features_lmi_lending | pop_class_large | Calculated in Python | 1 when `pop_class` is "L" (reference: S) | Encoded feature |
| ml_features_lmi_lending | charter_n, charter_sm, charter_savings | Calculated in Python | 1/0 from `charter_class`: N; SM; SB, SI or SL (reference: NM) | Encoded features (`charter_sm` is not used by the model; see Notes) |
| ml_features_lmi_lending | regulator_occ, regulator_fed | Calculated in Python | 1/0 from `primary_regulator` (reference: FDIC) | Encoded features |

Each encoded group leaves out one category (the reference) so the 0/1 columns are not redundant in a linear regression.

The dashboard's 2025 planner reads the 2024 (test) rows of this table as its starting inputs: every feature carried forward, `bank_age_years` plus 1, and `branches_in_county` set by the user.

## Predictions table: predictions

One row per ML feature table row (34,502 rows), written by `model/train_model.py` after the quality checks in `run_pipeline.py`. The script empties the table with `TRUNCATE ... CASCADE` before writing (which also empties `ai_summaries`), so re-running does not create duplicates.

| Table | Field | Comes from | How | Used for |
|---|---|---|---|---|
| predictions | fact_id | Joined | ml_features_lmi_lending `fact_id` | Key: primary key; foreign key to fact_bank_county_lending_year; links each prediction to its bank, county and year |
| predictions | split | Joined | ml_features_lmi_lending `split` | Separates rows the model learned from (train) from rows that show real performance (validate, test) |
| predictions | actual | Joined | ml_features_lmi_lending `lmi_lending_share` | The bank's real LMI share in the county that year |
| predictions | predicted | Calculated in Python | Random forest trained on the 2022 rows (`model/train_model.py`), applied to each row's 26 features | Dashboard: the LMI share predicted for a bank with this profile in a county like this |
| predictions | error | Calculated in Python | `actual` minus `predicted` | Dashboard: positive = the bank sent a larger share of its county lending to LMI tracts than predicted (ally when above the 2024 test MAE); negative = smaller (prospect when below minus the test MAE) |
| predictions | model_name | Created in Python | "random_forest" | Documentation: which model produced the prediction |

## AI summaries table: ai_summaries

One row per 2024 test prediction in the state set by `ai_summary_state_fips` in analysis_parameters, skipping counties where no reporting bank made any LMI loan in 2022-2024 (57 rows for Montana: 72 test rows minus 15). Written by `ai/generate_summaries.py` as the last step of `run_pipeline.py`; the script empties the table before writing, so re-running does not create duplicates.

| Table | Field | Comes from | How | Used for |
|---|---|---|---|---|
| ai_summaries | fact_id | Joined | predictions `fact_id` | Key: primary key; foreign key to predictions; links each note to its bank, county and year |
| ai_summaries | summary | Claude API (`claude-haiku-5-5`) | One call per row. A fixed prompt template is filled with that row's bank, exam tier, county, small-business and LMI dollars, actual and predicted LMI share and dollars, the gap in dollars and in multiples of the 2024 test MAE, the county poverty rate, the bank's branches in the county, and a recommendation (ally, prospect or low priority) set in Python from the gap and the test MAE | Dashboard Page 3: plain-language call note for each ally and prospect |
| ai_summaries | created_at | Created in Python | `datetime.now()` when the note was written | Documentation: when the note was written |

## Source fields used but not stored

- **FFIEC transmittal `Respondent ID`, `Agency Code`, `ID_RSSD`** (each year's file): bridge D1-1 rows to `dim_bank`. Keyed by year, because banks merge.
- **FFIEC D1-1 `Respondent ID` + `Agency Code`**: identify the bank on each row before the bridge.
- **FFIEC D1-1 `Income Group`**: selects LMI rows. Small counties (S) carry only the rollups 101 to 106; large counties (L) carry only the 10-point income brackets 001 to 015.
- **FFIEC D1-1 `Assessment Area Number` = "NA" or blank**: filters out lending outside the assessment area ("NA") and the combined inside-plus-outside rows that FFIEC adds for counties only partly inside an area (blank).
- **FFIEC D1-1 `Report Level`**: Report Level 040 rows count all lenders in each county (`other_reporters_in_county`). Report Level 050 (inside the area in a county) appears only where a bank lent both inside and outside its area in the same county, so the target is built from the income rows instead.
- **FFIEC D1-1 `MSA/MD`**: builds `is_metro`.
- **FFIEC D1-1 `Table ID`, `Loan Type`, `Action Taken Type`**: confirm the rows are small business originations.
- **FDIC BankFind `ACTIVE`**: breaks ties when one RSSD maps to several certificates.
- **FDIC BankFind `RSSDHCR`**: builds `holding_co_certified_cdfi`.
- **FDIC BankFind `ASSET` at Dec 31 two years before the activity year**: second year for the exam tier test.
- **FDIC Summary of Deposits `CERT`, `YEAR`, `STCNTYBR`, `DEPSUMBR`**: build the four branch and deposit fields.
- **Census ACS `state`, `county`, `B17001_001E`, `B17001_002E`**: build `county_fips` and `poverty_rate`.
- **Census ZCTA-to-county `GEOID_ZCTA5_20`, `GEOID_COUNTY_20`, `AREALAND_PART`**: assign each CDFI ZIP to one county.
- **CDFI Fund list `Zipcode`, `Financial Institution Type`, `RSSD ID`**: build `cdfi_count` and the two CDFI flags.

## Notes

- **Only information available before the reporting year goes into the ML table.** FDIC financials are taken at Dec 31 of the prior year, and exam tier uses the two prior year-ends. Summary of Deposits branch data is from June 30 of the activity year; branch networks change slowly, so it is close to known at the start of the year. `other_reporters_in_county` (known only after the year ends) and the CDFI fields (a 2026 snapshot) stay in the star schema for the dashboard but are not ML features.
- **Why 2022 to 2024.** 2025 FFIEC data is not yet published. 2022 is the first year FFIEC classified tract income with the 2016-2020 ACS on 2020 census tracts, so earlier years measure the target against a different map. 2020 and 2021 small-business data is also distorted by Paycheck Protection Program loans.
- **Connecticut.** FFIEC uses Connecticut's new planning regions in 2024, and the Summary of Deposits uses them from 2023; the ACS 2016-2020 uses the old counties. Connecticut 2024 rows are dropped (no ACS county), and Connecticut 2023 branch fields are NULL. See `missing_data.md`.
- **Schema changes in Weeks 8-9.** Added `ml_features_lmi_lending` and `financials_as_of`; ID columns changed from SERIAL to INTEGER because `transform.py` assigns them; FDIC financials moved from Dec 31 of the activity year to Dec 31 of the prior year; `county_deposit_share` divides by the sum of branch deposits.
- **Schema change in Weeks 10-11.** Added the `predictions` table, with a foreign key to `fact_bank_county_lending_year`.
- **Schema changes in Weeks 12-13.** Added the `ai_summaries` table, with a foreign key to `predictions`, and the `ai_summary_state_fips` row in `analysis_parameters`. `train_model.py` now empties `predictions` with `TRUNCATE ... CASCADE` and saves the chosen model to `model/lmi_share_model.joblib` (not committed; rebuilt by the pipeline) for the dashboard's 2025 planner.
- **No-LMI-lending counties (dashboard).** A county where no reporting bank made any LMI loan in 2022-2024 likely has no LMI tracts, so a bank's 0 share there means "nowhere to lend," not underperformance. The dashboard flags these counties with a query (sum of `lmi_loan_amt` by county equals 0), leaves them out of share averages and the ally/prospect lists, and the AI summaries skip them. A tract-income source would replace this stand-in.
- **`charter_sm` is not a model feature.** It equals `regulator_fed` on all 34,502 rows: state-chartered Fed member banks are exactly the banks the Federal Reserve supervises. The column stays in the ML table; `model/train_model.py` leaves it out, so the model uses 26 features.
- **Train-row errors understate.** The model learned from the 2022 rows, so their average miss (0.045) is far smaller than on 2023 (0.106) or 2024 (0.115). Only the validate and test rows show real performance.
- **The target is built from income rows, not Report Level 50.** The Week 5 proposal planned to read the inside-area total from Report Level 50. Checking the 2024 file showed that row exists only for counties where a bank lent both inside and outside its area (144 bank-counties). For counties entirely inside an area, the inside-area income rows equal the county total exactly, so they are the consistent source for both the numerator and the denominator.
- **Report Level is 3 characters (positions 43 to 45).** The 2024 disclosure file specification lists garbled positions for this field. The width was confirmed against the data.
- **Known limitations:** the CDFI list is a September 17, 2026 snapshot; ZIPs that exist only for PO boxes or single buildings have no ZCTA and do not place a CDFI in a county (89 of 1,281); ACS values are 2016-2020 estimates in 2020 dollars for all years.