# Morning costs on the local M4

Within each run the trace includes CPU overhead, checks and synchronized MLX work. Component timings describe parts of that trace. Each of the 12 extra sanity readouts per run contributes to total costs. Together these use 30 calls and 30 output IDs in each run. Each other readout starts with the question in one forward pass. Every subsequent token needs another call. Prefills are additional calls. Replacing cache positions also takes time. The conditions test behavior, so these timings cannot establish a speedup.

| Measurement | P08 | P09 | P10 | P11 | P12 |
|---|---:|---:|---:|---:|---:|
| Trace (s) | 57.488 | 142.942 | 144.927 | 181.937 | 120.527 |
| Peak MLX (GB) | 2.673 | 2.919 | 2.954 | 3.067 | 2.920 |
| Verification (s) | 1.783 | 1.559 | 1.668 | 1.573 | 1.517 |
| Backend and loading (s) | 0.155 | 0.153 | 0.147 | 0.148 | 0.143 |
| Prefills | 140 | 144 | 648 | 432 | 312 |
| Prefill IDs | 1964 | 2448 | 10584 | 7056 | 7248 |
| Prefill (s) | 8.646 | 8.723 | 36.348 | 24.359 | 23.839 |
| Forks | 488 | 1608 | 2016 | 2400 | 1488 |
| Forks including checks (s) | 3.163 | 11.276 | 7.750 | 8.606 | 5.561 |
| Other timed checks (s) | 0.437 | 2.974 | 3.713 | 4.135 | 2.710 |
| Readouts excluding sanity checks | 348 | 816 | 720 | 1056 | 600 |
| Readout question IDs | 7392 | 15312 | 13392 | 19488 | 10896 |
| Readout output IDs and calls | 773 | 2007 | 1667 | 2594 | 1700 |
| Readout time (s) | 41.019 | 114.068 | 92.904 | 140.658 | 84.674 |
| Median time to first ID (ms) | 97.776 | 97.731 | 96.528 | 96.784 | 96.734 |
| Median completion (ms) | 127.361 | 129.463 | 121.513 | 121.949 | 146.231 |
| Capped / malformed | 0 / 0 | 3 / 3 | 3 / 3 | 2 / 6 | 0 / 0 |
| Sanity checks (s) | 1.701 | 1.705 | 1.704 | 1.706 | 1.708 |
| First check, included (s) | 0.150 | 0.153 | 0.159 | 0.152 | 0.149 |
| Decode checks (s) | 0.152 | 0.350 | 0.214 | 0.315 | 0.183 |
| Scoring (s) | 0.022 | 0.033 | 0.040 | 0.029 | 0.022 |
| Trace logging (s) | 0.096 | 0.194 | 0.070 | 0.085 | 0.057 |
| All input IDs | 9617 | 18021 | 24237 | 26805 | 18405 |
| All output IDs | 803 | 2037 | 1697 | 2624 | 1730 |
| All model calls | 943 | 2181 | 2345 | 3056 | 2042 |

The [experiment log](../EXPERIMENTS.md) adds process wall time, CPU preflights and post-run analyses. See the individual trace files for raw per-token timings and all failed answers.
