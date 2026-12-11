# E1: information oracle against reactive scheduling (simulated)

Settings: {"loads": [0.5, 0.7, 0.85, 0.95], "tune_seeds": [0], "eval_seeds": [1, 2, 3], "kv_blocks": 384, "variants": ["fcfs", "model", "reactive", "reactive_scalar", "packserve", "nowcast", "oracle"], "traces": {"flat": {"duration_s": 600.0, "s_dec_mean": 1.0, "s_pf_mean": 1.0}, "telegraph_20s": {"duration_s": 600.0, "s_dec_mean": 1.108, "s_pf_mean": 1.0}, "independent_20s": {"duration_s": 600.0, "s_dec_mean": 1.108, "s_pf_mean": 1.102}, "independent_60s": {"duration_s": 600.0, "s_dec_mean": 1.169, "s_pf_mean": 1.088}, "e0_calibration_r1": {"duration_s": 366.0, "s_dec_mean": 1.081, "s_pf_mean": 1.0}, "e0_calibration_r2": {"duration_s": 357.0, "s_dec_mean": 1.122, "s_pf_mean": 1.0}, "e0_calibration_r3": {"duration_s": 354.0, "s_dec_mean": 1.122, "s_pf_mean": 1.0}, "e0_cpu_coupling_r1": {"duration_s": 607.0, "s_dec_mean": 1.192, "s_pf_mean": 1.098}}}

Saturation throughput per trace (FCFS under overload, req/s): flat 1.79, telegraph_20s 1.69, independent_20s 1.62, independent_60s 1.55, e0_calibration_r1 1.62, e0_calibration_r2 1.57, e0_calibration_r3 1.57, e0_cpu_coupling_r1 1.52

## SLO server (TTFT <= 2000 ms, TPOT <= 100 ms)

Attainment (met SLO / sent, rejections count as failures), mean over the evaluation seeds. Gain: oracle minus the best of fcfs, model, reactive, reactive_scalar, packserve, paired by seed (min to max over seeds).

