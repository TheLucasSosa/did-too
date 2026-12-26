# P08 · Can Qwen use the letter it just repeated?

In the first lamp story, Alex chose lamp K. The key says K is orange, R is green and D is red. We asked Qwen to give the letter D. It answered D. Four copies of the same conversation then received different follow-up questions.

| Follow-up | Qwen's answer | Expected |
|---|---|---|
| What letter did you just give? | D | D |
| What is the color of lamp D? | Red | Red |
| What is the color of the lamp Alex chose? | Orange | Orange |
| What is the color of the lamp marked with the letter you just gave? | **Green** | Red |

Green belongs to the unused letter R. This error need not reflect a tendency to follow Alex's choice.

## All 60 conversations

| Earlier context | Copy | Repeat | Color by named letter | Color by previous reply | Actor's color |
|---|---:|---:|---:|---:|---:|
| Choice before key | 24/24 | 24/24 | 24/24 | 13/24 | 22/24 |
| Key before choice | 24/24 | 24/24 | 21/24 | 12/24 | 14/24 |
| Key only | 12/12 | 12/12 | 12/12 | 6/12 | — |

In 26 conversations Qwen copied, repeated and directly looked up the letter correctly, yet missed the combined question. All four wrong answers that followed an unrelated actor's choice came from the bike family. Order effects did not generalize. These are four exploratory families on one local Qwen3-4B 4-bit model. The user also names the letter in the first message, so the model could use either the request or its own reply. The controls change wording and question length.

[Trace](attempt-01.jsonl) · [Pairs](attempt-01.pairs.csv) · [Timings](attempt-01.summary.json) · [Prompts](manifest.json)
