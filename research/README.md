# How can a corrected choice produce an outdated answer?

Mark changed his choice from wheel R to wheel X. We kept the model's old record of five lines saying which wheels were available. **Only then** did we supply the colors. The new text said X was brown and R was gray.

On separate copies of that history, Qwen correctly reported X, brown for X and gray for R. Asked what color Mark chose, it answered **gray**. The old availability list contained no colors. Its stored state could still influence which later fact the model used.

[Inspect Mark's record](repair/p28/manifest.json) · [Compare the answers](repair/p28/attempt-01.pairs.csv) · [Read the full experiment](repair/README.md#p28--timing-one-generation-after-the-edit)

## What changed the answer?

In P28, the edit replaced the old choice in the prompt. We compared three ways of processing the unchanged lines after it, using a resident cache and pretokenized inputs on one Apple M4.

| Treatment of the five lines | Chosen color correct | Median time through stop |
|---|---:|---:|
| Reuse all five from the old record | 10/48 | 270 ms |
| Refresh the lines for the old and new choices | 48/48 | 293 ms |
| Rebuild everything from the edit in one prompt call | 48/48 | 333 ms |

The two-row repair finished sooner than the full rebuild in 46 cases. The median of the paired savings was 37 ms. It used more calls but processed 15 fewer fresh input tokens. In [P29](repair/README.md#p29--which-part-of-the-row-matters), refreshing only the letters was slower than refreshing both rows and missed one answer.

In [P31](repair/README.md#p31--can-an-unrelated-object-with-the-same-letter-carry-the-error), a list of **different objects with the same letters** still produced 12 old-color answers. With disjoint letters there were none. This is a reason to test the consequences of an edit as well as direct recall.

These 48 layouts reuse four synthetic stories and one quantized Qwen3-4B model. The experiments deliberately reuse state beyond a changed token. Ordinary caching restricted to an identical prefix avoids this mismatch. Other wordings failed controls, including [P30](repair/README.md#p30--move-the-letter-without-changing-any-other-facts). The timings describe this implementation, with no claim of a general serving speedup.

## What survived a second test?

In [P32](repair/p32/README.md), two previous choices led to the same corrected prompt. After restoring an unrelated list, the freshly computed rows still differed internally, but the chosen color was identical across the two histories in all 48 pairs.

In [P33](repair/p33/README.md), Qwen generated a tour ID and its destination in one reply. Two pairs produced the correct ID followed by each former tour’s destination. Both came from one layout, and a clean format check failed. We kept the pilot inconclusive.

## Explore by question

| Experiments | Question | Recorded examples |
|---|---|---|
| [P01–P07 · Reference](reference/README.md) | Does “did too” carry an older choice? | [P03 replay](reference/p03/results.html) |
| [P08–P12 · Retrieval](retrieval/README.md) | Does the earlier choice matter while reading or answering? | [P11 replay](retrieval/p11/attempt-01.html) |
| [P13–P15 · Ordering](ordering/README.md) | Can position, distance or renaming explain the effect? | [P13 replay](ordering/p13/attempt-01.html) |
| [P16–P23 · Binding](binding/README.md) | Can a choice transfer between tables that share no colors? | [P20 cases](binding/p20/attempt-01.pairs.csv) |
| [P24–P31 · Repair](repair/README.md) | Which entries need refreshing after an edit? | [P31 cases](repair/p31/attempt-01.pairs.csv) |
| [P32 · Restored lists](repair/p32/README.md) | Do different stored states change the answer? | [P32 replay](repair/p32/choice-history.html) |
| [P33 · Joint answers](repair/p33/README.md) | Can a correct ID precede the wrong city? | [P33 cases](repair/p33/attempt-01.pairs.csv) |

Download the HTML replays and open them locally. Each experiment folder contains the frozen prompts, runners, raw event logs, answer comparisons and summaries. P14 includes a separate development run. P01 and P18 retain failed first attempts.

[Experiment log](EXPERIMENTS.md) · [Measured costs](COSTS.md) · [Literature review](LITERATURE.md) · [Search record](SEARCHES.md)

## Verify the records

From the repository root, Python 3.11+ can check the saved traces, source hashes, token counts, repeated answers and recorded failures without downloads or inference.

```sh
python3 research/verify.py
python3 research/costs.py
```

For a full recount, follow the [environment setup](../README.md#run-the-actual-model-on-apple-silicon) through `python fetch.py`. The following command uses the local tokenizer to rerun the scoring code, compare all case tables and summaries, and execute the independent checks. It does not load model weights.

```sh
python research/verify.py --tokenizer .model
```

## Reproduce one experiment

With the pinned environment and model on Apple silicon, this command runs P28 and writes a new trace and scored files. Use a new filename for each run.

```sh
python research/reproduce.py p28 --out runs/local/p28.jsonl
```

Use these entry points for the archived scripts. The original traces include their source paths and hashes. [workspace.py](workspace.py) recreates that layout in a temporary directory so the original scripts and measurements remain byte-for-byte intact. The checkpoint stays outside version control.