| trace | load | rate | fcfs | model | reactive | reactive_scalar | packserve | nowcast | oracle | best baseline | oracle gain | gain range | of which forecast |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| flat | 0.50 | 0.89 | 0.999 | 0.998 | 0.998 | 0.998 | 0.998 | 0.998 | 0.998 | fcfs | -0.002 | -0.006 to +0.000 | +0.000 |
| flat | 0.70 | 1.25 | 0.981 | 0.996 | 0.996 | 0.996 | 0.996 | 0.996 | 0.996 | model | +0.000 | +0.000 to +0.000 | +0.000 |
| flat | 0.85 | 1.52 | 0.922 | 0.983 | 0.983 | 0.983 | 0.983 | 0.983 | 0.983 | model | +0.000 | +0.000 to +0.000 | +0.000 |
| flat | 0.95 | 1.70 | 0.632 | 0.949 | 0.949 | 0.949 | 0.949 | 0.949 | 0.949 | model | +0.000 | +0.000 to +0.000 | +0.000 |
| telegraph_20s | 0.50 | 0.84 | 0.997 | 0.997 | 0.997 | 0.997 | 0.997 | 0.997 | 0.997 | fcfs | +0.000 | +0.000 to +0.000 | +0.000 |
| telegraph_20s | 0.70 | 1.18 | 0.979 | 0.993 | 0.993 | 0.995 | 0.995 | 0.995 | 0.993 | packserve | -0.001 | -0.004 to +0.000 | -0.001 |
| telegraph_20s | 0.85 | 1.44 | 0.910 | 0.980 | 0.980 | 0.980 | 0.980 | 0.980 | 0.980 | model | +0.000 | +0.000 to +0.000 | +0.000 |
| telegraph_20s | 0.95 | 1.60 | 0.607 | 0.951 | 0.951 | 0.951 | 0.951 | 0.951 | 0.951 | reactive_scalar | -0.000 | -0.001 to +0.000 | +0.000 |
| independent_20s | 0.50 | 0.81 | 0.998 | 0.997 | 0.997 | 0.997 | 0.997 | 0.997 | 0.998 | fcfs | +0.000 | +0.000 to +0.000 | +0.001 |
| independent_20s | 0.70 | 1.14 | 0.978 | 0.994 | 0.994 | 0.994 | 0.994 | 0.994 | 0.994 | packserve | +0.000 | +0.000 to +0.000 | +0.000 |
| independent_20s | 0.85 | 1.38 | 0.907 | 0.979 | 0.979 | 0.980 | 0.979 | 0.979 | 0.979 | reactive_scalar | -0.001 | -0.003 to +0.000 | +0.000 |
| independent_20s | 0.95 | 1.54 | 0.674 | 0.960 | 0.961 | 0.959 | 0.960 | 0.961 | 0.961 | reactive | +0.000 | -0.001 to +0.001 | +0.000 |
| independent_60s | 0.50 | 0.78 | 0.999 | 0.999 | 0.998 | 0.999 | 0.999 | 0.998 | 0.998 | fcfs | -0.001 | -0.004 to +0.000 | +0.000 |
| independent_60s | 0.70 | 1.09 | 0.979 | 0.994 | 0.994 | 0.994 | 0.994 | 0.994 | 0.994 | model | +0.000 | +0.000 to +0.000 | +0.000 |
| independent_60s | 0.85 | 1.32 | 0.902 | 0.980 | 0.980 | 0.980 | 0.980 | 0.980 | 0.980 | model | +0.000 | +0.000 to +0.000 | +0.000 |
| independent_60s | 0.95 | 1.47 | 0.633 | 0.960 | 0.958 | 0.958 | 0.960 | 0.958 | 0.958 | model | -0.002 | -0.005 to +0.000 | +0.000 |
| e0_calibration_r1 | 0.50 | 0.81 | 0.999 | 0.999 | 0.998 | 0.996 | 0.999 | 0.999 | 0.999 | fcfs | +0.000 | +0.000 to +0.000 | +0.000 |
| e0_calibration_r1 | 0.70 | 1.13 | 0.978 | 0.993 | 0.993 | 0.994 | 0.994 | 0.994 | 0.994 | packserve | +0.000 | +0.000 to +0.000 | +0.000 |
| e0_calibration_r1 | 0.85 | 1.38 | 0.925 | 0.984 | 0.984 | 0.984 | 0.984 | 0.984 | 0.984 | model | +0.000 | +0.000 to +0.000 | +0.000 |
| e0_calibration_r1 | 0.95 | 1.54 | 0.763 | 0.957 | 0.957 | 0.957 | 0.957 | 0.957 | 0.957 | model | +0.000 | +0.000 to +0.000 | +0.000 |
| e0_calibration_r2 | 0.50 | 0.78 | 0.999 | 0.999 | 0.999 | 0.996 | 0.996 | 0.996 | 1.000 | fcfs | +0.001 | +0.000 to +0.004 | +0.004 |
| e0_calibration_r2 | 0.70 | 1.10 | 0.975 | 0.994 | 0.996 | 0.996 | 0.994 | 0.994 | 0.996 | reactive | +0.000 | +0.000 to +0.000 | +0.002 |
| e0_calibration_r2 | 0.85 | 1.33 | 0.922 | 0.979 | 0.980 | 0.977 | 0.979 | 0.980 | 0.979 | reactive | -0.001 | -0.002 to +0.000 | -0.001 |
| e0_calibration_r2 | 0.95 | 1.49 | 0.765 | 0.963 | 0.962 | 0.962 | 0.964 | 0.964 | 0.964 | packserve | +0.000 | +0.000 to +0.000 | +0.000 |
| e0_calibration_r3 | 0.50 | 0.78 | 0.999 | 1.000 | 0.996 | 1.000 | 0.999 | 0.999 | 0.999 | model | -0.001 | -0.004 to +0.000 | +0.000 |
| e0_calibration_r3 | 0.70 | 1.10 | 0.977 | 0.990 | 0.990 | 0.994 | 0.995 | 0.990 | 0.990 | packserve | -0.005 | -0.014 to +0.000 | +0.000 |
| e0_calibration_r3 | 0.85 | 1.33 | 0.916 | 0.980 | 0.980 | 0.980 | 0.980 | 0.980 | 0.980 | model | +0.000 | +0.000 to +0.000 | +0.000 |
| e0_calibration_r3 | 0.95 | 1.49 | 0.785 | 0.966 | 0.965 | 0.965 | 0.965 | 0.965 | 0.965 | model | -0.001 | -0.002 to +0.000 | +0.000 |
| e0_cpu_coupling_r1 | 0.50 | 0.76 | 0.999 | 0.998 | 0.999 | 1.000 | 1.000 | 0.999 | 0.999 | packserve | -0.001 | -0.002 to +0.000 | +0.000 |
| e0_cpu_coupling_r1 | 0.70 | 1.07 | 0.979 | 0.995 | 0.995 | 0.996 | 0.995 | 0.995 | 0.995 | reactive_scalar | -0.001 | -0.002 to +0.000 | +0.000 |
| e0_cpu_coupling_r1 | 0.85 | 1.29 | 0.919 | 0.979 | 0.979 | 0.979 | 0.979 | 0.979 | 0.979 | model | -0.001 | -0.001 to +0.000 | +0.000 |
| e0_cpu_coupling_r1 | 0.95 | 1.45 | 0.600 | 0.950 | 0.948 | 0.948 | 0.948 | 0.948 | 0.948 | model | -0.002 | -0.006 to +0.003 | +0.000 |

