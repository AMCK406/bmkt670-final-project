# Dashboard Notes

## Plan

**Who uses it:** a business-development officer at a coalition of community development financial institutions (CDFIs), mission-driven lenders that seek investment and partnership capital from banks.

**What decision it helps with:** which banks to approach in a given county, and with what offer. A bank that sends a larger share of its small-business lending to low- and moderate-income (LMI) census tracts than the model predicts for its county is an ally, a candidate for co-investment. A bank below its prediction is a prospect, a candidate to buy or participate in CDFI-originated small-business loans in LMI tracts.

**What it measures:** small-business lending only, the part of a bank's Community Reinvestment Act (CRA) lending test that looks at where its loans go. It does not measure community development lending or investment, which CRA exams grade separately.

| Page | Question it answers |
|---|---|
| 1. What happened | In a state, which banks put the most small-business lending into LMI tracts from 2022 to 2024, and which exam tiers lag? |
| 2. How good are the predictions | Can we trust the model's predicted LMI share for a bank in a county, and where does it miss? |
| 3. What should we do | Which banks in a county should we approach, and as an ally or a prospect? |

## AI Feature

`ai/generate_summaries.py` sends Claude Haiku (`claude-haiku-5-5`) one prompt per 2024 Montana bank-county (57 rows; 15 in counties with no LMI lending are skipped) and saves each note to `ai_summaries`. Python sets the recommendation, not the model: ally above prediction by more than the 2024 test MAE (11.5 points), prospect below by more than that, low priority otherwise.

**Prompt**, filled once per row:

> You are writing a call note for a business-development officer at a coalition of community development financial institutions (CDFIs) who is deciding which banks to approach in a county and what to offer them. Write under 50 words. Start with the bank name and the recommendation, then give the dollar figure that supports it. Then state the county poverty rate and this bank's branch count in the county as context, not as causes. For a low-priority row, one sentence is enough. Use only the facts below, copy numbers exactly, and do no math. Do not add information, praise, or the words significant, notably, potentially, or only.
>
> Bank: {bank}, {tier} exam tier. County: {county}. Year: 2024. This bank's small-business lending in this county: {sb_amt} total, {lmi_amt} in LMI census tracts, an LMI share of {actual}. Predicted LMI share for a bank like this in a county like this: {predicted}, which is {predicted_amt} of LMI lending. Gap: {gap_dollars} {above_or_below} the prediction, {times} times the model's typical miss. County poverty rate: {poverty}. This bank's branches in the county: {branches}. Recommendation: {call}.

**What checking found.** The first prompt's notes had real errors: one note corrected itself mid-answer and both versions were saved; several did their own math and garbled it; some read the bank's branch count as the county's; and some added terms not in the facts. I added the predicted dollars as a fact, labeled the branches as the bank's, told the model to copy numbers and do no math, and capped notes at 50 words. Three notes from the final run, checked against the database:

| Note | Facts checked | Match? |
|---|---|---|
| Opportunity Bank, Lewis and Clark (prospect) | $0 LMI vs. $2.5M predicted (14.7%), 1.3× typical miss, poverty 9.5%, 4 branches | Yes |
| Glacier Bank, Lincoln (ally) | $7.7M LMI, $2.1M above the $5.7M predicted, poverty 17.0%, 2 branches | Yes |
| U.S. Bank, Cascade (low priority) | $3.6M total, $1.3M LMI (34.6%), $211K above prediction, poverty 13.5%, 3 branches | Yes |

One quirk remains: a few low-priority notes add "do not approach," stronger than the rule.

**Cost of one run:** 57 calls, about 24,100 input and 6,100 output tokens; at $0.10 and $0.50 per million tokens, about $0.006.

## With More Time

Add the FFIEC census file's tract income levels, so the dashboard can tell a county with no LMI tracts from a bank that made no LMI loans. Today it uses a stand-in (no reporting bank made any LMI loan there in 2022-2024), which keeps 15 of Montana's 72 test rows off the call list.