# E1 on recorded runs (replayed arrivals and capacity)

Settings: {"runs": ["e0_saturation_sweep_r1"], "reference": "runs/20261211T011829Z_e0_calibration_r1", "warmup_s": 20.0, "phase_warmup_s": 10.0, "tune": "in-sample", "variants": ["fcfs", "model", "reactive", "reactive_scalar", "packserve", "nowcast", "oracle"]}

## SLO tpot35 (TTFT <= 500 ms, TPOT <= 35 ms)

Attainment over the scored window (rejections count as failures). `measured`: what the run itself achieved under vLLM's FCFS, against the simulated `fcfs`.

| run | tuned on | measured | fcfs | model | reactive | reactive_scalar | packserve | nowcast | oracle | best baseline | oracle_gain | forecast_gain | two_factor_vs_reactive_scalar | two_factor_vs_packserve |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| e0_saturation_sweep_r1 | in-sample | 0.124 | 0.125 | 0.539 | 0.579 | 0.579 | 0.573 | 0.580 | 0.595 | reactive | +0.016 | +0.015 | +0.000 | +0.006 |
| e0_saturation_sweep_r1:rate_0p5 | in-sample | 0.976 | 0.976 | 0.976 | 0.976 | 0.976 | 0.976 | 0.976 | 0.976 | fcfs | +0.000 | +0.000 | +0.000 | +0.000 |
| e0_saturation_sweep_r1:rate_0p75 | in-sample | 0.627 | 0.627 | 0.791 | 0.851 | 0.866 | 0.836 | 0.851 | 0.851 | reactive_scalar | -0.015 | +0.000 | -0.015 | +0.015 |
| e0_saturation_sweep_r1:rate_1p0 | in-sample | 0.176 | 0.176 | 0.604 | 0.670 | 0.681 | 0.670 | 0.670 | 0.703 | reactive_scalar | +0.022 | +0.033 | -0.011 | +0.000 |
| e0_saturation_sweep_r1:rate_1p15 | in-sample | 0.019 | 0.028 | 0.589 | 0.692 | 0.664 | 0.682 | 0.636 | 0.664 | reactive | -0.028 | +0.028 | +0.028 | +0.009 |
| e0_saturation_sweep_r1:rate_1p3 | in-sample | 0.008 | 0.008 | 0.557 | 0.607 | 0.615 | 0.607 | 0.615 | 0.615 | reactive_scalar | +0.000 | +0.000 | -0.008 | +0.000 |
| e0_saturation_sweep_r1:rate_1p45 | in-sample | 0.007 | 0.007 | 0.486 | 0.493 | 0.493 | 0.507 | 0.514 | 0.493 | packserve | -0.014 | -0.021 | +0.000 | -0.014 |
| e0_saturation_sweep_r1:rate_1p6 | in-sample | 0.000 | 0.000 | 0.453 | 0.493 | 0.507 | 0.480 | 0.493 | 0.513 | reactive_scalar | +0.007 | +0.020 | -0.013 | +0.013 |
| e0_saturation_sweep_r1:rate_1p8 | in-sample | 0.000 | 0.000 | 0.415 | 0.432 | 0.432 | 0.426 | 0.438 | 0.460 | reactive | +0.028 | +0.023 | +0.000 | +0.006 |
| e0_saturation_sweep_r1:rate_2p0 | in-sample | 0.000 | 0.000 | 0.421 | 0.426 | 0.384 | 0.384 | 0.368 | 0.416 | reactive | -0.011 | +0.047 | +0.042 | +0.042 |

Oracle gain over the best realisable variant: mean +0.001, min -0.028, max +0.028 over 10 runs.

## SLO tpot40 (TTFT <= 500 ms, TPOT <= 40 ms)

Attainment over the scored window (rejections count as failures). `measured`: what the run itself achieved under vLLM's FCFS, against the simulated `fcfs`.