Two-factor estimator (reactive) minus each single-factor rival, paired by seed (mean, min to max):

| trace | load | vs reactive_scalar | vs packserve |
|---|---|---|---|
| flat | 0.50 | -0.001 (-0.002 to +0.000) | +0.000 (+0.000 to +0.000) |
| flat | 0.70 | +0.000 (+0.000 to +0.000) | +0.000 (+0.000 to +0.000) |
| flat | 0.85 | +0.000 (+0.000 to +0.000) | +0.000 (+0.000 to +0.000) |
| flat | 0.95 | +0.000 (+0.000 to +0.000) | +0.000 (+0.000 to +0.000) |
| telegraph_20s | 0.50 | +0.000 (+0.000 to +0.000) | +0.000 (+0.000 to +0.000) |
| telegraph_20s | 0.70 | -0.001 (-0.004 to +0.000) | -0.001 (-0.004 to +0.000) |
| telegraph_20s | 0.85 | +0.000 (+0.000 to +0.000) | +0.000 (+0.000 to +0.000) |
| telegraph_20s | 0.95 | -0.000 (-0.001 to +0.000) | +0.000 (+0.000 to +0.000) |
| independent_20s | 0.50 | +0.000 (+0.000 to +0.000) | +0.001 (+0.000 to +0.002) |
| independent_20s | 0.70 | +0.001 (+0.000 to +0.002) | +0.000 (+0.000 to +0.000) |
| independent_20s | 0.85 | -0.001 (-0.001 to +0.000) | -0.000 (-0.001 to +0.001) |
| independent_20s | 0.95 | +0.002 (-0.001 to +0.006) | +0.001 (+0.000 to +0.002) |
| independent_60s | 0.50 | -0.001 (-0.002 to +0.000) | -0.001 (-0.002 to +0.000) |
| independent_60s | 0.70 | +0.000 (+0.000 to +0.000) | +0.000 (+0.000 to +0.000) |
| independent_60s | 0.85 | +0.000 (+0.000 to +0.000) | +0.000 (+0.000 to +0.000) |
| independent_60s | 0.95 | +0.000 (+0.000 to +0.001) | -0.002 (-0.004 to +0.000) |
| e0_calibration_r1 | 0.50 | +0.001 (+0.000 to +0.004) | -0.001 (-0.004 to +0.000) |
| e0_calibration_r1 | 0.70 | -0.001 (-0.002 to +0.000) | -0.001 (-0.002 to +0.000) |
| e0_calibration_r1 | 0.85 | +0.000 (+0.000 to +0.000) | +0.000 (+0.000 to +0.000) |
| e0_calibration_r1 | 0.95 | +0.000 (+0.000 to +0.000) | +0.000 (+0.000 to +0.000) |
| e0_calibration_r2 | 0.50 | +0.003 (+0.000 to +0.008) | +0.003 (+0.000 to +0.008) |
| e0_calibration_r2 | 0.70 | +0.000 (+0.000 to +0.000) | +0.002 (+0.000 to +0.005) |
| e0_calibration_r2 | 0.85 | +0.002 (+0.000 to +0.007) | +0.001 (+0.000 to +0.002) |
| e0_calibration_r2 | 0.95 | +0.000 (-0.002 to +0.002) | -0.001 (-0.004 to +0.000) |
| e0_calibration_r3 | 0.50 | -0.004 (-0.012 to +0.000) | -0.003 (-0.008 to +0.000) |
| e0_calibration_r3 | 0.70 | -0.004 (-0.011 to +0.000) | -0.005 (-0.014 to +0.000) |
| e0_calibration_r3 | 0.85 | +0.000 (+0.000 to +0.000) | +0.000 (+0.000 to +0.000) |
| e0_calibration_r3 | 0.95 | -0.000 (-0.002 to +0.002) | +0.000 (+0.000 to +0.000) |
| e0_cpu_coupling_r1 | 0.50 | -0.001 (-0.002 to +0.000) | -0.001 (-0.002 to +0.000) |
| e0_cpu_coupling_r1 | 0.70 | -0.001 (-0.002 to +0.000) | +0.000 (-0.002 to +0.002) |
| e0_cpu_coupling_r1 | 0.85 | +0.000 (-0.001 to +0.003) | -0.000 (-0.001 to +0.000) |
| e0_cpu_coupling_r1 | 0.95 | +0.000 (+0.000 to +0.001) | +0.000 (-0.001 to +0.001) |

