# Does moving a fact change how easily an old choice can override it?

26 December 2026 · Original design, written before inference. [P13 and P14 are now complete](README.md).

## What the saved answers show

In [P11](../retrieval/p11/RESULTS.md), the old choice was present only while an availability list was encoded. The affected list was visible during the color key. Before asking the question, we restored everything except the color key. The old choice's color appeared 33/48 times against 0/48 when the altered list was available only at question time.

The key rotation changed which colors each letter meant. **A letter kept its row within each story.** Here are the old-color answers grouped by the old letter's position in the later key. Parentheses give the count also passing the original controls.

| Existing comparison | First | Middle | Last |
|---|---:|---:|---:|
| P10 · Three conflicting choices | 5/8 (4) | 8/8 (8) | 8/8 (8) |
| P11 · Altered list visible during colors only | 11/16 (11) | 16/16 (15) | 6/16 (6) |
| P12 · Reuse only the previous turn's list | 4/8 (3) | 8/8 (6) | 7/8 (5) |

These are post hoc observations from four stories per pilot. Do not combine the denominators. Different interventions, fixed row assignments, brief prompts and the failed P12 letter control limit any inference. In P11 the temporary letter changed row between the early list and the color table in every case. Simply taking the same row number between lists accounts for only eight responses. This leaves open how easy it is to override a *particular* row.

[Order audit](../retrieval/p11/order_audit.json) · [Related records](../retrieval/compare_order.json) · [Research log](../EXPERIMENTS.md) · [Prior art](../LITERATURE.md)

## P13 · Move the same fact

Use fresh three-item stories in at least two wordings. Start with four exploratory families. Keep the choice, temporary alternative, facts and question fixed within each comparison.

| Fixed choice A, temporary B | Row 1 | Row 2 | Row 3 |
|---|---|---|---|
| B in middle | A pink | **B blue** | C gold |
| B at end | A pink | C gold | **B blue** |

Keep A fixed while B and the unused row trade places. Mirror with A last. Use all six permutations to also check what happens when B stays put and A moves. Independently cycle the three availability rows. Use equal token widths, matching separators and verified question boundaries. Rotate which label is real and temporary between families and reverse each ordered pair.

Compare intact history, the P11 color-only intervention, the question-only intervention and the color-only intervention with disjoint list labels. Ask for the chosen color, the original letter and a direct literal lookup on separate copies. For each order, compare the frequency of returning the temporary color under the color-only intervention with its frequency under the question-only intervention. The primary contrast is how much that difference changes when B moves from an edge to the middle with A fixed. Average the two mirrored comparisons within each family. Retain malformed answers and every miss. Count gains and losses, including the stricter outcome requiring correct control answers.

- If the effect moves with B and the controls stay stable, report a position-dependent change in susceptibility. The same fact is read correctly in an intact cache but can be overridden more readily in one layout. Check sensitivity to the position of the correct row separately.
- If the middle advantage disappears and the P11 timing difference persists, drop the position claim. Test the label change below using balanced orders.
- If intact, letter or named lookup falls below 85% by condition, or fewer than 95% of outputs are in set, treat the result as a feasibility check. Keep the failed control visible. If the timing effect disappears under counterbalancing, pause the mechanism claim.

**Estimated cost.** Four families × two directions × three list rotations × six color orders × four conditions × three questions gives 1,728 planned readouts before identity and technical checks. At P11's measured 182 seconds per 1,056 readouts including its overhead, allow roughly 5–7 minutes on the M4. No speed claim. Freeze materials, IDs, scripts, sampling, no-op and cache restoration checks before inference. Use the P11 pinned model and backend. Keep new pilot examples out of confirmation. Require independent review and a fresh family-level replication on Qwen and separately on the planned Gemma reader before making a broader claim.

## The stronger question · Can the old choice follow a new name?

A customer selects item A. The temporary choice is B. After that intervention ends, all items receive new tags. Only then are colors introduced. Use two tag assignments and keep the color facts fixed.

| Prediction | A → C, B → D | A → D, B → C |
|---|---|---|
| Actual A item | C pink | D blue |
| Temporarily selected B item | D blue | C pink |
| Literal B tag | B black | B black |
| Literal A tag | A gold | A gold |

In both versions let old C become A and old D become B. Verify the model can solve both mappings with genuine A and genuine B choices first. Require the literal new-tag lookups and original choice to be correct. Keep row order independent of names. Vary access to the altered list only while reading the tag changes, only while reading the colors or only while answering. In the first condition restore the list before reading colors, then restore everything through the tag changes before answering. This leaves only the color block able to carry the earlier effect at readout.

The strongest observation would be blue then pink under the first condition while clean answers are pink then blue, with the original choice still readable as A. A constant black response tracks the literal B tag. A single answer cannot distinguish all shortcuts. Compare both assignments, reverse the choices and retain all failures. This is a test of how an intervention affects later lookup, with no conclusion about human-like understanding.
