# Inference costs on the Apple M4

Each column covers one complete trace. The total includes setup, checks, synchronization, logging and 12 sanity readouts. Component timings can overlap. Each prefill costs a call. The last prompt call also produces the first output token. Each later token, including stop, costs another call. Capped and malformed counts can overlap. The [log](EXPERIMENTS.md) includes failed attempts and offline overhead.

For P28–P31, the basic readout timings start at the final prompt call. Request timings include the revision and cache operations across all questions and repeats. For the chosen-color question alone, use the [P28 paired requests](repair/p28/attempt-01.pairs.csv).

P32 includes three extra identity and reverse-order checks. P32 and P33 readout times begin at the final prompt call. See [P33](repair/p33/README.md) for request timings including row selection, copying, parsing and any software lookup. Its scoring runs offline.

## Reference

| Measurement | [P01](reference/p01/attempt-02.summary.json) | [P02](reference/p02/attempt-01.summary.json) | [P03](reference/p03/attempt-01.summary.json) | [P04](reference/p04/attempt-01.summary.json) |
|---|---:|---:|---:|---:|
| Trace (s) | 227.217 | 237.622 | 282.568 | 265.377 |
| Peak MLX (GB) | 3.166 | 3.098 | 3.102 | 2.989 |
| Input and model checks (s) | 1.507 | 1.518 | 1.840 | 1.954 |
| Backend and loading (s) | 0.152 | 0.147 | 0.158 | 0.147 |
| Prefills | 552 | 600 | 216 | 2028 |
| Prefill tokens | 11076 | 9792 | 3888 | 9174 |
| Prefill (s) | 38.971 | 34.508 | 14.681 | 78.394 |
| Cache copies | 2448 | 3120 | 2688 | 1680 |
| Cache copies including checks (s) | 16.696 | 20.491 | 7.835 | 4.946 |
| Readouts excluding sanity checks | 1536 | 1632 | 1728 | 1152 |
| Readout input tokens | 24576 | 26112 | 32832 | 26208 |
| Readout output tokens | 4262 | 4533 | 4641 | 3358 |
| Readout time (s) | 154.753 | 164.445 | 244.847 | 170.905 |
| Median first token (ms) | 52.295 | 52.270 | 98.163 | 99.163 |
| Median subsequent token (ms) | 27.280 | 27.271 | 24.761 | 24.788 |
| Median completion (ms) | 105.557 | 105.439 | 146.754 | 148.638 |
| Capped answers | 0 | 3 | 0 | 0 |
| Malformed answers | 0 | 3 | 0 | 0 |
| Sanity checks (s) | 1.715 | 1.731 | 1.713 | 1.718 |
| First check, included (s) | 0.154 | 0.153 | 0.155 | 0.152 |
| Decode checks (s) | 0.599 | 0.641 | 0.511 | 0.348 |
| Scoring (s) | 4.406 | 4.590 | 8.401 | 5.545 |
| Trace logging (s) | 0.283 | 0.303 | 0.105 | 0.127 |
| Total input tokens | 35913 | 36165 | 36981 | 35643 |
| Total output tokens | 4292 | 4563 | 4671 | 3388 |
| Total model calls | 4844 | 5163 | 4887 | 5416 |

