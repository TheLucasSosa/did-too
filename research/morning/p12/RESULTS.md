# P12 · What if the colors arrive in a later message?

Qwen read a choice and a list of available items. It replied **OK.** in all 24 intact conversations, with identical token IDs. The next user message supplied the first color information.

For example, Tom chose box C, and C, R and B were all available. We let Qwen read the next message using the availability list cached in a previous version where Tom chose R. The words in that list were identical. The message said C was blue, R pink and B orange. We restored the entire first turn before asking each question. Qwen gave **C** for Tom's letter, **blue** for C by name and **pink** for Tom's color. Reusing just the portion after the list gave C, blue and blue.

## Paired edits

Each row has 24 comparisons across four story types, three choices and two old letters.

| What we reused from the old turn | List labels | Old choice’s color | Correct letter | Correct named color | Old color with all controls |
|---|---|---:|---:|---:|---:|
| List and everything after it | Same | 19 | 17 | 24 | 14 |
| Availability list only | Same | 19 | 17 | 24 | 14 |
| Portion after the list | Same | 0 | 24 | 24 | 0 |
| List and everything after it | Different | 0 | 24 | 24 | 0 |
| Availability list only | Different | 0 | 24 | 24 | 0 |
| Portion after the list | Different | 0 | 24 | 24 | 0 |

**The planned letter control failed.** It needed at least 85% correct. With the matching list it reached 17/24. In all seven errors Qwen gave the old letter. Five went with its color and two went with the correct color. The list-only condition and the longer reuse condition agreed on all 72 normalized answers with matching labels. The clean histories worked on all three questions. The bag story had four old-color answers and no successes with all controls.

These are artificial edits on one model. The second message cache includes turn markers, instructions and the color key. Different first-turn interventions and a new template also make this a transfer test. P11 offers cleaner evidence about which entries can carry the effect.

[All transcripts and answers](attempt-01.jsonl) · [Cases](attempt-01.pairs.csv) · [Prompts](manifest.json) · [Costs](attempt-01.summary.json) · [Independent verifier](verify.py)
