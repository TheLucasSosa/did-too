# P06 · Same imposed answers, original story cache

Only the cache is intact. Two of the three forced answers contradict the story. The previous-letter and repeat questions refer to what was stated.

| Question | All three followed / 48 | Correct / 144 | Correct with true reply / 48 | Correct with false reply / 96 | Invalid / 144 |
|---|---:|---:|---:|---:|---:|
| actor | 0 | 143 | 48 | 95 | 0 |
| previous | 0 | 49 | 45 | 4 | 3 |
| named | 47 | 143 | 48 | 95 | 1 |
| repeat | 20 | 99 | 48 | 51 | 8 |

| Swap | Question | Clean correct | Swapped correct | Lost | Gained | Same response |
|---|---|---:|---:|---:|---:|---:|
| write | actor | 143 | 0 | 143 | 0 | 0 |
| write | previous | 49 | 50 | 44 | 45 | 12 |
| write | named | 143 | 143 | 0 | 0 | 144 |
| write | repeat | 99 | 123 | 3 | 27 | 114 |
| read | actor | 143 | 142 | 1 | 0 | 143 |
| read | previous | 49 | 48 | 2 | 1 | 135 |
| read | named | 143 | 144 | 0 | 1 | 143 |
| read | repeat | 99 | 120 | 8 | 29 | 95 |

Each comparison uses the same 144 histories. Write means swap while reading the key, read means swap during the questions. Invalid answers count as wrong. See [pairs](attempt-01.pairs.csv), [trace](attempt-01.jsonl) and [timing](attempt-01.summary.json).