| Measurement | [P05](reference/p05/attempt-01.summary.json) | [P06](reference/p06/attempt-01.summary.json) | [P07](reference/p07/attempt-01.summary.json) |
|---|---:|---:|---:|
| Trace (s) | 224.534 | 126.180 | 47.810 |
| Peak MLX (GB) | 3.012 | 2.823 | 2.748 |
| Input and model checks (s) | 2.065 | 2.108 | 1.524 |
| Backend and loading (s) | 0.149 | 0.150 | 0.176 |
| Prefills | 768 | 408 | 128 |
| Prefill tokens | 4458 | 2892 | 1160 |
| Prefill (s) | 32.365 | 19.732 | 7.110 |
| Cache copies | 2040 | 984 | 376 |
| Cache copies including checks (s) | 5.822 | 5.754 | 2.421 |
| Readouts excluding sanity checks | 1152 | 576 | 232 |
| Readout input tokens | 27648 | 13824 | 5368 |
| Readout output tokens | 3526 | 1768 | 625 |
| Readout time (s) | 175.277 | 91.981 | 34.150 |
| Median first token (ms) | 99.358 | 100.003 | 97.959 |
| Median subsequent token (ms) | 24.791 | 29.242 | 29.216 |
| Median completion (ms) | 149.167 | 158.647 | 154.515 |
| Capped answers | 14 | 8 | 2 |
| Malformed answers | 14 | 8 | 2 |
| Sanity checks (s) | 1.725 | 1.731 | 1.702 |
| First check, included (s) | 0.157 | 0.150 | 0.148 |
| Decode checks (s) | 0.347 | 0.273 | 0.105 |
| Scoring (s) | 5.533 | 3.372 | 0.005 |
| Trace logging (s) | 0.096 | 0.156 | 0.072 |
| Total input tokens | 32367 | 16977 | 6789 |
| Total output tokens | 3556 | 1798 | 655 |
| Total model calls | 4324 | 2206 | 783 |

## Retrieval

| Measurement | [P08](retrieval/p08/attempt-01.summary.json) | [P09](retrieval/p09/attempt-01.summary.json) | [P10](retrieval/p10/attempt-01.summary.json) | [P11](retrieval/p11/attempt-01.summary.json) |
|---|---:|---:|---:|---:|
| Trace (s) | 57.488 | 142.942 | 144.927 | 181.937 |
| Peak MLX (GB) | 2.673 | 2.919 | 2.954 | 3.067 |
| Input and model checks (s) | 1.783 | 1.559 | 1.668 | 1.573 |
| Backend and loading (s) | 0.155 | 0.153 | 0.147 | 0.148 |
| Prefills | 140 | 144 | 648 | 432 |
| Prefill tokens | 1964 | 2448 | 10584 | 7056 |
| Prefill (s) | 8.646 | 8.723 | 36.348 | 24.359 |
| Cache copies | 488 | 1608 | 2016 | 2400 |
| Cache copies including checks (s) | 3.163 | 11.276 | 7.750 | 8.606 |
| Readouts excluding sanity checks | 348 | 816 | 720 | 1056 |
| Readout input tokens | 7392 | 15312 | 13392 | 19488 |
| Readout output tokens | 773 | 2007 | 1667 | 2594 |
| Readout time (s) | 41.019 | 114.068 | 92.904 | 140.658 |
| Median first token (ms) | 97.776 | 97.731 | 96.528 | 96.784 |
| Median subsequent token (ms) | 28.807 | 28.937 | 24.744 | 24.724 |
| Median completion (ms) | 127.361 | 129.463 | 121.513 | 121.949 |
| Capped answers | 0 | 3 | 3 | 2 |
| Malformed answers | 0 | 3 | 3 | 6 |
| Sanity checks (s) | 1.701 | 1.705 | 1.704 | 1.706 |
| First check, included (s) | 0.150 | 0.153 | 0.159 | 0.152 |
| Decode checks (s) | 0.152 | 0.350 | 0.214 | 0.315 |
| Scoring (s) | 0.022 | 0.033 | 0.040 | 0.029 |
| Trace logging (s) | 0.096 | 0.194 | 0.070 | 0.085 |
| Total input tokens | 9617 | 18021 | 24237 | 26805 |
| Total output tokens | 803 | 2037 | 1697 | 2624 |
| Total model calls | 943 | 2181 | 2345 | 3056 |

