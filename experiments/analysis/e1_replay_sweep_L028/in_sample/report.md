# E1 on recorded runs (replayed arrivals and capacity)

Settings: {"runs": ["e0_saturation_sweep_r1"], "reference": "runs/20261211T011829Z_e0_calibration_r1", "warmup_s": 20.0, "phase_warmup_s": 10.0, "tune": "in-sample", "variants": ["fcfs", "model", "reactive", "reactive_scalar", "packserve", "nowcast", "oracle"]}

## SLO server (TTFT <= 2000 ms, TPOT <= 100 ms)

Attainment over the scored window (rejections count as failures). `measured`: what the run itself achieved under vLLM's FCFS, against the simulated `fcfs`.

| run | tuned on | measured | fcfs | model | reactive | reactive_scalar | packserve | nowcast | oracle | best baseline | oracle_gain | forecast_gain | two_factor_vs_reactive_scalar | two_factor_vs_packserve |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| e0_saturation_sweep_r1 | in-sample | 0.626 | 0.626 | 0.934 | 0.935 | 0.937 | 0.934 | 0.935 | 0.935 | reactive_scalar | -0.002 | +0.000 | -0.002 | +0.001 |
| e0_saturation_sweep_r1:rate_0p5 | in-sample | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | fcfs | +0.000 | +0.000 | +0.000 | +0.000 |
| e0_saturation_sweep_r1:rate_0p75 | in-sample | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | fcfs | +0.000 | +0.000 | +0.000 | +0.000 |
| e0_saturation_sweep_r1:rate_1p0 | in-sample | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | fcfs | +0.000 | +0.000 | +0.000 | +0.000 |
| e0_saturation_sweep_r1:rate_1p15 | in-sample | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | fcfs | +0.000 | +0.000 | +0.000 | +0.000 |
| e0_saturation_sweep_r1:rate_1p3 | in-sample | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | fcfs | +0.000 | +0.000 | +0.000 | +0.000 |
| e0_saturation_sweep_r1:rate_1p45 | in-sample | 0.964 | 0.964 | 0.971 | 0.971 | 0.971 | 0.971 | 0.971 | 0.971 | model | +0.000 | +0.000 | +0.000 | +0.000 |
| e0_saturation_sweep_r1:rate_1p6 | in-sample | 0.293 | 0.280 | 0.900 | 0.907 | 0.907 | 0.907 | 0.907 | 0.907 | reactive | +0.000 | +0.000 | +0.000 | +0.000 |
| e0_saturation_sweep_r1:rate_1p8 | in-sample | 0.125 | 0.131 | 0.875 | 0.881 | 0.881 | 0.875 | 0.881 | 0.881 | reactive | +0.000 | +0.000 | +0.000 | +0.006 |
| e0_saturation_sweep_r1:rate_2p0 | in-sample | 0.047 | 0.047 | 0.805 | 0.795 | 0.800 | 0.805 | 0.805 | 0.805 | model | +0.000 | +0.000 | -0.005 | -0.011 |

Oracle gain over the best realisable variant: mean -0.000, min -0.002, max +0.000 over 10 runs.

## SLO interactive (TTFT <= 500 ms, TPOT <= 30 ms)

Attainment over the scored window (rejections count as failures). `measured`: what the run itself achieved under vLLM's FCFS, against the simulated `fcfs`.

| run | tuned on | measured | fcfs | model | reactive | reactive_scalar | packserve | nowcast | oracle | best baseline | oracle_gain | forecast_gain | two_factor_vs_reactive_scalar | two_factor_vs_packserve |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| e0_saturation_sweep_r1 | in-sample | 0.051 | 0.052 | 0.249 | 0.298 | 0.298 | 0.309 | 0.305 | 0.371 | packserve | +0.062 | +0.067 | +0.000 | -0.011 |
| e0_saturation_sweep_r1:rate_0p5 | in-sample | 0.810 | 0.786 | 0.833 | 0.857 | 0.857 | 0.857 | 0.833 | 0.881 | reactive | +0.024 | +0.048 | +0.000 | +0.000 |
| e0_saturation_sweep_r1:rate_0p75 | in-sample | 0.075 | 0.104 | 0.388 | 0.448 | 0.478 | 0.493 | 0.433 | 0.552 | packserve | +0.060 | +0.119 | -0.030 | -0.045 |
| e0_saturation_sweep_r1:rate_1p0 | in-sample | 0.000 | 0.000 | 0.264 | 0.319 | 0.308 | 0.341 | 0.297 | 0.341 | packserve | +0.000 | +0.044 | +0.011 | -0.022 |
| e0_saturation_sweep_r1:rate_1p15 | in-sample | 0.000 | 0.000 | 0.271 | 0.355 | 0.346 | 0.374 | 0.318 | 0.374 | packserve | +0.000 | +0.056 | +0.009 | -0.019 |
| e0_saturation_sweep_r1:rate_1p3 | in-sample | 0.000 | 0.000 | 0.213 | 0.303 | 0.320 | 0.344 | 0.336 | 0.344 | packserve | +0.000 | +0.008 | -0.016 | -0.041 |
| e0_saturation_sweep_r1:rate_1p45 | in-sample | 0.000 | 0.000 | 0.236 | 0.236 | 0.250 | 0.264 | 0.229 | 0.350 | packserve | +0.086 | +0.121 | -0.014 | -0.029 |
| e0_saturation_sweep_r1:rate_1p6 | in-sample | 0.000 | 0.000 | 0.227 | 0.220 | 0.187 | 0.260 | 0.240 | 0.320 | packserve | +0.060 | +0.080 | +0.033 | -0.040 |
| e0_saturation_sweep_r1:rate_1p8 | in-sample | 0.000 | 0.000 | 0.222 | 0.250 | 0.222 | 0.205 | 0.216 | 0.267 | reactive | +0.017 | +0.051 | +0.028 | +0.045 |
| e0_saturation_sweep_r1:rate_2p0 | in-sample | 0.000 | 0.000 | 0.174 | 0.174 | 0.226 | 0.205 | 0.179 | 0.242 | reactive_scalar | +0.016 | +0.063 | -0.053 | -0.032 |

