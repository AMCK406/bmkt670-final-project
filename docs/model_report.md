# Model Report: Bank LMI Lending Share by County

**Target:** `lmi_lending_share`, a bank's small-business loan dollars in a county's low- and moderate-income (LMI) census tracts ÷ all its small-business loan dollars in that county, inside its Community Reinvestment Act (CRA) assessment area (0 to 1; 0.25 = 25%). **One row** = one bank × county × year. **Split by time:** learn from 2022 (11,946 rows), choose a model on 2023 (11,278), test once on 2024 (11,278).

**Terms:** The **CRA** requires insured banks to help meet the credit needs of their whole communities; regulators grade lending inside each bank's designated assessment areas. An **LMI tract** has a median family income below 80% of its area's median; a county's **poverty rate**, the share of residents below the federal poverty line, is a related but separate measure.

## 1. Exploring the 2022 training rows

<img src="figures/target_histogram.png" width="410"> <img src="figures/poverty_vs_share.png" width="410">

- **Left:** About 2,300 of 11,946 rows sit near 0 and a few at 1.0; a 0 means the county has no LMI tracts or the bank made no loans in them, and this table cannot tell which.
- **Right:** Most rows sit in counties with 5% to 20% poverty; shares tilt upward with poverty, but weakly (correlation +0.25, still the strongest feature).

<img src="figures/share_by_poverty_and_branch.png" width="410" align="right">

The average share climbs from 0.145 in the lowest poverty quartile to 0.290 to 0.358 in the highest. Branch presence matters only there: banks with no branch in the county averaged 0.358 against 0.290 for banks with branches.

## 2. Error measure: MAE

The target is a number, so models are scored by mean absolute error (MAE): the gap between each guessed and actual LMI share, ignoring direction, averaged over all rows. An MAE of 0.10 means guesses miss by 10 percentage points on average; lower is better.

## 3. Model comparison (validate rows, 2023)

All models learned from 2022, the first year on 2020 census tracts, using 26 features (Fed membership was dropped as identical to Fed regulation). Gradient boosting, common in business analytics, was also tried larger.

| Model | Validate MAE | Better than baseline? |
|---|---|---|
| Baseline: the 2022 average share (0.227) for every row | 0.160 | — |
| Linear regression | 0.153 | Yes |
| Random forest | **0.106** | Yes |
| Gradient boosting (default: 100 trees, depth 3) | 0.134 | Yes |
| Gradient boosting (300 trees, depth 5) | 0.116 | Yes |

## 4. Chosen model: random forest

Random forest had the lowest validate MAE, a third below the baseline. Linear regression barely beat the baseline, so the relationships are mostly curved or combined, which trees capture.

## 5. Test score vs. validate score

The same forest, trained once on 2022, scored **0.106** on 2023 (validate) and **0.115** on 2024 (test, scored once), a small slip two years past its training data. Its 0.045 miss on the 2022 rows it learned from shows why only validate and test measure real performance.

## 6. What the model learned

| Rank | Feature | Importance |
|---|---|---|
| 1 | County poverty rate | 0.199 |
| 2 | County median household income | 0.129 |
| 3 | County housing units | 0.104 |
| 4 | County population | 0.099 |
| 5 | The bank's deposits held at its branches in the county | 0.062 |

The four county traits total 0.53 of importance; no bank-wide financial trait (size, capital, profitability, lending appetite) reaches 0.05. A bank's LMI share mostly reflects where it lends, so actual minus predicted, a county-adjusted peer comparison like the one CRA examiners make, is a better starting point for ranking banks than raw share. Deposits in the county could reflect local roots, deposit pricing or fintech sponsorship. Importance shows reliance; the charts show direction, and neither shows cause.

## 7. Limits

- **Product and lender coverage:** CRA data has loan-size bands but no product type, and it omits nonbank, fintech and personal-credit borrowing (common for gig workers). The target is each bank's own lending mix and ignores its share of the county's lending.
- **An unexplained pattern:** Branchless banks' higher shares in the poorest counties are untested; credit cards are one possibility.
- **Same banks every year:** The model may learn individual banks' habits, masking steady underperformers; a split by bank is the next step.
- **Data that would help most:** Each county's share of small businesses in LMI tracts (the examiners' benchmark), and the size bands already in the FFIEC files.