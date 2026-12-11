# Simulator validation (protocol §6)

Runs: 20261211T011829Z_e0_calibration_r1, 20261211T013031Z_e0_calibration_r2, 20261211T014055Z_e0_calibration_r3, 20261211T020644Z_e0_cpu_coupling_r1

Each metric is judged against the spread (max - min) of the measured value across the runs that have the phase; `within` means the largest simulated error on any run is no larger than that spread. A phase seen in only one run has no spread: it is listed (within = None) but not counted in the summary.

## Summary by variant

| variant | attainment within spread | max attainment error | TTFT/TPOT percentiles within | completed requests within |
| --- | --- | --- | --- | --- |
| full | 12/12 | 0.167 | 20/24 | 6/6 |
| scalar_capacity | 10/12 | 0.667 | 14/24 | 6/6 |
| constant_capacity | 10/12 | 0.357 | 11/24 | 2/6 |
| sync_scheduling | 12/12 | 0.262 | 18/24 | 6/6 |
| no_stalls | 12/12 | 0.167 | 19/24 | 6/6 |

## Full model, per phase

| phase | metric | measured (per run) | simulated (per run) | max abs error | spread | within |
| --- | --- | --- | --- | --- | --- | --- |
| decode_c1 | ttft_ms_p50 | 70, 72, 55 | 70, 71, 54 | 0.816 | 17.6 | True |
| decode_c1 | ttft_ms_p90 | 124, 76, 78 | 122, 75, 78 | 1.16 | 47.7 | True |
| decode_c1 | tpot_ms_p50 | 23, 24, 25 | 23, 24, 25 | 0.219 | 1.25 | True |
| decode_c1 | tpot_ms_p90 | 24, 24, 28 | 24, 25, 28 | 0.179 | 4.22 | True |
| decode_c1 | attain_server | 1.000, 1.000, 1.000 | 1.000, 1.000, 1.000 | 0 | 0 | True |
| decode_c1 | attain_interactive | 1.000, 1.000, 1.000 | 1.000, 1.000, 1.000 | 0 | 0 | True |
| decode_c1 | n | 9.000, 9.000, 8.000 | 9.000, 9.000, 8.000 | 0 | 1 | True |
| decode_c32 | ttft_ms_p50 | 136, 134, 140 | 146, 131, 137 | 9.54 | 5.95 | False |
| decode_c32 | ttft_ms_p90 | 487, 465, 453 | 713, 545, 446 | 226 | 34.3 | False |
| decode_c32 | tpot_ms_p50 | 32, 35, 35 | 33, 36, 36 | 0.357 | 2.94 | True |
| decode_c32 | tpot_ms_p90 | 36, 36, 37 | 36, 37, 38 | 0.43 | 1.54 | True |
| decode_c32 | attain_server | 1.000, 1.000, 1.000 | 1.000, 1.000, 1.000 | 0 | 0 | True |
| decode_c32 | attain_interactive | 0.290, 0.050, 0.036 | 0.130, 0.050, 0.036 | 0.16 | 0.254 | True |
| decode_c32 | n | 210, 201, 193 | 207, 201, 193 | 3 | 17 | True |
| decode_c8 | ttft_ms_p50 | 101, 105, 103 | 101, 104, 102 | 0.596 | 3.56 | True |
| decode_c8 | ttft_ms_p90 | 303, 300, 359 | 331, 364, 383 | 63.7 | 58.7 | False |
| decode_c8 | tpot_ms_p50 | 29, 30, 30 | 29, 30, 30 | 0.0808 | 0.542 | True |
| decode_c8 | tpot_ms_p90 | 30, 30, 30 | 30, 30, 30 | 0.129 | 0.426 | True |
| decode_c8 | attain_server | 1.000, 1.000, 1.000 | 1.000, 1.000, 1.000 | 0 | 0 | True |
| decode_c8 | attain_interactive | 1.000, 0.845, 0.932 | 1.000, 0.845, 0.949 | 0.0169 | 0.155 | True |
| decode_c8 | n | 61, 58, 59 | 61, 58, 59 | 0 | 3 | True |
| decode_c96 | ttft_ms_p50 | 25387, 18670, 18465 | 25285, 18645, 18530 | 102 | 6.92e+03 | True |
| decode_c96 | ttft_ms_p90 | 26738, 28869, 28289 | 26930, 28763, 28478 | 192 | 2.13e+03 | True |
| decode_c96 | tpot_ms_p50 | 45, 56, 54 | 45, 56, 55 | 1.16 | 10.5 | True |
| decode_c96 | tpot_ms_p90 | 64, 82, 78 | 63, 79, 79 | 2.59 | 18.2 | True |
| decode_c96 | attain_server | 0.089, 0.067, 0.065 | 0.078, 0.067, 0.066 | 0.0109 | 0.0245 | True |
| decode_c96 | attain_interactive | 0.000, 0.000, 0.000 | 0.000, 0.000, 0.000 | 0 | 0 | True |
| decode_c96 | n | 191, 180, 186 | 192, 178, 182 | 4 | 11 | True |
| main | ttft_ms_p50 | 106 | 108 | 2.44 | nan | None |
| main | ttft_ms_p90 | 125 | 116 | 9.14 | nan | None |
| main | tpot_ms_p50 | 30 | 30 | 0.105 | nan | None |
| main | tpot_ms_p90 | 30 | 30 | 0.0749 | nan | None |
| main | attain_server | 1.000 | 1.000 | 0 | nan | None |
| main | attain_interactive | 0.560 | 0.523 | 0.0365 | nan | None |
| main | n | 577 | 579 | 2 | nan | None |
| mixed_c24 | ttft_ms_p50 | 13584, 10956, 12978 | 13576, 10524, 13041 | 433 | 2.63e+03 | True |
| mixed_c24 | ttft_ms_p90 | 17429, 14343, 16214 | 15790, 13806, 15904 | 1.64e+03 | 3.09e+03 | True |
| mixed_c24 | tpot_ms_p50 | 48, 56, 52 | 49, 57, 53 | 1.1 | 7.78 | True |
| mixed_c24 | tpot_ms_p90 | 54, 61, 64 | 54, 69, 64 | 7.24 | 9.49 | True |
| mixed_c24 | attain_server | 0.067, 0.072, 0.091 | 0.066, 0.072, 0.091 | 0.00109 | 0.0242 | True |
| mixed_c24 | attain_interactive | 0.000, 0.000, 0.000 | 0.000, 0.000, 0.000 | 0 | 0 | True |
| mixed_c24 | n | 60, 69, 66 | 61, 69, 66 | 1 | 9 | True |
| prefill_c2 | ttft_ms_p50 | 1670, 1714, 1702 | 1655, 1727, 1701 | 14.5 | 44.6 | True |
| prefill_c2 | ttft_ms_p90 | 1963, 2023, 1966 | 1963, 2002, 1986 | 21 | 59.6 | True |
| prefill_c2 | tpot_ms_p50 | 64, 62, 62 | 60, 62, 62 | 3.85 | 1.47 | False |
| prefill_c2 | tpot_ms_p90 | 97, 101, 99 | 96, 100, 97 | 2.16 | 4.47 | True |
| prefill_c2 | attain_server | 0.932, 0.643, 0.976 | 0.955, 0.810, 0.977 | 0.167 | 0.333 | True |
| prefill_c2 | attain_interactive | 0.000, 0.000, 0.000 | 0.000, 0.000, 0.000 | 0 | 0 | True |
| prefill_c2 | n | 44, 42, 42 | 44, 42, 44 | 2 | 2 | True |

