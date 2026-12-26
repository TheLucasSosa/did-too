# P11 · What stayed behind?

[Explore every answer in the offline viewer](attempt-01.html)

Harry chose map Z. The next three lines just say maps L, M and Z are all available. The colors appear afterward. Z is pink, L is black and M is white.

While Qwen read the availability list, we temporarily changed the cached choice from Z to L. We restored Z before any colors appeared. Then we varied whether the model could see that altered list while reading the colors or while answering. The printed words, positions and lengths stayed fixed.

| When Qwen could see the altered list | Harry's letter | Harry's color | Color of Z by name |
|---|---|---|---|
| Never | Z | Pink | — |
| Only while reading colors | Z | **Black** | Pink |
| Only while answering | Z | Pink | Pink |
| Both | Z | **Black** | Pink |

In the second row, every cache entry before the color key was identical to the intact story when we asked each question. Only the 15 entries for the color sentences, including punctuation, could be different. In the third row, only the 15 availability entries could differ. We verified this for both keys and values in every layer. Each answer came from its own copy of the same prepared cache.

## Results across four stories

Each row below has 48 comparisons, from four objects × three visible choices × two alternative letters × two color keys.

| List labels | Altered list accessible during | Temporary choice's color | Visible choice's color | Outside key | Temporary color with controls |
|---|---|---:|---:|---:|---:|
| Same | Reading colors only | **33** | 10 | 5 | 32 |
| Same | Answering only | **0** | 48 | 0 | 0 |
| Same | Both | 35 | 8 | 5 | 33 |
| Different | Reading colors only | 0 | 48 | 0 | 0 |
| Different | Answering only | 0 | 48 | 0 | 0 |
| Different | Both | 0 | 48 | 0 | 0 |

Controls require correct answers on all three intact choices for that story and key, correct letter recall, and correct lookup when naming the visible letter. In the main comparison Qwen gave the correct letter in 48/48 and named color in 47/48. The 33 temporary choices split into map 9, ship 10, bed 6 and wheel 8, each out of 12.

Changing which colors the letters meant supplied a harder check. For each visible choice, did both alternative letters give their respective colors on both keys, with controls intact? That happened in **5 of 12** groups, including Harry's Z example. The bed story passed none of its three groups.

This establishes that later cache entries alone can carry the effect in these examples. They could contain a cue for retrieving the color or the answer itself. We cannot tell which. The model received a deliberately modified memory. This measures no rate of failure in ordinary conversation.

[Prompts](manifest.json) · [Raw answers](attempt-01.jsonl) · [Paired cases](attempt-01.pairs.csv) · [Counts and costs](attempt-01.summary.json) · [Independent verifier](verify.py)
