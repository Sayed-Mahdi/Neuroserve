# E0 analysis: 20261211T203338Z_e0_saturation_sweep_r1

30886 timed steps over 1266 s.

## Drift of the capacity trace

| window | CV | p5 | p50 | p95 | max/min | >10% slower | >25% slower |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1s | 0.078 | 0.994 | 1.164 | 1.203 | 1.31 | 52.0% | 0.2% |
| 10s | 0.070 | 0.999 | 1.123 | 1.195 | 1.21 | 57.3% | 0.0% |
| 60s | 0.065 | 1.008 | 1.164 | 1.188 | 1.19 | 58.3% | 0.0% |

Autocorrelation e-folding time: 2 s

## Lead/lag (positive lag = signal moves first)

```
{
  "sm_clock_mhz": {
    "peak_lag_s": 0,
    "peak_corr": 0.40817310262766143,
    "corr_at_0": 0.40817310262766143
  },
  "mem_clock_mhz": {
    "peak_lag_s": 0,
    "peak_corr": -0.26830763450793493,
    "corr_at_0": -0.26830763450793493
  },
  "power_w": {
    "peak_lag_s": 1,
    "peak_corr": 0.27047914317549876,
    "corr_at_0": 0.26684882051626435
  },
  "temp_c": {
    "peak_lag_s": 0,
    "peak_corr": 0.4245631002997494,
    "corr_at_0": 0.4245631002997494
  },
  "power_limit_w": {
    "peak_lag_s": -30,
    "peak_corr": -0.08354683677906928,
    "corr_at_0": -0.05509977763035953
  },
  "throttled": {
    "peak_lag_s": 0,
    "peak_corr": 0.15754702205145418,
    "corr_at_0": 0.15754702205145418
  }
}
```

## Added predictive value of telemetry over a reactive (EMA) predictor

```
{
  "telemetry_features": [
    "sm_clock_mhz",
    "mem_clock_mhz",
    "power_w",
    "temp_c",
    "power_limit_w",
    "throttled"
  ],
  "h1s": {
    "persistence_mae": 0.06717676527434065,
    "reactive_mae": 0.06966811736192816,
    "reactive+telemetry_mae": 0.06916458597866647,
    "best_baseline": "persistence",
    "telemetry_gain_vs_best_pct": -2.959089643878854
  },
  "h5s": {
    "persistence_mae": 0.08480952211018637,
    "reactive_mae": 0.07658936825844664,
    "reactive+telemetry_mae": 0.07683519735691634,
    "best_baseline": "reactive",
    "telemetry_gain_vs_best_pct": -0.32097026527253547
  },
  "h10s": {
    "persistence_mae": 0.07962004903005507,
    "reactive_mae": 0.07712177320633795,
    "reactive+telemetry_mae": 0.07951814259205514,
    "best_baseline": "reactive",
    "telemetry_gain_vs_best_pct": -3.107254003750337
  },
  "h30s": {
    "persistence_mae": 0.09509679362169873,
    "reactive_mae": 0.08032801890418995,
    "reactive+telemetry_mae": 0.08290082506814561,
    "best_baseline": "reactive",
    "telemetry_gain_vs_best_pct": -3.2028751599418204
  }
}
```

## Power-state stability (a run with a changed limit mixes two machines)

```
{
  "stable": false,
  "limit_ceiling_w": 120.0,
  "limit_min_w": 85.0,
  "regimes": [
    {
      "ceiling_w": 120.0,
      "from_s": 0.0
    }
  ],
  "frac_time_limit_below_ceiling": 0.2748,
  "limit_changes": 2418,
  "host_states_seen": [
    "('ac', 'balanced')"
  ],
  "host_mismatches": [],
  "same_regime": true,
  "calibration_grade": false,
  "reference_limit_ceiling_w": 120.0,
  "same_ceiling_as_reference": true
}
```

## Disturbance ON vs OFF (model-free)

```
{
  "note": "no disturbance in this run"
}
```

## Memory-clock state effect (model-free)

