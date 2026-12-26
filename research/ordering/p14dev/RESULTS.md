# P14 development · Can Qwen do the lookup without intervention?

Two objects (fan and rock), two layouts, both true choices and both reassignments gave 16 histories per format. Each question ran on a fresh copy of an intact cache. No choice was temporarily changed.

| Format | Original ID | New ID | Chosen item's color | Color by new ID | Valid replies |
|---|---:|---:|---:|---:|---:|
| Prose | 9/16 | 13/16 | 1/16 | 16/16 | 60/64 |
| Explicit old/new tags | 16/16 | 5/16 | 0/16 | 16/16 | 60/64 |
| Compact lookup key | 16/16 | 8/16 | 6/16 | 15/16 | 61/64 |

None passed. The threshold was at least 85% on each question, 95% valid in total and one layout where both choices and both reassignments worked on every question. No format met the last requirement. The prespecified fallback selected the compact key on chosen-color accuracy for a separate diagnostic on fresh objects.

For example, David chose fan V in the first prose record. Its new letter was L. The color key assigned black to L and pink to V. On separate copies Qwen gave the right original and new letters, and said L was black. It answered **pink** for David's fan. This error required no altered cache.

[Materials](manifest.json) · [Trace](attempt-01.jsonl) · [All 48 histories](attempt-01.pairs.csv) · [Summary](attempt-01.summary.json)
