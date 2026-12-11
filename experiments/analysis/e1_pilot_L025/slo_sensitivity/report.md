# E1 pilot: information oracle against reactive scheduling (simulated)

Settings: {"loads": [0.5, 0.85], "tune_seeds": [0], "eval_seeds": [1, 2, 3], "kv_blocks": 384, "traces": {"telegraph_20s": {"duration_s": 600.0, "s_dec_mean": 1.108, "s_pf_mean": 1.0}, "e0_calibration_r2": {"duration_s": 357.0, "s_dec_mean": 1.122, "s_pf_mean": 1.0}}}

Saturation throughput per trace (FCFS under overload, req/s): telegraph_20s 1.69, e0_calibration_r2 1.57

## SLO tpot30 (TTFT <= 500 ms, TPOT <= 30 ms)

Attainment (met SLO / sent, rejections count as failures), mean over the evaluation seeds. Gain: oracle minus the best of fcfs, model and reactive, paired by seed (min to max over seeds).

| trace | load | rate | fcfs | model | reactive | nowcast | oracle | best baseline | oracle gain | gain range | of which forecast |
|---|---|---|---|---|---|---|---|---|---|---|---|
| telegraph_20s | 0.50 | 0.84 | 0.244 | 0.450 | 0.584 | 0.590 | 0.618 | reactive | +0.035 | +0.026 to +0.039 | +0.028 |
| telegraph_20s | 0.85 | 1.44 | 0.041 | 0.318 | 0.427 | 0.453 | 0.477 | reactive | +0.050 | +0.041 to +0.057 | +0.024 |
| e0_calibration_r2 | 0.50 | 0.78 | 0.216 | 0.426 | 0.591 | 0.587 | 0.609 | reactive | +0.018 | -0.004 to +0.042 | +0.022 |
| e0_calibration_r2 | 0.85 | 1.33 | 0.053 | 0.281 | 0.398 | 0.419 | 0.467 | reactive | +0.069 | +0.056 to +0.087 | +0.049 |

## SLO tpot35 (TTFT <= 500 ms, TPOT <= 35 ms)

Attainment (met SLO / sent, rejections count as failures), mean over the evaluation seeds. Gain: oracle minus the best of fcfs, model and reactive, paired by seed (min to max over seeds).

| trace | load | rate | fcfs | model | reactive | nowcast | oracle | best baseline | oracle gain | gain range | of which forecast |
|---|---|---|---|---|---|---|---|---|---|---|---|
| telegraph_20s | 0.50 | 0.84 | 0.637 | 0.820 | 0.852 | 0.852 | 0.860 | reactive | +0.008 | +0.002 to +0.016 | +0.008 |
| telegraph_20s | 0.85 | 1.44 | 0.152 | 0.622 | 0.702 | 0.702 | 0.719 | reactive | +0.016 | +0.011 to +0.020 | +0.017 |
| e0_calibration_r2 | 0.50 | 0.78 | 0.666 | 0.787 | 0.867 | 0.866 | 0.868 | reactive | +0.001 | +0.000 to +0.004 | +0.003 |
| e0_calibration_r2 | 0.85 | 1.33 | 0.162 | 0.623 | 0.712 | 0.713 | 0.718 | reactive | +0.005 | +0.000 to +0.012 | +0.005 |

## SLO tpot40 (TTFT <= 500 ms, TPOT <= 40 ms)

Attainment (met SLO / sent, rejections count as failures), mean over the evaluation seeds. Gain: oracle minus the best of fcfs, model and reactive, paired by seed (min to max over seeds).

| trace | load | rate | fcfs | model | reactive | nowcast | oracle | best baseline | oracle gain | gain range | of which forecast |
|---|---|---|---|---|---|---|---|---|---|---|---|
| telegraph_20s | 0.50 | 0.84 | 0.847 | 0.925 | 0.927 | 0.927 | 0.927 | reactive | +0.000 | +0.000 to +0.000 | +0.000 |
| telegraph_20s | 0.85 | 1.44 | 0.343 | 0.763 | 0.835 | 0.842 | 0.843 | reactive | +0.008 | -0.004 to +0.015 | +0.001 |
| e0_calibration_r2 | 0.50 | 0.78 | 0.872 | 0.909 | 0.922 | 0.925 | 0.923 | reactive | +0.001 | +0.000 to +0.004 | -0.001 |
| e0_calibration_r2 | 0.85 | 1.33 | 0.381 | 0.794 | 0.834 | 0.831 | 0.836 | reactive | +0.002 | +0.000 to +0.005 | +0.005 |

## SLO tpot50 (TTFT <= 500 ms, TPOT <= 50 ms)

Attainment (met SLO / sent, rejections count as failures), mean over the evaluation seeds. Gain: oracle minus the best of fcfs, model and reactive, paired by seed (min to max over seeds).