## Ablation `scalar_capacity`: metrics outside the spread

| phase | metric | measured (per run) | simulated (per run) | max abs error | spread | within |
| --- | --- | --- | --- | --- | --- | --- |
| decode_c32 | ttft_ms_p50 | 136, 134, 140 | 141, 131, 133 | 6.52 | 5.95 | False |
| decode_c32 | ttft_ms_p90 | 487, 465, 453 | 726, 590, 470 | 240 | 34.3 | False |
| decode_c8 | ttft_ms_p50 | 101, 105, 103 | 124, 125, 125 | 22.8 | 3.56 | False |
| decode_c8 | ttft_ms_p90 | 303, 300, 359 | 369, 393, 427 | 92.9 | 58.7 | False |
| decode_c8 | tpot_ms_p50 | 29, 30, 30 | 30, 30, 30 | 0.66 | 0.542 | False |
| decode_c8 | tpot_ms_p90 | 30, 30, 30 | 30, 31, 31 | 0.724 | 0.426 | False |
| decode_c8 | attain_interactive | 1.000, 0.845, 0.932 | 0.700, 0.276, 0.351 | 0.581 | 0.155 | False |
| prefill_c2 | ttft_ms_p50 | 1670, 1714, 1702 | 1842, 1753, 1770 | 172 | 44.6 | False |
| prefill_c2 | ttft_ms_p90 | 1963, 2023, 1966 | 2094, 2153, 2129 | 163 | 59.6 | False |
| prefill_c2 | tpot_ms_p50 | 64, 62, 62 | 67, 60, 60 | 3.39 | 1.47 | False |
| prefill_c2 | tpot_ms_p90 | 97, 101, 99 | 103, 107, 106 | 7.02 | 4.47 | False |
| prefill_c2 | attain_server | 0.932, 0.643, 0.976 | 0.595, 0.300, 0.310 | 0.667 | 0.333 | False |

