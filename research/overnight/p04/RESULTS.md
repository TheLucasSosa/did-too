# P04 · Do two answers agree once the model has seen the first one?

Each line counts 48 actor–story cases from the same four families. The two orders reuse the same stories. The key-only swap changes the source letter during the color key and restores it. The question-only swap changes it after the key. The first answer always matched P03. Each second answer came from an actual continuation.

| Swap | First question | Agree separately | Agree in sequence | Both correct | Both follow alternative | Initially conflicting | Conflicts resolved | Resolved correctly |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| None | letter | 46 | 48 | 48 | 0 | 0 | 0 | 0 |
| None | color | 46 | 46 | 46 | 0 | 0 | 0 | 0 |
| Key only | letter | 7 | 6 | 0 | 6 | 41 | 0 | 0 |
| Key only | color | 7 | 11 | 0 | 11 | 41 | 7 | 0 |
| Question only | letter | 8 | 7 | 7 | 0 | 40 | 0 | 0 |
| Question only | color | 8 | 6 | 6 | 0 | 40 | 3 | 3 |

Agreement means the stated letter and color form a row of the printed key. Correctness also requires that row to be the intact story's choice. The conflict count requires two valid isolated answers. Invalid responses remain in the full denominator.

## Changing the earlier answer

Each forced history supplies one of three first-answer tokens and a period before generating the complementary answer. The third option is unused by either intervention. These are controlled continuations, separate from the model’s own first answers.

| Swap | First field supplied | All three followed out of 48 | Third option followed out of 48 |
|---|---|---:|---:|
| Key only | letter | 0 | 0 |
| Key only | color | 0 | 0 |
| Question only | letter | 0 | 1 |
| Question only | color | 0 | 0 |

[Responses](attempt-01.jsonl) · [Pairs](attempt-01.pairs.csv) · [Checks and timing](attempt-01.summary.json)
