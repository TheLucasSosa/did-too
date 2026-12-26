# When does an old choice change a new answer?

Harry chose map Z. All the maps were available. Only later did the story say that Z was pink and L was black.

We briefly gave Qwen the choice L in its cache while it read the availability list. We restored Z before any colors appeared. After Qwen read the colors, we restored the entire earlier cache, including the list. Asked on three separate copies, Qwen gave **Z** for Harry’s letter, **pink** for Z by name and **black** for Harry’s map.

[Explore the 96 recorded cases](morning/p11/attempt-01.html) · [See the controls](morning/p11/RESULTS.md) · [Inspect individual answers](morning/p11/attempt-01.pairs.csv)

Download the HTML file and open it locally. Switch the temporary letter, rotate the color key or replace the availability labels. The viewer works offline.

| When Qwen could access the altered list | Answers with the temporary choice’s color |
|---|---:|
| Only when reading colors | 33/48 |
| Only when answering | 0/48 |
| Only when reading colors, with unrelated list labels | 0/48 |

In the first row, only the 15 positions containing the color sentences and punctuation could differ at question time. Earlier entries matched the intact cache across all 36 layers. Of the 33 answers, 32 also passed the letter, named-color and intact-story checks. The other 15 cases included ten correct answers and five responses outside the color key.

These are repeated comparisons on four synthetic stories in one 4-bit Qwen3-4B model. The effect could reflect a stored answer or a retrieval cue. The [two-turn experiment](morning/p12/RESULTS.md) missed its letter-recall threshold. The pilots do not establish a special role for ellipsis, a failure rate in normal chat or a speedup.

## Explore the series

- [P01–P07](OVERNIGHT.md) start with “did too” and test when changing a choice can reverse a contradiction. [Replay P03](overnight/p03/results.html).
- [P08–P12](MORNING.md) test real replies, multiple attributes, timing and later chat messages. [Compare measured costs](morning/COSTS.md).
- [Experiment log](EXPERIMENTS.md) records the plans, checks, failures and decisions. The [literature review](LITERATURE.md) and [search record](SEARCHES.md) cover prior work.

## Verify the records

From the repository root, Python 3.11+ can verify the first six run digests and read the later timing summaries without any model files.

```sh
python3 research/overnight/verify.py
python3 research/morning/costs.py
```

For the token-level checks, follow the [Apple silicon setup](../README.md#run-the-actual-model-on-apple-silicon) through `python fetch.py`. With the environment active, run the following from the repository root. The four links in `research/did-too/` preserve the paths used by the original run hashes. The local model link goes in an ignored directory.

```sh
mkdir -p research/.pilot
ln -s ../../.model research/.pilot/qwen
cd research
python overnight/p07/verify.py attempt-01.jsonl
python morning/verify.py p08/attempt-01.jsonl
python morning/verify.py p09/attempt-01.jsonl
python morning/p09/first.py
python morning/p10/verify.py attempt-01.jsonl
python morning/p11/verify.py attempt-01.jsonl
python morning/p12/verify.py attempt-01.jsonl
```

Each pilot directory contains the frozen inputs, inference runner, raw outputs and paired summaries. For example, to generate a separate P11 trace on the tested hardware, run `python morning/p11/run.py local.jsonl` from this directory, then `python morning/p11/summarize.py local.jsonl` and `python morning/p11/verify.py local.jsonl`. The runner requires a new filename. The checks above do not run inference.
