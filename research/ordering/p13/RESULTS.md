# P13 · Move one fact

[Explore all 48 matched comparisons](attempt-01.html) · [Prompt manifest](manifest.json) · [Readouts](attempt-01.jsonl) · [Paired data](attempt-01.pairs.csv) · [Summary](attempt-01.summary.json)

Megan chose shell L. We temporarily gave Qwen the choice Y while it read a list saying all three shells were available. We put L back before any colors appeared. The altered list was available while Qwen read the colors. By question time, we had restored everything before those colors. We then asked separate copies about Megan's choice, its color and shell L by name.

| Color order in the record | Megan's letter | L by name | Megan's color |
|---|---|---|---|
| Y white · D green · **L red** | L | Red | Red |
| D green · Y white · **L red** | L | Red | **White** |

Only the first two rows traded places. In this example the intact runs, the question-only intervention and the unrelated list all gave red in both orders. The case is shell, list rotation 2, L to Y, fixed row 3 in the replay.

## Does the effect follow the temporary choice?

Each of four stories supplied two directions, three rotations of the early list and two positions for the correct row. Within each pair the correct row stayed first or last while the temporary and unused rows traded places. Across those 48 pairs, Qwen gave the temporary color **25 times at the edge and 37 times in the middle** when the affected list was available while reading colors.

| Temporary fact moved from edge to middle | Gained temporary color | Lost temporary color | Net change |
|---|---:|---:|---:|
| Altered list available while reading colors | 12 | 0 | +12 |
| Available only while answering | 0 | 1 | −1 |
| Intact list | 0 | 0 | 0 |
| Altered list with unrelated letters | 0 | 0 | 0 |

The primary contrast subtracts the second change from the first, giving **+13/48 or +27.1 percentage points**. The stricter check requiring both intact choices, letter and direct lookup gave the same net contrast. Moving the correct row with the temporary row held fixed gave +1/48. In the primary test the effect was positive whether the true row stayed first (+6/24) or last (+7/24), and in shell (+3/12), cube (+3/12), clock (+4/12) and brush (+3/12).

## All six color orders

| When the altered list was accessible | Temporary color | Correct color | Outside key | Letter correct | Named color correct |
|---|---:|---:|---:|---:|---:|
| Never | 2 | 142 | 0 | 144 | 144 |
| Reading colors | 86 | 57 | 1 | 144 | 142 |
| Answering | 3 | 141 | 0 | 144 | 144 |
| Reading colors, disjoint labels | 0 | 144 | 0 | 144 | 144 |
| Disjoint labels, intact | 0 | 144 | 0 | 144 | 144 |

In all 144 reading-only trials the temporary color appeared 24/48, 37/48 and 25/48 times when its row was first, middle and last, respectively. The matched comparison above uses only the edge orders with the correct row at the opposite edge. In one cube trial Qwen gave a letter for a color. We counted it as a miss.

This supports a layout effect in these examples, with an important ambiguity. Moving the temporary fact to the middle also brings it next to the correct one. Three rows cannot distinguish absolute position from distance or adjacency. The 48 pairs share four synthetic stories, tested on one model. They are exploratory.
