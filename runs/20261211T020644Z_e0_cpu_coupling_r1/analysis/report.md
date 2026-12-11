# E0 analysis: 20261211T020644Z_e0_cpu_coupling_r1

20593 timed steps over 606 s.

## Drift of the capacity trace

| window | CV | p5 | p50 | p95 | max/min | >10% slower | >25% slower |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1s | 0.052 | 1.011 | 1.213 | 1.229 | 1.24 | 89.8% | 0.0% |
| 10s | 0.051 | 1.011 | 1.216 | 1.227 | 1.22 | 90.2% | 0.0% |
| 60s | 0.051 | 1.011 | 1.214 | 1.221 | 1.21 | 90.0% | 0.0% |

Autocorrelation e-folding time: 32 s

## Lead/lag (positive lag = signal moves first)

```
{
  "sm_clock_mhz": {
    "peak_lag_s": 0,
    "peak_corr": -0.1931367847288119,
    "corr_at_0": -0.1931367847288119
  },
  "mem_clock_mhz": {
    "peak_lag_s": 0,
    "peak_corr": -0.9662390657999065,
    "corr_at_0": -0.9662390657999065
  },
  "power_w": {
    "peak_lag_s": 1,
    "peak_corr": -0.5915448001223632,
    "corr_at_0": -0.5912805168636245
  },
  "temp_c": {
    "peak_lag_s": -6,
    "peak_corr": 0.8069460472113551,
    "corr_at_0": 0.7343573042142352
  },
  "power_limit_w": {
    "peak_lag_s": 0,
    "peak_corr": -0.6000985684501092,
    "corr_at_0": -0.6000985684501092
  },
  "throttled": {
    "note": "constant"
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
    "persistence_mae": 0.003522702971666369,
    "reactive_mae": 0.003652729943837762,
    "reactive+telemetry_mae": 0.005319923955095926,
    "best_baseline": "persistence",
    "telemetry_gain_vs_best_pct": -51.01823792368747
  },
  "h5s": {
    "persistence_mae": 0.009995959818516042,
    "reactive_mae": 0.009842167509376597,
    "reactive+telemetry_mae": 0.0210241186093519,
    "best_baseline": "reactive",
    "telemetry_gain_vs_best_pct": -113.61268835672935
  },
  "h10s": {
    "persistence_mae": 0.012279420940216522,
    "reactive_mae": 0.012015761487696322,
    "reactive+telemetry_mae": 0.03929298788840308,
    "best_baseline": "reactive",
    "telemetry_gain_vs_best_pct": -227.01204937063366
  },
  "h30s": {
    "persistence_mae": 0.017826427595527404,
    "reactive_mae": 0.01517067729524256,
    "reactive+telemetry_mae": 0.057173050379474843,
    "best_baseline": "reactive",
    "telemetry_gain_vs_best_pct": -276.8655101338422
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
    },
    {
      "ceiling_w": 114.0,
      "from_s": 120.0
    },
    {
      "ceiling_w": 120.0,
      "from_s": 600.0
    }
  ],
  "frac_time_limit_below_ceiling": 0.9301,
  "limit_changes": 2059,
  "host_states_seen": [
    "('ac', 'balanced')"
  ],
  "host_mismatches": [],
  "same_regime": false,
  "calibration_grade": false,
  "reference_limit_ceiling_w": 120.0,
  "same_ceiling_as_reference": true
}
```

## Disturbance ON vs OFF (model-free)

