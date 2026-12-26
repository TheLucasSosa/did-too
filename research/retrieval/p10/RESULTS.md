# P10 · When does a list with no colors change a color answer?

Anne chose book T. Book L is blue, T is brown and R is white. Just before the colors, a short list says each book is available. Each time, Qwen sees the same final question about the book Anne chose.

We changed one entry in the model's memory while it read each section. It had L during the availability list, R during the colors and T at the question. The separator after the choice stayed fixed to T.

| Availability list | Color Qwen gave | Which choice does that fit? |
|---|---|---|
| Books T, R, L | Blue | L during availability |
| Mats K, P, D | White | R during colors |

In both cases it gave **T** for the letter and **brown** for the color when the question directly named T. Those questions went to separate copies of the cache.

## All 24 matched cases per condition

| What the early list shared with the color key | Early choice | Choice during colors | Final choice | Outside key | Early choice with all controls |
|---|---:|---:|---:|---:|---:|
| Noun and letters | 21 | 0 | 0 | 3 | 20 |
| Letters alone | 7 | 10 | 2 | 5 | 7 |
| Noun alone | 0 | 23 | 1 | 0 | 0 |
| Neither | 0 | 24 | 0 | 0 | 0 |
| Noun and letters, three different sizes | 23 | 1 | 0 | 0 | 21 |
| Noun and letters, separator also changed | 24 | 0 | 0 | 0 | 23 |

Changing just three letter IDs in the first list, leaving the noun alone, removed all 21 early choices. With both repeated, the book, pen, toy and jar stories showed 5, 4, 6 and 6 early choices out of six. Across the 72 intact histories, both the letter and the color were always right. The failures in the first two rows include three capped replies and five letter answers to color questions. All count as misses.

The list could influence how Qwen stores the color key or the model could refer to the list while answering. P10 alone cannot separate those paths. All counts come from four exploratory stories, each with six assignments of the three letters to the three stages.

[Trace](attempt-01.jsonl) · [Raw pairs](attempt-01.pairs.csv) · [Costs and contrasts](attempt-01.summary.json) · [Prompts](manifest.json) · [Recount](verify.py)
