# Editing cached records · P24–P33

The last two pilots compare two previous choices that lead to the same final prompt. [P32](p32/README.md) tests whether an error survives restoring an unrelated list. [P33](p33/README.md) asks for an ID and a destination in a single reply.

[Text updates](#p24-and-p25--what-happens-without-changing-the-cache) · [Stale reuse](#p26--reusing-a-list-after-revising-the-choice) · [Timing](#p28--timing-one-generation-after-the-edit) · [Identifier overlap](#p31--can-an-unrelated-object-with-the-same-letter-carry-the-error)

## P24 and P25 · What happens without changing the cache?

We wrote both an initial choice and a final choice in the prompt. We kept the list and the color table in the same places, moving the final choice between equal-length slots. We asked for both letters, each color by name and the final choice's color. We also repeated the experiment with the same letter in both slots as a control. The second pilot specified that the color answers should contain one color word only.

Qwen recalled both letters correctly throughout. It gave the initial color despite all the controls passing on 5/48 layouts in each pilot when the final choice came after the table. Four of those five examples repeated under the new wording. No such controlled error appeared when the final choice came before the table.

There was a serious limitation. The model often gave the final **letter** for a color. Asking for a color word reduced out-of-key replies on the updated records from 53/144 to 36/144. Both pilots failed a validity criterion. The examples show that an inconsistent answer can occur with ordinary text. They cannot tell us how frequent that error is or whether the same internal process caused it.

[P24 full records](p24/manifest.json) · [P24 answers](p24/attempt-01.pairs.csv) · [P25 full records](p25/manifest.json) · [P25 answers](p25/attempt-01.pairs.csv)

## P26 · Reusing a list after revising the choice

Bob initially picked board H. We let Qwen read that and the three “is available” lines. We replaced the choice with L and reused the old stored list. Only then did we supply the colors. The edited prompt contained a single choice, L.

In [board-0, order HML](p26/attempt-01.pairs.csv), Qwen said Bob picked L, that L was black and H was red. Asked which color Bob picked, it said **red**. Recomputing the list rows for L and H before seeing any colors changed its answer to **black**. The stored list could influence the choice of a later fact even though the list itself contained no colors.

Across four stories, two directions, two palettes and three table orders, a completely reused list gave 7/48 correct chosen colors. In 33/48 cases Qwen gave the old choice’s color even while answering the three direct questions correctly and passing both clean checks. Recomputing both relevant rows raised accuracy to 46/48, matching recomputing all three on every answer. Recomputing the unrelated row changed none of the four normalized answers in any case. Neither single relevant row consistently prevented more old-color errors across stories.

This simulates approximate reuse **beyond** an edited token. Ordinary caching of a shared, unchanged prefix avoids this particular problem. The test used one model, four synthetic stories, known row boundaries and short prompts. The full baseline used a separate call per row. There is no measured speedup over a normal full prefill here.

[Prompts](p26/manifest.json) · [Trace](p26/attempt-01.jsonl) · [Results](p26/attempt-01.summary.json)

## P27 · Does the result follow the labels when we move them?

We made the list five items long. We moved the old and current choices to the first two positions, the last two or two separated positions, without changing the color table. We tried all ten ways of refreshing two rows.

- Reusing the whole list gave 10/48 correct colors. In the other 38, the model gave the old choice's color while correctly answering all three direct questions.
- Recomputing the rows naming **both choices** gave 48/48 correct. Recomputing two unrelated rows gave 10, 10 or 11 out of 48. The best pair of fixed positions scored 33/48.
- All four normalized replies agreed with full recomputation on all 48 cases. Three secondary conditions that refreshed the old choice and one unrelated row missed the validity threshold. We keep the full experiment exploratory.
- On this Mac, refreshing the two relevant rows took 98 ms at the median for the list alone. Recomputing the list in one call took 114 ms. A full request also has to apply the edit, read the new table and generate the answer.

[Case data](p27/attempt-01.pairs.csv) · [Summary](p27/attempt-01.summary.json) · [Timings](../COSTS.md)

## P28 · Timing one generation after the edit

All the new text was available at once. We let the full rebuild start at the first changed token and read through the question in a single call. We timed from selecting the rows to generating the stop token, with old state and tokenized inputs already in memory. Each matched case used the median of three repeats, with method order shuffled.

| Handling of the five old list rows | Correct chosen color | Fresh input tokens | Median calls | Median first token | Median through stop |
|---|---:|---:|---:|---:|---:|
| Keep all five | 10/48 | 46 | 4 | 221 ms | 270 ms |
| Refresh both relevant rows | 48/48 | 56 | 4 | 245 ms | 293 ms |
| Rebuild from the edit | 48/48 | 71 | 3 | 285 ms | 333 ms |

The focused refresh finished sooner in 46 of 48 cases. Median paired saving **37 ms**, or **11%** when taking the median of the case-level percentages. Including final checks left 36 ms. All direct questions passed. The two accurate methods agreed on 44/48 exact chosen-color sequences. Four responses had different punctuation. The focused refresh generated slightly more tokens and used more calls.

This reuses the same four stories as P27. It measures this checked implementation on the M4 with known row boundaries, a resident cache and no tokenization or serving costs in the request clock. The first-token and stop timings in [the paired data](p28/attempt-01.pairs.csv) include revision and copying. The [general cost table](../COSTS.md) times the final generation step separately.

[Request trace](p28/attempt-01.jsonl) · [Summary](p28/attempt-01.summary.json)

## P29 · Which part of the row matters?

For each of the two relevant rows, we refreshed one token. In “Wheel X is available.”, the candidates were “Wheel”, “ X”, “ is”, “ available” and the period together with the newline.

Refreshing just the two **letters** gave 47/48 correct colors. Refreshing the corresponding nouns, “is”, “available” or punctuation gave 10, 10, 10 or 9. One error remained with letters only. Refreshing both whole rows gave 48/48. Direct questions passed throughout the five one-token conditions.

Fewer tokens sometimes cost more time. The two-letter version needed six model calls at the median and took 337 ms through completion. The two-row version needed four calls and took 303 ms. These are single timings on the same examples as P28. [Case data](p29/attempt-01.pairs.csv) · [Summary](p29/attempt-01.summary.json)

## P30 · Move the letter without changing any other facts

In four fresh stories we exchanged just the two tokens for the letter and “available” within each line. With “Coin Q: available.”, refreshing position two beat refreshing position four, 41 vs 11 correct. With “Coin available: Q.” the result flipped to 15 vs 41. The useful position followed the identifier in 21/48 paired cases. No case favored “available” in both wordings.

The direct letter question failed too often with stale rows in both wordings. Only nine pairs showed the full reversal with both strict stale errors and every control intact. Seven of those nine came from coin. Even a full rebuild gave just 44/48 correct in each wording. The wording matters. [Matched cases](p30/attempt-01.pairs.csv) · [Summary](p30/attempt-01.summary.json)

## P31 · Can an unrelated object with the same letter carry the error?

Mark changed his choice from wheel R to wheel X. In one version of the record the old list said **Shell X is available** and **Shell R is available**. After the edit we added wheel colors for the first time. Qwen said Mark chose X, wheel X was brown and wheel R was gray. Asked what color Mark chose, it said gray. Each question used a separate copy of the same history. The exact case is `wheel-0-DS-0`, current X, in the [case data](p31/attempt-01.pairs.csv).

| Stored list compared with the later lookup | Old choice's color despite correct direct answers | Correct color with stale list | Correct after full rebuild |
|---|---:|---:|---:|
| Same object type, same letters | 38/48 | 10/48 | 48/48 |
| Different object type, same letters | 12/48 | 36/48 | 48/48 |
| Same object type, different letters | 0/48 | 48/48 | 48/48 |
| Different object type, different letters | 0/48 | 48/48 | 48/48 |

For the different-object lists, switching from disjoint to shared letters introduced 12 errors and removed none. Wheel accounted for six, shell four, ball two and plate zero. Qwen got a direct question wrong twice in this condition, outside those 12 cases. All checks passed their thresholds. The same-object, same-letter comparison exactly reproduced P28 on all 384 generated sequences.

**Interpretation.** The repeated identifier matters even when it belongs to another kind of object. The much higher count for the same noun shows that the rest of the wording also matters. This does not tell us whether the model understands a shared identity. It shows why checking a corrected fact alone can miss its effect on later answers.

[Prompts](p31/manifest.json) · [Trace](p31/attempt-01.jsonl) · [Summary](p31/attempt-01.summary.json)
