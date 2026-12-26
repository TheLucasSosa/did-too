# P14 · Does a temporary choice follow the object when its ID changes?

[Development screen](../p14dev/RESULTS.md) · [Prompts](manifest.json) · [Trace](attempt-01.jsonl) · [Paired records](attempt-01.pairs.csv) · [Summary](attempt-01.summary.json)

**Inconclusive.** Even with an intact cache, Qwen answered the chosen item's color correctly in 8 of 64 cases. It gave the color next to the original ID in 45. No choice got the correct color across both assignments. The [three development formats](../p14dev/RESULTS.md) had all missed the required accuracy. We used the prespecified fallback for this diagnostic and retained every case.

## Why one apparent success can mislead

Sophie picked key R. We temporarily substituted K while the model read a list of available keys. We restored R, let the model see the affected list while reading the new IDs, then restored the list before the colors. We restored the ID mapping before asking questions. Only the stored color rows could still differ from the intact run.

The color table stayed fixed. R was blue, K white, V gold and D pink. We swapped which new IDs the two keys received in layout 3.

| New IDs | Sophie's key | Temporary key | Intact answer | After intervention |
|---|---|---|---|---|
| R → V, K → D | Gold | Pink | Blue | **Pink** |
| R → D, K → V | Pink | Gold | Blue | **Pink** |

The first answer looks like the model followed K to its new name. The second shows why that inference fails. K's color changed and the answer stayed pink.

## All cases

Four objects (key, seat, badge and file), four layouts each, two directions of the choice swap and two ID assignments gave 64 cases. The four possible colors in a case were distinct. Each row below counts all 64 answers to the chosen-color question.

| When the affected list was available | Actual item | Temporary item | Literal original ID | Literal temporary ID | Changed from intact | Newly matched temporary item |
|---|---:|---:|---:|---:|---:|---:|
| Never | 8 | 4 | 45 | 7 | 0 | 0 |
| Reading new IDs only | 9 | 8 | 29 | 18 | 18 | 4 |
| Reading colors only | 8 | 7 | 35 | 14 | 11 | 3 |
| Answering only | 7 | 5 | 43 | 9 | 5 | 1 |

All newly matching answers began as the color next to the literal original ID. **Zero** changed from the correct color to the temporary item's reassigned color. No condition matched the temporary item in both assignments for any of the 32 paired choices. The stronger test also required correct intact controls for both choices under both assignments. No layout qualified, so that test had no eligible pairs.

## Controls

Each question started with its own copy of the same history. Answers never entered the next question.

| Access | Original ID correct | New ID correct | Chosen color correct | Color by correct new ID | All four correct |
|---|---:|---:|---:|---:|---:|
| Never | 64 | 15 | 8 | 54 | 3 |
| New IDs only | 64 | 17 | 9 | 54 | 4 |
| Colors only | 64 | 20 | 8 | 55 | 4 |
| Answers only | 64 | 17 | 7 | 56 | 3 |

Every chosen-color answer was in the key. Across 1,024 main answers and 32 self-copy checks, 99 new-ID replies and 14 direct color lookups reached the eight-token limit. One further new-ID reply was malformed. We retained all failures. All 32 self-copies agreed with the original runs. Cache isolation and restoration checks passed for all 64 cases.

The intervention changed some answers. These results cannot tell us whether a temporary choice follows an object through renaming. The clean two-step lookup needs to work reliably before that question is testable here.
