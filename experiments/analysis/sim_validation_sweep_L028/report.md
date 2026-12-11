# Simulator validation (protocol §6)

Runs: 20261211T203338Z_e0_saturation_sweep_r1

Each metric is judged against the spread (max - min) of the measured value across the runs that have the phase; `within` means the largest simulated error on any run is no larger than that spread. A phase seen in only one run has no spread: it is listed (within = None) but not counted in the summary.

## Summary by variant

| variant | attainment within spread | max attainment error | TTFT/TPOT percentiles within | completed requests within |
| --- | --- | --- | --- | --- |
| full | 0/0 | nan | 0/0 | 0/0 |
| scalar_capacity | 0/0 | nan | 0/0 | 0/0 |
| constant_capacity | 0/0 | nan | 0/0 | 0/0 |
| sync_scheduling | 0/0 | nan | 0/0 | 0/0 |
| no_stalls | 0/0 | nan | 0/0 | 0/0 |

## Full model, per phase

| phase | metric | measured (per run) | simulated (per run) | max abs error | spread | within |
| --- | --- | --- | --- | --- | --- | --- |
| rate_0p5 | ttft_ms_p50 | 288 | 292 | 3.64 | nan | None |
| rate_0p5 | ttft_ms_p90 | 426 | 413 | 13.1 | nan | None |
| rate_0p5 | tpot_ms_p50 | 28 | 28 | 0.318 | nan | None |
| rate_0p5 | tpot_ms_p90 | 31 | 31 | 0.25 | nan | None |
| rate_0p5 | attain_server | 1.000 | 1.000 | 0 | nan | None |
| rate_0p5 | attain_interactive | 0.827 | 0.808 | 0.0192 | nan | None |
| rate_0p5 | n | 52 | 52 | 0 | nan | None |
| rate_0p75 | ttft_ms_p50 | 289 | 296 | 7.48 | nan | None |
| rate_0p75 | ttft_ms_p90 | 458 | 447 | 11 | nan | None |
| rate_0p75 | tpot_ms_p50 | 34 | 34 | 0.012 | nan | None |
| rate_0p75 | tpot_ms_p90 | 36 | 36 | 0.118 | nan | None |
| rate_0p75 | attain_server | 1.000 | 1.000 | 0 | nan | None |
| rate_0p75 | attain_interactive | 0.116 | 0.151 | 0.0349 | nan | None |
| rate_0p75 | n | 86 | 86 | 0 | nan | None |
| rate_1p0 | ttft_ms_p50 | 304 | 305 | 0.361 | nan | None |
| rate_1p0 | ttft_ms_p90 | 446 | 470 | 24 | nan | None |
| rate_1p0 | tpot_ms_p50 | 37 | 38 | 0.259 | nan | None |
| rate_1p0 | tpot_ms_p90 | 41 | 41 | 0.0366 | nan | None |
| rate_1p0 | attain_server | 1.000 | 1.000 | 0 | nan | None |
| rate_1p0 | attain_interactive | 0.009 | 0.009 | 0 | nan | None |
| rate_1p0 | n | 113 | 113 | 0 | nan | None |
| rate_1p15 | ttft_ms_p50 | 301 | 302 | 1.28 | nan | None |
| rate_1p15 | ttft_ms_p90 | 500 | 472 | 28.9 | nan | None |
| rate_1p15 | tpot_ms_p50 | 40 | 39 | 0.301 | nan | None |
| rate_1p15 | tpot_ms_p90 | 43 | 43 | 0.0523 | nan | None |
| rate_1p15 | attain_server | 1.000 | 1.000 | 0 | nan | None |
| rate_1p15 | attain_interactive | 0.102 | 0.102 | 0 | nan | None |
| rate_1p15 | n | 128 | 128 | 0 | nan | None |
| rate_1p3 | ttft_ms_p50 | 328 | 325 | 3.59 | nan | None |
| rate_1p3 | ttft_ms_p90 | 539 | 532 | 6.88 | nan | None |
| rate_1p3 | tpot_ms_p50 | 42 | 41 | 0.157 | nan | None |
| rate_1p3 | tpot_ms_p90 | 45 | 45 | 0.28 | nan | None |
| rate_1p3 | attain_server | 1.000 | 1.000 | 0 | nan | None |
| rate_1p3 | attain_interactive | 0.014 | 0.014 | 0 | nan | None |
| rate_1p3 | n | 148 | 148 | 0 | nan | None |
| rate_1p45 | ttft_ms_p50 | 385 | 376 | 9.57 | nan | None |
| rate_1p45 | ttft_ms_p90 | 1414 | 1347 | 67.1 | nan | None |
| rate_1p45 | tpot_ms_p50 | 46 | 46 | 0.123 | nan | None |
| rate_1p45 | tpot_ms_p90 | 49 | 50 | 0.288 | nan | None |
| rate_1p45 | attain_server | 0.926 | 0.926 | 0 | nan | None |
| rate_1p45 | attain_interactive | 0.006 | 0.000 | 0.00613 | nan | None |
| rate_1p45 | n | 163 | 163 | 0 | nan | None |
| rate_1p6 | ttft_ms_p50 | 2938 | 3040 | 102 | nan | None |
| rate_1p6 | ttft_ms_p90 | 7477 | 7441 | 36.6 | nan | None |
| rate_1p6 | tpot_ms_p50 | 48 | 48 | 0.152 | nan | None |
| rate_1p6 | tpot_ms_p90 | 52 | 52 | 0.185 | nan | None |
| rate_1p6 | attain_server | 0.317 | 0.306 | 0.0109 | nan | None |
| rate_1p6 | attain_interactive | 0.000 | 0.000 | 0 | nan | None |
| rate_1p6 | n | 183 | 183 | 0 | nan | None |
| rate_1p8 | ttft_ms_p50 | 7566 | 7840 | 274 | nan | None |
| rate_1p8 | ttft_ms_p90 | 14929 | 15627 | 698 | nan | None |
| rate_1p8 | tpot_ms_p50 | 49 | 49 | 0.385 | nan | None |
| rate_1p8 | tpot_ms_p90 | 53 | 55 | 1.5 | nan | None |
| rate_1p8 | attain_server | 0.180 | 0.184 | 0.00485 | nan | None |
| rate_1p8 | attain_interactive | 0.000 | 0.000 | 0 | nan | None |
| rate_1p8 | n | 206 | 206 | 0 | nan | None |
| rate_2p0 | ttft_ms_p50 | 15640 | 16084 | 444 | nan | None |
| rate_2p0 | ttft_ms_p90 | 30775 | 30793 | 17.4 | nan | None |
| rate_2p0 | tpot_ms_p50 | 49 | 49 | 0.288 | nan | None |
| rate_2p0 | tpot_ms_p90 | 53 | 53 | 0.296 | nan | None |
| rate_2p0 | attain_server | 0.113 | 0.113 | 0 | nan | None |
| rate_2p0 | attain_interactive | 0.009 | 0.009 | 0 | nan | None |
| rate_2p0 | n | 231 | 231 | 0 | nan | None |