```
{
  "kind": "cpu",
  "intervals_on": 5,
  "edge_excluded_s": 5.0,
  "thermal_abort": null,
  "telemetry_on": {
    "limit_w_median": 90.0,
    "frac_limit_below_ceiling": 1.0,
    "mem_clock_share": {
      "9001": 1.0
    },
    "sm_clock_median": 1672.0,
    "power_w_median": 89.8,
    "temp_c_median": 62.0,
    "cpu_util_pct_median": 100.0
  },
  "telemetry_off": {
    "limit_w_median": 109.6,
    "frac_limit_below_ceiling": 0.963,
    "mem_clock_share": {
      "9001": 0.782,
      "11001": 0.215,
      "810": 0.003
    },
    "sm_clock_median": 2010.0,
    "power_w_median": 109.2,
    "temp_c_median": 63.0,
    "cpu_util_pct_median": 11.0
  },
  "gpu_elapsed": {
    "cells": [
      {
        "decode_reqs": "(4, 8]",
        "n_on": 8817,
        "n_off": 9467,
        "on_median": 29.613,
        "off_median": 29.051
      }
    ],
    "weighted_ratio_on_vs_off": 1.019
  },
  "matched_decode_steps": [
    {
      "decode_reqs": "(4, 8]",
      "n_on": 8817,
      "n_off": 9467,
      "on_median": 29.613,
      "off_median": 29.051
    }
  ],
  "weighted_ratio_on_vs_off": 1.019,
  "gpu_elapsed_within_memory_state": {
    "9001.0": {
      "cells": [
        {
          "decode_reqs": "(4, 8]",
          "n_on": 8817,
          "n_off": 7259,
          "on_median": 29.613,
          "off_median": 29.097
        }
      ],
      "weighted_ratio_on_vs_off": 1.018
    },
    "11001.0": {
      "cells": []
    }
  },
  "host_gap": {
    "cells": [
      {
        "decode_reqs": "(4, 8]",
        "n_on": 8817,
        "n_off": 9467,
        "on_median": -0.026,
        "off_median": -0.023
      }
    ],
    "weighted_diff_ms_on_minus_off": -0.003
  },
  "requests": {
    "mixed": {
      "n": 45,
      "ttft_ms_median": 103.620109,
      "itl_ms_median": 29.970487331730766,
      "itl_ms_p90": 30.18520929897579
    },
    "off": {
      "n": 282,
      "ttft_ms_median": 101.53188449999999,
      "itl_ms_median": 29.499270537226327,
      "itl_ms_p90": 29.770723608647792
    },
    "on": {
      "n": 250,
      "ttft_ms_median": 111.5605325,
      "itl_ms_median": 30.21430748135353,
      "itl_ms_p90": 30.48323234236941
    }
  },
  "cycles": [
    {
      "cycle": 0,
      "start_s": 60.0,
      "norm_step_time_on": 1.018,
      "norm_step_time_off_adjacent": 0.858,
      "ratio": 1.186,
      "temp_on": 59.0,
      "temp_off": 55.0,
      "slow_state_share_on": 1.0,
      "slow_state_share_off": 0.463
    },
    {
      "cycle": 1,
      "start_s": 180.0,
      "norm_step_time_on": 1.018,
      "norm_step_time_off_adjacent": 1.002,
      "ratio": 1.016,
      "temp_on": 61.0,
      "temp_off": 61.0,
      "slow_state_share_on": 1.0,
      "slow_state_share_off": 1.0
    },
    {
      "cycle": 2,
      "start_s": 300.0,
      "norm_step_time_on": 1.02,
      "norm_step_time_off_adjacent": 1.003,
      "ratio": 1.017,
      "temp_on": 62.0,
      "temp_off": 63.0,
      "slow_state_share_on": 1.0,
      "slow_state_share_off": 1.0
    },
    {
      "cycle": 3,
      "start_s": 420.0,
      "norm_step_time_on": 1.021,
      "norm_step_time_off_adjacent": 1.002,
      "ratio": 1.019,
      "temp_on": 63.0,
      "temp_off": 64.0,
      "slow_state_share_on": 1.0,
      "slow_state_share_off": 1.0
    },
    {
      "cycle": 4,
      "start_s": 540.0,
      "norm_step_time_on": 1.02,
      "norm_step_time_off_adjacent": 1.001,
      "ratio": 1.019,
      "temp_on": 64.0,
      "temp_off": 65.0,
      "slow_state_share_on": 1.0,
      "slow_state_share_off": 0.912
    }
  ],
  "cycles_summary": {
    "n": 5,
    "ratio_median": 1.019,
    "ratio_min": 1.016,
    "ratio_max": 1.186,
    "cycles_with_ratio_above_1": 5
  },
  "regression_norm_step_time": {
    "on": 0.037,
    "per_deg_c": 0.0158,
    "per_minute": -0.0081,
    "n": 18413,
    "note": "normalised step time ~ 1 + on + temperature + time"
  }
}
```

## Memory-clock state effect (model-free)

```
{
  "reference_mem_clock_mhz": 9001.0,
  "share_of_decode_steps": {
    "9001.0": 0.888,
    "11001.0": 0.112
  },
  "matched_comparisons": [
    {
      "decode_reqs": "(4, 8]",
      "decode_kv_tokens": "(-1.0, 2000.0]",
      "mem_clock_mhz": 11001.0,
      "n": 116,
      "n_ref": 573,
      "step_time_ratio_vs_ref": 0.835
    },
    {
      "decode_reqs": "(4, 8]",
      "decode_kv_tokens": "(2000.0, 5000.0]",
      "mem_clock_mhz": 11001.0,
      "n": 1989,
      "n_ref": 17065,
      "step_time_ratio_vs_ref": 0.832
    }
  ],
  "weighted_ratio": 0.832
}
```

## Clock elasticity (H1b)

```
{
  "decode_only": {
    "n": 20033,
    "elasticity": -0.07690422410110055
  },
  "prefill_heavy": {
    "n": 1,
    "note": "not enough clock variation"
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
  "requests": 577,
  "errors_counted_as_failures": 0,
  "attainment": 1.0,
  "sent": 577,
  "unrecorded_counted_as_failures": 0,
  "attainment_over_sent": 1.0,
  "attainment_by_capacity_quartile": {
    "q1_fastest": {
      "attainment": 1.0,
      "mean_s": 1.1173526339624038,
      "n": 143
    },
    "q2": {
      "attainment": 1.0,
      "mean_s": 1.2031552102941991,
      "n": 142
    },
    "q3": {
      "attainment": 1.0,
      "mean_s": 1.2175823603558018,
      "n": 142
    },
    "q4_slowest": {
      "attainment": 1.0,
      "mean_s": 1.225831467927907,
      "n": 142
    }
  }
}
```

![capacity_trace.png](capacity_trace.png)
![slo_vs_capacity.png](slo_vs_capacity.png)
