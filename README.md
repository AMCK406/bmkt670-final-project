# Predicting In-Assessment-Area LMI Small-Business Lending by Bank and County

## Business Question
In the counties where a CDFI coalition works, which banks that carry a community development examination obligation are lending most heavily in low- and moderate-income (LMI) tracts, and which are underperforming what their market supports?

## Target Variable
`lmi_lending_share`: the share of a bank's small-business loan dollars, in a given county inside its CRA assessment area and reporting year, originated in low- or moderate-income census tracts. Continuous, bounded 0 to 1.

## Prediction Unit
One row in my ML feature table = one bank × county × reporting year, restricted to counties inside the bank's CRA assessment area.

## Data Sources
Reporting years 2022 to 2024.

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

## Method Notes
- **How the target is built.** Inside-area dollars come from D1-1 income rows that carry a numbered assessment area. Small counties (under 500,000 people) report LMI as income codes 101 + 102; large counties report 10-point income brackets, where LMI is codes 001 to 008. The Week 5 proposal planned to use the Report Level 50 total instead; checking the 2024 file showed that row exists only where a bank lent both inside and outside its area in the same county (144 bank-counties), so it cannot serve as the general source. Details are in `docs/field_sources.md`.
- **Inclusion rule.** A bank-county-year row is excluded from modeling only if it has fewer than 20 loans and its dollars fall below a floor calibrated next week; excluded rows are flagged, not deleted.
- **Known limitations.** The CDFI list is a 2026 snapshot applied to all years; ACS values are 2016-2020 estimates in 2020 dollars; CRA data covers banks that report CRA lending, mostly large institutions.

## How to Run
1. Create and activate a virtual environment: `python3.11 -m venv .venv`, then `source .venv/bin/activate`
2. Install packages: `pip install -r requirements.txt`
3. Create a `.env` file with `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`, `PGPASSWORD` and `CENSUS_API_KEY` (free at https://api.census.gov/data/key_signup.html). `PGPASSWORD` is blank on the development machine because local PostgreSQL (Homebrew, macOS) uses trust authentication; set it if your PostgreSQL requires a password.
4. Pull the data:
   - Download the FFIEC files by hand (see Manual downloads), then check them: `python etl/check_ffiec_files.py`
   - `python etl/extract_fdic_bankfind.py`
   - `python etl/extract_fdic_sod.py`
   - `python etl/extract_census_acs.py`
   - `python etl/extract_cdfi_list.py`
5. Build the database: `createdb cra_lending`, then `psql -d cra_lending -f sql/schema.sql`
6. Confirm it worked: `python db_check.py` (should print all table names)

## AI Usage
Claude (Anthropic), in a claude.ai project chat, provided step-by-step setup guidance (repository, virtual environment, Git), first drafts of the extract and check scripts, `db_check.py` and `sql/schema.sql`, drafts of this README and `docs/field_sources.md`, and drew `docs/data_flow.png`. I ran every script on my machine and compared row counts against the sources, and Claude tested scripts against the live FDIC, Census and CDFI Fund sources before handing them over. Checking the FFIEC files against their specification caught two problems before any data was loaded: a field width the published specification lists incorrectly, and income codes that differ by county size. All code was checked with Ruff and Semgrep before committing. The business question, target variable, table design, reporting years, choice of revised FFIEC files, ACS release, CDFI county-assignment rule and CDFI flags are my decisions.