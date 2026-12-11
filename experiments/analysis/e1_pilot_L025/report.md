# E1 pilot: information oracle against reactive scheduling (simulated)

Settings: {"loads": [0.3, 0.5, 0.7, 0.85, 0.95, 1.05], "tune_seeds": [0], "eval_seeds": [1, 2, 3], "kv_blocks": 384, "traces": {"flat": {"duration_s": 600.0, "s_dec_mean": 1.0, "s_pf_mean": 1.0}, "telegraph_5s": {"duration_s": 600.0, "s_dec_mean": 1.091, "s_pf_mean": 1.0}, "telegraph_20s": {"duration_s": 600.0, "s_dec_mean": 1.108, "s_pf_mean": 1.0}, "telegraph_60s": {"duration_s": 600.0, "s_dec_mean": 1.169, "s_pf_mean": 1.0}, "e0_calibration_r1": {"duration_s": 366.0, "s_dec_mean": 1.081, "s_pf_mean": 1.0}, "e0_calibration_r2": {"duration_s": 357.0, "s_dec_mean": 1.122, "s_pf_mean": 1.0}, "e0_calibration_r3": {"duration_s": 354.0, "s_dec_mean": 1.122, "s_pf_mean": 1.0}, "e0_cpu_coupling_r1": {"duration_s": 607.0, "s_dec_mean": 1.192, "s_pf_mean": 1.098}}}

Saturation throughput per trace (FCFS under overload, req/s): flat 1.79, telegraph_5s 1.70, telegraph_20s 1.69, telegraph_60s 1.60, e0_calibration_r1 1.62, e0_calibration_r2 1.57, e0_calibration_r3 1.57, e0_cpu_coupling_r1 1.52

## SLO server (TTFT <= 2000 ms, TPOT <= 100 ms)

Attainment (met SLO / sent, rejections count as failures), mean over the evaluation seeds. Gain: oracle minus the best of fcfs, model and reactive, paired by seed (min to max over seeds).