| run | tuned on | measured | fcfs | model | reactive | reactive_scalar | packserve | nowcast | oracle | best baseline | oracle_gain | forecast_gain | two_factor_vs_reactive_scalar | two_factor_vs_packserve |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| e0_saturation_sweep_r1 | in-sample | 0.255 | 0.259 | 0.690 | 0.746 | 0.747 | 0.739 | 0.752 | 0.753 | reactive_scalar | +0.006 | +0.001 | -0.001 | +0.007 |
| e0_saturation_sweep_r1:rate_0p5 | in-sample | 0.976 | 0.976 | 0.976 | 0.976 | 0.976 | 0.976 | 0.976 | 0.976 | fcfs | +0.000 | +0.000 | +0.000 | +0.000 |
| e0_saturation_sweep_r1:rate_0p75 | in-sample | 0.940 | 0.955 | 0.955 | 0.955 | 0.955 | 0.955 | 0.955 | 0.955 | fcfs | +0.000 | +0.000 | +0.000 | +0.000 |
| e0_saturation_sweep_r1:rate_1p0 | in-sample | 0.780 | 0.780 | 0.868 | 0.879 | 0.879 | 0.879 | 0.879 | 0.879 | reactive | +0.000 | +0.000 | +0.000 | +0.000 |
| e0_saturation_sweep_r1:rate_1p15 | in-sample | 0.383 | 0.421 | 0.794 | 0.860 | 0.850 | 0.850 | 0.860 | 0.860 | reactive | +0.000 | +0.000 | +0.009 | +0.009 |
| e0_saturation_sweep_r1:rate_1p3 | in-sample | 0.139 | 0.148 | 0.779 | 0.811 | 0.803 | 0.803 | 0.803 | 0.803 | reactive | -0.008 | +0.000 | +0.008 | +0.008 |
| e0_saturation_sweep_r1:rate_1p45 | in-sample | 0.014 | 0.014 | 0.643 | 0.700 | 0.693 | 0.693 | 0.693 | 0.693 | reactive | -0.007 | +0.000 | +0.007 | +0.007 |
| e0_saturation_sweep_r1:rate_1p6 | in-sample | 0.000 | 0.000 | 0.647 | 0.707 | 0.693 | 0.693 | 0.707 | 0.707 | reactive | +0.000 | +0.000 | +0.013 | +0.013 |
| e0_saturation_sweep_r1:rate_1p8 | in-sample | 0.000 | 0.000 | 0.568 | 0.574 | 0.602 | 0.597 | 0.574 | 0.591 | reactive_scalar | -0.011 | +0.017 | -0.028 | -0.023 |
| e0_saturation_sweep_r1:rate_2p0 | in-sample | 0.000 | 0.000 | 0.532 | 0.553 | 0.574 | 0.553 | 0.584 | 0.584 | reactive_scalar | +0.011 | +0.000 | -0.021 | +0.000 |

Oracle gain over the best realisable variant: mean -0.001, min -0.011, max +0.011 over 10 runs.

## SLO tpot50 (TTFT <= 500 ms, TPOT <= 50 ms)

Attainment over the scored window (rejections count as failures). `measured`: what the run itself achieved under vLLM's FCFS, against the simulated `fcfs`.

| run | tuned on | measured | fcfs | model | reactive | reactive_scalar | packserve | nowcast | oracle | best baseline | oracle_gain | forecast_gain | two_factor_vs_reactive_scalar | two_factor_vs_packserve |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| e0_saturation_sweep_r1 | in-sample | 0.508 | 0.516 | 0.863 | 0.868 | 0.864 | 0.863 | 0.868 | 0.871 | reactive | +0.003 | +0.002 | +0.003 | +0.005 |
| e0_saturation_sweep_r1:rate_0p5 | in-sample | 0.976 | 0.976 | 0.976 | 0.976 | 0.976 | 0.976 | 0.976 | 0.976 | fcfs | +0.000 | +0.000 | +0.000 | +0.000 |
| e0_saturation_sweep_r1:rate_0p75 | in-sample | 0.940 | 0.955 | 0.955 | 0.955 | 0.955 | 0.955 | 0.955 | 0.955 | fcfs | +0.000 | +0.000 | +0.000 | +0.000 |
| e0_saturation_sweep_r1:rate_1p0 | in-sample | 0.934 | 0.956 | 0.956 | 0.956 | 0.956 | 0.956 | 0.956 | 0.956 | fcfs | +0.000 | +0.000 | +0.000 | +0.000 |
| e0_saturation_sweep_r1:rate_1p15 | in-sample | 0.897 | 0.935 | 0.944 | 0.944 | 0.944 | 0.944 | 0.944 | 0.944 | model | +0.000 | +0.000 | +0.000 | +0.000 |
| e0_saturation_sweep_r1:rate_1p3 | in-sample | 0.885 | 0.902 | 0.918 | 0.926 | 0.918 | 0.918 | 0.918 | 0.918 | reactive | -0.008 | +0.000 | +0.008 | +0.008 |
| e0_saturation_sweep_r1:rate_1p45 | in-sample | 0.629 | 0.657 | 0.864 | 0.879 | 0.871 | 0.864 | 0.871 | 0.879 | reactive | +0.000 | +0.007 | +0.007 | +0.014 |
| e0_saturation_sweep_r1:rate_1p6 | in-sample | 0.140 | 0.147 | 0.827 | 0.847 | 0.833 | 0.833 | 0.847 | 0.847 | reactive | +0.000 | +0.000 | +0.013 | +0.013 |
| e0_saturation_sweep_r1:rate_1p8 | in-sample | 0.045 | 0.040 | 0.795 | 0.795 | 0.812 | 0.795 | 0.784 | 0.795 | reactive_scalar | -0.017 | +0.011 | -0.017 | +0.000 |
| e0_saturation_sweep_r1:rate_2p0 | in-sample | 0.021 | 0.021 | 0.742 | 0.758 | 0.768 | 0.742 | 0.763 | 0.763 | reactive_scalar | -0.005 | +0.000 | -0.011 | +0.016 |

