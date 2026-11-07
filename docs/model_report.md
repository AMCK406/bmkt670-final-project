# Model Report: Predicting a Bank's LMI Lending Share by County

**Target:** `lmi_lending_share`, a bank's small-business loan dollars in a county's low- and moderate-income (LMI) census tracts ÷ all of that bank's small-business loan dollars in that county, inside its Community Reinvestment Act (CRA) assessment area. It runs from 0 to 1 (0.25 = 25%). **One row** = one bank × one county × one year. **Split by time:** learn from 2022 (11,946 rows), choose a model on 2023 (11,278 rows), test once on 2024 (11,278 rows).

**Three terms:** The **CRA** requires federally insured banks to help meet the credit needs of their whole communities, including LMI neighborhoods; each bank designates its assessment areas, and regulators grade its lending inside them. An **LMI tract** is a census tract whose median family income is below 80% of its area's median (the metro area, or the state's rural counties). A county's **poverty rate** is the share of its residents whose family income falls below the federal poverty line, a fixed cutoff that depends on family size; it moves with the number of LMI tracts without being the same measure.

## 1. Exploring the 2022 training rows

<img src="figures/target_histogram.png" width="440">

About 2,300 of the 11,946 rows show a share near 0 and a small cluster sits at exactly 1.0; a 0 can mean the county has no LMI tracts or that the bank made no loans in the ones it has, and this table cannot tell the two apart.

<img src="figures/poverty_vs_share.png" width="440">

Most rows sit in counties with 5% to 20% poverty, and a bank's LMI share tilts upward as county poverty rises, but the link is weak (correlation +0.25, still the strongest of the features) and shares run from 0 to 1 at every poverty level.

<img src="figures/share_by_poverty_and_branch.png" width="440">

The average LMI share climbs from 0.145 in the lowest poverty quartile to between 0.290 and 0.358 in the highest, and having a branch in the county makes almost no difference except in that highest quartile, where banks with no branch there averaged 0.358 (35.8%) against 0.290 (29.0%) for banks with branches.

## 2. Error measure: MAE

The target is a number, so models are scored by mean absolute error (MAE): for each row, the gap between the model's guessed LMI share and the bank's actual LMI share in that county, ignoring whether the guess was high or low, averaged over all rows. An MAE of 0.10 means the guesses miss a bank's actual share by 10 percentage points on average. Lower is better.

## 3. Model comparison (validate rows, 2023)

Every model learned from the 2022 rows only, with fixed random settings so results repeat exactly. The models use 26 of the table's 27 features: whether a bank is a state-chartered Federal Reserve member was left out because it is identical, row for row, to whether the Federal Reserve is the bank's regulator. Gradient boosting was included because it is the most widely used model for business data tables; its default settings are deliberately cautious, so a larger version was also tried.

| Model | Validate MAE | Better than baseline? |
|---|---|---|
| Baseline: the 2022 average share (0.227) for every row | 0.160 | — |
| Linear regression | 0.153 | Yes |
| Random forest | **0.106** | Yes |
| Gradient boosting (default: 100 trees, depth 3) | 0.134 | Yes |
| Gradient boosting (300 trees, depth 5) | 0.116 | Yes |

## 4. Chosen model: random forest

Random forest had the lowest validate MAE, cutting the baseline's average miss by about a third (from 16.0 to 10.6 percentage points). Linear regression barely beat the baseline, so the relationships between these features and a bank's LMI share are mostly curved or work in combination, which tree models capture and a straight line cannot. The larger gradient boosting model closed most of the gap but still trailed.

## 5. Test score vs. validate score

| Random forest (trained once on 2022) | MAE |
|---|---|
| Validate (2023) | 0.106 |
| Test (2024), scored once | 0.115 |

The same fitted forest produced both scores. The test error is 0.9 points higher, which is expected: 2024 is two years past the model's newest data while 2023 was one, and the links between county and bank traits and LMI lending drift over time. On the 2022 rows it learned from, its average miss is only 0.045, which is why only the validate and test errors measure real performance.

## 6. What the model learned

| Rank | Feature | Importance |
|---|---|---|
| 1 | County poverty rate | 0.199 |
| 2 | County median household income | 0.129 |
| 3 | County housing units | 0.104 |
| 4 | County population | 0.099 |
| 5 | The bank's deposits held at its branches in the county | 0.062 |

County traits carry most of what the model relies on. Poverty rate, median household income, housing units and population together account for 0.53 of total importance (0.58 with metro status), while no single bank-wide financial trait, such as size, capital, profitability or loan-to-deposit ratio, reaches 0.05. In 2022, where a bank lent did far more to set its LMI share than what kind of bank it was: shares ran higher in poorer, lower-income and larger counties. For the business question, a bank's raw LMI share says more about its geography than its effort. The model's prediction estimates what banks with similar traits sent to LMI tracts in similar counties, the same county-adjusted peer comparison CRA examiners make, so the gap between actual and predicted is a better starting point for ranking banks than raw share; it is only as good as the model, which still misses by about 11 points on average. Among the bank's own traits, deposits held in the county rank highest, followed by the county's share of the bank's total deposits (0.053). Deposit amounts could reflect a bank's local roots, its deposit pricing, or its business model, such as a sponsor bank holding deposits for fintech partners, and this data cannot separate those. Importance shows which features the model relied on; it gives no direction and proves no cause, and direction comes from the charts above.

## 7. Limits

- **Product and lender coverage:** CRA data reports loans in three size bands but not by product, so business credit cards, lines of credit and commercial real estate loans cannot be told apart, and this project stored only the totals. Nonbank and fintech lending, and business borrowing done on personal credit (common for gig workers and independent contractors), is not in CRA data, which covers only reporting banks.
- **What the target measures:** The mix of one bank's own lending in a county, which says nothing about how much of the county's lending it wins.
- **An unexplained pattern:** Why banks without branches in the poorest counties show higher LMI shares is untested; one possibility is small-dollar lending such as business credit cards, which CRA data counts as small-business loans.
- **Same banks every year:** Part of the model's accuracy may come from learning individual banks' habits, which would make consistent underperformers look normal. Scoring the model on banks it never saw in training (a split by bank) is the next step.
- **One training year:** 2022 is the first year FFIEC classified tract income on 2020 census tracts with the 2016-2020 ACS; earlier years use a different tract map, so adding them would mix two definitions of an LMI tract.
- **Data that would help most:** The share of each county's small businesses located in LMI tracts, the benchmark CRA examiners use, would measure each county's LMI opportunity directly instead of through poverty, income and size. The three loan-size bands already in the FFIEC files would separate small-dollar lending from larger term and real estate loans.