## Ablation `constant_capacity`: metrics outside the spread

| phase | metric | measured (per run) | simulated (per run) | max abs error | spread | within |
| --- | --- | --- | --- | --- | --- | --- |
| decode_c1 | tpot_ms_p50 | 23, 24, 25 | 23, 23, 23 | 1.26 | 1.25 | False |
| decode_c1 | tpot_ms_p90 | 24, 24, 28 | 23, 23, 23 | 4.77 | 4.22 | False |
| decode_c32 | ttft_ms_p50 | 136, 134, 140 | 144, 144, 144 | 10 | 5.95 | False |
| decode_c32 | ttft_ms_p90 | 487, 465, 453 | 730, 548, 445 | 243 | 34.3 | False |
| decode_c32 | tpot_ms_p50 | 32, 35, 35 | 31, 31, 31 | 4.49 | 2.94 | False |
| decode_c32 | tpot_ms_p90 | 36, 36, 37 | 32, 32, 32 | 5.19 | 1.54 | False |
| decode_c32 | attain_interactive | 0.290, 0.050, 0.036 | 0.161, 0.172, 0.371 | 0.335 | 0.254 | False |
| decode_c32 | n | 210, 201, 193 | 217, 227, 221 | 28 | 17 | False |
| decode_c8 | tpot_ms_p50 | 29, 30, 30 | 25, 25, 25 | 4.64 | 0.542 | False |
| decode_c8 | tpot_ms_p90 | 30, 30, 30 | 25, 25, 25 | 4.62 | 0.426 | False |
| decode_c8 | n | 61, 58, 59 | 67, 68, 68 | 10 | 3 | False |
| decode_c96 | ttft_ms_p90 | 26738, 28869, 28289 | 26497, 25839, 25997 | 3.03e+03 | 2.13e+03 | False |
| decode_c96 | n | 191, 180, 186 | 192, 209, 210 | 29 | 11 | False |
| prefill_c2 | ttft_ms_p50 | 1670, 1714, 1702 | 1590, 1619, 1813 | 110 | 44.6 | False |
| prefill_c2 | ttft_ms_p90 | 1963, 2023, 1966 | 1813, 1813, 1813 | 210 | 59.6 | False |
| prefill_c2 | tpot_ms_p50 | 64, 62, 62 | 57, 57, 57 | 7.14 | 1.47 | False |
| prefill_c2 | tpot_ms_p90 | 97, 101, 99 | 88, 88, 88 | 12.9 | 4.47 | False |
| prefill_c2 | attain_server | 0.932, 0.643, 0.976 | 1.000, 1.000, 0.957 | 0.357 | 0.333 | False |
| prefill_c2 | n | 44, 42, 42 | 46, 46, 46 | 4 | 2 | False |

