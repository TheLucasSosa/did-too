# P02 · Paired generation audit

Each row covers 48 donor–legend pairs from 24 records in four families. Clean and identity results are shared across donors. Each cell counts a pair unless marked as a single actor. The original letter stays visible in all but the explicit source interventions. The donor letter points to another color in the same legend.

A selective hit requires the first answer to be correct and the second to name the donor color. A foil hit uses the third color instead. New hits start from two correct answers. A crossover requires a selective hit on both legends for one donor, or under both donors for a single record. Each crossover column has 24 opportunities. The final column counts pairs where either person gave an answer outside the three colors.

## Ellipsis

| Condition | Both right | First donor | Second donor | Selective | Foil | New | Both legends | Both donors | Invalid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| clean | 44 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 2 |
| identity | 44 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 2 |
| stale | 38 | 0 | 3 | 3 | 3 | 2 | 1 | 0 | 4 |
| fresh_phrase | 38 | 0 | 3 | 3 | 3 | 2 | 1 | 0 | 4 |
| fresh_neutral | 39 | 0 | 3 | 3 | 2 | 2 | 1 | 0 | 4 |
| both | 41 | 0 | 1 | 1 | 2 | 0 | 0 | 0 | 4 |
| source_write | 1 | 46 | 39 | 0 | 0 | 0 | 0 | 0 | 1 |
| source_read | 45 | 0 | 2 | 2 | 1 | 1 | 0 | 0 | 0 |
| source | 0 | 47 | 40 | 0 | 0 | 0 | 0 | 0 | 1 |

### New selective hits

| Condition | Key | Donor | First answer | Second answer | Unused color |
|---|---|---|---|---|---|
| stale | bus-ellipsis-K-0 | T | black | pink | white |
| stale | bus-ellipsis-K-1 | T | black | white | pink |
| fresh_phrase | bus-ellipsis-K-0 | T | black | pink | white |
| fresh_phrase | bus-ellipsis-K-1 | T | black | white | pink |
| fresh_neutral | bus-ellipsis-K-0 | T | black | pink | white |
| fresh_neutral | bus-ellipsis-K-1 | T | black | white | pink |
| source_read | bus-ellipsis-K-1 | T | black | white | pink |

## Overt

| Condition | Both right | First donor | Second donor | Selective | Foil | New | Both legends | Both donors | Invalid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| clean | 44 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 4 |
| identity | 44 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 4 |
| stale | 45 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 3 |
| fresh_phrase | 44 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 4 |
| fresh_neutral | 44 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 4 |
| both | 45 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 3 |
| source_write | 0 | 48 | 43 | 0 | 0 | 0 | 0 | 0 | 0 |
| source_read | 48 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| source | 0 | 47 | 43 | 0 | 0 | 0 | 0 | 0 | 1 |

The columns can overlap. Questions, alternative letters, conditions and legends share content. These counts describe the four fixtures only.

[Raw run](attempt-01.jsonl) · [Paired CSV](attempt-01.pairs.csv) · [Summary and timings](attempt-01.summary.json)
