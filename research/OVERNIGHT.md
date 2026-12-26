# The first seven experiments

**First six pilots complete at 23:55 PST.** [Open the reversible contradiction](overnight/p03/results.html) or [jump to the intact-cache baseline](overnight/p06/RESULTS.md). Qwen3-4B could give a letter and a color that contradicted each other. Switching when the model saw a temporary change reversed the mismatch. It happened with both “did too” and “chose the same tent.” The strongest finding concerns the timing of a lookup. We have no evidence that the effect is specific to ellipsis. The runs below are exploratory, with no independent language ratings or held-out test.

### P01 · Does an old interpretation survive after the earlier cache is restored?

At 23:19 the first pilot finished. In one story Grace chose bus K and Ben did too. The legend had black for K, white for M and pink for T. We briefly replaced the cache at “did too” with one computed when the letter had been M. After the model read the legend, we restored the whole prefix through the sentence before the legend. Only its memory of the legend could now differ. We tested whether Grace's answer stayed black while Ben's became white. We then changed what M meant and repeated the experiment.

**No new selective answer changes** in the two-word or four-token version. All 96 four-token swaps changed some legend entries. Zero of the 48 ellipsis cases and zero of the 48 overt cases showed the predicted change from a fully correct baseline. An apparent success on a boat story was already an error before the swap. The explicit letter control reached 40/48 for the second person after “did too”, below the required 85%. This is inconclusive evidence against an effect on these examples. It cannot rule out a mechanism.

[Paired counts](overnight/p01/RESULTS.md) · [Full log](EXPERIMENTS.md) · [Literature and linguistic background](LITERATURE.md) · [Independent decode](overnight/p01/attempt-02.audit.json)

### Reproduce the audits