```
{
  "reference_mem_clock_mhz": 11001.0,
  "share_of_decode_steps": {
    "11001.0": 0.507,
    "9001.0": 0.493,
    "405.0": 0.0
  },
  "matched_comparisons": [
    {
      "decode_reqs": "(0, 1]",
      "decode_kv_tokens": "(-1.0, 2000.0]",
      "mem_clock_mhz": 9001.0,
      "n": 27,
      "n_ref": 1214,
      "step_time_ratio_vs_ref": 1.201
    },
    {
      "decode_reqs": "(1, 4]",
      "decode_kv_tokens": "(2000.0, 5000.0]",
      "mem_clock_mhz": 9001.0,
      "n": 250,
      "n_ref": 2728,
      "step_time_ratio_vs_ref": 1.197
    },
    {
      "decode_reqs": "(1, 4]",
      "decode_kv_tokens": "(5000.0, 10000.0]",
      "mem_clock_mhz": 9001.0,
      "n": 160,
      "n_ref": 552,
      "step_time_ratio_vs_ref": 1.192
    },
    {
      "decode_reqs": "(4, 8]",
      "decode_kv_tokens": "(2000.0, 5000.0]",
      "mem_clock_mhz": 9001.0,
      "n": 175,
      "n_ref": 902,
      "step_time_ratio_vs_ref": 1.186
    },
    {
      "decode_reqs": "(4, 8]",
      "decode_kv_tokens": "(5000.0, 10000.0]",
      "mem_clock_mhz": 9001.0,
      "n": 2187,
      "n_ref": 1857,
      "step_time_ratio_vs_ref": 1.194
    },
    {
      "decode_reqs": "(4, 8]",
      "decode_kv_tokens": "(10000.0, 20000.0]",
      "mem_clock_mhz": 9001.0,
      "n": 497,
      "n_ref": 249,
      "step_time_ratio_vs_ref": 1.186
    },
    {
      "decode_reqs": "(8, 16]",
      "decode_kv_tokens": "(5000.0, 10000.0]",
      "mem_clock_mhz": 9001.0,
      "n": 237,
      "n_ref": 63,
      "step_time_ratio_vs_ref": 1.184
    },
    {
      "decode_reqs": "(8, 16]",
      "decode_kv_tokens": "(10000.0, 20000.0]",
      "mem_clock_mhz": 9001.0,
      "n": 5089,
      "n_ref": 1769,
      "step_time_ratio_vs_ref": 1.166
    },
    {
      "decode_reqs": "(8, 16]",
      "decode_kv_tokens": "(20000.0, 50000.0]",
      "mem_clock_mhz": 9001.0,
      "n": 233,
      "n_ref": 90,
      "step_time_ratio_vs_ref": 1.18
    },
    {
      "decode_reqs": "(16, 32]",
      "decode_kv_tokens": "(10000.0, 20000.0]",
      "mem_clock_mhz": 9001.0,
      "n": 66,
      "n_ref": 160,
      "step_time_ratio_vs_ref": 1.141
    },
    {
      "decode_reqs": "(16, 32]",
      "decode_kv_tokens": "(20000.0, 50000.0]",
      "mem_clock_mhz": 9001.0,
      "n": 3029,
      "n_ref": 2463,
      "step_time_ratio_vs_ref": 1.15
    }
  ],
  "weighted_ratio": 1.171
}
```

## Clock elasticity (H1b)

```
{
  "decode_only": {
    "n": 29617,
    "elasticity": 0.15703613691214366
  },
  "prefill_heavy": {
    "n": 1070,
    "elasticity": -0.11793970852601543
  },
  "reading": "-1 = step time scales inversely with SM clock (compute-bound); ~0 = insensitive"
}
```

## SLO impact (errors and rejections count as failures)

```
{
  "slo": {
    "ttft_ms": 2000.0,
    "itl_ms": 100.0
  },
  "requests": 1310,
  "errors_counted_as_failures": 0,
  "attainment": 0.6099236641221374,
  "sent": 1310,
  "unrecorded_counted_as_failures": 0,
  "attainment_over_sent": 0.6099236641221374,
  "attainment_by_capacity_quartile": {
    "q1_fastest": {
      "attainment": 0.7439024390243902,
      "mean_s": 1.0119616209039872,
      "n": 328
    },
    "q2": {
      "attainment": 0.44648318042813456,
      "mean_s": 1.087310320420742,
      "n": 327
    },
    "q3": {
      "attainment": 0.7706422018348624,
      "mean_s": 1.184021660779965,
      "n": 327
    },
    "q4_slowest": {
      "attainment": 0.47706422018348627,
      "mean_s": 1.1991428253753753,
      "n": 327
    }
  }
}
```

![capacity_trace.png](capacity_trace.png)
![slo_vs_capacity.png](slo_vs_capacity.png)