## SLO interactive (TTFT <= 500 ms, TPOT <= 30 ms)

Attainment (met SLO / sent, rejections count as failures), mean over the evaluation seeds. Gain: oracle minus the best of fcfs, model, reactive, reactive_scalar, packserve, paired by seed (min to max over seeds).

| trace | load | rate | fcfs | model | reactive | reactive_scalar | packserve | nowcast | oracle | best baseline | oracle gain | gain range | of which forecast |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| flat | 0.50 | 0.89 | 0.467 | 0.822 | 0.822 | 0.822 | 0.822 | 0.822 | 0.822 | model | +0.000 | +0.000 to +0.000 | +0.000 |
| flat | 0.70 | 1.25 | 0.181 | 0.721 | 0.721 | 0.721 | 0.721 | 0.721 | 0.721 | model | +0.000 | +0.000 to +0.000 | +0.000 |
| flat | 0.85 | 1.52 | 0.061 | 0.655 | 0.655 | 0.655 | 0.655 | 0.655 | 0.655 | model | +0.000 | +0.000 to +0.000 | +0.000 |
| flat | 0.95 | 1.70 | 0.026 | 0.608 | 0.608 | 0.608 | 0.608 | 0.608 | 0.608 | model | +0.000 | +0.000 to +0.000 | +0.000 |
| telegraph_20s | 0.50 | 0.84 | 0.244 | 0.450 | 0.584 | 0.566 | 0.575 | 0.590 | 0.618 | reactive | +0.035 | +0.026 to +0.039 | +0.028 |
| telegraph_20s | 0.70 | 1.18 | 0.103 | 0.381 | 0.509 | 0.498 | 0.495 | 0.507 | 0.543 | reactive | +0.035 | +0.020 to +0.049 | +0.036 |
| telegraph_20s | 0.85 | 1.44 | 0.041 | 0.318 | 0.427 | 0.435 | 0.433 | 0.453 | 0.477 | reactive_scalar | +0.042 | +0.036 to +0.045 | +0.024 |
| telegraph_20s | 0.95 | 1.60 | 0.017 | 0.308 | 0.429 | 0.414 | 0.406 | 0.428 | 0.452 | reactive | +0.023 | +0.021 to +0.027 | +0.024 |
| independent_20s | 0.50 | 0.81 | 0.244 | 0.419 | 0.599 | 0.583 | 0.573 | 0.608 | 0.619 | reactive | +0.020 | +0.009 to +0.040 | +0.011 |
| independent_20s | 0.70 | 1.14 | 0.092 | 0.355 | 0.499 | 0.488 | 0.477 | 0.513 | 0.530 | reactive | +0.031 | +0.015 to +0.052 | +0.017 |
| independent_20s | 0.85 | 1.38 | 0.043 | 0.303 | 0.446 | 0.431 | 0.412 | 0.454 | 0.477 | reactive | +0.031 | +0.015 to +0.053 | +0.023 |
| independent_20s | 0.95 | 1.54 | 0.018 | 0.282 | 0.420 | 0.385 | 0.385 | 0.429 | 0.449 | reactive | +0.029 | +0.017 to +0.040 | +0.020 |
| independent_60s | 0.50 | 0.78 | 0.118 | 0.324 | 0.488 | 0.479 | 0.471 | 0.497 | 0.503 | reactive | +0.014 | +0.009 to +0.018 | +0.006 |
| independent_60s | 0.70 | 1.09 | 0.064 | 0.263 | 0.413 | 0.392 | 0.387 | 0.418 | 0.422 | reactive | +0.010 | +0.000 to +0.019 | +0.005 |
| independent_60s | 0.85 | 1.32 | 0.026 | 0.235 | 0.363 | 0.365 | 0.352 | 0.373 | 0.379 | reactive_scalar | +0.015 | +0.001 to +0.028 | +0.007 |
| independent_60s | 0.95 | 1.47 | 0.016 | 0.220 | 0.332 | 0.335 | 0.315 | 0.355 | 0.357 | reactive_scalar | +0.022 | +0.006 to +0.041 | +0.002 |
| e0_calibration_r1 | 0.50 | 0.81 | 0.357 | 0.573 | 0.667 | 0.668 | 0.659 | 0.673 | 0.708 | reactive_scalar | +0.040 | +0.011 to +0.073 | +0.035 |
| e0_calibration_r1 | 0.70 | 1.13 | 0.136 | 0.406 | 0.547 | 0.544 | 0.542 | 0.549 | 0.589 | reactive | +0.042 | +0.027 to +0.053 | +0.040 |
| e0_calibration_r1 | 0.85 | 1.38 | 0.068 | 0.385 | 0.494 | 0.494 | 0.461 | 0.496 | 0.529 | reactive | +0.034 | +0.022 to +0.043 | +0.033 |
| e0_calibration_r1 | 0.95 | 1.54 | 0.026 | 0.368 | 0.457 | 0.444 | 0.454 | 0.434 | 0.488 | reactive | +0.031 | +0.019 to +0.045 | +0.054 |
| e0_calibration_r2 | 0.50 | 0.78 | 0.216 | 0.426 | 0.591 | 0.574 | 0.551 | 0.587 | 0.609 | reactive | +0.018 | -0.004 to +0.042 | +0.022 |
| e0_calibration_r2 | 0.70 | 1.10 | 0.086 | 0.305 | 0.477 | 0.465 | 0.438 | 0.479 | 0.503 | reactive | +0.025 | +0.008 to +0.054 | +0.024 |
| e0_calibration_r2 | 0.85 | 1.33 | 0.053 | 0.281 | 0.398 | 0.396 | 0.403 | 0.419 | 0.467 | packserve | +0.065 | +0.053 to +0.087 | +0.049 |
| e0_calibration_r2 | 0.95 | 1.49 | 0.024 | 0.265 | 0.375 | 0.394 | 0.368 | 0.412 | 0.432 | reactive_scalar | +0.038 | +0.026 to +0.048 | +0.020 |
| e0_calibration_r3 | 0.50 | 0.78 | 0.229 | 0.409 | 0.582 | 0.575 | 0.563 | 0.587 | 0.598 | reactive | +0.016 | +0.013 to +0.019 | +0.011 |
| e0_calibration_r3 | 0.70 | 1.10 | 0.077 | 0.327 | 0.479 | 0.475 | 0.459 | 0.483 | 0.505 | reactive | +0.026 | +0.009 to +0.041 | +0.022 |
| e0_calibration_r3 | 0.85 | 1.33 | 0.043 | 0.242 | 0.436 | 0.425 | 0.393 | 0.426 | 0.457 | reactive | +0.021 | +0.017 to +0.029 | +0.031 |
| e0_calibration_r3 | 0.95 | 1.49 | 0.025 | 0.262 | 0.379 | 0.378 | 0.364 | 0.396 | 0.426 | reactive | +0.047 | +0.037 to +0.054 | +0.030 |
| e0_cpu_coupling_r1 | 0.50 | 0.76 | 0.064 | 0.281 | 0.427 | 0.419 | 0.394 | 0.423 | 0.423 | reactive | -0.005 | -0.023 to +0.009 | -0.001 |
| e0_cpu_coupling_r1 | 0.70 | 1.07 | 0.047 | 0.214 | 0.352 | 0.364 | 0.357 | 0.377 | 0.376 | reactive_scalar | +0.013 | -0.012 to +0.028 | -0.001 |
| e0_cpu_coupling_r1 | 0.85 | 1.29 | 0.032 | 0.193 | 0.311 | 0.319 | 0.313 | 0.322 | 0.340 | reactive_scalar | +0.021 | +0.012 to +0.031 | +0.018 |
| e0_cpu_coupling_r1 | 0.95 | 1.45 | 0.017 | 0.179 | 0.299 | 0.301 | 0.295 | 0.304 | 0.307 | reactive_scalar | +0.006 | -0.002 to +0.014 | +0.003 |