From the research directory with the [environment set up](README.md#verify-the-records), use `python overnight/audit.py overnight/p01/attempt-02.jsonl` to check the recorded token IDs and outputs, or `python overnight/paired_report.py overnight/p01/attempt-02.jsonl` to independently recount the pairs against the saved CSV. Both commands are offline. They do not run inference. The run-specific summarizers create new files exclusively. Never overwrite a trace or run the existing fixtures as a confirmation set.

### P02 · Which moment determines the color?

**The strongest lead came from a control.** When the only thing we swapped was the letter at its first mention, the answer followed the swap much more often if the model saw it while reading the color key. At answer time we had restored the entire original story, including the correct letter. The difference could survive only through the model's stored representation of the key and its delimiters.

| When the alternative letter was present | Answers giving its color out of 192 |
|---|---:|
| While reading the key only | **176** |
| While answering only | **2** |
| Both | 177 |

This occurred in all four families and in both phrasings. These are repeated queries and alternatives on four fixtures. Storing information in a later lookup has precedent in [Compute, Commit, Retrieve, Appendix D.2](https://arxiv.org/html/2612.23920). The timing gap deserves replication. It says little about “did too” specifically.

**A tempting false lead.** Leaving everything after the letter and before the key outdated produced a two-color reversal for Ben on bus K. When the outdated text had been computed with T, his answer followed T across both keys. Changing the outdated text to come from M instead still made him answer with T. Restoring the predicate did not fix the error. Counting both donors and the unused third color ruled out what first looked like a selective transfer.

[Paired results](overnight/p02/RESULTS.md) · [Per-case comparisons](overnight/p02/attempt-01.pairs.csv) · [Independent decode](overnight/p02/attempt-01.audit.json)

### P03 · A reversible contradiction

This is the strongest result so far. [Explore all 192 cases](overnight/p03/results.html) or [read the exact paired outcomes](overnight/p03/attempt-01.pairs.csv).

Rose chose tent J and Oscar did too. J was green, W was red and X was brown. We changed one letter's internal state from J to W at different times. We gave two identical copies of each resulting cache questions differing by just one word, “letter” or “color”. Here is the first record, using the actual answers for both people.

| When the model had W instead of J | Letter answer | Color answer | Compatible with the key? |
|---|---|---|---|
| Never | J | green | Yes |
| Only while reading the color key | J | red | No |
| Only when answering | W | green | No |
| Both | W | red | Yes |
| Entire story recomputed with W | W | red | Yes |

**139/192** comparisons showed both contradictory pairs in the predicted directions. **133/192** did so with all three controls correct. Each comparison fixes a person, a story, a phrasing, two letter versions and a mapping. They come from four story families. The strict counts were 45/48 tent, 41/48 van, 27/48 cap and 20/48 chair. Chair fell short of our planned majority in every family. Two-word ellipsis had 60/96 strict reversals and overt phrasing had 73/96. The role with the explicit letter had 87/96, the other 46/96.

The P02 timing effect repeated on these new stories. The alternative color appeared 188/192 times when the altered letter was present only during the key and 1/192 times when present only at answer time. The direct letter answer went the other way, 31/192 vs 172/192. This suggests that a direct question can read the letter near the start while the derived question uses information in later states. We induced the contradiction by deliberately mixing caches. Answering two questions on separate copies gives no evidence yet about what happens if the model sees its first answer before the second question.

[Full decision rules and timings](EXPERIMENTS.md) · [Closest prior work](LITERATURE.md) · [Raw responses](overnight/p03/attempt-01.jsonl)

### P04 · Let the model see its first answer

We asked the questions in sequence, preserving the entire generated history. This time we used the first color key and one alternate per letter. Of 96 comparisons with a swap, 81 had conflicting answers when asked separately. All 81 still conflicted after asking for the letter first. Asking for the color first made 10 of 81 consistent. Only three ended with both answers correct. Seven agreed on the wrong tent, van, cap or chair.

In the first example, Rose's letter was J. With W present while reading the key, Qwen said J, then red. Even when we supplied X as the preceding answer, the model still said red. Changing the first answer among all three options never produced the three corresponding second answers for any of the 96 comparisons in either direction. The second question still asked about Rose. Ignoring a previous reply may be appropriate if the story is the intended source.

[Two-turn results](overnight/p04/RESULTS.md) · [All continuations](overnight/p04/attempt-01.pairs.csv)

### P05 · Can the model use the letter it just gave?

We supplied each of the three possible letters as the preceding reply. Qwen gave the correct color **287/288** times when the new question named the letter and **98/288** times when it said “the letter you just gave.” It repeated the previous letter correctly 243/288 times, just below the planned threshold. In 52 of 96 cases it could both repeat every supplied answer and look up every explicitly named letter. In none of those 52 did it apply the full mapping to all three previous answers without the reminder.

For example, in one forced history the last reply was W, X or J. Separate copies correctly repeated each and looked up red, brown or green when the question supplied the letter. Referring to “the letter you just gave” yielded red three times. The previous replies were deliberately imposed and often disagreed with the story. That alone might be enough to produce this result.

[Four-way comparison](overnight/p05/RESULTS.md) · [Individual histories](overnight/p05/attempt-01.pairs.csv)

### P06 · What changes without the cache swap?

With the original story cache intact, Qwen still gave the right color only **49/144** times when asked about the previous reply. When that supplied reply conflicted with the story, it succeeded **4/96** times. Asking about the same letter by name succeeded **95/96** times. These were deliberately supplied replies, so this says little about how often a normal conversation will go wrong.

The cache swap changed *which* color Qwen favored. Across the same 144 histories, changing the source only while reading the key left total accuracy almost level at 50/144. It lost 44 previously correct answers and gained 45. It answered with the temporary letter's color 130/144 times. With the original cache, it had favored the story's color 131/144 times. Directly naming the letter gave identical normalized answers across those two conditions.

[Matched baseline](overnight/p06/RESULTS.md) · [Paired data](overnight/p06/attempt-01.pairs.csv) · [Six-run verification](overnight/audit-p01-p06.json)

### P07 · A genuine first reply

**P07 tested a genuine first reply.** Four new stories asked Qwen to copy a letter from a separate list. A different choice from the character's was legitimate. Qwen copied correctly 15/24 times, below the planned 85% threshold. The full task succeeded 7/24 times. In the seven cases where the copied letter was correct and differed from the character's, Qwen could repeat it and look up its color by name every time. It answered “the letter you just gave” correctly only once. Those seven are a selected subset. P03's reversible mismatch remains the strongest result. No breakthrough or ellipsis-specific mechanism has been established.

[Morning pairs](overnight/p07/attempt-01.pairs.csv) · [Full record](EXPERIMENTS.md) · [Assessment](LITERATURE.md)
