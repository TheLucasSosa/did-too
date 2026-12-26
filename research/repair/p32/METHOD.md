# P32 · Following a previous choice through a refreshed list

This is a development pilot on one quantized model. [Design and advance rule](../../EXPERIMENTS.md#26-december-2026--p32-proposal-only) · [Prior work](../../LITERATURE.md#26-december-2026--implementation-check-for-p32)

## What changes

In the disk story George now chooses disk K. In one history he previously chose T. In the other he previously chose V. Both records include a list of available baskets followed by a list of available disks. At that point no item has a color.

As Qwen reads a row it stores a key and a value at each token in each layer. It can attend to earlier rows while computing these entries. The same sentence about a basket can therefore have different stored values depending on which disk George chose earlier. To test the effect on a second row we can give the model an old version of the baskets while it processes the disks, then restore the baskets completely.

Each request ends with a new color table and a question. A copy of the same pre-color state goes to each question. One asks for the chosen ID, three ask for individual colors and one asks for the chosen color. All three colors rotate through all three positions, with a fresh copy for every assignment. No reply becomes part of any other question.

## Conditions

Every condition uses the new selector and the same final text within a given pair. Only the stored states and the segmentation of computation may differ. The unrelated list is always first except in one separate implementation check.

| Trace arm | How the target list was computed | Unrelated list visible for colors and question |
|---|---|---|
| dense | Rebuild from the edit through the question in one call | Corrected |
| clean | Rebuild each block in order | Corrected |
| **early** | Recompute after the edit with the old unrelated list | **Corrected** |
| late | Recompute after the edit with the corrected unrelated list | Old |
| both | Recompute after the edit with the old unrelated list | Old |
| reuse | Retain the original target rows, computed before the edit | Old |

**Early** is the primary intervention. At the moment before colors, only the target rows can differ between the two histories. **Late** exposes the unrelated rows during both color processing and answering. It cannot distinguish between those two stages. **Both** represents recomputing only the target list. **Reuse** checks whether retaining genuinely old target rows produces the predicted error at all.

## Reading the scores

One strict success requires both answers to give the newly assigned color of their own previous ID. Both sets of direct checks and both clean baselines for both histories must also be correct. A single wrong answer, a correct ID with an arbitrary wrong color, or the same wrong color in both histories fails this criterion. All planned pairs stay in the denominator.

Compare that count when baskets and disks use the same letters with the count when they use disjoint letters. Within each story we also switch the order of the two alternatives in the first list. The unit for the advance rule is the story. The three palettes and two orders are repeated observations. The story families reuse a sentence frame, two noun pairings and two letter sets. Four families cannot support a precise population estimate.

## Reproduction

Use the [repository setup and verification commands](../../README.md#verify-the-records). The [manifest](manifest.json) contains the prompts, token IDs, assignments and request order. The [runner](run.py) regenerates the inputs and records the source hashes. The [scorer](score.py) writes summaries and paired cases. The [audit](audit.py) independently reconstructs the results from saved tokens. The runner checks the transient cache tensors in memory.

From the repository root, with the pinned environment and local model, use a new output name for each fresh run.

```sh
python research/reproduce.py p32 --out runs/local/p32.jsonl
```

For an offline recount with the matching tokenizer and no inference, run

```sh
python research/verify.py --tokenizer .model
```