Oracle gain over the best realisable variant: mean +0.032, min +0.000, max +0.086 over 10 runs.


## Prevention oracle: the same runs with the memory clock held fast

Capacity per 1 s bin with the slow-state share taken out (`fast_memory`): e0_saturation_sweep_r1: slow share 0.42, slow/fast decode x1.181, prefill x0.972. No cost is charged for holding the clock, so the gains are upper bounds. `policy`: the best realisable variant, chosen separately on each capacity. `information oracle`: what knowing the measured capacity in advance adds (for comparison).

### SLO server (TTFT <= 2000 ms, TPOT <= 100 ms)

| run | fcfs | fcfs, fast memory | gain | policy | policy, fast memory | gain | information oracle gain |
|---|---|---|---|---|---|---|---|
| e0_saturation_sweep_r1 | 0.626 | 0.672 | +0.046 | reactive_scalar 0.937 | model 0.944 | +0.007 | -0.002 |
| e0_saturation_sweep_r1:rate_0p5 | 1.000 | 1.000 | +0.000 | fcfs 1.000 | fcfs 1.000 | +0.000 | +0.000 |
| e0_saturation_sweep_r1:rate_0p75 | 1.000 | 1.000 | +0.000 | fcfs 1.000 | fcfs 1.000 | +0.000 | +0.000 |
| e0_saturation_sweep_r1:rate_1p0 | 1.000 | 1.000 | +0.000 | fcfs 1.000 | fcfs 1.000 | +0.000 | +0.000 |
| e0_saturation_sweep_r1:rate_1p15 | 1.000 | 1.000 | +0.000 | fcfs 1.000 | fcfs 1.000 | +0.000 | +0.000 |
| e0_saturation_sweep_r1:rate_1p3 | 1.000 | 1.000 | +0.000 | fcfs 1.000 | fcfs 1.000 | +0.000 | +0.000 |
| e0_saturation_sweep_r1:rate_1p45 | 0.964 | 0.993 | +0.029 | model 0.971 | fcfs 0.993 | +0.021 | +0.000 |
| e0_saturation_sweep_r1:rate_1p6 | 0.280 | 0.593 | +0.313 | reactive 0.907 | model 0.933 | +0.027 | +0.000 |
| e0_saturation_sweep_r1:rate_1p8 | 0.131 | 0.142 | +0.011 | reactive 0.881 | model 0.881 | +0.000 | +0.000 |
| e0_saturation_sweep_r1:rate_2p0 | 0.047 | 0.068 | +0.021 | model 0.805 | model 0.816 | +0.011 | +0.000 |

Mean gain over 10 units: FCFS +0.042 (max +0.313); best policy +0.007 (max +0.027).

### SLO interactive (TTFT <= 500 ms, TPOT <= 30 ms)

| run | fcfs | fcfs, fast memory | gain | policy | policy, fast memory | gain | information oracle gain |
|---|---|---|---|---|---|---|---|
| e0_saturation_sweep_r1 | 0.052 | 0.098 | +0.047 | packserve 0.309 | reactive 0.488 | +0.178 | +0.062 |
| e0_saturation_sweep_r1:rate_0p5 | 0.786 | 0.905 | +0.119 | reactive 0.857 | model 0.929 | +0.071 | +0.024 |
| e0_saturation_sweep_r1:rate_0p75 | 0.104 | 0.493 | +0.388 | packserve 0.493 | model 0.761 | +0.269 | +0.060 |
| e0_saturation_sweep_r1:rate_1p0 | 0.000 | 0.088 | +0.088 | packserve 0.341 | model 0.637 | +0.297 | +0.000 |
| e0_saturation_sweep_r1:rate_1p15 | 0.000 | 0.056 | +0.056 | packserve 0.374 | reactive 0.617 | +0.243 | +0.000 |
| e0_saturation_sweep_r1:rate_1p3 | 0.000 | 0.016 | +0.016 | packserve 0.344 | reactive 0.582 | +0.238 | +0.000 |
| e0_saturation_sweep_r1:rate_1p45 | 0.000 | 0.007 | +0.007 | packserve 0.264 | reactive 0.436 | +0.171 | +0.086 |
| e0_saturation_sweep_r1:rate_1p6 | 0.000 | 0.000 | +0.000 | packserve 0.260 | packserve 0.380 | +0.120 | +0.060 |
| e0_saturation_sweep_r1:rate_1p8 | 0.000 | 0.000 | +0.000 | reactive 0.250 | packserve 0.312 | +0.062 | +0.017 |
| e0_saturation_sweep_r1:rate_2p0 | 0.000 | 0.000 | +0.000 | reactive_scalar 0.226 | reactive 0.305 | +0.079 | +0.016 |

Mean gain over 10 units: FCFS +0.072 (max +0.388); best policy +0.173 (max +0.297).