| trace | load | rate | fcfs | model | reactive | nowcast | oracle | best baseline | oracle gain | gain range | of which forecast |
|---|---|---|---|---|---|---|---|---|---|---|---|
| flat | 0.30 | 0.54 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | fcfs | +0.000 | +0.000 to +0.000 | +0.000 |
| flat | 0.50 | 0.89 | 0.999 | 0.998 | 0.998 | 0.998 | 0.998 | fcfs | -0.002 | -0.006 to +0.000 | +0.000 |
| flat | 0.70 | 1.25 | 0.981 | 0.996 | 0.996 | 0.996 | 0.996 | model | +0.000 | +0.000 to +0.000 | +0.000 |
| flat | 0.85 | 1.52 | 0.922 | 0.983 | 0.983 | 0.983 | 0.983 | model | +0.000 | +0.000 to +0.000 | +0.000 |
| flat | 0.95 | 1.70 | 0.632 | 0.949 | 0.949 | 0.949 | 0.949 | model | +0.000 | +0.000 to +0.000 | +0.000 |
| flat | 1.05 | 1.88 | 0.242 | 0.915 | 0.915 | 0.915 | 0.915 | model | +0.000 | +0.000 to +0.000 | +0.000 |
| telegraph_5s | 0.30 | 0.51 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | fcfs | +0.000 | +0.000 to +0.000 | +0.000 |
| telegraph_5s | 0.50 | 0.85 | 0.999 | 0.999 | 0.997 | 0.997 | 0.999 | model | +0.000 | +0.000 to +0.000 | +0.002 |
| telegraph_5s | 0.70 | 1.19 | 0.975 | 0.993 | 0.993 | 0.993 | 0.993 | reactive | -0.000 | -0.001 to +0.000 | -0.000 |
| telegraph_5s | 0.85 | 1.45 | 0.911 | 0.980 | 0.979 | 0.979 | 0.979 | model | -0.001 | -0.004 to +0.000 | +0.000 |
| telegraph_5s | 0.95 | 1.62 | 0.600 | 0.954 | 0.955 | 0.954 | 0.954 | reactive | -0.000 | -0.001 to +0.000 | +0.000 |
| telegraph_5s | 1.05 | 1.79 | 0.253 | 0.915 | 0.914 | 0.914 | 0.914 | model | -0.001 | -0.003 to +0.000 | +0.000 |
| telegraph_20s | 0.30 | 0.51 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | fcfs | +0.000 | +0.000 to +0.000 | +0.000 |
| telegraph_20s | 0.50 | 0.84 | 0.997 | 0.997 | 0.997 | 0.997 | 0.997 | fcfs | +0.000 | +0.000 to +0.000 | +0.000 |
| telegraph_20s | 0.70 | 1.18 | 0.979 | 0.993 | 0.995 | 0.995 | 0.995 | reactive | +0.000 | +0.000 to +0.000 | +0.000 |
| telegraph_20s | 0.85 | 1.44 | 0.910 | 0.980 | 0.980 | 0.980 | 0.980 | model | +0.000 | +0.000 to +0.000 | +0.000 |
| telegraph_20s | 0.95 | 1.60 | 0.607 | 0.951 | 0.951 | 0.951 | 0.951 | model | +0.000 | +0.000 to +0.000 | +0.000 |
| telegraph_20s | 1.05 | 1.77 | 0.235 | 0.913 | 0.909 | 0.909 | 0.909 | model | -0.004 | -0.009 to -0.002 | +0.000 |
| telegraph_60s | 0.30 | 0.48 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | fcfs | +0.000 | +0.000 to +0.000 | +0.000 |
| telegraph_60s | 0.50 | 0.80 | 0.999 | 0.996 | 0.999 | 0.999 | 0.999 | reactive | -0.001 | -0.002 to +0.000 | +0.000 |
| telegraph_60s | 0.70 | 1.12 | 0.976 | 0.993 | 0.993 | 0.993 | 0.993 | model | +0.000 | +0.000 to +0.000 | +0.000 |
| telegraph_60s | 0.85 | 1.36 | 0.903 | 0.979 | 0.979 | 0.979 | 0.979 | model | +0.000 | +0.000 to +0.000 | +0.000 |
| telegraph_60s | 0.95 | 1.52 | 0.611 | 0.958 | 0.957 | 0.954 | 0.957 | model | -0.001 | -0.002 to +0.000 | +0.002 |
| telegraph_60s | 1.05 | 1.68 | 0.266 | 0.920 | 0.921 | 0.921 | 0.921 | reactive | +0.000 | +0.000 to +0.000 | +0.000 |
| e0_calibration_r1 | 0.30 | 0.49 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | fcfs | +0.000 | +0.000 to +0.000 | +0.000 |
| e0_calibration_r1 | 0.50 | 0.81 | 0.999 | 0.999 | 0.999 | 0.999 | 0.996 | fcfs | -0.002 | -0.007 to +0.000 | -0.002 |
| e0_calibration_r1 | 0.70 | 1.13 | 0.978 | 0.993 | 0.993 | 0.993 | 0.994 | model | +0.001 | +0.000 to +0.002 | +0.001 |
| e0_calibration_r1 | 0.85 | 1.38 | 0.925 | 0.984 | 0.984 | 0.984 | 0.984 | model | +0.000 | +0.000 to +0.000 | +0.000 |
| e0_calibration_r1 | 0.95 | 1.54 | 0.763 | 0.957 | 0.957 | 0.957 | 0.957 | model | +0.000 | +0.000 to +0.000 | +0.000 |
| e0_calibration_r1 | 1.05 | 1.70 | 0.442 | 0.931 | 0.931 | 0.931 | 0.931 | model | -0.001 | -0.002 to +0.000 | +0.000 |
| e0_calibration_r2 | 0.30 | 0.47 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | fcfs | +0.000 | +0.000 to +0.000 | +0.000 |
| e0_calibration_r2 | 0.50 | 0.78 | 0.999 | 1.000 | 0.999 | 1.000 | 0.999 | model | -0.001 | -0.004 to +0.000 | -0.001 |
| e0_calibration_r2 | 0.70 | 1.10 | 0.975 | 0.994 | 0.994 | 0.996 | 0.994 | model | +0.000 | +0.000 to +0.000 | -0.002 |
| e0_calibration_r2 | 0.85 | 1.33 | 0.922 | 0.979 | 0.980 | 0.979 | 0.980 | reactive | +0.000 | +0.000 to +0.000 | +0.001 |
| e0_calibration_r2 | 0.95 | 1.49 | 0.765 | 0.961 | 0.964 | 0.964 | 0.964 | reactive | +0.000 | +0.000 to +0.000 | +0.000 |
| e0_calibration_r2 | 1.05 | 1.65 | 0.420 | 0.932 | 0.934 | 0.934 | 0.934 | reactive | +0.000 | +0.000 to +0.000 | +0.000 |
| e0_calibration_r3 | 0.30 | 0.47 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | fcfs | +0.000 | +0.000 to +0.000 | +0.000 |
| e0_calibration_r3 | 0.50 | 0.78 | 0.999 | 0.999 | 0.999 | 0.997 | 0.996 | fcfs | -0.003 | -0.008 to +0.000 | -0.001 |
| e0_calibration_r3 | 0.70 | 1.10 | 0.977 | 0.995 | 0.990 | 0.995 | 0.990 | model | -0.005 | -0.014 to +0.000 | -0.005 |
| e0_calibration_r3 | 0.85 | 1.33 | 0.916 | 0.980 | 0.980 | 0.980 | 0.980 | model | +0.000 | +0.000 to +0.000 | +0.000 |
| e0_calibration_r3 | 0.95 | 1.49 | 0.785 | 0.966 | 0.965 | 0.965 | 0.965 | model | -0.001 | -0.002 to +0.000 | +0.000 |
| e0_calibration_r3 | 1.05 | 1.65 | 0.422 | 0.927 | 0.925 | 0.925 | 0.925 | model | -0.001 | -0.004 to +0.000 | +0.000 |
| e0_cpu_coupling_r1 | 0.30 | 0.46 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | fcfs | +0.000 | +0.000 to +0.000 | +0.000 |
| e0_cpu_coupling_r1 | 0.50 | 0.76 | 0.999 | 1.000 | 0.998 | 1.000 | 1.000 | model | +0.000 | +0.000 to +0.000 | +0.000 |
| e0_cpu_coupling_r1 | 0.70 | 1.07 | 0.979 | 0.995 | 0.995 | 0.995 | 0.995 | model | +0.000 | +0.000 to +0.000 | +0.000 |
| e0_cpu_coupling_r1 | 0.85 | 1.29 | 0.919 | 0.979 | 0.979 | 0.979 | 0.979 | model | -0.001 | -0.001 to +0.000 | +0.000 |
| e0_cpu_coupling_r1 | 0.95 | 1.45 | 0.600 | 0.950 | 0.948 | 0.948 | 0.948 | model | -0.002 | -0.006 to +0.003 | +0.000 |
| e0_cpu_coupling_r1 | 1.05 | 1.60 | 0.283 | 0.922 | 0.922 | 0.923 | 0.923 | reactive | +0.001 | -0.002 to +0.004 | +0.000 |

