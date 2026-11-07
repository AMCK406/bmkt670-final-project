# Model Report: Predicting a Bank's LMI Lending Share by County

**Target:** `lmi_lending_share`, a bank's small-business loan dollars in a county's low- and moderate-income (LMI) census tracts ÷ all its small-business loan dollars in that county, inside its Community Reinvestment Act (CRA) assessment area (0 to 1; 0.25 = 25%). **One row** = one bank × county × year. **Split by time:** learn from 2022 (11,946 rows), choose a model on 2023 (11,278), test once on 2024 (11,278).

**Terms:** The **CRA** requires insured banks to help meet the credit needs of their whole communities; regulators grade each bank's lending inside the assessment areas it designates. An **LMI tract** is a census tract whose median family income is below 80% of its area's median. A county's **poverty rate** is the share of its residents whose family income falls below the federal poverty line, one fixed national cutoff. Poorer counties usually contain more LMI tracts, but the two are measured differently: poverty compares people to a national line, while LMI rates each tract against its own area's median.

## 1. Exploring the 2022 training rows

<img src="figures/target_histogram.png" width="410"> <img src="figures/poverty_vs_share.png" width="410">

- **Left:** About 2,300 of the 11,946 rows show a share near 0 and a small cluster sits at 1.0; a 0 can mean the county has no LMI tracts or that the bank made no loans in the ones it has, and this table cannot tell which.
- **Right:** Most rows sit in counties with 5% to 20% poverty, and shares tilt upward as poverty rises, but weakly (correlation +0.25, still the strongest feature), with shares from 0 to 1 at every poverty level.

<img src="figures/share_by_poverty_and_branch.png" width="410">

The average share climbs from 0.145 in the lowest poverty quartile to 0.290 to 0.358 in the highest, and branch presence matters only there: banks with no branch in the county averaged 0.358 (35.8%) against 0.290 (29.0%) for banks with branches.

## 2. Error measure: MAE

Models are scored by mean absolute error (MAE): the gap between each guessed and actual LMI share, ignoring whether the guess was high or low, averaged over all rows. An MAE of 0.10 means the guesses miss a bank's actual share by 10 percentage points on average; lower is better.

## 3. Model comparison (validate rows, 2023)

Every model learned from 2022 only, with fixed random settings, on 26 of the table's 27 features (whether a bank is a state-chartered Federal Reserve member was dropped because it is identical to having the Federal Reserve as its regulator). Gradient boosting, the most widely used model for business data tables, was also tried at a larger size because its default settings are cautious.

| Model | Validate MAE | Better than baseline? |
|---|---|---|
| Baseline: the 2022 average share (0.227) for every row | 0.160 | — |
| Linear regression | 0.153 | Yes |
| Random forest | **0.106** | Yes |
| Gradient boosting (default: 100 trees, depth 3) | 0.134 | Yes |
| Gradient boosting (300 trees, depth 5) | 0.116 | Yes |

## 4. Chosen model: random forest

Random forest had the lowest validate MAE, cutting the baseline's average miss by about a third (from 16.0 to 10.6 percentage points). Linear regression barely beat the baseline, so the relationships are mostly curved or work in combination, which tree models capture and a straight line cannot.

## 5. Test score vs. validate score

| Random forest (trained once on 2022) | MAE |
|---|---|
| Validate (2023) | 0.106 |
| Test (2024), scored once | 0.115 |

The same fitted forest produced both scores. The test error is 0.9 points higher, as expected for data two years past the training year instead of one. On the 2022 rows it learned from, its miss is only 0.045, so only the validate and test errors show real performance.

## 6. What the model learned

| Rank | Feature | Importance |
|---|---|---|
| 1 | County poverty rate | 0.199 |
| 2 | County median household income | 0.129 |
| 3 | County housing units | 0.104 |
| 4 | County population | 0.099 |
| 5 | The bank's deposits held at its branches in the county | 0.062 |

County traits carry most of what the model relies on: the four above total 0.53 of importance (0.58 with metro status), and no bank-wide financial trait (size, capital, profitability, loan-to-deposit ratio) reaches 0.05. Where a bank lent did far more to set its LMI share than what kind of bank it was, so a raw share says more about geography than effort. The prediction estimates what similar banks sent to LMI tracts in similar counties, the county-adjusted peer comparison CRA examiners make, so actual minus predicted is a better starting point for ranking banks, within the model's 11-point average miss. Deposits held in the county, the top bank trait, could reflect local roots, deposit pricing, or a business model such as sponsor banking for fintechs, and this data cannot separate them. Importance shows what the model relied on; direction comes from the charts, and neither proves cause.

## 7. Limits

- **Product and lender coverage:** CRA data reports three loan-size bands but no product type, so business credit cards, credit lines and commercial real estate loans cannot be separated, and this project stored only the totals. Nonbank and fintech lending, and business borrowing on personal credit (common for gig workers), are absent.
- **What the target measures:** Each bank's own lending mix in a county, with nothing on its share of the county's lending.
- **An unexplained pattern:** Higher LMI shares among branchless banks in the poorest counties are untested; small-dollar lending such as business credit cards is one possibility.
- **Same banks every year:** The model may partly learn individual banks' habits, which would make consistent underperformers look normal; scoring it on banks held out of training is the next step.
- **One training year:** 2022 is the first year FFIEC classified tracts on 2020 census boundaries with 2016-2020 ACS income; earlier years use a different tract map.
- **Data that would help most:** Each county's share of small businesses in LMI tracts (the benchmark CRA examiners use), and the loan-size bands already in the FFIEC files.