## Ablation `sync_scheduling`: metrics outside the spread

| phase | metric | measured (per run) | simulated (per run) | max abs error | spread | within |
| --- | --- | --- | --- | --- | --- | --- |
| decode_c32 | ttft_ms_p50 | 136, 134, 140 | 96, 99, 104 | 40.6 | 5.95 | False |
| decode_c32 | ttft_ms_p90 | 487, 465, 453 | 677, 518, 423 | 190 | 34.3 | False |
| decode_c8 | ttft_ms_p50 | 101, 105, 103 | 72, 75, 73 | 29.9 | 3.56 | False |
| prefill_c2 | ttft_ms_p50 | 1670, 1714, 1702 | 1416, 1483, 1453 | 254 | 44.6 | False |
| prefill_c2 | ttft_ms_p90 | 1963, 2023, 1966 | 1492, 1534, 1511 | 489 | 59.6 | False |
| prefill_c2 | tpot_ms_p50 | 64, 62, 62 | 91, 95, 94 | 32.3 | 1.47 | False |

## Ablation `no_stalls`: metrics outside the spread

| phase | metric | measured (per run) | simulated (per run) | max abs error | spread | within |
| --- | --- | --- | --- | --- | --- | --- |
| decode_c1 | ttft_ms_p90 | 124, 76, 78 | 71, 75, 78 | 52.7 | 47.7 | False |
| decode_c32 | ttft_ms_p50 | 136, 134, 140 | 152, 131, 137 | 15.4 | 5.95 | False |
| decode_c32 | ttft_ms_p90 | 487, 465, 453 | 520, 357, 368 | 108 | 34.3 | False |
| decode_c8 | ttft_ms_p90 | 303, 300, 359 | 125, 132, 124 | 235 | 58.7 | False |
| prefill_c2 | tpot_ms_p50 | 64, 62, 62 | 60, 62, 62 | 3.85 | 1.47 | False |

## Disturbance windows, 20261211T020644Z_e0_cpu_coupling_r1

Mean TTFT and TPOT of requests sent in ON and OFF windows (5 s around each switch excluded); the simulator must reproduce the difference through s_dec(t), s_pf(t).

| source | n off | n on | TTFT off | TTFT on | TTFT on-off | TPOT off | TPOT on | TPOT on-off |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| measured | 246 | 225 | 103.9 | 114.6 | +10.73 | 28.61 | 30.19 | +1.578 |
| full | 249 | 222 | 101.6 | 113.4 | +11.80 | 28.67 | 30.28 | +1.611 |
| scalar_capacity | 247 | 222 | 122.7 | 129.4 | +6.72 | 29.17 | 30.64 | +1.472 |
| constant_capacity | 283 | 280 | 105.6 | 105.7 | +0.14 | 25.13 | 25.12 | -0.010 |
| sync_scheduling | 254 | 222 | 73.0 | 83.8 | +10.81 | 28.69 | 30.29 | +1.602 |
| no_stalls | 249 | 222 | 101.6 | 113.4 | +11.80 | 28.67 | 30.28 | +1.611 |

## Engine checks per run

