# Order, distance and renaming · P13–P15

26 December 2026 · Exploratory runs on Qwen3-4B, 4-bit, one Apple M4

[Replay the 48 comparisons offline](p13/attempt-01.html) · [P13 results](p13/RESULTS.md) · [P14 development](p14dev/RESULTS.md) · [P14 results](p14/RESULTS.md) · [Timings](../COSTS.md)

A model stores a record of each token as it reads. Restoring the record for an earlier word can leave traces of that word in later records. We changed a choice only while Qwen read a list of available items, then restored the choice. We controlled exactly when Qwen could use the affected list. Each question ran on a separate copy.

**P13.** When the list was accessible only while reading the color table, Qwen later answered with the temporary choice's color 86/144 times. When it was accessible only while answering, the count was 3/144. With unrelated letters in the list, it was 0/144. The original letter stayed readable throughout. Moving the temporary fact to the middle increased matches from 25 to 37 in 48 comparisons with the correct row fixed. All four stories contributed. The same stories recur in multiple layouts, so these comparisons do not represent 48 independent stories.

**P14.** We gave every item a new ID between the list and the color table. A model following the same item would have to change its color answer when we swapped the assignments. None of the 32 pairs followed the temporary item across both assignments. Even with an intact cache the model often read the original ID directly from the color key. This leaves the identity question open.

[Original design and position audit](DESIGN.md)

## P15 · Is the middle special when both facts are adjacent?

Qwen read a choice, then a list of five available items, then a table of their colors. We temporarily switched the choice while Qwen read the list and restored it before any colors appeared. We varied when the model could see the affected list. We used a fresh copy for each question.

| What Qwen could use | Temporary color | Correct letter | Correct color when asked by letter |
|---|---:|---:|---:|
| Intact history | 1/160 | 160/160 | 160/160 |
| Affected list only while reading the colors | **93/160** | 160/160 | 151/160 |
| Affected list only while answering | 2/160 | 160/160 | 159/160 |
| Unrelated list, intact | 2/160 | 160/160 | 160/160 |
| Affected unrelated list only while reading colors | 2/160 | 160/160 | 160/160 |

When we required both intact choices and the direct questions to work, 84 vs 1 temporary-color matches remained in the two timing conditions. The sole capped answer counts as a miss.

**The timing effect repeated. The center effect missed its threshold.** With the real item held at row 2 or 4, the temporary color won 23/40 times in the middle vs 18/40 at the adjacent edge. Seven gains, two losses. Three of five stories showed an increase. Our rule required four. The average change in the model's preference for the temporary color had opposite signs in the mirror layouts. We are setting the center hypothesis aside.

[Frozen prompts](p15/manifest.json) · [Trace](p15/attempt-01.jsonl) · [Paired data](p15/attempt-01.pairs.csv) · [Summary](p15/attempt-01.summary.json) · [Costs](../COSTS.md)