Oracle gain over the best realisable variant: mean -0.003, min -0.017, max +0.003 over 10 runs.


## Prevention oracle: the same runs with the memory clock held fast

Capacity per 1 s bin with the slow-state share taken out (`fast_memory`): e0_saturation_sweep_r1: slow share 0.42, slow/fast decode x1.181, prefill x0.972. No cost is charged for holding the clock, so the gains are upper bounds. `policy`: the best realisable variant, chosen separately on each capacity. `information oracle`: what knowing the measured capacity in advance adds (for comparison).

### SLO tpot35 (TTFT <= 500 ms, TPOT <= 35 ms)

| run | fcfs | fcfs, fast memory | gain | policy | policy, fast memory | gain | information oracle gain |
|---|---|---|---|---|---|---|---|
| e0_saturation_sweep_r1 | 0.125 | 0.246 | +0.121 | reactive 0.579 | reactive 0.699 | +0.121 | +0.016 |
| e0_saturation_sweep_r1:rate_0p5 | 0.976 | 0.976 | +0.000 | fcfs 0.976 | fcfs 0.976 | +0.000 | +0.000 |
| e0_saturation_sweep_r1:rate_0p75 | 0.627 | 0.940 | +0.313 | reactive_scalar 0.866 | fcfs 0.940 | +0.075 | -0.015 |
| e0_saturation_sweep_r1:rate_1p0 | 0.176 | 0.736 | +0.560 | reactive_scalar 0.681 | model 0.890 | +0.209 | +0.022 |
| e0_saturation_sweep_r1:rate_1p15 | 0.028 | 0.421 | +0.393 | reactive 0.692 | model 0.850 | +0.159 | -0.028 |
| e0_saturation_sweep_r1:rate_1p3 | 0.008 | 0.148 | +0.139 | reactive_scalar 0.615 | reactive 0.803 | +0.189 | +0.000 |
| e0_saturation_sweep_r1:rate_1p45 | 0.007 | 0.021 | +0.014 | packserve 0.507 | reactive 0.664 | +0.157 | -0.014 |
| e0_saturation_sweep_r1:rate_1p6 | 0.000 | 0.000 | +0.000 | reactive_scalar 0.507 | reactive 0.627 | +0.120 | +0.007 |
| e0_saturation_sweep_r1:rate_1p8 | 0.000 | 0.000 | +0.000 | reactive 0.432 | reactive_scalar 0.506 | +0.074 | +0.028 |
| e0_saturation_sweep_r1:rate_2p0 | 0.000 | 0.000 | +0.000 | reactive 0.426 | reactive 0.474 | +0.047 | -0.011 |

Mean gain over 10 units: FCFS +0.154 (max +0.560); best policy +0.115 (max +0.209).

### SLO tpot40 (TTFT <= 500 ms, TPOT <= 40 ms)

