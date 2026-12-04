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
| CDFI Fund certified CDFI list | Certified CDFIs (as of September 17, 2026) with type, RSSD ID and headquarters ZIP | Downloaded from cdfifund.gov on November 7, 2026; that link returned 404 on November 21, 2026, so the snapshot is committed in `data/manual/cdfi/` |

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

**Committed snapshot: CDFI list.** The CDFI Fund replaces its certified-list file when it posts a new list, and the link this project used (cdfifund.gov/media/8018746) returned 404 on November 21, 2026. The September 17, 2026 list downloaded on November 7 is committed as `data/manual/cdfi/cdfi_certified_list.xlsx`, so every run uses the same snapshot. `python etl/extract_cdfi_list.py` checks the file and prints 1,281 rows.

**Hand-entered parameters.** `data/manual/analysis_parameters.csv` holds the two inclusion floors and the state the AI summaries cover (Montana, state FIPS code 30), with how each was set. `transform.py` reads the floors and `ai/generate_summaries.py` reads the state from this file (by way of the `analysis_parameters` table), so the values are not hard-coded in the scripts.

## Method Notes
- **How the target is built.** Inside-area dollars come from D1-1 income rows that carry a numbered assessment area. Small counties (under 500,000 people) report LMI as income codes 101 + 102; large counties report 10-point income brackets, where LMI is codes 001 to 008. The Week 5 proposal planned to use the Report Level 50 total instead; checking the 2024 file showed that row exists only where a bank lent both inside and outside its area in the same county (144 bank-counties), so it cannot serve as the general source. Details are in `docs/field_sources.md`.
- **Inclusion rule.** A bank-county-year row is excluded from modeling only if it has fewer than 20 loans and less than $1,814 thousand in loan dollars (20 loans × the median dollars per loan among rows with 20 or more loans). Excluded rows are flagged with `meets_inclusion`, not deleted.
- **Only information available before the reporting year is used as a feature.** Bank financials are taken at Dec 31 of the prior year. Same-year competitor counts and the 2026 CDFI list stay in the database for the dashboard but are not model features.
- **Dropped rows.** 166 rows have no ACS county (Connecticut's 2024 planning regions and three island territories) and are dropped. Every missing-value decision is listed in `docs/missing_data.md`.
- **Known limitations.** The CDFI list is a 2026 snapshot applied to all years; ACS values are 2016-2020 estimates in 2020 dollars; CRA data covers banks that report CRA lending, mostly large institutions.

## Model
`model/train_model.py` reads `ml_features_lmi_lending` from Postgres, learns from the 2022 rows, and compares a baseline (the 2022 average share) with linear regression, random forest and gradient boosting on the 2023 rows, using mean absolute error (MAE). Random forest had the lowest 2023 error (0.106, against 0.160 for the baseline) and was scored once on the 2024 rows (0.115). Its prediction for every bank-county-year, and the gap between actual and predicted, is written to the `predictions` table for the dashboard, and the trained model is saved to `model/lmi_share_model.joblib` (not committed; the pipeline rebuilds it) for the dashboard's 2025 planner. Results, charts and limits are in `docs/model_report.md`.

## Dashboard
`dashboard/app.py` is a Streamlit app for a business-development officer at a CDFI coalition deciding which banks to approach in a county, and with what offer. It reads every chart and table live from Postgres, with a state filter in the sidebar that opens on Montana, the coalition footprint:

1. **What happened:** what the tool assesses, with LMI and CRA defined; the top LMI small-business lenders in the selected state, each with its number of assessment-area counties; and the state's average bank-county LMI share against the national average, 2022 to 2024.
2. **How good are the predictions:** what the model's expected share means; the model's typical miss next to a simple guess's (the 2022 average share for every row); expected vs. actual share for 2023 and 2024; and the biggest misses.
3. **What should we do:** three suggested approaches, comparing each bank's 2024 share with its expected share at one test MAE: "Already lending more: co-invest," "Lending less: offer loans to buy" (seasoned CDFI-originated loans or shares of new ones), and "In line with its market"; recommendations and one limit; a county call list with the gap in dollars; the AI call notes; a roll-up across the counties shown; and a 2025 planner that estimates a bank's LMI share in a county from the saved model.

Counties where no reporting bank made any LMI loan in 2022-2024 (likely no LMI tracts) are flagged and left out of share averages and the call list. Plan and notes are in `docs/dashboard_notes.md`.

## AI Feature
`ai/generate_summaries.py` writes a short call note for each 2024 bank-county prediction in the state set in `analysis_parameters` (Montana), using the Claude API (`claude-haiku-5-5`), and saves the notes to the `ai_summaries` table. The suggested approach in each note (already lending more, lending less, or in line with its market) is set in Python from the gap between actual and predicted share and the model's 2024 test MAE; the model only writes it up from the facts it is given. One run makes 57 calls and costs about half a cent. The prompt, the checks of the output, and the cost estimate are in `docs/dashboard_notes.md`.

## Repository Layout

```
bmkt670-final-project/
├── README.md
├── requirements.txt
├── .gitignore
├── .env.example        # variable names for .env, no values
├── .env                # your settings and keys (not committed)
├── run_pipeline.py     # one command: extract, transform, load, checks, model, AI notes
├── db_check.py         # lists the tables in the database
├── sql/schema.sql      # creates every table
├── etl/                # FFIEC and CDFI file checks, FDIC and Census extracts, transform.py, load.py, quality_checks.py
├── model/              # train_model.py; the saved model file is written here (not committed)
├── ai/                 # generate_summaries.py: AI call notes
├── dashboard/          # app.py: Streamlit dashboard
├── data/
│   ├── manual/         # committed: FFIEC zips, CDFI list snapshot, analysis_parameters.csv
│   ├── raw/            # API pulls written by the extract scripts (not committed)
│   └── clean/          # transform output (not committed)
└── docs/               # data_flow.png, field_sources.md, missing_data.md, model_report.md, dashboard_notes.md, figures/
```

## How to Run
Run every command from the repository's top folder (`bmkt670-final-project`). The scripts use paths relative to that folder. Commands are shown for macOS; where Windows differs, the Windows version follows.

1. Install Python 3.11, then create and activate a virtual environment:
   - macOS: `python3.11 -m venv .venv`, then `source .venv/bin/activate`
   - Windows: `py -3.11 -m venv .venv`, then `.venv\Scripts\activate`
2. Install packages: `pip install -r requirements.txt`
3. Copy `.env.example` to `.env` (macOS: `cp .env.example .env`; Windows: `copy .env.example .env`) and fill in the values. Never commit `.env`.

   | Variable | Value |
   |---|---|
   | `PGHOST` | `localhost` |
   | `PGPORT` | `5432` |
   | `PGDATABASE` | `cra_lending` |
   | `PGUSER` | Your PostgreSQL user: `postgres` on a default Windows install; your Mac login name on a Homebrew install |
   | `PGPASSWORD` | That user's password; blank under Homebrew's default trust authentication |
   | `CENSUS_API_KEY` | Free at https://api.census.gov/data/key_signup.html |
   | `ANTHROPIC_API_KEY` | From https://platform.claude.com; the AI summary step fails without it |

4. Make sure PostgreSQL is running (macOS with Homebrew: for example `brew services start postgresql@18`; on Windows the PostgreSQL service normally starts with the computer), then create the database once:
   - macOS: `createdb cra_lending`
   - Windows: `psql -U postgres -c "CREATE DATABASE cra_lending;"`
5. No downloads are needed. The FFIEC files and the CDFI list are committed in `data/manual/`; Manual downloads above explains how they were obtained.
6. Rebuild the whole database, model and AI summaries with one command:

   `python run_pipeline.py`

   This runs, in order: the FFIEC file check, three extract scripts (FDIC institutions and financials, Summary of Deposits, Census ACS and ZCTA file), the CDFI list check, `etl/transform.py` (writes clean CSVs to `data/clean/`), `etl/load.py` (drops and recreates every table from `sql/schema.sql`, then loads the CSVs), `etl/quality_checks.py` (prints PASS or FAIL with a number for each check), `model/train_model.py` (saves the exploration charts to `docs/figures/`, prints the baseline and model comparison, scores the chosen model on the test rows, saves the model file, and writes the `predictions` table), and `ai/generate_summaries.py` (writes the AI call notes to `ai_summaries`). It stops if any script fails. `data/clean/` and the model file are rebuilt on every run and are not committed. A full run takes about 5 minutes.

   The extract scripts call the FDIC and Census APIs on every run. If an FDIC extract fails with HTTP 429 (too many requests), wait a few minutes before running the pipeline again.
7. **Run the Dashboard:** `streamlit run dashboard/app.py`. It opens in the browser at http://localhost:8501, showing Montana; pick another state in the sidebar. Run the pipeline first so the tables and the model file exist, and keep PostgreSQL running while the dashboard is open. Press Control+C in the terminal to stop it.
8. Optional: `python db_check.py` lists the tables in `cra_lending`.

## AI Usage
Claude (Anthropic), in a claude.ai project chat, provided step-by-step setup guidance (repository, virtual environment, Git), first drafts of the extract and check scripts, `db_check.py`, `sql/schema.sql`, `etl/transform.py`, `etl/load.py`, `etl/quality_checks.py`, `run_pipeline.py` and `model/train_model.py`, drafts of this README, `docs/field_sources.md`, `docs/missing_data.md` and `docs/model_report.md`, and drew `docs/data_flow.png`. Claude tested the Week 8-9 scripts against copies of my raw files before I ran them, and I then reviewed each script with Claude line by line and replaced code that did not match patterns from class with simpler forms, confirming the output did not change. I ran every script on my machine and compared row counts against the sources. Checking the FFIEC files against their specification caught two problems before any data was loaded: a field width the published specification lists incorrectly, and income codes that differ by county size. All code was checked with Ruff and Semgrep before committing. The business question, target variable, table design, reporting years and time split, choice of revised FFIEC files, ACS release, CDFI county-assignment rule and CDFI flags, the decision to use only prior-year bank financials as features, the four derived features, the dollar floor, and the rows dropped are my decisions. For the model, I chose the features to chart (including the county poverty and branch-presence comparison), gradient boosting as a model to compare with a larger variant, dropping `charter_sm` because it duplicates `regulator_fed`, random forest as the final model by its validate score, and the top features reported.

For the dashboard milestone, Claude explained how Streamlit runs and drafted `dashboard/app.py`, `ai/generate_summaries.py`, the `ai_summaries` table, the model-saving lines in `model/train_model.py`, and updates to `run_pipeline.py`, `etl/extract_cdfi_list.py`, `etl/transform.py`, this README, `docs/field_sources.md` and `docs/dashboard_notes.md`. I ran each piece and checked it against the database before committing. My decisions: the dashboard's user and decision; rebuilding Page 1 around the state's top LMI lenders and the state against the nation after a first draft gave the user nothing to act on; separating small-business lending (the CRA lending test) from community development lending in every label; flagging counties with no LMI lending instead of treating their zeros as underperformance; Montana as the coalition footprint and the AI summary state, recorded in `analysis_parameters`; the three-way call rule at one test MAE; rewriting the AI prompt into a call note with dollar figures and, after reading the first run against the data, giving it the predicted dollars and tightening it; the 2025 planner's inputs; choosing several counties at once for CDFIs that lend across county lines; and committing the CDFI list snapshot when its download link stopped working.

For the final milestone, Claude reviewed this README against the assignment's checklist, drafted the Windows setup steps, the `.env` table, the repository layout, `.env.example` and the placeholder files that keep `data/raw/` and `data/clean/` in a fresh clone, and walked me through testing the project from a fresh clone. Claude also drafted plainer dashboard text and the matching AI prompt change. My decisions: rewriting the dashboard for a viewer new to CRA and CDFIs while keeping the page structure, the call rule and the model unchanged; the three approach labels and their definitions, including offering seasoned loans; Montana as the default view; and requiring the AI notes to copy the labels exactly.