## SLO interactive (TTFT <= 500 ms, TPOT <= 30 ms)

Attainment (met SLO / sent, rejections count as failures), mean over the evaluation seeds. Gain: oracle minus the best of fcfs, model and reactive, paired by seed (min to max over seeds).

| trace | load | rate | fcfs | model | reactive | nowcast | oracle | best baseline | oracle gain | gain range | of which forecast |
|---|---|---|---|---|---|---|---|---|---|---|---|
| flat | 0.30 | 0.54 | 0.847 | 0.926 | 0.926 | 0.926 | 0.926 | model | +0.000 | +0.000 to +0.000 | +0.000 |
| flat | 0.50 | 0.89 | 0.467 | 0.822 | 0.822 | 0.822 | 0.822 | model | +0.000 | +0.000 to +0.000 | +0.000 |
| flat | 0.70 | 1.25 | 0.181 | 0.721 | 0.721 | 0.721 | 0.721 | model | +0.000 | +0.000 to +0.000 | +0.000 |
| flat | 0.85 | 1.52 | 0.061 | 0.655 | 0.655 | 0.655 | 0.655 | model | +0.000 | +0.000 to +0.000 | +0.000 |
| flat | 0.95 | 1.70 | 0.026 | 0.608 | 0.608 | 0.608 | 0.608 | model | +0.000 | +0.000 to +0.000 | +0.000 |
| flat | 1.05 | 1.88 | 0.007 | 0.567 | 0.567 | 0.567 | 0.567 | model | +0.000 | +0.000 to +0.000 | +0.000 |
| telegraph_5s | 0.30 | 0.51 | 0.648 | 0.751 | 0.761 | 0.767 | 0.812 | reactive | +0.051 | +0.028 to +0.069 | +0.044 |
| telegraph_5s | 0.50 | 0.85 | 0.267 | 0.541 | 0.604 | 0.605 | 0.656 | reactive | +0.051 | +0.025 to +0.068 | +0.051 |
| telegraph_5s | 0.70 | 1.19 | 0.104 | 0.432 | 0.483 | 0.504 | 0.574 | reactive | +0.091 | +0.079 to +0.104 | +0.070 |
| telegraph_5s | 0.85 | 1.45 | 0.035 | 0.378 | 0.432 | 0.451 | 0.515 | reactive | +0.084 | +0.059 to +0.114 | +0.065 |
| telegraph_5s | 0.95 | 1.62 | 0.018 | 0.346 | 0.399 | 0.417 | 0.481 | reactive | +0.083 | +0.064 to +0.109 | +0.065 |
| telegraph_5s | 1.05 | 1.79 | 0.006 | 0.318 | 0.376 | 0.388 | 0.459 | reactive | +0.084 | +0.081 to +0.085 | +0.071 |
| telegraph_20s | 0.30 | 0.51 | 0.523 | 0.640 | 0.745 | 0.743 | 0.761 | reactive | +0.016 | +0.004 to +0.037 | +0.018 |
| telegraph_20s | 0.50 | 0.84 | 0.244 | 0.450 | 0.584 | 0.590 | 0.618 | reactive | +0.035 | +0.026 to +0.039 | +0.028 |
| telegraph_20s | 0.70 | 1.18 | 0.103 | 0.381 | 0.509 | 0.507 | 0.543 | reactive | +0.035 | +0.020 to +0.049 | +0.036 |
| telegraph_20s | 0.85 | 1.44 | 0.041 | 0.318 | 0.427 | 0.453 | 0.477 | reactive | +0.050 | +0.041 to +0.057 | +0.024 |
| telegraph_20s | 0.95 | 1.60 | 0.017 | 0.308 | 0.429 | 0.428 | 0.452 | reactive | +0.023 | +0.021 to +0.027 | +0.024 |
| telegraph_20s | 1.05 | 1.77 | 0.006 | 0.269 | 0.389 | 0.390 | 0.427 | reactive | +0.038 | +0.034 to +0.041 | +0.036 |
| telegraph_60s | 0.30 | 0.48 | 0.279 | 0.458 | 0.612 | 0.614 | 0.625 | reactive | +0.012 | +0.007 to +0.019 | +0.010 |
| telegraph_60s | 0.50 | 0.80 | 0.134 | 0.339 | 0.484 | 0.484 | 0.497 | reactive | +0.013 | +0.002 to +0.025 | +0.013 |
| telegraph_60s | 0.70 | 1.12 | 0.061 | 0.262 | 0.410 | 0.415 | 0.420 | reactive | +0.010 | +0.005 to +0.020 | +0.005 |
| telegraph_60s | 0.85 | 1.36 | 0.025 | 0.232 | 0.370 | 0.382 | 0.388 | reactive | +0.019 | +0.013 to +0.027 | +0.006 |
| telegraph_60s | 0.95 | 1.52 | 0.016 | 0.212 | 0.349 | 0.351 | 0.367 | reactive | +0.017 | +0.007 to +0.023 | +0.016 |
| telegraph_60s | 1.05 | 1.68 | 0.007 | 0.206 | 0.319 | 0.329 | 0.342 | reactive | +0.023 | -0.003 to +0.037 | +0.013 |
| e0_calibration_r1 | 0.30 | 0.49 | 0.638 | 0.751 | 0.783 | 0.784 | 0.809 | reactive | +0.026 | +0.013 to +0.034 | +0.025 |
| e0_calibration_r1 | 0.50 | 0.81 | 0.357 | 0.573 | 0.667 | 0.673 | 0.708 | reactive | +0.041 | +0.011 to +0.081 | +0.035 |
| e0_calibration_r1 | 0.70 | 1.13 | 0.136 | 0.406 | 0.547 | 0.549 | 0.589 | reactive | +0.042 | +0.027 to +0.053 | +0.040 |
| e0_calibration_r1 | 0.85 | 1.38 | 0.068 | 0.385 | 0.494 | 0.496 | 0.529 | reactive | +0.034 | +0.022 to +0.043 | +0.033 |
| e0_calibration_r1 | 0.95 | 1.54 | 0.026 | 0.368 | 0.457 | 0.434 | 0.488 | reactive | +0.031 | +0.019 to +0.045 | +0.054 |
| e0_calibration_r1 | 1.05 | 1.70 | 0.012 | 0.352 | 0.438 | 0.445 | 0.476 | reactive | +0.038 | +0.032 to +0.041 | +0.030 |
| e0_calibration_r2 | 0.30 | 0.47 | 0.458 | 0.621 | 0.726 | 0.724 | 0.734 | reactive | +0.009 | +0.007 to +0.012 | +0.011 |
| e0_calibration_r2 | 0.50 | 0.78 | 0.216 | 0.426 | 0.591 | 0.587 | 0.609 | reactive | +0.018 | -0.004 to +0.042 | +0.022 |
| e0_calibration_r2 | 0.70 | 1.10 | 0.086 | 0.305 | 0.477 | 0.479 | 0.503 | reactive | +0.025 | +0.008 to +0.054 | +0.024 |
| e0_calibration_r2 | 0.85 | 1.33 | 0.053 | 0.281 | 0.398 | 0.419 | 0.467 | reactive | +0.069 | +0.056 to +0.087 | +0.049 |
| e0_calibration_r2 | 0.95 | 1.49 | 0.024 | 0.265 | 0.375 | 0.412 | 0.432 | reactive | +0.057 | +0.044 to +0.079 | +0.020 |
| e0_calibration_r2 | 1.05 | 1.65 | 0.012 | 0.239 | 0.353 | 0.375 | 0.407 | reactive | +0.054 | +0.040 to +0.076 | +0.032 |
| e0_calibration_r3 | 0.30 | 0.47 | 0.451 | 0.595 | 0.724 | 0.727 | 0.733 | reactive | +0.008 | -0.030 to +0.033 | +0.006 |
| e0_calibration_r3 | 0.50 | 0.78 | 0.229 | 0.409 | 0.582 | 0.587 | 0.598 | reactive | +0.016 | +0.013 to +0.019 | +0.011 |
| e0_calibration_r3 | 0.70 | 1.10 | 0.077 | 0.327 | 0.479 | 0.483 | 0.505 | reactive | +0.026 | +0.009 to +0.041 | +0.022 |
| e0_calibration_r3 | 0.85 | 1.33 | 0.043 | 0.242 | 0.387 | 0.426 | 0.457 | reactive | +0.070 | +0.054 to +0.084 | +0.031 |
| e0_calibration_r3 | 0.95 | 1.49 | 0.025 | 0.262 | 0.379 | 0.396 | 0.426 | reactive | +0.047 | +0.037 to +0.054 | +0.030 |
| e0_calibration_r3 | 1.05 | 1.65 | 0.012 | 0.243 | 0.383 | 0.377 | 0.407 | reactive | +0.024 | +0.008 to +0.042 | +0.030 |
| e0_cpu_coupling_r1 | 0.30 | 0.46 | 0.198 | 0.415 | 0.559 | 0.564 | 0.569 | reactive | +0.010 | +0.007 to +0.012 | +0.005 |
| e0_cpu_coupling_r1 | 0.50 | 0.76 | 0.064 | 0.281 | 0.427 | 0.423 | 0.423 | reactive | -0.005 | -0.023 to +0.009 | -0.001 |
| e0_cpu_coupling_r1 | 0.70 | 1.07 | 0.047 | 0.214 | 0.367 | 0.377 | 0.376 | reactive | +0.009 | -0.016 to +0.035 | -0.001 |
| e0_cpu_coupling_r1 | 0.85 | 1.29 | 0.032 | 0.193 | 0.311 | 0.322 | 0.340 | reactive | +0.029 | +0.023 to +0.035 | +0.018 |
| e0_cpu_coupling_r1 | 0.95 | 1.45 | 0.017 | 0.179 | 0.299 | 0.304 | 0.307 | reactive | +0.008 | +0.006 to +0.011 | +0.003 |
| e0_cpu_coupling_r1 | 1.05 | 1.60 | 0.008 | 0.164 | 0.275 | 0.283 | 0.283 | reactive | +0.008 | -0.002 to +0.019 | -0.000 |