| run | fcfs | fcfs, fast memory | gain | policy | policy, fast memory | gain | information oracle gain |
|---|---|---|---|---|---|---|---|
| e0_saturation_sweep_r1 | 0.259 | 0.410 | +0.151 | reactive_scalar 0.747 | reactive_scalar 0.814 | +0.067 | +0.006 |
| e0_saturation_sweep_r1:rate_0p5 | 0.976 | 0.976 | +0.000 | fcfs 0.976 | fcfs 0.976 | +0.000 | +0.000 |
| e0_saturation_sweep_r1:rate_0p75 | 0.955 | 0.955 | +0.000 | fcfs 0.955 | fcfs 0.955 | +0.000 | +0.000 |
| e0_saturation_sweep_r1:rate_1p0 | 0.780 | 0.945 | +0.165 | reactive 0.879 | model 0.956 | +0.077 | +0.000 |
| e0_saturation_sweep_r1:rate_1p15 | 0.421 | 0.916 | +0.495 | reactive 0.860 | model 0.944 | +0.084 | +0.000 |
| e0_saturation_sweep_r1:rate_1p3 | 0.148 | 0.779 | +0.631 | reactive 0.811 | reactive 0.910 | +0.098 | -0.008 |
| e0_saturation_sweep_r1:rate_1p45 | 0.014 | 0.257 | +0.243 | reactive 0.700 | reactive_scalar 0.814 | +0.114 | -0.007 |
| e0_saturation_sweep_r1:rate_1p6 | 0.000 | 0.000 | +0.000 | reactive 0.707 | reactive 0.780 | +0.073 | +0.000 |
| e0_saturation_sweep_r1:rate_1p8 | 0.000 | 0.000 | +0.000 | reactive_scalar 0.602 | reactive 0.653 | +0.051 | -0.011 |
| e0_saturation_sweep_r1:rate_2p0 | 0.000 | 0.000 | +0.000 | reactive_scalar 0.574 | reactive_scalar 0.642 | +0.068 | +0.011 |

Mean gain over 10 units: FCFS +0.169 (max +0.631); best policy +0.063 (max +0.114).

### SLO tpot50 (TTFT <= 500 ms, TPOT <= 50 ms)

| run | fcfs | fcfs, fast memory | gain | policy | policy, fast memory | gain | information oracle gain |
|---|---|---|---|---|---|---|---|
| e0_saturation_sweep_r1 | 0.516 | 0.562 | +0.046 | reactive 0.868 | reactive_scalar 0.878 | +0.010 | +0.003 |
| e0_saturation_sweep_r1:rate_0p5 | 0.976 | 0.976 | +0.000 | fcfs 0.976 | fcfs 0.976 | +0.000 | +0.000 |
| e0_saturation_sweep_r1:rate_0p75 | 0.955 | 0.955 | +0.000 | fcfs 0.955 | fcfs 0.955 | +0.000 | +0.000 |
| e0_saturation_sweep_r1:rate_1p0 | 0.956 | 0.956 | +0.000 | fcfs 0.956 | fcfs 0.956 | +0.000 | +0.000 |
| e0_saturation_sweep_r1:rate_1p15 | 0.935 | 0.935 | +0.000 | model 0.944 | model 0.944 | +0.000 | +0.000 |
| e0_saturation_sweep_r1:rate_1p3 | 0.902 | 0.910 | +0.008 | reactive 0.926 | reactive 0.926 | +0.000 | -0.008 |
| e0_saturation_sweep_r1:rate_1p45 | 0.657 | 0.850 | +0.193 | reactive 0.879 | model 0.879 | +0.000 | +0.000 |
| e0_saturation_sweep_r1:rate_1p6 | 0.147 | 0.267 | +0.120 | reactive 0.847 | reactive 0.867 | +0.020 | +0.000 |
| e0_saturation_sweep_r1:rate_1p8 | 0.040 | 0.074 | +0.034 | reactive_scalar 0.812 | reactive 0.818 | +0.006 | -0.017 |
| e0_saturation_sweep_r1:rate_2p0 | 0.021 | 0.026 | +0.005 | reactive_scalar 0.768 | model 0.779 | +0.011 | -0.005 |

Mean gain over 10 units: FCFS +0.041 (max +0.193); best policy +0.005 (max +0.020).

