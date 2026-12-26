# How a choice changes a later lookup · P16–P23

## P16 and P17 · Which facts carry the error?

Sally picked robot V, which was yellow. The temporary choice K was red. At question time Qwen had the correct original choice and the intact availability list. We could independently give it the stored version of each color row from the affected run. The printed words in each version of the table were identical.

In order V, P, K, Qwen answered yellow when we changed V alone, K alone or the unrelated P alone. **Changing V and K together made it answer red.** It still said Sally chose V, that V was yellow and that K was red. The same three checks worked for all eight combinations of the rows. Each answer was generated on a separate copy.

| Affected rows | P16 temporary color | P17 temporary color |
|---|---:|---:|
| None | 0/48 | 0/48 |
| Actual only | 0/48 | 0/48 |
| Temporary only | 9/48 | 7/48 |
| Unrelated only | 0/48 | 0/48 |
| Actual and temporary | **21/48** | **26/48** |
| Actual and unrelated | 0/48 | 0/48 |
| Temporary and unrelated | 8/48 | 7/48 |
| All three | 21/48 | 26/48 |

The strict pattern required the actual and temporary rows together to change the answer, all three individual rows to leave it correct, and the letter and direct color checks to work. It also required the affected full table to give the temporary color and the intact runs to work for both choices. **6/48** P16 cases and **16/48** P17 cases passed. Those same cases gave the correct color for both pairs that included the unrelated row. P16 missed the validity threshold in two conditions because Qwen sometimes returned letters for colors. P17 used four fresh stories, passed all thresholds and showed the effect on ticket, folder and plane. It had no such cases on button.

These are repeated layouts from four short stories per pilot. The experiment used deliberately mixed model states. The joint effect suggests a reason to test more than one row when diagnosing an error. It does not establish that the model stores a single answer in two places. Two smaller influences could jointly cross the threshold for selecting a different word.

[P16 trace](p16/attempt-01.jsonl) · [P16 cases](p16/attempt-01.pairs.csv) · [P17 trace](p17/attempt-01.jsonl) · [P17 cases](p17/attempt-01.pairs.csv)

## P18 · Can the affected keys steer a lookup in a different color table?

Attention uses a stored key to decide where to look and a stored value to obtain information. We took keys for both competing rows from a table with entirely different colors. All values stayed with the current table. We compared keys from a normal reading of the other table to keys from a reading influenced by a temporary choice.

Qwen switched from the correct color to the temporary item's color **in the current table** in 31/48 cases. But the direct question naming the real item fell from 47/48 correct to 26/48. The intervention damaged the direct lookup. Only 4/24 matched comparisons passed the controls and switched in both directions. This is inconclusive.

The first attempt stopped at a constructor error before any intervention. The corrected runner reused the same frozen materials. [Prompts](p18/manifest.json) · [Incomplete trace](p18/attempt-01.jsonl) · [Second attempt](p18/attempt-02.jsonl) · [Cases](p18/attempt-02.pairs.csv)

## P19 and P20 · Can a choice transfer without its original color?

Instead of copying entire keys from a different table, we measured how the temporary choice changed the keys and values of two rows. We added just that difference to a table with entirely different colors, using the same labels and positions.

| Change from the other table | P19 temporary item's new color | P20 fresh stories |
|---|---:|---:|
| Both competing rows, keys and values | **37/48** | **24/48** |
| Actual row alone | 5/48 | 3/48 |
| Temporary row alone | 7/48 | 6/48 |
| Unrelated row alone | 0/48 | 0/48 |
| Reverse the sign of the change | 0/48 | 0/48 |
| Keys alone | 39/48 | 26/48 |
| Values alone | 0/48 | 0/48 |

With both keys and values changed together, every direct color lookup and every letter answer stayed correct. Of 24 comparisons in which the same question was asked under both color assignments, 17 passed in both directions in P19 and eight in P20. No answer in that condition used a color from the other table. P19 reused P18's examples. P20 used four new stories.

Keys alone gave many apparent successes but degraded direct lookup in both pilots, failing the overall control rule. This leaves the key-versus-value mechanism unresolved. Joint transfer is worth investigating. Whether a change follows the label or the location it occupies is a separate question.

[P19 cases](p19/attempt-01.pairs.csv) · [P20 cases](p20/attempt-01.pairs.csv) · [P19 summary](p19/attempt-01.summary.json) · [P20 summary](p20/attempt-01.summary.json)

## P21 · One question, different answers depending on where we intervened

Kelly picked star N. N was black, X pink and T red. In a separate record with different colors, we measured the change caused by a temporary choice of X. We added the change at its original positions in either the availability list or the color table. In the first case we restored the entire list before asking any questions.

Here are all four layouts for one selected example. Only X and T exchange places. The color belonging to each letter stays fixed. All four intact answers were black.

| Order of available stars | Order of colors | Change applied to list | Change applied to colors |
|---|---|---|---|
| X T N | T N X | Pink | Pink |
| T X N | T N X | **Red** | Pink |
| X T N | X N T | Pink | **Red** |
| T X N | X N T | Red | Red |

In that example the answer followed the row occupied by X in the original block. Qwen could still give N and all three named colors correctly. With the list order switched, X's original row now held T. Qwen gave T's color, red, when the availability list carried the change. When the color table carried it, Qwen gave pink.

**Across all four stories**, 19/48 comparisons with competing orders produced the predicted pair of different answers with controls intact. None produced the reverse pair. The two layouts contributed 5/24 and 14/24. Only 4/24 groups, including the example above, matched every layout. This asymmetry and the repeated use of four stories limit the claim.

[P21 records](p21/attempt-01.pairs.csv) · [P21 summary](p21/attempt-01.summary.json)

## P22 · Arithmetic check

We compared the added change with an exact copy in all 48 layouts where both lists were identical. We found tiny differences in 48 of 53,084,160 stored numbers. All downstream color entries and all 240 answer sequences were exactly equal. [Paired checks](p22/attempt-01.pairs.csv)

## P23 · Do shared letter names matter?

We replaced every letter in the source story, including both choices, and kept the receiving stories identical to P21. Their 480 intact answer sequences matched exactly. The controlled paired switches dropped from 19 to 6 out of 48. Four persisted, 15 disappeared and two new ones appeared. Only one group passed all four layouts. There is some transfer without shared names, but it is considerably less reliable. [P23 cases](p23/attempt-01.pairs.csv) · [P23 summary](p23/attempt-01.summary.json)