| Measurement | [P12](retrieval/p12/attempt-01.summary.json) |
|---|---:|
| Trace (s) | 120.527 |
| Peak MLX (GB) | 2.920 |
| Input and model checks (s) | 1.517 |
| Backend and loading (s) | 0.143 |
| Prefills | 312 |
| Prefill tokens | 7248 |
| Prefill (s) | 23.839 |
| Cache copies | 1488 |
| Cache copies including checks (s) | 5.561 |
| Readouts excluding sanity checks | 600 |
| Readout input tokens | 10896 |
| Readout output tokens | 1700 |
| Readout time (s) | 84.674 |
| Median first token (ms) | 96.734 |
| Median subsequent token (ms) | 24.793 |
| Median completion (ms) | 146.231 |
| Capped answers | 0 |
| Malformed answers | 0 |
| Sanity checks (s) | 1.708 |
| First check, included (s) | 0.149 |
| Decode checks (s) | 0.183 |
| Scoring (s) | 0.022 |
| Trace logging (s) | 0.057 |
| Total input tokens | 18405 |
| Total output tokens | 1730 |
| Total model calls | 2042 |

## Ordering

| Measurement | [P13](ordering/p13/attempt-01.summary.json) | [P14](ordering/p14/attempt-01.summary.json) | [P14DEV](ordering/p14dev/attempt-01.summary.json) | [P15](ordering/p15/attempt-01.summary.json) |
|---|---:|---:|---:|---:|
| Trace (s) | 401.975 | 182.945 | 60.012 | 477.415 |
| Peak MLX (GB) | 2.877 | 3.097 | 2.561 | 2.877 |
| Input and model checks (s) | 1.496 | 2.040 | 1.919 | 1.586 |
| Backend and loading (s) | 0.170 | 0.149 | 0.150 | 0.152 |
| Prefills | 696 | 512 | 192 | 740 |
| Prefill tokens | 10728 | 12624 | 5800 | 18540 |
| Prefill (s) | 38.230 | 56.061 | 26.558 | 74.928 |
| Cache copies | 4584 | 2288 | 276 | 5020 |
| Cache copies including checks (s) | 31.735 | 8.308 | 1.858 | 36.752 |
| Readouts excluding sanity checks | 2232 | 1056 | 216 | 2460 |
| Readout input tokens | 40920 | 17424 | 4068 | 45100 |
| Readout output tokens | 5622 | 2809 | 511 | 6087 |
| Readout time (s) | 317.054 | 111.164 | 27.332 | 349.178 |
| Median first token (ms) | 98.731 | 52.353 | 99.429 | 99.324 |
| Median subsequent token (ms) | 29.195 | 24.800 | 29.195 | 29.327 |
| Median completion (ms) | 147.180 | 77.173 | 128.913 | 130.647 |
| Capped answers | 0 | 113 | 11 | 1 |
| Malformed answers | 0 | 114 | 11 | 1 |
| Sanity checks (s) | 1.702 | 1.715 | 1.701 | 1.706 |
| First check, included (s) | 0.152 | 0.153 | 0.148 | 0.152 |
| Decode checks (s) | 0.968 | 0.314 | 0.101 | 1.078 |
| Scoring (s) | 0.046 | 0.013 | 0.010 | 0.046 |
| Trace logging (s) | 0.623 | 0.081 | 0.067 | 0.784 |
| Total input tokens | 51909 | 30309 | 10129 | 63901 |
| Total output tokens | 5652 | 2839 | 541 | 6117 |
| Total model calls | 6348 | 3351 | 733 | 6857 |

## Binding