Two-factor estimator (reactive) minus each single-factor rival, paired by seed (mean, min to max):

| trace | load | vs reactive_scalar | vs packserve |
|---|---|---|---|
| flat | 0.50 | +0.000 (+0.000 to +0.000) | +0.000 (+0.000 to +0.000) |
| flat | 0.70 | +0.000 (+0.000 to +0.000) | +0.000 (+0.000 to +0.000) |
| flat | 0.85 | +0.000 (+0.000 to +0.000) | +0.000 (+0.000 to +0.000) |
| flat | 0.95 | +0.000 (+0.000 to +0.000) | +0.000 (+0.000 to +0.000) |
| telegraph_20s | 0.50 | +0.018 (+0.011 to +0.030) | +0.008 (-0.008 to +0.031) |
| telegraph_20s | 0.70 | +0.011 (-0.007 to +0.022) | +0.014 (+0.005 to +0.019) |
| telegraph_20s | 0.85 | -0.009 (-0.014 to -0.005) | -0.006 (-0.019 to +0.004) |
| telegraph_20s | 0.95 | +0.015 (+0.006 to +0.023) | +0.023 (+0.012 to +0.035) |
| independent_20s | 0.50 | +0.016 (+0.009 to +0.023) | +0.026 (+0.015 to +0.046) |
| independent_20s | 0.70 | +0.011 (-0.002 to +0.027) | +0.022 (+0.015 to +0.027) |
| independent_20s | 0.85 | +0.015 (+0.001 to +0.029) | +0.033 (+0.008 to +0.051) |
| independent_20s | 0.95 | +0.035 (+0.032 to +0.039) | +0.035 (+0.016 to +0.050) |
| independent_60s | 0.50 | +0.009 (+0.004 to +0.019) | +0.018 (+0.004 to +0.034) |
| independent_60s | 0.70 | +0.021 (+0.013 to +0.028) | +0.026 (+0.017 to +0.036) |
| independent_60s | 0.85 | -0.002 (-0.016 to +0.010) | +0.011 (+0.000 to +0.018) |
| independent_60s | 0.95 | -0.003 (-0.016 to +0.016) | +0.017 (-0.016 to +0.041) |
| e0_calibration_r1 | 0.50 | -0.001 (-0.007 to +0.004) | +0.008 (-0.011 to +0.028) |
| e0_calibration_r1 | 0.70 | +0.003 (-0.005 to +0.008) | +0.005 (-0.014 to +0.022) |
| e0_calibration_r1 | 0.85 | +0.000 (-0.017 to +0.031) | +0.034 (-0.014 to +0.087) |
| e0_calibration_r1 | 0.95 | +0.013 (-0.004 to +0.035) | +0.003 (-0.008 to +0.021) |
| e0_calibration_r2 | 0.50 | +0.017 (-0.013 to +0.035) | +0.040 (+0.017 to +0.052) |
| e0_calibration_r2 | 0.70 | +0.013 (-0.027 to +0.052) | +0.039 (+0.020 to +0.074) |
| e0_calibration_r2 | 0.85 | +0.002 (-0.004 to +0.012) | -0.005 (-0.011 to +0.000) |
| e0_calibration_r2 | 0.95 | -0.018 (-0.037 to +0.000) | +0.007 (-0.019 to +0.022) |
| e0_calibration_r3 | 0.50 | +0.007 (-0.008 to +0.016) | +0.019 (-0.012 to +0.051) |
| e0_calibration_r3 | 0.70 | +0.004 (-0.009 to +0.012) | +0.020 (+0.009 to +0.028) |
| e0_calibration_r3 | 0.85 | +0.011 (+0.002 to +0.025) | +0.043 (+0.032 to +0.054) |
| e0_calibration_r3 | 0.95 | +0.000 (-0.013 to +0.010) | +0.014 (+0.002 to +0.026) |
| e0_cpu_coupling_r1 | 0.50 | +0.009 (+0.000 to +0.016) | +0.033 (+0.017 to +0.044) |
| e0_cpu_coupling_r1 | 0.70 | -0.012 (-0.025 to -0.003) | -0.005 (-0.014 to +0.005) |
| e0_cpu_coupling_r1 | 0.85 | -0.008 (-0.018 to -0.001) | -0.002 (-0.009 to +0.003) |
| e0_cpu_coupling_r1 | 0.95 | -0.002 (-0.010 to +0.003) | +0.003 (+0.000 to +0.010) |

