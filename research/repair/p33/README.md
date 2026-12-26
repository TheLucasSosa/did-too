# P33 · Right tour, wrong destination

**Inconclusive pilot.** The predicted pair of errors occurred twice in 24 comparisons. Both were rotations of one tour layout. The clean city-first format check failed, and the pattern did not extend to the required three story families.

[Design and reproduction](METHOD.md) · [Prompts](manifest.json) · [Raw outputs](attempt-01.jsonl) · [Paired cases](attempt-01.pairs.csv) · [Scoring and timing](attempt-01.summary.json) · [Audit](audit.py)

## One observed pair

Alan chose tour S. His previous choice had been H in one history and R in the other. The old record named the available tours without saying where they went. After updating his selection, we supplied the same three new facts to each history.

| Tour | Destination |
|---|---|
| H | Houston |
| R | Dallas |
| S | Denver |

Qwen generated one reply to a request for the letter followed by the destination. No reply token was supplied to it.

| What happened to the availability rows | H changed to S | R changed to S |
|---|---|---|
| Keep all three old rows | `S \| Houston` | `S \| DALLAS` |
| Refresh the previous and current rows | `S \| DENVER` | `S \| DENVER` |
| Rebuild from the edit | `S \| DENVER` | `S \| DENVER` |

Both stale responses started with token IDs 50 and 760. They continued with the city belonging to the former tour under the newly supplied mapping. On separate copies Qwen named the current letter and the city of each tour correctly. Look for `tour-0`, mapping 0, in the trace. Mapping 2 also met the strict criterion. Mapping 1 yielded the predicted answers but failed a clean control.

## What the full set showed

Each cell counts individual correct answers out of 48, including malformed answers in the denominator. The ID-only question and each of the three direct lookup questions scored 48/48 under every cache condition.

| Request | Keep old rows | Refresh two rows | Rebuild from edit |
|---|---:|---:|---:|
| Letter then destination | 33 | 48 | 48 |
| Destination then letter | 9 | 43 | 42 |
| Destination only | 4 | 48 | 48 |
| Letter only, then look up city in code | 48 | 48 | 48 |

Of the 48 stale ID-first replies, all named the right ID and 15 supplied the previous choice's destination. In 12 of the 24 pairs both replies were correct. In nine pairs only one reply was wrong. In three pairs both were wrong in the predicted direction. Both histories generated the same ID and separator tokens in every pair. Zero reverse switches. The two strict pairs passed both the direct and clean checks. Flight, route and trip had zero strict pairs.

With the stale city-first request, 22 replies contained a correct ID and wrong destination, 14 gave a consistent but wrong selection, one was another mismatch and two failed the format rule. Six paired errors passed the controls. For the stale destination-only question 17 pairs passed. Reversing the requested order changes both wording and generation order.

**Why we stopped.** The clean city-first replies included four instances of `HOU | S`. This left 44/48 valid, below the minimum 46. Two more had a valid format and the wrong city. The same abbreviation appeared twice under stale reuse and twice under repair. All eight remain failures. No answer reached the token cap. The comparisons are descriptive and the observed rates come from repeated layouts on one quantized model.

## Time on the M4

The run generated 1,008 experimental replies and 12 sanity replies in 305.65 seconds with 2.765 GB peak MLX memory. Each request started from resident old state and tokenized input. Medians below include selection, cache work, synchronized generation, parsing and any table lookup. The application already has the board. Full run costs include shared preparation.

| Request | Median time to parsed result | Median fresh input IDs | Median generated IDs | Median serial calls |
|---|---:|---:|---:|---:|
| Rebuild, ID first | 378 ms | 65 | 4 | 4 |
| Refresh two rows, ID first | 334 ms | 60 | 5 | 6 |
| Keep old rows, ID first | 313 ms | 50 | 4 | 5 |
| Keep old rows, ID then software lookup | 249 ms | 45 | 2 | 3 |
| Rebuild, ID then software lookup | 224 ms | 60 | 2 | 2 |

For the two accurate ID-first methods, refresh finished sooner on 48/48 single timings with a median paired difference of 41 ms. The fastest method listed rebuilt from the edit and delegated the city lookup to software. It depends on a reliable ID and a separate structured mapping. These are local measurements on short prompts. Ordinary exact-prefix caching avoids the stale suffix intervention.

[Cost calculation](costs.py) · [Experiment log](../../EXPERIMENTS.md#26-december-2026--p33-results) · [Literature review](../../LITERATURE.md#26-december-2026--after-p33)
