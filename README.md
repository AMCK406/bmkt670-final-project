# Predicting In-Assessment-Area LMI Small-Business Lending by Bank and County

## Business Question
In the counties where a CDFI coalition works, which banks that carry a community development examination obligation are lending most heavily in low- and moderate-income (LMI) tracts, and which are underperforming what their market supports?

## Target Variable
`lmi_lending_share`: the share of a bank's small-business loan dollars, in a given county inside its CRA assessment area and reporting year, originated in low- or moderate-income census tracts. Continuous, bounded 0 to 1.

## Prediction Unit
One row in my ML feature table = one bank × county × reporting year, restricted to counties inside the bank's CRA assessment area.

## Data Sources
Reporting years 2022 to 2024, split by time: train on 2022, validate on 2023, test on 2024.

| Source | What it provides | Access |
|---|---|---|
| FFIEC CRA flat files: transmittal and disclosure Table D1-1 | Small-business loan originations by bank, county, assessment area and tract income group; the transmittal file links each bank's FFIEC Respondent ID to its Federal Reserve RSSD ID; builds the target variable | Hand download from ffiec.gov (scripted downloads are blocked); committed in `data/manual/ffiec/` |
| FDIC BankFind Suite API: institutions and financials | Bank identity, charter class, regulator, headquarters, holding company RSSD; Dec 31 financials for 2020 to 2024 (assets, net loans and leases, deposits, equity capital, return on assets) | Public REST API (api.fdic.gov); no key required |
| FDIC Summary of Deposits | Branch locations and deposits by county for each bank, 2022 to 2024 | FDIC BankFind API (`sod` dataset); no key required |
| U.S. Census Bureau: ACS 2016-2020 5-year and 2020 ZCTA-to-county relationship file | County median household income, poverty, population, housing units; ZIP-to-county land-area relationships used to place CDFIs in counties | Census Data API (free key required); relationship file by direct download (www2.census.gov) |
| CDFI Fund certified CDFI list | Certified CDFIs (as of September 17, 2026) with type, RSSD ID and headquarters ZIP | Direct download link (xlsx), cdfifund.gov |

**Manual downloads: FFIEC CRA flat files.** ffiec.gov rejects scripted downloads (HTTP 403, including with a browser User-Agent), so these files were downloaded by hand on October 10, 2026 and are committed in `data/manual/ffiec/`.

- Page: https://www.ffiec.gov/data/cra/flat-files
- Steps: in Chrome, find the year's row, right-click the file link, choose **Save Link As**, and save into `data/manual/ffiec/`. Keep the zip files unopened.

| Year | Transmittal file | Disclosure file | Version used |
|---|---|---|---|
| 2022 | `CRA2022_Transmittal.zip` | `cra2022_Discl_D22.zip` | Revised (link labeled "Revised") |
| 2023 | `CRA2023_Transmittal.zip` | `cra2023_Discl_D22.zip` | Revised (link labeled "Revised") |
| 2024 | `24exp_trans.zip` | `24exp_discl.zip` | Original (link labeled "Zip"; no revision posted) |

- Revised files replace the originals in full. Comparing transmittal files, every bank in each original also appears in its revised file (2022: 711 original, 713 revised; 2023: 721 in both), and every record carries its own file's activity year. The original 2022 and 2023 transmittal files (`22exp_trans.zip`, `23exp_trans.zip`) are kept as the record of that comparison and are not used.
- Each disclosure zip holds one `.dat` file per table; this project uses `craYYYY_Discl_D11.dat` (Table D1-1, small business loans by county, originations).
- Check: `python etl/check_ffiec_files.py` prints 713, 721 and 731 transmittal rows and 985,636, 912,820 and 931,010 Table D1-1 rows for 2022 to 2024.

**Hand-entered parameters.** `data/manual/analysis_parameters.csv` holds the two inclusion floors, with how each was derived. `transform.py` reads the floors from this file, so the values are not hard-coded in the script.