## Chosen settings (on the tuning seed)

| trace | load | slo | model | reactive | reactive_scalar | packserve | nowcast | oracle |
|---|---|---|---|---|---|---|---|---|
| flat | 0.50 | server | {"kv_reserve": true, "margin": -0.1} | {"kv_reserve": true, "margin": -0.1, "tau_s": 4.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": -0.1, "weight": 0.02} | {"kv_reserve": true, "margin": -0.1} | {"kv_reserve": true, "margin": -0.1} |
| flat | 0.50 | interactive | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0, "weight": 0.02} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| flat | 0.70 | server | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.0, "weight": 0.02} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| flat | 0.70 | interactive | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0, "weight": 0.02} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| flat | 0.85 | server | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0, "weight": 0.1} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| flat | 0.85 | interactive | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0, "weight": 0.02} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| flat | 0.95 | server | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.0, "weight": 0.02} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| flat | 0.95 | interactive | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.0, "weight": 0.3} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| telegraph_20s | 0.50 | server | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": -0.1, "tau_s": 4.0} | {"kv_reserve": true, "margin": -0.1, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0, "weight": 0.1} | {"kv_reserve": true, "margin": -0.1} | {"kv_reserve": true, "margin": -0.1} |
| telegraph_20s | 0.50 | interactive | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0, "weight": 0.3} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| telegraph_20s | 0.70 | server | {"kv_reserve": false, "margin": -0.1} | {"kv_reserve": false, "margin": -0.1, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.0, "weight": 0.02} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": -0.1} |
| telegraph_20s | 0.70 | interactive | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0, "weight": 0.1} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| telegraph_20s | 0.85 | server | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.1, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.1, "weight": 0.1} | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1} |
| telegraph_20s | 0.85 | interactive | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0, "weight": 0.3} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| telegraph_20s | 0.95 | server | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.1, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.1, "weight": 0.3} | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1} |
| telegraph_20s | 0.95 | interactive | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0, "weight": 0.3} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| independent_20s | 0.50 | server | {"kv_reserve": true, "margin": 0.1} | {"kv_reserve": true, "margin": 0.1, "tau_s": 4.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.2, "weight": 0.02} | {"kv_reserve": true, "margin": 0.1} | {"kv_reserve": false, "margin": 0.2} |
| independent_20s | 0.50 | interactive | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": true, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0, "weight": 0.1} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| independent_20s | 0.70 | server | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.1, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.1, "weight": 0.02} | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1} |
| independent_20s | 0.70 | interactive | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0, "weight": 0.3} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| independent_20s | 0.85 | server | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.0, "weight": 0.02} | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1} |
| independent_20s | 0.85 | interactive | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": true, "margin": 0.0, "weight": 0.3} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| independent_20s | 0.95 | server | {"kv_reserve": false, "margin": 0.2} | {"kv_reserve": false, "margin": 0.2, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.2, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.2, "weight": 0.1} | {"kv_reserve": false, "margin": 0.2} | {"kv_reserve": false, "margin": 0.2} |
| independent_20s | 0.95 | interactive | {"kv_reserve": true, "margin": 0.1} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.0, "weight": 0.1} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| independent_60s | 0.50 | server | {"kv_reserve": false, "margin": 0.2} | {"kv_reserve": false, "margin": 0.2, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.2, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.2, "weight": 0.02} | {"kv_reserve": false, "margin": 0.2} | {"kv_reserve": false, "margin": 0.2} |
| independent_60s | 0.50 | interactive | {"kv_reserve": true, "margin": 0.2} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0, "weight": 0.1} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| independent_60s | 0.70 | server | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.1, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.1, "weight": 0.3} | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1} |
| independent_60s | 0.70 | interactive | {"kv_reserve": false, "margin": 0.2} | {"kv_reserve": true, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": true, "margin": 0.0, "weight": 0.1} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| independent_60s | 0.85 | server | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.1, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.1, "weight": 0.3} | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1} |
| independent_60s | 0.85 | interactive | {"kv_reserve": false, "margin": 0.2} | {"kv_reserve": true, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": true, "margin": 0.0, "weight": 0.3} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| independent_60s | 0.95 | server | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.1, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.1, "weight": 0.02} | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1} |
| independent_60s | 0.95 | interactive | {"kv_reserve": false, "margin": 0.2} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.0, "weight": 0.02} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r1 | 0.50 | server | {"kv_reserve": false, "margin": -0.1} | {"kv_reserve": true, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": true, "margin": -0.1, "tau_s": 0.25} | {"kv_reserve": false, "margin": -0.1, "weight": 0.3} | {"kv_reserve": false, "margin": -0.1} | {"kv_reserve": false, "margin": -0.1} |
| e0_calibration_r1 | 0.50 | interactive | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": true, "margin": 0.0, "weight": 0.02} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r1 | 0.70 | server | {"kv_reserve": false, "margin": -0.1} | {"kv_reserve": false, "margin": -0.1, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0, "weight": 0.02} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r1 | 0.70 | interactive | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": true, "margin": 0.0, "weight": 0.3} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| e0_calibration_r1 | 0.85 | server | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.0, "weight": 0.02} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r1 | 0.85 | interactive | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.0, "weight": 0.02} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r1 | 0.95 | server | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.1, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.1, "weight": 0.02} | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1} |
| e0_calibration_r1 | 0.95 | interactive | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.0, "weight": 0.1} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r2 | 0.50 | server | {"kv_reserve": false, "margin": -0.1} | {"kv_reserve": false, "margin": -0.1, "tau_s": 1.0} | {"kv_reserve": true, "margin": -0.1, "tau_s": 0.25} | {"kv_reserve": true, "margin": -0.1, "weight": 0.1} | {"kv_reserve": true, "margin": -0.1} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r2 | 0.50 | interactive | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": true, "margin": 0.0, "weight": 0.3} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| e0_calibration_r2 | 0.70 | server | {"kv_reserve": false, "margin": -0.1} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": false, "margin": -0.1, "weight": 0.02} | {"kv_reserve": false, "margin": -0.1} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r2 | 0.70 | interactive | {"kv_reserve": true, "margin": 0.1} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0, "weight": 0.3} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| e0_calibration_r2 | 0.85 | server | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": false, "margin": -0.1, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.1, "weight": 0.1} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.1} |
| e0_calibration_r2 | 0.85 | interactive | {"kv_reserve": true, "margin": 0.1} | {"kv_reserve": true, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.0, "weight": 0.02} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r2 | 0.95 | server | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.0, "weight": 0.02} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r2 | 0.95 | interactive | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": true, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": true, "margin": 0.0, "weight": 0.02} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| e0_calibration_r3 | 0.50 | server | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": true, "margin": -0.1, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": false, "margin": -0.1, "weight": 0.1} | {"kv_reserve": false, "margin": -0.1} | {"kv_reserve": false, "margin": -0.1} |
| e0_calibration_r3 | 0.50 | interactive | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0, "weight": 0.3} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r3 | 0.70 | server | {"kv_reserve": false, "margin": -0.1} | {"kv_reserve": false, "margin": -0.1, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.0, "weight": 0.1} | {"kv_reserve": false, "margin": -0.1} | {"kv_reserve": false, "margin": -0.1} |
| e0_calibration_r3 | 0.70 | interactive | {"kv_reserve": true, "margin": 0.1} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0, "weight": 0.3} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r3 | 0.85 | server | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.1, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.1, "weight": 0.3} | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1} |
| e0_calibration_r3 | 0.85 | interactive | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": true, "margin": 0.0, "weight": 0.02} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| e0_calibration_r3 | 0.95 | server | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.1, "weight": 0.1} | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1} |
| e0_calibration_r3 | 0.95 | interactive | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0, "weight": 0.1} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| e0_cpu_coupling_r1 | 0.50 | server | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.2, "tau_s": 0.25} | {"kv_reserve": false, "margin": -0.1, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.0, "weight": 0.1} | {"kv_reserve": false, "margin": 0.2} | {"kv_reserve": false, "margin": 0.2} |
| e0_cpu_coupling_r1 | 0.50 | interactive | {"kv_reserve": false, "margin": 0.2} | {"kv_reserve": true, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": true, "margin": 0.0, "weight": 0.02} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_cpu_coupling_r1 | 0.70 | server | {"kv_reserve": false, "margin": 0.2} | {"kv_reserve": false, "margin": 0.1, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.1, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.2, "weight": 0.02} | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1} |
| e0_cpu_coupling_r1 | 0.70 | interactive | {"kv_reserve": false, "margin": 0.2} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0, "weight": 0.3} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| e0_cpu_coupling_r1 | 0.85 | server | {"kv_reserve": false, "margin": 0.2} | {"kv_reserve": false, "margin": 0.2, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.1, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.2, "weight": 0.1} | {"kv_reserve": false, "margin": 0.2} | {"kv_reserve": false, "margin": 0.2} |
| e0_cpu_coupling_r1 | 0.85 | interactive | {"kv_reserve": true, "margin": 0.2} | {"kv_reserve": false, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.0, "weight": 0.02} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_cpu_coupling_r1 | 0.95 | server | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.0, "weight": 0.3} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_cpu_coupling_r1 | 0.95 | interactive | {"kv_reserve": false, "margin": 0.2} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.0, "weight": 0.3} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