- 20261211T011829Z_e0_calibration_r1: KV 344 blocks of 64, largest step 2048 tokens (budget 2048), stalls replayed 3: [[-0.32, 271.4, True], [53.61, 206.7, True], [110.7, 192.8, True]]
  - decode_c1: prefill tokens computed measured 1459, simulated 1459; mean running 1.0 vs 1.0; KV used 0.014 vs 0.014; simulated preemptions 0
  - decode_c8: prefill tokens computed measured 8737, simulated 8737; mean running 7.4 vs 7.4; KV used 0.105 vs 0.105; simulated preemptions 0
  - decode_c32: prefill tokens computed measured 26749, simulated 29143; mean running 29.4 vs 29.1; KV used 0.417 vs 0.412; simulated preemptions 0
  - decode_c96: prefill tokens computed measured 134759, simulated 137890; mean running 27.4 vs 27.2; KV used 0.876 vs 0.867; simulated preemptions 73
  - prefill_c2: prefill tokens computed measured 181726, simulated 181726; mean running 1.7 vs 1.7; KV used 0.299 vs 0.298; simulated preemptions 0
  - mixed_c24: prefill tokens computed measured 110659, simulated 114924; mean running 9.8 vs 10.0; KV used 0.854 vs 0.874; simulated preemptions 16
  - preemptions: vLLM logged 78, simulated 89
- 20261211T013031Z_e0_calibration_r2: KV 416 blocks of 64, largest step 2048 tokens (budget 2048), stalls replayed 4: [[55.57, 233.3, True], [112.32, 210.1, True], [116.51, 20.7, True], [169.87, 162.3, True]]
  - decode_c1: prefill tokens computed measured 1460, simulated 1460; mean running 1.0 vs 1.0; KV used 0.012 vs 0.012; simulated preemptions 0
  - decode_c8: prefill tokens computed measured 8254, simulated 8254; mean running 7.5 vs 7.5; KV used 0.088 vs 0.087; simulated preemptions 0
  - decode_c32: prefill tokens computed measured 25048, simulated 25176; mean running 29.1 vs 29.1; KV used 0.338 vs 0.337; simulated preemptions 0
  - decode_c96: prefill tokens computed measured 122724, simulated 122358; mean running 34.4 vs 34.1; KV used 0.902 vs 0.889; simulated preemptions 62
  - prefill_c2: prefill tokens computed measured 173466, simulated 173466; mean running 1.7 vs 1.7; KV used 0.247 vs 0.247; simulated preemptions 0
  - mixed_c24: prefill tokens computed measured 120844, simulated 122487; mean running 13.1 vs 13.1; KV used 0.904 vs 0.903; simulated preemptions 12
  - preemptions: vLLM logged 70, simulated 74
- 20261211T014055Z_e0_calibration_r3: KV 416 blocks of 64, largest step 2048 tokens (budget 2048), stalls replayed 2: [[52.93, 264.8, True], [109.82, 136.4, True]]
  - decode_c1: prefill tokens computed measured 1297, simulated 1297; mean running 1.0 vs 1.0; KV used 0.012 vs 0.012; simulated preemptions 0
  - decode_c8: prefill tokens computed measured 8539, simulated 8539; mean running 7.5 vs 7.5; KV used 0.088 vs 0.088; simulated preemptions 0
  - decode_c32: prefill tokens computed measured 23614, simulated 23742; mean running 28.6 vs 28.7; KV used 0.333 vs 0.333; simulated preemptions 0
  - decode_c96: prefill tokens computed measured 128047, simulated 128078; mean running 35.5 vs 34.7; KV used 0.929 vs 0.907; simulated preemptions 63
  - prefill_c2: prefill tokens computed measured 173464, simulated 181724; mean running 1.7 vs 1.7; KV used 0.247 vs 0.247; simulated preemptions 0
  - mixed_c24: prefill tokens computed measured 126722, simulated 128341; mean running 12.6 vs 12.6; KV used 0.923 vs 0.921; simulated preemptions 16
  - preemptions: vLLM logged 67, simulated 79
- 20261211T020644Z_e0_cpu_coupling_r1: KV 416 blocks of 64, largest step 1136 tokens (budget 2048), stalls replayed 0: []
  - main: prefill tokens computed measured 93562, simulated 93886; mean running 7.9 vs 7.9; KV used 0.105 vs 0.105; simulated preemptions 0
  - preemptions: vLLM logged 0, simulated 0