## Ablation `scalar_capacity`: metrics outside the spread

none

## Ablation `constant_capacity`: metrics outside the spread

none

## Ablation `sync_scheduling`: metrics outside the spread

none

## Ablation `no_stalls`: metrics outside the spread

none

## Engine checks per run

- 20261211T203338Z_e0_saturation_sweep_r1: KV 384 blocks of 64, largest step 2048 tokens (budget 2048), stalls replayed 9: [[-0.24, 146.8, True], [130.35, 122.0, True], [263.33, 181.7, True], [398.9, 187.9, True], [534.17, 84.5, True], [671.47, 237.8, True], [805.84, 262.3, True], [947.44, 254.3, True], [1098.63, 265.8, True]]
  - rate_0p5: prefill tokens computed measured 55393, simulated 55393; mean running 3.2 vs 3.2; KV used 0.166 vs 0.165; simulated preemptions 0
  - rate_0p75: prefill tokens computed measured 90616, simulated 90616; mean running 5.6 vs 5.6; KV used 0.283 vs 0.281; simulated preemptions 0
  - rate_1p0: prefill tokens computed measured 119673, simulated 119673; mean running 8.0 vs 8.0; KV used 0.405 vs 0.405; simulated preemptions 0
  - rate_1p15: prefill tokens computed measured 123272, simulated 123272; mean running 9.6 vs 9.6; KV used 0.491 vs 0.488; simulated preemptions 0
  - rate_1p3: prefill tokens computed measured 155998, simulated 155998; mean running 12.1 vs 12.0; KV used 0.617 vs 0.614; simulated preemptions 0
  - rate_1p45: prefill tokens computed measured 174816, simulated 175945; mean running 14.5 vs 14.4; KV used 0.742 vs 0.738; simulated preemptions 11
  - rate_1p6: prefill tokens computed measured 198753, simulated 199412; mean running 16.3 vs 16.3; KV used 0.830 vs 0.829; simulated preemptions 54
  - rate_1p8: prefill tokens computed measured 224837, simulated 231582; mean running 16.7 vs 16.7; KV used 0.841 vs 0.840; simulated preemptions 69
  - rate_2p0: prefill tokens computed measured 251937, simulated 258029; mean running 16.9 vs 17.0; KV used 0.860 vs 0.860; simulated preemptions 79
  - preemptions: vLLM logged 130, simulated 213
