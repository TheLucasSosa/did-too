# The color that arrived later

**26 December 2026 · Five local experiments on Qwen3-4B**

[Explore the recorded cases](morning/p11/attempt-01.html) · [Read the strongest test](morning/p11/RESULTS.md) · [Check the two-turn result](morning/p12/RESULTS.md)

Harry chose map Z. Each of three maps was available. Only afterward did the record say Z was pink, L black and M white.

We temporarily changed the letter in Qwen's memory to L while it read the availability list. We put Z back **before the first color appeared**. Qwen read the colors. Then we restored its memory of the entire story up to the colors, including the availability list.

| Question asked on an independent copy | Answer |
|---|---|
| What is the letter of the map Harry chose? | Z |
| What is the color of map Z? | Pink |
| What is the color of the map Harry chose? | **Black** |

A transformer saves keys and values for earlier tokens so it can use them at later steps. A new entry can depend on older entries. Restoring the original choice and list leaves the color entries as they were computed. At question time only those 15 positions, including punctuation, could differ from an intact run. The experiment checks the entire cache in all 36 layers.

## The comparison that matters

Across 48 matched comparisons, Qwen returned the temporary letter's color **33 times** when the altered list was available only while reading the colors. It did so **zero times** when the altered list was available only during the question, and **zero times** when the list used three different letters. In 32 of those 33 cases it also passed the letter, explicit lookup and intact-story controls. Five answers fell outside the color key and ten gave the correct color.

The 48 comparisons use four stories, three choices, two alternative letters and two mappings. For just 5 of the 12 story-and-choice groups, both alternative letters worked under both mappings with controls. The effect does not work reliably on every example.

## How we got here

| Pilot | Observation | Decision |
|---|---|---|
| [P08 · Real replies](morning/p08/RESULTS.md) | Qwen repeated 60/60 letters and found 57/60 colors by name. Referring to “the letter you just gave” worked 31/60 times. | The errors seldom followed the actor's choice. |
| [P09 · Two attributes](morning/p09/RESULTS.md) | Three independently set choices gave 0/48 strict successes. Color often followed the first choice even with sizes first. | Isolate early repetition and punctuation. |
| [P10 · No useful attribute](morning/p10/RESULTS.md) | An availability list gave 21/24 earlier colors with the same noun and letters, 0/24 when both differed. | Separate reading the color table from answering the question. |
| [P11 · Timing](morning/p11/RESULTS.md) | Only the later color entries needed to differ at question time. | Strongest controlled example. |
| [P12 · Later message](morning/p12/RESULTS.md) | After genuine identical “OK.” replies, 19/24 old colors vs 0/24 with only the rest of the turn reused. Letter recall fell to 17/24. | The 85% letter criterion failed. Only 14/24 passed every control. |

## Scope and verification

These are synthetic interventions in one 4-bit model. They show a route through later cache entries. They do not establish what the entries encode, how often this happens without intervention, a special role for ellipsis or any speed improvement. The [literature assessment](LITERATURE.md) identifies close precedents. The timing comparison is the strongest portfolio angle. These examples are excluded from the formal study.

The [snapshot](../snapshot.json), [environment](../requirements.txt), per-run manifests, inputs and output IDs are pinned. The [cost table](morning/COSTS.md) covers verification, prefills, forks, serial decoding and readout overhead. The [experiment log](EXPERIMENTS.md) records hypotheses, thresholds, attempts and decisions.

After [setting up the environment](README.md#verify-the-records), run these checks from the research directory. They use saved outputs without new inference.

```sh
python morning/verify.py p08/attempt-01.jsonl
python morning/verify.py p09/attempt-01.jsonl
python morning/p09/first.py
python morning/p10/verify.py attempt-01.jsonl
python morning/p11/verify.py attempt-01.jsonl
python morning/p12/verify.py attempt-01.jsonl
python morning/costs.py
```
