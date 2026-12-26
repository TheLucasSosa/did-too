# P09 · Three chances to change one choice

A card has a letter, a size and a color. We briefly changed one position in Qwen's memory, the letter in “Lucy chose card H.” We tried to make each question pick up the letter that was present when the relevant information arrived.

| When Qwen read this part | Choice in memory | Value predicted for that question | Actual answer |
|---|---|---|---|
| Sizes | T | Large | Large |
| Colors | M | Green | **White** |
| Questions | H | H | H |

White was T's color. At the time Qwen had T as its choice, **no colors had appeared yet**. Separate copies given “What is the color of card H?” and “What is the size of card H?” correctly answered pink and small. All three intact stories worked. This example illustrates the failed prediction. Each question was asked independently.

## All 48 cases with three different choices

| First list | Color followed first choice | Size followed first choice | Both followed it | Letter followed final choice |
|---|---:|---:|---:|---:|
| Color | 24/24 | 17/24 | 17/24 | 23/24 |
| Size | 21/24 | 19/24 | 16/24 | 23/24 |

The original prediction matched only 3/48 cases. None passed the full set of checks. Intact size lookup succeeded in 19/24 cases. Those baseline errors limit interpretation.

The pattern above emerged after looking at the results. The first list also included the punctuation immediately following the choice. [P10](../p10/RESULTS.md) isolates that potential confound and tests whether the first list needs to contain useful information.

[Trace](attempt-01.jsonl) · [Paired schedules](attempt-01.pairs.csv) · [All 216 schedules and costs](attempt-01.summary.json) · [Prompts](manifest.json)
