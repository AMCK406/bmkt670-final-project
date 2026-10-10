# Predicting In-Assessment-Area LMI Small-Business Lending by Bank and County

## Business Question
In the counties where a CDFI coalition works, which banks that carry a community development examination obligation are lending most heavily in low- and moderate-income (LMI) tracts, and which are underperforming what their market supports?

## Target Variable
`lmi_lending_share`: the share of a bank's small-business loan dollars, in a given county inside its CRA assessment area and reporting year, originated in low- or moderate-income census tracts. Continuous, bounded 0 to 1.

## Prediction Unit
One row in my ML feature table = one bank × county × reporting year, restricted to counties inside the bank's CRA assessment area.

## Data Sources
| Source | What it provides | Access |
|---|---|---|
| FFIEC CRA Disclosure flat files (Table D1-1) | Small-business loan originations by bank, county and census-tract income group, with assessment-area report levels; builds the target variable | Flat-file download, published annually (ffiec.gov) |
| FDIC BankFind Suite API | Bank identity and financials: total assets (sets exam tier), net loans and leases, total deposits, equity capital, net income, return on assets, charter class, primary federal regulator, RSSD ID | Public REST API (api.fdic.gov); no key required |
| FDIC Summary of Deposits | Branch locations and deposits by county; measures each bank's physical presence in a county | Annual download (FDIC) |
| U.S. Census Bureau American Community Survey, 5-year estimates | County median household income, poverty rate, population, housing units | Public API (api.census.gov); no key required at this volume |
| CDFI Fund certified CDFI list | Certified CDFIs by headquarters county, for partnership density | Download (CDFI Fund) |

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

## How to Run
1. Create and activate a virtual environment: `python3.11 -m venv .venv`, then `source .venv/bin/activate`
2. Install packages: `pip install -r requirements.txt`
3. Create a `.env` file with database settings: `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`, `PGPASSWORD`. No API keys are required. `PGPASSWORD` is blank on the development machine because local PostgreSQL (Homebrew, macOS) uses trust authentication; set it if your PostgreSQL requires a password.
4. Pull the data: run each script in `etl/` (e.g., `python etl/extract_fdic_bankfind.py`)
5. Build the database: `createdb cra_lending`, then `psql -d cra_lending -f sql/schema.sql`
6. Confirm it worked: `python db_check.py` (should print all table names)

## AI Usage
Claude (Anthropic), in a claude.ai project chat, provided step-by-step setup guidance (repository, virtual environment, Git) and first drafts of routine code (extract scripts, `db_check.py`) and this README. I reviewed, ran and tested each piece, and checked code with Semgrep and Ruff before committing. The business question, target variable, table design and feature choices are mine, from my Week 5 proposal.