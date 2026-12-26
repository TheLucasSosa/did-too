# Did Too

**Can two words remember a color?** In one Qwen3-4B example, swapping the cached states for “did too” left both answers alone. Swapping the states for the color itself changed **both** answers, even with the next 20 positions left untouched.

**[Explore the 33 experiments](research/README.md)** · In [P28](research/repair/README.md#p28--timing-one-generation-after-the-edit), Qwen could name a corrected choice and both colors correctly, yet gave the old choice’s color in 38 of 48 layouts when we reused an outdated list. The colors arrived **after** the edit. Recomputing two rows fixed all 38 errors in these four synthetic stories. [Inspect the cases](research/repair/p28/attempt-01.pairs.csv) or [replay the earlier timing experiment](research/retrieval/p11/attempt-01.html).

[![A heatmap of 36 Qwen layers. A single highlighted position changes Paul’s and Sam’s answers from green to yellow.](preview.png)](index.html)

**Try the replay** by downloading [index.html](index.html) and opening it in a browser. Everything is inside the file. No install, GPU or server required. On GitHub, use **Download raw file**. The page replays recorded outputs. It makes no live model calls.

1. Choose **Color only** to put the yellow position into the green record.
2. Try **“did too”** to swap only those two positions instead.
3. Try **All after color**. Every later position comes from yellow, but both answers stay green.
4. Reverse the colors or switch to **chose the same tile**. Hover over the heatmap or focus it and use the arrow keys to read a cell.

## What happened?

> The gallery had one tile of each color, all fixed to the wall. Paul chose the green tile in the main hall, and Sam did too after lunch. The floor was clean and dry.

The second version changes only *green* to *yellow*. Each version goes through the model up to the end of the record. At every layer, the model saves keys and values for each token. Later tokens use keys to decide where to look and values to retrieve information. Those saved arrays are the **KV cache**.

The demo takes a copy of the green cache, replaces specified positions across all 36 layers with their yellow counterparts and asks two questions separately. Neither question sees the other answer.

| Positions taken from yellow | What color tile did Paul choose? | What color tile did Sam choose? |
|---|---|---|
| None | Green. | Green. |
| Just “did too” | Green. | Green. |
| “did too after lunch” | Green. | Green. |
| All 20 positions after the color | Green. | Green. |
| **Just the color** | **Yellow.** | **Yellow.** |
| Entire record | Yellow. | Yellow. |

The pattern held in reverse and when Sam **chose the same tile**. All 56 main readouts gave the color at the source position. Eight additional readouts checked the one-position swap. These are repeated observations on **one story**.

## Why the heatmap lights up

Changing the color altered the saved vectors at all 20 later positions in layers 2–36. The first layer projects keys and values before mixing information across tokens, so only the edited position differs there. In later layers, even the word *dry* can reflect earlier context. A vector changing and the output changing are two separate observations.

Each cell compares two full runs at a fixed layer and position. For concatenated keys and values `a` and `b` across the eight KV heads, the plotted number is

```text
sqrt(2 * sum((a - b)²) / (sum(a²) + sum(b²)))
```

The color scale takes the square root and saturates at 1. The inspector shows the underlying value. A bright cell does not measure attention or causal importance.

## One result, two constructions

Causal attention prevents earlier positions from seeing a later edit. The color is a single token at index 33 in both records. The following two ways of building the cache therefore ought to agree.

```text
                       prefix 0–32     color 33     suffix 34–53
green + yellow color     green          yellow         green
yellow + green tail      yellow         yellow         green
```

The prefixes came from different runs but were identical at every layer. The [audit](audit.py) checked all pre-edit states, compared every resulting K/V entry, and regenerated both answers. All eight comparisons matched exactly on the cache, output IDs and both recorded color logits. Keys were already position-encoded. Equal offsets meant no rotation or index shift was needed.

The model produced capitalized words with a period. The score table also reports a separate diagnostic using the two bare **lowercase** first-token logits. The raw run stores current minus alternative and its change from clean. The replay always orients the displayed change toward the selected donor. These are neither answer probabilities nor a measure of time saved.

## Reproduce

### Check the saved results on any machine

Python 3.11+ with the standard library suffices. Run from this directory.

```sh
python3 -m unittest -v
python3 report.py
python3 research/verify.py
```

The report checks the recorded file hashes, complete condition grid, identity controls, complementary swaps and first-token arithmetic before rebuilding the standalone page from [viewer.html](viewer.html). To view the social card, append `?card` to the local page URL in a 1200 × 675 viewport.

### Run the actual model on Apple silicon

Tested on an Apple M4 with 16 GB of unified memory and macOS 15.6. Exact replay uses Python 3.14.8, MLX and mlx-metal 0.33.0, mlx-lm 0.32.2, Transformers 5.27.1 and tokenizers 0.23.3. The [pinned Qwen3-4B 4-bit checkpoint](https://huggingface.co/mlx-community/Qwen3-4B-4bit/tree/4dcb3d101c2a062e5c1d4bb173588c54ea6c4d25) is a separate 2.26 GB download. Downloading requires internet access and curl. The scripts verify [file hashes](snapshot.json) and run inference locally.

```sh
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python fetch.py
python preflight.py
python demo.py --out runs/local.jsonl
python audit.py --run runs/local.jsonl --out runs/local-audit.jsonl
python report.py --run runs/local.jsonl --audit runs/local-audit.jsonl --out local.html
```

Choose new filenames for another attempt. The runners refuse to overwrite logs. The viewer is tied to this example and refuses to present the recorded conclusion if answers change.

- [story.py](story.py) renders one user turn with thinking disabled. [inputs.json](inputs.json) contains the exact prompts, token IDs, alternative answer encodings and half-open patch spans.
- [demo.py](demo.py) builds independent caches, checks every copied region, and uses greedy decoding with an eight-ID cap, stopping at 151645. Clean self-copies must preserve the entire first-step logit vector and generated IDs exactly. Four unrelated prompts also run with default, zero-penalty and repeat decoding.
- [Main trace](runs/v1.jsonl) and [audit trace](runs/audit.jsonl) include every attempt, raw answer IDs, per-token timings, copies, checks and peak allocations. The recorded processes took 10.86 s and 3.42 s including setup on the test machine, excluding downloads. Other hardware may differ.

## Scope and prior work

The original demo uses two full prefills to supply the states. It tests how changing cache entries affects answers. The [later repair experiment](research/repair/README.md#p28--timing-one-generation-after-the-edit) measures latency separately on one local implementation. The short record, one model, two phrasings and lack of independent human review limit any linguistic conclusion.

[CarryKV](https://arxiv.org/html/2612.12618) tests whether changing cached states transfers bindings. [Han et al.](https://arxiv.org/html/2612.21907) compare how related questions depend on intermediate representations. [PatchKV](https://arxiv.org/html/2609.26219) examines how state differences relate to generation. [Edit-Path](https://arxiv.org/html/2612.38268) gives examples where editing the source alone fails. This project makes the distinction between a changed cache and a changed answer inspectable on a laptop.