## Method Notes
- **How the target is built.** Inside-area dollars come from D1-1 income rows that carry a numbered assessment area. Small counties (under 500,000 people) report LMI as income codes 101 + 102; large counties report 10-point income brackets, where LMI is codes 001 to 008. The Week 5 proposal planned to use the Report Level 50 total instead; checking the 2024 file showed that row exists only where a bank lent both inside and outside its area in the same county (144 bank-counties), so it cannot serve as the general source. Details are in `docs/field_sources.md`.
- **Inclusion rule.** A bank-county-year row is excluded from modeling only if it has fewer than 20 loans and less than $1,814 thousand in loan dollars (20 loans × the median dollars per loan among rows with 20 or more loans). Excluded rows are flagged with `meets_inclusion`, not deleted.
- **Only information available before the reporting year is used as a feature.** Bank financials are taken at Dec 31 of the prior year. Same-year competitor counts and the 2026 CDFI list stay in the database for the dashboard but are not model features.
- **Dropped rows.** 166 rows have no ACS county (Connecticut's 2024 planning regions and three island territories) and are dropped. Every missing-value decision is listed in `docs/missing_data.md`.
- **Known limitations.** The CDFI list is a 2026 snapshot applied to all years; ACS values are 2016-2020 estimates in 2020 dollars; CRA data covers banks that report CRA lending, mostly large institutions.

## Model
`model/train_model.py` reads `ml_features_lmi_lending` from Postgres, learns from the 2022 rows, and compares a baseline (the 2022 average share) with linear regression, random forest and gradient boosting on the 2023 rows, using mean absolute error (MAE). Random forest had the lowest 2023 error (0.106, against 0.160 for the baseline) and was scored once on the 2024 rows (0.115). Its prediction for every bank-county-year, and the gap between actual and predicted, is written to the `predictions` table for the dashboard. Results, charts and limits are in `docs/model_report.md`.

## How to Run
Run every command from the repository's top folder (`bmkt670-final-project`). The scripts use paths relative to that folder.

1. Create and activate a virtual environment: `python3.11 -m venv .venv`, then `source .venv/bin/activate`
2. Install packages: `pip install -r requirements.txt`
3. Create a `.env` file with `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`, `PGPASSWORD` and `CENSUS_API_KEY` (free at https://api.census.gov/data/key_signup.html). `PGPASSWORD` is blank on the development machine because local PostgreSQL (Homebrew, macOS) uses trust authentication; set it if your PostgreSQL requires a password.
4. Make sure PostgreSQL is running, then create the database once: `createdb cra_lending`
5. Download the FFIEC files by hand into `data/manual/ffiec/` (see Manual downloads).
6. Rebuild the whole database and model with one command:

   `python run_pipeline.py`

   This runs, in order: the FFIEC file check, the four extract scripts (FDIC institutions and financials, Summary of Deposits, Census ACS and ZCTA file, CDFI list), `etl/transform.py` (writes clean CSVs to `data/clean/`), `etl/load.py` (drops and recreates every table from `sql/schema.sql`, then loads the CSVs), `etl/quality_checks.py` (prints PASS or FAIL with a number for each check), and `model/train_model.py` (saves the exploration charts to `docs/figures/`, prints the baseline and model comparison, scores the chosen model on the test rows, and writes the `predictions` table). It stops if any script fails. `data/clean/` is rebuilt on every run and is not committed.
7. Optional: `python db_check.py` lists the tables in `cra_lending`.

## AI Usage
Claude (Anthropic), in a claude.ai project chat, provided step-by-step setup guidance (repository, virtual environment, Git), first drafts of the extract and check scripts, `db_check.py`, `sql/schema.sql`, `etl/transform.py`, `etl/load.py`, `etl/quality_checks.py`, `run_pipeline.py` and `model/train_model.py`, drafts of this README, `docs/field_sources.md`, `docs/missing_data.md` and `docs/model_report.md`, and drew `docs/data_flow.png`. Claude tested the Week 8-9 scripts against copies of my raw files before I ran them, and I then reviewed each script with Claude line by line and replaced code that did not match patterns from class with simpler forms, confirming the output did not change. I ran every script on my machine and compared row counts against the sources. Checking the FFIEC files against their specification caught two problems before any data was loaded: a field width the published specification lists incorrectly, and income codes that differ by county size. All code was checked with Ruff and Semgrep before committing. The business question, target variable, table design, reporting years and time split, choice of revised FFIEC files, ACS release, CDFI county-assignment rule and CDFI flags, the decision to use only prior-year bank financials as features, the four derived features, the dollar floor, and the rows dropped are my decisions. For the model, I chose the features to chart (including the county poverty and branch-presence comparison), gradient boosting as a model to compare with a larger variant, dropping `charter_sm` because it duplicates `regulator_fed`, random forest as the final model by its validate score, and the top features reported.