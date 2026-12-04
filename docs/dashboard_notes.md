# Dashboard Notes

## Plan

**Who uses it:** a business-development officer at a coalition of community development financial institutions (CDFIs), mission-driven lenders that seek investment and partnership capital from banks.

**What decision it helps with:** which banks to approach in a given county, and with what offer. The model estimates each bank's expected share of small-business lending in low- and moderate-income (LMI) census tracts for its county. A bank more than the model's typical miss above that share is "Already lending more: co-invest," a partner for co-investment. A bank more than the typical miss below it is "Lending less: offer loans to buy," a candidate to buy seasoned CDFI-originated LMI small-business loans or join new ones. A bank within the typical miss is "In line with its market" and gets the standard pitch. The dashboard covers small-business lending only, not community development lending or investment.

| Page | Question it answers |
|---|---|
| 1. What happened | In a state, which banks put the most small-business lending into LMI tracts from 2022 to 2024, and how does the state's LMI share compare with the nation's? |
| 2. How good are the predictions | Can we trust the model's expected LMI share for a bank in a county, and where does it miss? |
| 3. What should we do | Which banks in a county should we approach, and with what offer? |

## AI Feature

`ai/generate_summaries.py` sends Claude Haiku (`claude-haiku-5-5`) one prompt per 2024 Montana bank-county (57 rows; 15 in counties with no LMI lending are skipped) and saves each note to `ai_summaries`. Python sets the suggested approach from the gap and the 2024 test MAE (11.5 points); the model only writes it up.

**Prompt**, filled once per row:

> You are writing a call note for a business-development officer at a coalition of community development financial institutions (CDFIs) who is deciding which banks to approach in a county and what to offer them. Write under 50 words. Start with the bank name, then copy the recommendation's label exactly as written (the words before the first period). Then give the dollar figure that supports it, comparing dollars with dollars and shares with shares. Then state the county poverty rate and this bank's branch count in the county as context, not as causes. For a low-priority row, one sentence is enough. Use only the facts below, copy numbers exactly, and do no math. Do not add information, praise, or the words significant, notably, potentially, or only.
>
> Bank: {bank}, {tier} exam tier. County: {county}. Year: 2024. This bank's small-business lending in this county: {sb_amt} total, {lmi_amt} in low- and moderate-income (LMI) census tracts, an LMI share of {actual}. Predicted LMI share for a bank like this in a county like this: {predicted}, which is {predicted_amt} of LMI lending. Gap: {gap_dollars} {above_or_below} the prediction, {times} times the model's typical miss. County poverty rate: {poverty}. This bank's branches in the county: {branches}. Recommendation: {call}.

**What checking found.** The first prompt's notes had errors: one corrected itself mid-answer, several did their own math and garbled it, some read the bank's branch count as the county's, and some added terms not in the facts. I gave the model the predicted dollars, labeled the branches as the bank's, told it to copy numbers and do no math, and capped notes at 50 words. When the dashboard labels changed (Dec 3), the notes paraphrased the new labels ("Prioritize," "Co-invest") and two compared a share with a dollar figure, so the prompt now tells the model to copy the label exactly and compare like with like. Three final-run notes, checked against the database:

| Note | Facts checked | Match? |
|---|---|---|
| Opportunity Bank, Lewis and Clark (lending less) | $0 LMI vs. $2.5M expected; 0.0% vs. 14.7% share; poverty 9.5%; 4 branches | Yes |
| Glacier Bank, Lincoln (lending more) | $7.7M of $9.9M (78.4%) vs. $5.7M (57.2%) expected; $2.1M gap; poverty 17.0%; 2 branches | Yes |
| U.S. Bank, Cascade (in line) | $1.3M LMI, 34.6% vs. 28.8% expected; $211K gap; poverty 13.5%; 3 branches | Yes |

**Cost of one run:** 57 calls, about 26,700 input and 6,200 output tokens; at $0.10 and $0.50 per million tokens, about $0.006.

## With More Time

Add the FFIEC census file's tract income levels to tell a county with no LMI tracts from a bank that made no LMI loans; the current stand-in keeps 15 of Montana's 72 test rows off the call list.