| trace | load | rate | fcfs | model | reactive | nowcast | oracle | best baseline | oracle gain | gain range | of which forecast |
|---|---|---|---|---|---|---|---|---|---|---|---|
| telegraph_20s | 0.50 | 0.84 | 0.919 | 0.936 | 0.936 | 0.936 | 0.936 | model | +0.000 | +0.000 to +0.000 | +0.000 |
| telegraph_20s | 0.85 | 1.44 | 0.676 | 0.900 | 0.902 | 0.902 | 0.902 | reactive | +0.000 | +0.000 to +0.000 | +0.000 |
| e0_calibration_r2 | 0.50 | 0.78 | 0.922 | 0.934 | 0.937 | 0.938 | 0.938 | reactive | +0.001 | +0.000 to +0.004 | +0.000 |
| e0_calibration_r2 | 0.85 | 1.33 | 0.736 | 0.908 | 0.912 | 0.912 | 0.912 | reactive | +0.000 | +0.000 to +0.000 | +0.000 |

## SLO tpot70 (TTFT <= 500 ms, TPOT <= 70 ms)

Attainment (met SLO / sent, rejections count as failures), mean over the evaluation seeds. Gain: oracle minus the best of fcfs, model and reactive, paired by seed (min to max over seeds).

| trace | load | rate | fcfs | model | reactive | nowcast | oracle | best baseline | oracle gain | gain range | of which forecast |
|---|---|---|---|---|---|---|---|---|---|---|---|
| telegraph_20s | 0.50 | 0.84 | 0.922 | 0.938 | 0.936 | 0.936 | 0.936 | model | -0.003 | -0.008 to +0.000 | +0.000 |
| telegraph_20s | 0.85 | 1.44 | 0.715 | 0.907 | 0.907 | 0.907 | 0.907 | model | -0.000 | -0.004 to +0.003 | +0.000 |
| e0_calibration_r2 | 0.50 | 0.78 | 0.924 | 0.935 | 0.938 | 0.939 | 0.939 | reactive | +0.001 | +0.000 to +0.004 | +0.000 |
| e0_calibration_r2 | 0.85 | 1.33 | 0.777 | 0.916 | 0.916 | 0.916 | 0.916 | model | +0.000 | +0.000 to +0.000 | +0.000 |

## SLO tpot100 (TTFT <= 500 ms, TPOT <= 100 ms)

Attainment (met SLO / sent, rejections count as failures), mean over the evaluation seeds. Gain: oracle minus the best of fcfs, model and reactive, paired by seed (min to max over seeds).

| trace | load | rate | fcfs | model | reactive | nowcast | oracle | best baseline | oracle gain | gain range | of which forecast |
|---|---|---|---|---|---|---|---|---|---|---|---|
| telegraph_20s | 0.50 | 0.84 | 0.923 | 0.939 | 0.939 | 0.939 | 0.937 | model | -0.003 | -0.008 to +0.000 | -0.002 |
| telegraph_20s | 0.85 | 1.44 | 0.717 | 0.907 | 0.907 | 0.907 | 0.907 | model | -0.000 | -0.004 to +0.003 | +0.000 |
| e0_calibration_r2 | 0.50 | 0.78 | 0.925 | 0.935 | 0.938 | 0.939 | 0.939 | reactive | +0.001 | +0.000 to +0.004 | +0.000 |
| e0_calibration_r2 | 0.85 | 1.33 | 0.780 | 0.916 | 0.916 | 0.916 | 0.916 | model | +0.000 | +0.000 to +0.000 | +0.000 |

## Chosen settings (on the tuning seed)

| trace | load | slo | model | reactive | nowcast | oracle |
|---|---|---|---|---|---|---|
| telegraph_20s | 0.50 | tpot30 | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| telegraph_20s | 0.50 | tpot35 | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| telegraph_20s | 0.50 | tpot40 | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| telegraph_20s | 0.50 | tpot50 | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| telegraph_20s | 0.50 | tpot70 | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| telegraph_20s | 0.50 | tpot100 | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| telegraph_20s | 0.85 | tpot30 | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| telegraph_20s | 0.85 | tpot35 | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| telegraph_20s | 0.85 | tpot40 | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| telegraph_20s | 0.85 | tpot50 | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| telegraph_20s | 0.85 | tpot70 | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| telegraph_20s | 0.85 | tpot100 | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r2 | 0.50 | tpot30 | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| e0_calibration_r2 | 0.50 | tpot35 | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| e0_calibration_r2 | 0.50 | tpot40 | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r2 | 0.50 | tpot50 | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| e0_calibration_r2 | 0.50 | tpot70 | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r2 | 0.50 | tpot100 | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| e0_calibration_r2 | 0.85 | tpot30 | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r2 | 0.85 | tpot35 | {"kv_reserve": true, "margin": 0.1} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r2 | 0.85 | tpot40 | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r2 | 0.85 | tpot50 | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r2 | 0.85 | tpot70 | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r2 | 0.85 | tpot100 | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
