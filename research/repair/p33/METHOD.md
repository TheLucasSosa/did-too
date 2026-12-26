# P33 · One booking, two generated fields

[Design and decision rule](../../EXPERIMENTS.md#26-december-2026--p33-proposed-only) · [Before inference](../../EXPERIMENTS.md#26-december-2026--p33-freeze-before-inference) · [Manifest](manifest.json)

## Question

A model can correctly answer a question about an identifier and still use a previous selection when a separate question asks for its destination. P33 asks for both answers in one uninterrupted generation. After predicting the letter, the model reads its own letter and separator before it predicts the city. If two histories have the same corrected input and the same generated prefix, different subsequent cities cannot be explained by seeing different printed letters.

## How the records work

For flight, route, tour and trip, the first identifier in the manifest's letters field is the current selection. The other two are different previous selections. For example, Carlos previously chose flight R or S. His selection is H in both corrected records. The three availability sentences are unchanged. Each position in these sentences has attention keys and values computed using the preceding choice. Reusing them after changing a choice leaves information computed under the old choice accessible to later tokens.

Each record gets three destinations for the first time **after** the edit. Rotating them makes each ID go to every city once. Two permutations of the availability rows exchange the previous selections without moving the current selection. The destination board stays in the same order. This yields six pairs per family and 24 pairs overall.

Every request begins from an isolated copy of the exact common prefix. The revised ID and its delimiter are always recomputed. Dense recomputes everything from there through the question in one call. Stale reuses all three availability rows. Repair recomputes the two rows naming the previous and current IDs, reusing only the third row. The runner combines adjacent fresh spans into one call and verifies every reused span at the same offsets in all 36 layers. Reuse beyond an edit is deliberate here. A cache restricted to a matching prefix does not introduce this mismatch.

## Scoring

Each of the three cache conditions gets seven independent questions for both histories. Two joint requests ask for the ID and destination in opposite orders. One asks for the ID, one asks for the destination of the choice and three ask for individual destinations by ID. No generated field is forced. The software comparison uses the ID-only output and an ordinary lookup in the supplied board. It requires the application to have that mapping.

For a strict paired ID-first error the two replies must start with the correct letter and exactly matching bytes and token IDs through the bar. Each following city must match its own previous selection. Both dense histories have to answer every question correctly. Both tested histories must answer the ID and three named-city questions correctly. All planned pairs remain in the denominator. Reverse-order and city-only controls do not have a common initial ID requirement. The parser allows case and spacing variation and a final period. It requires a listed letter and city for a joint response. All invalid replies and truncated runs count against the relevant rates.

At least 46 of 48 answers per condition and question must be in format. At least 41 of 48 must be correct for every dense or direct control. A failed gate makes the pilot inconclusive. With passing gates, advancing the primary hypothesis requires at least one strict pair in at least three story families. These are repeated layouts of four synthetic scenarios on one quantized reader. The screening rule gives no calibrated population estimate.

## Reproduction

Use the [repository setup and verification commands](../../README.md#verify-the-records). The [manifest](manifest.json) contains the prompts, token IDs, assignments and request order. The [runner](run.py) regenerates the inputs and records the source hashes. The [scorer](score.py) writes summaries and paired cases. The [audit](audit.py) independently reconstructs the results from saved tokens. The runner checks the transient cache tensors in memory.

From the repository root, with the pinned environment and local model, use a new output name for each fresh run.

```sh
python research/reproduce.py p33 --out runs/local/p33.jsonl
```

For an offline recount with the matching tokenizer and no inference, run

```sh
python research/verify.py --tokenizer .model
```


For per-request costs from the saved trace, run

```sh
python3 research/repair/p33/costs.py attempt-01.jsonl
```