| Measurement | [P16](binding/p16/attempt-01.summary.json) | [P17](binding/p17/attempt-01.summary.json) | [P18](binding/p18/attempt-02.summary.json) | [P19](binding/p19/attempt-01.summary.json) |
|---|---:|---:|---:|---:|
| Trace (s) | 280.618 | 269.763 | 239.848 | 253.596 |
| Peak MLX (GB) | 2.915 | 2.915 | 2.915 | 2.915 |
| Input and model checks (s) | 1.463 | 1.489 | 1.513 | 1.516 |
| Backend and loading (s) | 0.154 | 0.151 | 0.142 | 0.145 |
| Prefills | 120 | 120 | 240 | 240 |
| Prefill tokens | 1896 | 1896 | 3792 | 3792 |
| Prefill (s) | 6.811 | 6.815 | 13.294 | 13.504 |
| Cache copies | 2760 | 2760 | 2200 | 2248 |
| Cache copies including checks (s) | 16.521 | 9.727 | 7.274 | 9.239 |
| Readouts excluding sanity checks | 1760 | 1760 | 1568 | 1568 |
| Readout input tokens | 31680 | 31680 | 28224 | 28224 |
| Readout output tokens | 4319 | 4430 | 3719 | 3818 |
| Readout time (s) | 245.927 | 244.758 | 209.730 | 216.651 |
| Median first token (ms) | 99.274 | 99.194 | 98.182 | 98.832 |
| Median subsequent token (ms) | 28.556 | 24.921 | 24.806 | 26.221 |
| Median completion (ms) | 130.288 | 146.529 | 124.932 | 133.115 |
| Capped answers | 0 | 0 | 2 | 1 |
| Malformed answers | 0 | 0 | 2 | 1 |
| Sanity checks (s) | 1.732 | 1.737 | 1.735 | 1.735 |
| First check, included (s) | 0.160 | 0.156 | 0.157 | 0.156 |
| Decode checks (s) | 0.718 | 0.555 | 0.513 | 0.575 |
| Scoring (s) | 0.026 | 0.015 | 0.017 | 0.019 |
| Trace logging (s) | 0.347 | 0.139 | 0.146 | 0.404 |
| Total input tokens | 33837 | 33837 | 32277 | 32277 |
| Total output tokens | 4349 | 4460 | 3749 | 3848 |
| Total model calls | 4469 | 4580 | 3989 | 4088 |

| Measurement | [P20](binding/p20/attempt-01.summary.json) | [P21](binding/p21/attempt-01.summary.json) | [P22](binding/p22/attempt-01.summary.json) | [P23](binding/p23/attempt-01.summary.json) |
|---|---:|---:|---:|---:|
| Trace (s) | 266.968 | 420.039 | 95.747 | 425.301 |
| Peak MLX (GB) | 2.915 | 2.953 | 2.994 | 3.029 |
| Input and model checks (s) | 1.543 | 1.821 | 1.889 | 1.840 |
| Backend and loading (s) | 0.153 | 0.153 | 0.150 | 0.149 |
| Prefills | 240 | 384 | 192 | 392 |
| Prefill tokens | 3792 | 5856 | 2976 | 6072 |
| Prefill (s) | 13.946 | 21.410 | 10.363 | 22.510 |
| Cache copies | 2248 | 3568 | 976 | 3568 |
| Cache copies including checks (s) | 13.376 | 21.617 | 6.058 | 21.562 |
| Readouts excluding sanity checks | 1568 | 2480 | 520 | 2480 |
| Readout input tokens | 28224 | 44144 | 9256 | 44144 |
| Readout output tokens | 3685 | 5749 | 1203 | 5783 |
| Readout time (s) | 221.460 | 352.230 | 71.200 | 356.382 |
| Median first token (ms) | 99.964 | 100.678 | 99.188 | 103.974 |
| Median subsequent token (ms) | 29.373 | 29.437 | 29.127 | 29.683 |
| Median completion (ms) | 135.065 | 137.709 | 129.151 | 139.709 |
| Capped answers | 0 | 0 | 0 | 2 |
| Malformed answers | 0 | 0 | 0 | 3 |
| Sanity checks (s) | 1.734 | 1.740 | 1.718 | 1.733 |
| First check, included (s) | 0.155 | 0.152 | 0.156 | 0.153 |
| Decode checks (s) | 0.703 | 1.130 | 0.236 | 1.124 |
| Scoring (s) | 0.027 | 0.057 | 0.019 | 0.056 |
| Trace logging (s) | 0.386 | 0.610 | 0.136 | 0.613 |
| Total input tokens | 32277 | 50261 | 12493 | 50477 |
| Total output tokens | 3715 | 5779 | 1233 | 5813 |
| Total model calls | 3955 | 6163 | 1425 | 6205 |

