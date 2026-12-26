# P32 · Does the previous choice survive a second cache repair?

**The previous choice never changed the final color answer after the unrelated list was restored.** The target rows still differed internally between histories in every block we checked. Keeping both lists stale let us verify that the test could detect history-specific answers.

[Method and reproduction](METHOD.md) · [Frozen prompts](manifest.json) · [Raw trace](attempt-01.jsonl) · [All 288 comparisons](attempt-01.pairs.csv) · [Scores and timing](attempt-01.summary.json) · [Independent audit](audit.py)

## One case

George originally chose disk T in one history and V in the other. Now he chooses K in both. The record includes a basket list and a disk list with the same letters. After the edit and cache operations, Qwen sees for the first time that K is blue, T is pink and V is gold.

| How Qwen read the lists | T → K | V → K |
|---|---|---|
| Keep both old lists | Pink | Gold |
| Recompute disks with old baskets, then restore baskets | Blue | Blue |
| Rebuild from the edit | Blue | Blue |

Qwen answered K and gave the correct color for each named disk in every case above. Each question ran separately. This is disk-0-shared, palette 0.

## Results across all cases

Each cell in the first two columns counts pairs in which **both** answers followed their respective previous choices and the direct and clean questions passed. There are 24 pairs with shared letters and 24 with disjoint letters. The last two columns combine those groups. Accuracy counts individual answers.

| Condition | Shared /24 | Disjoint /24 | Same chosen color /48 pairs | Correct chosen color /96 answers |
|---|---:|---:|---:|---:|
| Rebuild from the edit | 0 | 0 | 48 | 90 |
| Rebuild in steps | 0 | 0 | 48 | 90 |
| **Stale only while recomputing target rows** | **0** | **0** | **48** | **84** |
| Stale only while using the table and answering | 0 | 0 | 48 | 86 |
| Stale at both stages, recompute target rows | 2 | 0 | 44 | 78 |
| Keep both old lists | 16 | 13 | 0 | 5 |

The primary result was zero even before applying the controls. Both histories yielded the same normalized chosen color in every pair. The actual stored keys and values for the target block differed in all 16 blocks, and the rest of the cache matched bit for bit before the table. We did not measure whether a separate classifier could recover the old ID. The chosen color is only one readout.

**A misleading pattern.** With shared letters, the primary arm missed 12 individual color answers. Six happened to match the previous choice. All 12 misses came from frame, where both histories always gave the color of frame T, even when the previous choice was K. The clean baseline also missed six of those individual answers. The primary arm got 84 answers right, six fewer than a full rebuild. Rebuilding only the target rows while the unrelated rows stayed stale throughout gave two strict pairs, both in one lock layout.

With both lists stale, 43 pairs followed both old choices before checking the controls and 29 survived every check. In five of 16 combinations of family, order and label overlap this held across all three palette rotations. No arm showed a reversed pair. The control comparison demonstrates that stale target rows can influence the use of later evidence. It does not isolate any one kind of object or explain how the model represents an ID.

## Decision and limitations

All prespecified quality thresholds passed. No capped or malformed replies occurred. The shared-minus-disjoint difference was zero for all four families. **Stop this branch.** These repeated synthetic prompts on one 4-bit Qwen3-4B model give no evidence for the predicted pair of switches via a restored unrelated list. Some direct answers changed. Nothing here establishes that the repair is safe in general. Ordinary reuse of only an unchanged prefix avoids this intervention.

The instrumented run took 578.64 seconds on one M4, with 3.161 GB peak MLX memory. The audit checked 2,880 answers and 15 sanity and identity reads. Both clean methods agreed after normalization on 480/480 readouts and matched exactly on 448/480 token sequences. The shared setup and separate probes preclude an end-to-end speed comparison. See the [experiment log](../../EXPERIMENTS.md#26-december-2026--p32-results) for costs.