## Chosen settings (on the tuning seed)

| trace | load | slo | model | reactive | nowcast | oracle |
|---|---|---|---|---|---|---|
| flat | 0.30 | server | {"kv_reserve": true, "margin": -0.1} | {"kv_reserve": false, "margin": -0.1, "tau_s": 4.0} | {"kv_reserve": true, "margin": 0.1} | {"kv_reserve": false, "margin": -0.1} |
| flat | 0.30 | interactive | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| flat | 0.50 | server | {"kv_reserve": true, "margin": -0.1} | {"kv_reserve": true, "margin": -0.1, "tau_s": 0.25} | {"kv_reserve": true, "margin": -0.1} | {"kv_reserve": true, "margin": -0.1} |
| flat | 0.50 | interactive | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| flat | 0.70 | server | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| flat | 0.70 | interactive | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| flat | 0.85 | server | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| flat | 0.85 | interactive | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| flat | 0.95 | server | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| flat | 0.95 | interactive | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| flat | 1.05 | server | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1} |
| flat | 1.05 | interactive | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| telegraph_5s | 0.30 | server | {"kv_reserve": true, "margin": -0.1} | {"kv_reserve": true, "margin": 0.2, "tau_s": 0.25} | {"kv_reserve": false, "margin": -0.1} | {"kv_reserve": false, "margin": -0.1} |
| telegraph_5s | 0.30 | interactive | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| telegraph_5s | 0.50 | server | {"kv_reserve": false, "margin": -0.1} | {"kv_reserve": true, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": -0.1} |
| telegraph_5s | 0.50 | interactive | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| telegraph_5s | 0.70 | server | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": -0.1} |
| telegraph_5s | 0.70 | interactive | {"kv_reserve": true, "margin": 0.1} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| telegraph_5s | 0.85 | server | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| telegraph_5s | 0.85 | interactive | {"kv_reserve": true, "margin": 0.1} | {"kv_reserve": true, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| telegraph_5s | 0.95 | server | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1} |
| telegraph_5s | 0.95 | interactive | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| telegraph_5s | 1.05 | server | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1} |
| telegraph_5s | 1.05 | interactive | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| telegraph_20s | 0.30 | server | {"kv_reserve": false, "margin": -0.1} | {"kv_reserve": false, "margin": -0.1, "tau_s": 0.25} | {"kv_reserve": true, "margin": -0.1} | {"kv_reserve": false, "margin": -0.1} |
| telegraph_20s | 0.30 | interactive | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| telegraph_20s | 0.50 | server | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": -0.1, "tau_s": 1.0} | {"kv_reserve": true, "margin": -0.1} | {"kv_reserve": true, "margin": -0.1} |
| telegraph_20s | 0.50 | interactive | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| telegraph_20s | 0.70 | server | {"kv_reserve": false, "margin": -0.1} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| telegraph_20s | 0.70 | interactive | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| telegraph_20s | 0.85 | server | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1} |
| telegraph_20s | 0.85 | interactive | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| telegraph_20s | 0.95 | server | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1} |
| telegraph_20s | 0.95 | interactive | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| telegraph_20s | 1.05 | server | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1} |
| telegraph_20s | 1.05 | interactive | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| telegraph_60s | 0.30 | server | {"kv_reserve": false, "margin": -0.1} | {"kv_reserve": false, "margin": -0.1, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": -0.1} |
| telegraph_60s | 0.30 | interactive | {"kv_reserve": false, "margin": 0.2} | {"kv_reserve": true, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| telegraph_60s | 0.50 | server | {"kv_reserve": true, "margin": -0.1} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": false, "margin": -0.1} | {"kv_reserve": false, "margin": 0.2} |
| telegraph_60s | 0.50 | interactive | {"kv_reserve": true, "margin": 0.2} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| telegraph_60s | 0.70 | server | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| telegraph_60s | 0.70 | interactive | {"kv_reserve": true, "margin": 0.2} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| telegraph_60s | 0.85 | server | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| telegraph_60s | 0.85 | interactive | {"kv_reserve": true, "margin": 0.2} | {"kv_reserve": true, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| telegraph_60s | 0.95 | server | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.2} | {"kv_reserve": false, "margin": 0.1} |
| telegraph_60s | 0.95 | interactive | {"kv_reserve": true, "margin": 0.2} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| telegraph_60s | 1.05 | server | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1} |
| telegraph_60s | 1.05 | interactive | {"kv_reserve": false, "margin": 0.2} | {"kv_reserve": true, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| e0_calibration_r1 | 0.30 | server | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": -0.1} |
| e0_calibration_r1 | 0.30 | interactive | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r1 | 0.50 | server | {"kv_reserve": false, "margin": -0.1} | {"kv_reserve": false, "margin": -0.1, "tau_s": 0.25} | {"kv_reserve": false, "margin": -0.1} | {"kv_reserve": true, "margin": -0.1} |
| e0_calibration_r1 | 0.50 | interactive | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r1 | 0.70 | server | {"kv_reserve": false, "margin": -0.1} | {"kv_reserve": false, "margin": -0.1, "tau_s": 4.0} | {"kv_reserve": false, "margin": -0.1} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r1 | 0.70 | interactive | {"kv_reserve": true, "margin": 0.1} | {"kv_reserve": true, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| e0_calibration_r1 | 0.85 | server | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r1 | 0.85 | interactive | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| e0_calibration_r1 | 0.95 | server | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1} |
| e0_calibration_r1 | 0.95 | interactive | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r1 | 1.05 | server | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r1 | 1.05 | interactive | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r2 | 0.30 | server | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.2, "tau_s": 1.0} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r2 | 0.30 | interactive | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| e0_calibration_r2 | 0.50 | server | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": -0.1, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": -0.1} |
| e0_calibration_r2 | 0.50 | interactive | {"kv_reserve": true, "margin": 0.1} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r2 | 0.70 | server | {"kv_reserve": false, "margin": -0.1} | {"kv_reserve": false, "margin": -0.1, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": -0.1} |
| e0_calibration_r2 | 0.70 | interactive | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r2 | 0.85 | server | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r2 | 0.85 | interactive | {"kv_reserve": true, "margin": 0.1} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r2 | 0.95 | server | {"kv_reserve": false, "margin": 0.2} | {"kv_reserve": false, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r2 | 0.95 | interactive | {"kv_reserve": true, "margin": 0.1} | {"kv_reserve": false, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| e0_calibration_r2 | 1.05 | server | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1} |
| e0_calibration_r2 | 1.05 | interactive | {"kv_reserve": true, "margin": 0.1} | {"kv_reserve": true, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r3 | 0.30 | server | {"kv_reserve": false, "margin": -0.1} | {"kv_reserve": true, "margin": 0.1, "tau_s": 4.0} | {"kv_reserve": false, "margin": -0.1} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r3 | 0.30 | interactive | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| e0_calibration_r3 | 0.50 | server | {"kv_reserve": false, "margin": -0.1} | {"kv_reserve": false, "margin": -0.1, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": -0.1} |
| e0_calibration_r3 | 0.50 | interactive | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r3 | 0.70 | server | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": -0.1, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": -0.1} |
| e0_calibration_r3 | 0.70 | interactive | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| e0_calibration_r3 | 0.85 | server | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1} |
| e0_calibration_r3 | 0.85 | interactive | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r3 | 0.95 | server | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1} |
| e0_calibration_r3 | 0.95 | interactive | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r3 | 1.05 | server | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_calibration_r3 | 1.05 | interactive | {"kv_reserve": true, "margin": 0.1} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| e0_cpu_coupling_r1 | 0.30 | server | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": -0.1, "tau_s": 0.25} | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1} |
| e0_cpu_coupling_r1 | 0.30 | interactive | {"kv_reserve": false, "margin": 0.2} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_cpu_coupling_r1 | 0.50 | server | {"kv_reserve": false, "margin": -0.1} | {"kv_reserve": true, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_cpu_coupling_r1 | 0.50 | interactive | {"kv_reserve": false, "margin": 0.2} | {"kv_reserve": false, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| e0_cpu_coupling_r1 | 0.70 | server | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1} |
| e0_cpu_coupling_r1 | 0.70 | interactive | {"kv_reserve": true, "margin": 0.2} | {"kv_reserve": true, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| e0_cpu_coupling_r1 | 0.85 | server | {"kv_reserve": false, "margin": 0.2} | {"kv_reserve": false, "margin": 0.2, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.2} | {"kv_reserve": false, "margin": 0.2} |
| e0_cpu_coupling_r1 | 0.85 | interactive | {"kv_reserve": false, "margin": 0.2} | {"kv_reserve": true, "margin": 0.0, "tau_s": 1.0} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_cpu_coupling_r1 | 0.95 | server | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.0} | {"kv_reserve": false, "margin": 0.0} |
| e0_cpu_coupling_r1 | 0.95 | interactive | {"kv_reserve": true, "margin": 0.2} | {"kv_reserve": false, "margin": 0.0, "tau_s": 4.0} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
| e0_cpu_coupling_r1 | 1.05 | server | {"kv_reserve": false, "margin": 0.2} | {"kv_reserve": false, "margin": 0.1, "tau_s": 4.0} | {"kv_reserve": false, "margin": 0.1} | {"kv_reserve": false, "margin": 0.1} |
| e0_cpu_coupling_r1 | 1.05 | interactive | {"kv_reserve": true, "margin": 0.2} | {"kv_reserve": false, "margin": 0.0, "tau_s": 0.25} | {"kv_reserve": true, "margin": 0.0} | {"kv_reserve": true, "margin": 0.0} |