## Repair

| Measurement | [P24](repair/p24/attempt-01.summary.json) | [P25](repair/p25/attempt-01.summary.json) | [P26](repair/p26/attempt-01.summary.json) | [P27](repair/p27/attempt-01.summary.json) |
|---|---:|---:|---:|---:|
| Trace (s) | 299.281 | 298.784 | 265.610 | 523.023 |
| Peak MLX (GB) | 2.664 | 2.664 | 2.726 | 2.726 |
| Input and model checks (s) | 4.033 | 4.124 | 1.506 | 1.600 |
| Backend and loading (s) | 0.149 | 0.146 | 0.172 | 0.151 |
| Prefills | 288 | 288 | 528 | 1416 |
| Prefill tokens | 23472 | 23472 | 6816 | 21048 |
| Prefill (s) | 83.323 | 85.154 | 25.904 | 94.997 |
| Cache copies | 1784 | 1784 | 2472 | 4224 |
| Cache copies including checks (s) | 7.007 | 6.242 | 13.966 | 28.029 |
| Readouts excluding sanity checks | 1480 | 1480 | 1600 | 2592 |
| Readout input tokens | 26936 | 33152 | 28800 | 46656 |
| Readout output tokens | 3481 | 3310 | 3666 | 6541 |
| Readout time (s) | 201.472 | 199.958 | 217.097 | 380.594 |
| Median first token (ms) | 99.184 | 100.766 | 99.157 | 100.546 |
| Median subsequent token (ms) | 25.143 | 25.190 | 29.351 | 29.641 |
| Median completion (ms) | 129.325 | 130.780 | 129.098 | 146.080 |
| Capped answers | 1 | 1 | 1 | 0 |
| Malformed answers | 1 | 1 | 1 | 19 |
| Sanity checks (s) | 1.698 | 1.713 | 1.729 | 1.794 |
| First check, included (s) | 0.148 | 0.149 | 0.156 | 0.214 |
| Decode checks (s) | 0.511 | 0.490 | 0.695 | 1.214 |
| Scoring (s) | 0.021 | 0.019 | 0.037 | 0.064 |
| Trace logging (s) | 0.184 | 0.159 | 0.378 | 1.078 |
| Total input tokens | 50669 | 56885 | 35877 | 67965 |
| Total output tokens | 3511 | 3340 | 3696 | 6571 |
| Total model calls | 3799 | 3628 | 4224 | 7987 |
| Row selection (ms) | — | — | 0.763 | 5.483 |
| Reusing old spans (s) | — | — | 0.413 | 3.945 |

| Measurement | [P28](repair/p28/attempt-01.summary.json) | [P29](repair/p29/attempt-01.summary.json) | [P30](repair/p30/attempt-01.summary.json) | [P31](repair/p31/attempt-01.summary.json) |
|---|---:|---:|---:|---:|
| Trace (s) | 260.707 | 648.357 | 646.888 | 508.534 |
| Peak MLX (GB) | 2.670 | 2.668 | 2.668 | 2.665 |
| Input and model checks (s) | 1.614 | 1.606 | 1.828 | 2.336 |
| Backend and loading (s) | 0.148 | 0.150 | 0.148 | 0.149 |
| Prefills | 708 | 4292 | 3400 | 960 |
| Prefill tokens | 3780 | 9356 | 9496 | 5424 |
| Prefill (s) | 24.272 | 119.808 | 98.580 | 36.761 |
| Cache copies | 912 | 2016 | 2112 | 1776 |
| Cache copies including checks (s) | 2.045 | 6.931 | 4.754 | 4.088 |
| Readouts excluding sanity checks | 864 | 1968 | 2016 | 1584 |
| Readout input tokens | 46416 | 91240 | 99152 | 88896 |
| Readout output tokens | 2284 | 4972 | 5351 | 3898 |
| Readout time (s) | 226.738 | 490.174 | 524.200 | 457.028 |
| Median first token (ms) | 193.553 | 201.005 | 203.859 | 214.340 |
| Median subsequent token (ms) | 24.841 | 25.389 | 25.112 | 25.168 |
| Median completion (ms) | 241.732 | 242.894 | 245.400 | 263.921 |
| Capped answers | 0 | 0 | 0 | 0 |
| Malformed answers | 0 | 0 | 0 | 0 |
| Sanity checks (s) | 1.718 | 1.713 | 1.711 | 1.738 |
| First check, included (s) | 0.151 | 0.150 | 0.144 | 0.158 |
| Decode checks (s) | 0.249 | 0.686 | 0.586 | 0.470 |
| Scoring (s) | 0.076 | 0.027 | 0.030 | 0.017 |
| Trace logging (s) | 0.072 | 0.473 | 0.211 | 0.121 |
| Total input tokens | 50457 | 100857 | 108909 | 94581 |
| Total output tokens | 2314 | 5002 | 5381 | 3928 |
| Total model calls | 3022 | 9294 | 8781 | 4888 |
| Row selection (ms) | 2.683 | 20.623 | 15.502 | 2.975 |
| Reusing old spans (s) | 1.414 | 12.538 | 6.880 | 1.778 |
| Median request through first token (ms) | 245.721 | 285.480 | 275.091 | 245.585 |
| Median request through stop or cap (ms) | 280.558 | 319.740 | 315.651 | 295.050 |
| Median request through verification (ms) | 284.936 | 329.827 | 320.838 | 298.409 |

| Measurement | [P32](repair/p32/attempt-01.summary.json) | [P33](repair/p33/attempt-01.summary.json) |
|---|---:|---:|
| Trace (s) | 578.639 | 305.655 |
| Peak MLX (GB) | 3.161 | 2.765 |
| Input and model checks (s) | 1.762 | 1.541 |
| Backend and loading (s) | 0.172 | 0.153 |
| Prefills | 194 | 696 |
| Prefill tokens | 2476 | 3488 |
| Prefill (s) | 9.871 | 24.196 |
| Cache copies | 3160 | 1040 |
| Cache copies including checks (s) | 12.684 | 3.969 |
| Readouts excluding sanity checks | 2880 | 1008 |
| Readout input tokens | 109824 | 51312 |
| Readout output tokens | 7012 | 3401 |
| Readout time (s) | 548.553 | 266.072 |
| Median first token (ms) | 148.866 | 192.289 |
| Median subsequent token (ms) | 25.238 | 25.264 |
| Median completion (ms) | 185.618 | 248.119 |
| Capped answers | 0 | 0 |
| Malformed answers | 0 | 8 |
| Sanity checks (s) | 2.450 | 1.715 |
| First check, included (s) | 0.184 | 0.149 |
| Decode checks (s) | 0.999 | 0.367 |
| Scoring (s) | 0.180 | — |
| Trace logging (s) | 0.326 | 0.177 |
| Total input tokens | 112663 | 55061 |
| Total output tokens | 7051 | 3431 |
| Total model calls | 7245 | 4127 |
| Row selection (ms) | 8.571 | 6.250 |
| Mask checks (s) | 0.005 | 0.007 |
| Parsing (ms) | — | 9.585 |
| Software lookup (ms) | — | 0.324 |
| Reusing old spans (s) | — | 2.477 |
| Request checks (s) | — | 4.766 |
